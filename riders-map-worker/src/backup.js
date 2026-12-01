/* 30 Nov: automatic daily backup of the live database (Turso) into Cloudflare D1.
   - Runs from its own cron ("*\/5 * * * *"), never inside the every-minute cron, so a failure here
     cannot touch notifications.
   - Due when today's (Cairo) backup is not done AND it is 03:00 Cairo or later (or no backup exists yet).
   - Works in small steps (400 rows per query, state saved after each part) so it resumes on the next
     tick if an invocation is cut short.
   - Output: SQL text (CREATE + INSERT), gzip per part, base64, stored in D1 table backup_parts.
     The parts are independent gzip members: concatenating the decoded bytes in seq order gives one
     valid .sql.gz file.
   - Keeps the newest 14 days. Not a single transaction: rows written during the few minutes the
     dump takes can be missing from that day's file. */

export const BK_KEEP = 14;
const BK_ROWS = 400;
const BK_PIECE = 600000; // base64 chars per stored row (multiple of 4)
const BK_BUDGET_MS = 20000;
let __bkDoneDay = '';
let __bkReady = false;

function cairoDay(ts) {
  return new Intl.DateTimeFormat('en-CA', { timeZone: 'Africa/Cairo', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date(ts || Date.now()));
}
function cairoHour(ts) {
  return Number(new Intl.DateTimeFormat('en-GB', { timeZone: 'Africa/Cairo', hour: '2-digit', hourCycle: 'h23' }).format(new Date(ts || Date.now())));
}
function lit(v) {
  if (v === null || v === undefined) return 'NULL';
  if (typeof v === 'number') return Number.isFinite(v) ? String(v) : 'NULL';
  return "'" + String(v).replace(/'/g, "''") + "'";
}
async function gzB64(text) {
  const stream = new Blob([text]).stream().pipeThrough(new CompressionStream('gzip'));
  const buf = new Uint8Array(await new Response(stream).arrayBuffer());
  let bin = '';
  for (let i = 0; i < buf.length; i += 8192) bin += String.fromCharCode.apply(null, buf.subarray(i, i + 8192));
  return btoa(bin);
}
async function ensureTables(d1) {
  if (__bkReady) return;
  await d1.prepare('CREATE TABLE IF NOT EXISTS backup_runs(day TEXT PRIMARY KEY, status TEXT, tix INTEGER DEFAULT 0, off INTEGER DEFAULT 0, seq INTEGER DEFAULT 0, tables TEXT, nrows INTEGER DEFAULT 0, bytes INTEGER DEFAULT 0, started INTEGER, finished INTEGER, err TEXT)').run();
  await d1.prepare('CREATE TABLE IF NOT EXISTS backup_parts(day TEXT NOT NULL, seq INTEGER NOT NULL, data TEXT NOT NULL, PRIMARY KEY(day, seq))').run();
  __bkReady = true;
}
async function putPart(d1, day, seq, text) {
  const b64 = await gzB64(text);
  let n = 0;
  for (let i = 0; i < b64.length || i === 0; i += BK_PIECE) {
    await d1.prepare('INSERT OR REPLACE INTO backup_parts(day,seq,data) VALUES(?,?,?)').bind(day, seq + n, b64.slice(i, i + BK_PIECE)).run();
    n++;
  }
  return { pieces: n, bytes: b64.length };
}

/* src: the live database (Turso adapter or D1), d1: the D1 binding that stores backups,
   claim(slot): async fn returning true for exactly one caller, note(k, obj): async fn to log status. */
export async function runBackup(src, d1, claim, note, forceDay) {
  if (!src || !d1 || !d1.prepare) return { skipped: 'no_db' };
  const day = forceDay || cairoDay(); // forceDay = manual backup run (admin button), kept apart from the daily one
  if (!forceDay && __bkDoneDay === day) return { skipped: 'done_today' };
  await ensureTables(d1);
  let run = await d1.prepare('SELECT * FROM backup_runs WHERE day=?').bind(day).first();
  if (run && run.status === 'done') { if (!forceDay) __bkDoneDay = day; return { skipped: 'done_today' }; }
  if (!run) {
    const any = await d1.prepare("SELECT day FROM backup_runs WHERE status='done' AND length(day)=10 LIMIT 1").first();
    if (!forceDay && any && cairoHour() < 3) return { skipped: 'waiting_for_3am' };
    if (!(await claim())) return { skipped: 'claimed_elsewhere' };
    await d1.prepare("INSERT OR IGNORE INTO backup_runs(day,status,started) VALUES(?, 'running', ?)").bind(day, Date.now()).run();
    run = await d1.prepare('SELECT * FROM backup_runs WHERE day=?').bind(day).first();
  } else if (!(await claim())) return { skipped: 'claimed_elsewhere' };

  const t0 = Date.now();
  try {
    let tables = run.tables ? JSON.parse(run.tables) : null;
    let tix = run.tix || 0, off = run.off || 0, seq = run.seq || 0, nrows = run.nrows || 0, bytes = run.bytes || 0;
    const save = () => d1.prepare('UPDATE backup_runs SET tix=?, off=?, seq=?, tables=?, nrows=?, bytes=? WHERE day=?').bind(tix, off, seq, JSON.stringify(tables), nrows, bytes, day).run();
    if (!tables) {
      const meta = await src.prepare("SELECT type, name, sql FROM sqlite_master WHERE sql IS NOT NULL AND name NOT LIKE 'sqlite_%' AND name NOT LIKE 'backup_%' AND tbl_name NOT LIKE 'backup_%' ORDER BY CASE type WHEN 'table' THEN 0 ELSE 1 END, name").all();
      const m = meta.results || [];
      tables = m.filter(r => r.type === 'table').map(r => r.name);
      let text = '-- team_mh backup ' + day + ' (Cairo), created ' + new Date().toISOString() + '\n-- source: live Turso database\nPRAGMA foreign_keys=OFF;\n';
      for (const r of m) text += String(r.sql).replace(/^CREATE TABLE /i, 'CREATE TABLE IF NOT EXISTS ').replace(/^CREATE INDEX /i, 'CREATE INDEX IF NOT EXISTS ').replace(/^CREATE UNIQUE INDEX /i, 'CREATE UNIQUE INDEX IF NOT EXISTS ') + ';\n';
      const w = await putPart(d1, day, seq, text); seq += w.pieces; bytes += w.bytes;
      await save();
    }
    while (tix < tables.length && Date.now() - t0 < BK_BUDGET_MS) {
      const t = String(tables[tix]).replace(/"/g, '""');
      let rows;
      try { rows = (await src.prepare('SELECT * FROM "' + t + '" ORDER BY rowid LIMIT ? OFFSET ?').bind(BK_ROWS, off).all()).results || []; }
      catch (e) { rows = (await src.prepare('SELECT * FROM "' + t + '" LIMIT ? OFFSET ?').bind(BK_ROWS, off).all()).results || []; }
      if (rows.length) {
        const cols = Object.keys(rows[0]);
        const head = 'INSERT INTO "' + t + '"(' + cols.map(c => '"' + c.replace(/"/g, '""') + '"').join(',') + ') VALUES ';
        let text = '';
        for (const r of rows) text += head + '(' + cols.map(c => lit(r[c])).join(',') + ');\n';
        const w = await putPart(d1, day, seq, text); seq += w.pieces; bytes += w.bytes;
        off += rows.length; nrows += rows.length;
      }
      if (rows.length < BK_ROWS) { tix++; off = 0; }
      await save();
    }
    if (tix >= tables.length) {
      // footer: live row counts at the end, so a restore can be checked against the dump
      const counts = {};
      for (const name of tables) { const q = String(name).replace(/"/g, '""'); const c = await src.prepare('SELECT count(*) AS n FROM "' + q + '"').first(); counts[name] = c ? c.n : null; }
      const w = await putPart(d1, day, seq, '-- live row counts at end of dump: ' + JSON.stringify(counts) + '\n-- dumped rows total: ' + nrows + '\n'); seq += w.pieces; bytes += w.bytes;
      await save();
      await d1.prepare("UPDATE backup_runs SET status='done', finished=?, err=NULL WHERE day=?").bind(Date.now(), day).run();
      if (!forceDay) __bkDoneDay = day;
      // keep the newest BK_KEEP daily backups and the newest 5 manual ones (manual keys are longer than YYYY-MM-DD)
      const all = ((await d1.prepare('SELECT day FROM backup_runs ORDER BY day DESC').all()).results || []).map(r => r.day);
      const days = all.filter(d => d.length === 10), manual = all.filter(d => d.length > 10);
      for (const old of days.slice(BK_KEEP).concat(manual.slice(5))) {
        await d1.prepare('DELETE FROM backup_parts WHERE day=?').bind(old).run();
        await d1.prepare('DELETE FROM backup_runs WHERE day=?').bind(old).run();
      }
      if (note) await note(forceDay ? 'backup:manual' : 'backup:last', { day, rows: nrows, tables: tables.length, stored_b64_bytes: bytes, parts: seq, finished: Date.now(), counts });
      return { done: true, day, rows: nrows, parts: seq };
    }
    return { progress: true, day, tix, tables: tables.length };
  } catch (e) {
    try { await d1.prepare('UPDATE backup_runs SET err=? WHERE day=?').bind(String(e && e.message || e).slice(0, 300), day).run(); } catch {}
    if (note) { try { await note('backup:err', { day, ts: Date.now(), err: String(e && e.message || e).slice(0, 300) }); } catch {} }
    return { error: String(e && e.message || e) };
  }
}

export async function listBackups(d1) {
  await ensureTables(d1);
  const r = await d1.prepare('SELECT day,status,nrows,bytes,started,finished,err FROM backup_runs ORDER BY day DESC').all();
  return r.results || [];
}

/* Returns the concatenated gzip bytes of one day's backup (a valid .sql.gz). */
export async function readBackup(d1, day) {
  const rows = (await d1.prepare('SELECT data FROM backup_parts WHERE day=? ORDER BY seq').bind(day).all()).results || [];
  if (!rows.length) return null;
  const chunks = rows.map(r => { const bin = atob(r.data); const u = new Uint8Array(bin.length); for (let i = 0; i < bin.length; i++) u[i] = bin.charCodeAt(i); return u; });
  const out = new Uint8Array(chunks.reduce((a, c) => a + c.length, 0));
  let p = 0; for (const c of chunks) { out.set(c, p); p += c.length; }
  return out;
}
