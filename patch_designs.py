import io, re, sys

p = '/home/sandbox/team_mh/index.html'
src = io.open(p, encoding='utf-8').read()
orig_len = len(src)

# ---------- A. replace theme modal markup ----------
start = src.index('<div id="themeModal"')
end = src.index('<style>\n#mkFab', start)
old_modal = src[start:end]
new_modal = '''<div id="themeModal" style="display:none;position:fixed;inset:0;background:#000c;z-index:75;overflow:auto;padding:12px" onclick="if(event.target===this)this.style.display='none'">
 <div class="card" style="max-width:940px;margin:auto">
  <div class="row"><h3 style="margin:0">🎨 تصميم الموقع</h3><span id="themeSaved" class="sub" style="color:#4ade80"></span><button class="btn" style="margin-inline-start:auto" onclick="$('themeModal').style.display='none'">✕</button></div>
  <div class="sub" style="margin-bottom:10px;line-height:1.9">اختار تصميم كامل للموقع كله: الشكل والقوايم والجداول والأزرار وصفحة الدخول — مش ألوان بس. دوس على أي تصميم تشوفه على الموقع فورًا كمعاينة، وتقدر ترجع في أي وقت. مفيش أي حاجة بتتحفظ غير لما تدوس «حفظ التصميم».</div>
  <div id="siteDesignGrid" class="dz-grid"></div>
  <div class="row" style="margin-top:12px"><button type="button" class="btn" onclick="resetDesign()">↩️ رجوع للتصميم الأصلي</button><span id="designNow" class="sub"></span></div>
 </div>
</div>
'''
src = src[:start] + new_modal + src[end:]

# ---------- B. replace SITE_THEMES block + theme functions ----------
jstart = src.index('const SITE_THEMES=[')
jend = src.index('async function saveLoginTitle(){', jstart)
new_js = r'''const DESIGNS=[
{id:'cockpit',n:'لوحة القيادة',note:'كثيف داكن · قائمة جانبية',mode:'dark',nav:'sidebar',card:'flat',kpi:'bar',table:'compact',btn:'soft',t:['#070d18','#0e1727','#22d3ee','#e8eef8']},
{id:'modern',n:'حديث',note:'فاتح هوائي · شريط علوي',mode:'light',nav:'topbar',card:'elev',kpi:'bento',table:'line',btn:'pill',t:['#f4f6f9','#ffffff','#2563eb','#0f172a']},
{id:'aurora',n:'أورورا',note:'زجاج بنفسجي · قائمة عائمة',mode:'dark',nav:'drawer',card:'glass',kpi:'tile',table:'line',btn:'pill',t:['#0a0a16','#1a1140','#a78bfa','#f2f0ff']},
{id:'minimal',n:'مينيمال',note:'أبيض بخطوط رفيعة · جانبية',mode:'light',nav:'sidebar',card:'open',kpi:'plain',table:'line',btn:'outline',t:['#ffffff','#ffffff','#111111','#111111']},
{id:'office',n:'مكتبي',note:'رمادي مؤسسي · تبويبات علوية',mode:'light',nav:'topbar',card:'outline',kpi:'top',table:'grid',btn:'square',t:['#eef1f5','#ffffff','#1d4ed8','#1b2b40']},
{id:'neon',n:'نيون',note:'أسود بلمعة سماوي · جانبية',mode:'dark',nav:'sidebar',card:'glow',kpi:'bar',table:'line',btn:'pill',t:['#05060a','#0a0d16','#22d3ee','#e6f6ff']},
{id:'editorial',n:'تحريري',note:'كريمي بخط عربي قديم',mode:'light',nav:'drawer',card:'open',kpi:'plain',table:'line',btn:'outline',t:['#faf7f1','#fdfbf7','#b45309','#211c15']},
{id:'midnight',n:'ليلي',note:'كحلي هادئ · قائمة جانبية',mode:'dark',nav:'sidebar',card:'elev',kpi:'top',table:'zebra',btn:'soft',t:['#0a0f1e','#121a2e','#6366f1','#eef2fb']},
{id:'dense',n:'مضغوط',note:'عالي الكثافة · شريط علوي',mode:'dark',nav:'topbar',card:'outline',kpi:'bar',table:'grid',btn:'square',t:['#0d1117','#131a24','#58a6ff','#e6edf6']},
{id:'corporate',n:'مؤسسي',note:'أبيض وكحلي · تبويبات علوية',mode:'light',nav:'topbar',card:'stripe',kpi:'top',table:'grid',btn:'soft',t:['#f2f5f9','#ffffff','#1e3a8a','#12233d']},
{id:'warm',n:'دافئ',note:'بني دافئ · قائمة جانبية',mode:'dark',nav:'drawer',card:'elev',kpi:'tile',table:'line',btn:'pill',t:['#171210','#211a16','#f59e0b','#fbf1e7']},
{id:'sage',n:'هادئ',note:'أخضر فاتح مريح · جانبية',mode:'light',nav:'sidebar',card:'flat',kpi:'tile',table:'line',btn:'pill',t:['#eef4ef','#ffffff','#0f766e','#123527']},
{id:'carbon',n:'كربون',note:'جرافيت وليموني · جانبية',mode:'dark',nav:'sidebar',card:'outline',kpi:'bar',table:'compact',btn:'square',t:['#14171c','#1a1e24','#a3e635','#eef1f5']},
{id:'rose',n:'وردي',note:'وردي ناعم · تبويبات علوية',mode:'light',nav:'topbar',card:'elev',kpi:'bento',table:'line',btn:'pill',t:['#fdf3f7','#ffffff','#9d174d','#3f1029']},
{id:'porcelain',n:'بورسلين',note:'أبيض بارد · قائمة',mode:'light',nav:'drawer',card:'outline',kpi:'top',table:'zebra',btn:'soft',t:['#f7f8fa','#ffffff','#0f4c81','#161d26']}
];
const DESIGN_KEY='pd_site_design';
let DESIGN_PREVIEW=null;
function savedDesign(){try{const d=JSON.parse(localStorage.getItem(DESIGN_KEY)||'null');return d&&d.id?d:null}catch(e){return null}}
function designSpec(id){return DESIGNS.find(d=>d.id===id)||null}
function setDesignAttrs(spec){
 const h=document.documentElement;
 if(!spec){['design','dmode','dnav','dcard','dkpi','dtable','dbtn'].forEach(k=>delete h.dataset[k]);try{const t=localStorage.getItem('pd_theme');if(t==='light')h.dataset.theme='light';else delete h.dataset.theme}catch(e){}return}
 h.dataset.design=spec.id;h.dataset.dmode=spec.mode||'dark';h.dataset.dnav=spec.nav||'drawer';h.dataset.dcard=spec.card||'flat';h.dataset.dkpi=spec.kpi||'top';h.dataset.dtable=spec.table||'line';h.dataset.dbtn=spec.btn||'soft';
 delete h.dataset.theme;
}
function designThumb(d){
 const bg=d.t[0],card=d.t[1],ac=d.t[2],tx=d.t[3],nav=d.nav;
 let h='<span class="dz-thumb" style="background:'+bg+'">';
 if(nav==='sidebar')h+='<i style="top:0;bottom:0;inset-inline-start:0;width:24px;background:'+card+';border-inline-end:1px solid '+ac+'33"></i>';
 if(nav==='topbar')h+='<i style="top:0;inset-inline:0;height:14px;background:'+card+';border-bottom:1px solid '+ac+'44"></i>';
 const pad=nav==='sidebar'?30:8, top=nav==='topbar'?18:6, w='(100% - '+pad+'px)/4';
 for(let i=0;i<4;i++)h+='<i style="top:'+(top+4)+'px;inset-inline-start:calc('+pad+'px + '+i+'*'+w+');width:calc('+w+' - 4px);height:15px;background:'+card+';border-top:2px solid '+ac+'"></i>';
 h+='<i style="top:'+(top+26)+'px;inset-inline-start:'+pad+'px;inset-inline-end:8px;height:5px;background:'+ac+'aa"></i>';
 for(let i=0;i<3;i++)h+='<i style="top:'+(top+37+i*9)+'px;inset-inline-start:'+pad+'px;inset-inline-end:8px;height:5px;background:'+tx+'26"></i>';
 return h+'</span>';
}
function renderDesignGrid(){
 const g=$('siteDesignGrid');if(!g)return;
 const saved=savedDesign(), cur=DESIGN_PREVIEW?DESIGN_PREVIEW.id:(saved?saved.id:'');
 g.innerHTML=DESIGNS.map(d=>'<button type="button" class="dz-card'+(cur===d.id?' on':'')+'" onclick="previewDesign(\''+d.id+'\')">'+designThumb(d)+'<span class="dz-name">'+esc(d.n)+'</span><span class="dz-note">'+esc(d.note)+'</span></button>').join('');
 const now=$('designNow');if(now)now.textContent=saved?('الحالي: '+saved.n):'الحالي: التصميم الأصلي';
}
function designBar(){
 let b=$('designPreviewBar');
 if(b)return b;
 b=document.createElement('div');b.id='designPreviewBar';b.style.display='none';
 b.innerHTML='<b id="dpbName"></b><span class="sub" id="dpbHint">معاينة — لسه متحفظش</span><span class="dpb-sp"></span><button class="pr" type="button" onclick="saveDesign()">✅ حفظ التصميم</button><button type="button" onclick="cancelDesignPreview()">✕ إلغاء</button><button type="button" onclick="resetDesign()">↩️ الأصلي</button>';
 document.body.appendChild(b);return b;
}
function showDesignBar(spec){
 const b=designBar();b.style.display='flex';$('dpbName').textContent='👁 '+spec.n;
 document.body.classList.add('design-previewing');
}
function hideDesignBar(){const b=$('designPreviewBar');if(b)b.style.display='none';document.body.classList.remove('design-previewing')}
function previewDesign(id){
 const s=designSpec(id);if(!s)return;
 DESIGN_PREVIEW=s;setDesignAttrs(s);showDesignBar(s);renderDesignGrid();
 try{if(window.Chart&&Chart.getChart)Object.values(Chart.instances||{}).forEach(c=>{try{c.resize()}catch(e){}})}catch(e){}
}
function saveDesign(){
 const s=DESIGN_PREVIEW||savedDesign();if(!s)return;
 try{localStorage.setItem(DESIGN_KEY,JSON.stringify({id:s.id,n:s.n,mode:s.mode,nav:s.nav,card:s.card,kpi:s.kpi,table:s.table,btn:s.btn}))}catch(e){}
 DESIGN_PREVIEW=null;hideDesignBar();renderDesignGrid();
 const sv=$('themeSaved');if(sv){sv.textContent='اتحفظ ✅';setTimeout(()=>{if(sv)sv.textContent=''},2500)}
}
function cancelDesignPreview(){
 DESIGN_PREVIEW=null;hideDesignBar();setDesignAttrs(savedDesign());renderDesignGrid();
}
function resetDesign(){
 try{localStorage.removeItem(DESIGN_KEY)}catch(e){}
 DESIGN_PREVIEW=null;hideDesignBar();setDesignAttrs(null);renderDesignGrid();
 const sv=$('themeSaved');if(sv){sv.textContent='رجعت للأصلي';setTimeout(()=>{if(sv)sv.textContent=''},2500)}
}
function openThemePicker(){
 const sv=$('themeSaved');if(sv)sv.textContent='';
 renderDesignGrid();
 const b=$('designPreviewBar');if(b&&DESIGN_PREVIEW)showDesignBar(DESIGN_PREVIEW);
 $('themeModal').style.display='';
}
function applySavedDesign(){setDesignAttrs(savedDesign())}
try{applySavedDesign()}catch(e){}
'''
src = src[:jstart] + new_js + src[jend:]

# ---------- C. inline designs.css before </head> ----------
css = io.open('/home/sandbox/team_mh/designs.css', encoding='utf-8').read()
head_close = src.index('</head>')
src = src[:head_close] + '<style id="siteDesignCss">\n' + css + '\n</style>\n' + src[head_close:]

# ---------- D. early apply on load (avoid flash) ----------
marker = "<script>try{const st=localStorage.getItem('pd_site_theme');if(st)document.documentElement.dataset.stheme=st}catch(e){}</script>"
early = marker + """
<script>try{const d=JSON.parse(localStorage.getItem('pd_site_design')||'null');if(d&&d.id){const h=document.documentElement;h.dataset.design=d.id;h.dataset.dmode=d.mode||'dark';h.dataset.dnav=d.nav||'drawer';h.dataset.dcard=d.card||'flat';h.dataset.dkpi=d.kpi||'top';h.dataset.dtable=d.table||'line';h.dataset.dbtn=d.btn||'soft';delete h.dataset.theme}}catch(e){}</script>"""
assert marker in src
src = src.replace(marker, early, 1)

io.open(p, 'w', encoding='utf-8').write(src)
print('ok', orig_len, '->', len(src))
