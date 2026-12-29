/* ============ menu latéral ============ */
st.nav='home';
const SIDE_ICONS={home:ico('home'),news:ico('news'),map:ico('map'),sectors:ico('sectors'),themes:ico('themes'),method:ico('method'),all:ico('all')};
const GLOBAL_NAV=['al','etf','etfx','sim','funds','cal','divs','home','news','method','compare','watch','wn','pf'];
const navKey=()=>GLOBAL_NAV.includes(st.nav)?st.nav:'ALL/'+st.nav;
/*TABBAR>*/
// Lot 2.1 : entrée active de la barre du bas (une seule à la fois ; aucune dans les autres pages)
function tbKey(s){return s.tab==='home'?'home':s.tab==='pf'?'pf':s.tab==='list'?(s.watch?'watch':'list'):'';}
// glissement horizontal dans une fiche : onglet suivant ou précédent ; seuil et direction franche pour laisser le défilement
// vertical (rien non plus sur un graphique, une zone qui défile en largeur ou un champ de saisie)
function swipeDir(dx,dy,ms){return Math.abs(dx)>=60&&Math.abs(dx)>=2*Math.abs(dy)&&ms<=700?(dx<0?1:-1):0;}
/*<TABBAR*/
function tbMark(){const k=tbKey(st);document.querySelectorAll('#tabbar button').forEach(b=>{if(b.dataset.tb===k)b.setAttribute('aria-current','page');else b.removeAttribute('aria-current');});}
function tbInit(){
  if(!FEATURES.tabbar&&store.get('feat_tabbar')!=='1') return;
  document.body.classList.add('tb');
  $('#tabbar').onclick=e=>{const b=e.target.closest('button[data-tb]');if(!b)return;const k=b.dataset.tb;
    if(k==='search'){ckOpen();return;}
    if($('#drawer').classList.contains('open'))closeDetail();
    navTo(k==='list'?'list:all':k);};
  let t0=null;const dr=$('#drawer');
  dr.addEventListener('touchstart',e=>{const x=e.target;t0=null;if(e.touches.length!==1||x.closest('svg,canvas,iframe,input,select,textarea,#dtabs'))return;
    for(let a=x;a&&a!==dr;a=a.parentElement){if(a.scrollWidth>a.clientWidth+2&&/(auto|scroll)/.test(getComputedStyle(a).overflowX))return;}
    const p=e.touches[0];t0={x:p.clientX,y:p.clientY,t:Date.now()};},{passive:true});
  dr.addEventListener('touchend',e=>{if(!t0)return;const p=e.changedTouches[0],d=swipeDir(p.clientX-t0.x,p.clientY-t0.y,Date.now()-t0.t);t0=null;if(!d)return;
    const bs=[...dr.querySelectorAll('#dtabs button')],i=bs.findIndex(b=>b.classList.contains('on')),nb=bs[i+d];
    if(nb){nb.click();nb.scrollIntoView({block:'nearest',inline:'center'});}},{passive:true});
}
function markSide(){
  tbMark();
  const k=navKey();
  document.querySelectorAll('#snav a[data-nav]').forEach(a=>{const on=a.dataset.nav===k;a.classList.toggle('on',on);if(on){const d=a.closest('details');if(d)d.open=true;}});
}
function buildSide(){
  const cats={};THEMES.forEach(t=>(cats[t.cat]=cats[t.cat]||[]).push(t));
  const order=["Avantage concurrentiel","Structure de marché","Technologie","Énergie & ressources","Industrie & défense","Consommation","Santé","Finance","Infrastructures","Qualité","Rendement"];
  const catList=order.filter(c=>cats[c]).concat(Object.keys(cats).filter(c=>!order.includes(c)));
  const cur=navKey();
  const a=(key,label,ic,nb)=>`<a data-nav="${esc(key)}" class="${cur===key?'on':''}"><span class="ic">${ic||''}</span>${label}${nb!==undefined?`<span class="nb">${nb}</span>`:''}</a>`;
  const today=NEWS.filter(it=>Date.now()/1000-it.ts<86400).length;
  let h=a('home','Accueil',ico('home'))+a('news','Actualités',ico('news'),today||undefined);
  { // une seule entrée pour toutes les actions : le marché (S&P 500, STOXX 600…) est un filtre de la liste, pas une rubrique
    const P='ALL/',inPreset=cur.startsWith(P+'preset:'),inTheme=cur.startsWith(P+'theme:'),MF=svAll('f');
    h+=`<span class="sec">Actions</span>`+a(P+'list:all','Toutes les actions',ico('all'),ALL.length)
      +a(P+'map','Carte du marché',ico('map'))+a(P+'sectors','Secteurs',ico('sectors'))
      +(MF.length?`<details open><summary><span class="ic">${ico('watch')}</span>Mes filtres</summary><div class="ssub">${MF.map(([id,x])=>a(P+'flt:'+id,`<span class="notr">${esc(x.n)}</span>`,'',fltCount(x.q))).join('')}</div></details>`:'')
      +`<details ${inPreset?'open':''}><summary><span class="ic">${ico('watch')}</span>Sélections</summary><div class="ssub">${PRESETS.map(p=>a(P+'preset:'+p.k,p.t,'',ALL.filter(p.f).length)).join('')}</div></details>`
      +`<details ${inTheme?'open':''}><summary><span class="ic">${ico('themes')}</span>MOAT &amp; thèmes</summary><div class="ssub">${catList.map(cat=>`<span class="cat">${esc(cat)}</span>`+cats[cat].map(t=>a(P+'theme:'+t.id,esc(t.name),'',ALL.filter(c=>c.id in t.members).length)).join('')).join('')}${a(P+'themes','Vue d\'ensemble des thèmes','')}</div></details>`;
  }
  if(ETFS.length)h+=`<span class="sec">ETF</span>`+a('etf','Tous les ETF',ico('etf'),ETFS.length)+(featOn('etfx')?a('etfx','Chevauchement',ico('etfx')):'')+(featOn('sim')?a('sim',"Et si j'avais investi",ico('sim')):'');
  h+=`<span class="sec">Outils</span>`+a('pf','Mon portefeuille',ico('pf'))+a('wn','Quoi de neuf',ico('wn'),wnCount()||undefined)+(featOn('alerts')?a('al','Alertes',ico('al'),alCount()||undefined):'')+a('watch','Ma liste',ico('watch'),(wlShown().length+wlEtfs().length)||undefined)+a('compare','Comparateur',ico('compare'),CMP.length||undefined)
    +(featOn('cal')?a('cal','Calendrier des résultats',ico('cal')):'')+(featOn('divs')?a('divs','Dividendes à venir',ico('divs')):'')+(featOn('funds')&&FUNDS.length?a('funds','Grands fonds',ico('funds')):'');
  h+=`<span class="sec">Aide</span>`+a('method','Méthodologie & glossaire',ico('method'));
  $('#snav').innerHTML=h;
}
// Marché affiché par la liste, la carte et les secteurs : 'ALL' (tout) ou un indice
function setIdx(ix){if(ix!=='ALL'&&!IXK.includes(ix))ix='ALL';if(ix!==st.idx){st.idx=ix;refreshAll();}}
const ixT=()=>st.idx==='ALL'?'':DATA.indices[st.idx]+' · ';
function navTo(key){
  if(key.includes('/')){
    const [ix,rest]=key.split('/');
    setIdx(ix);
    key=rest;
  }
  if(key==='watch') goWatch();
  else if(key.startsWith('list:')) goList('all');
  else if(key.startsWith('flt:')) goFlt(key.slice(4));
  else if(key.startsWith('preset:')) goList('preset',key.slice(7));
  else if(key.startsWith('theme:')) goList('theme',key.slice(6));
  else switchTab(key);
}
function goWatch(){
  goList('all'); st.watch=true; st.nav='watch'; switchTab('list',true); fillSelects(); renderTable(); $('#ptitle').textContent=listTitle();
}
function goList(kind,val){
  st.watch=false;st.crit=[];st.flt='';CR.ask='';CR.msg='';CR.rows=null;CR.v++;CR.f=1;
  st.preset=kind==='preset'?val:'';st.theme='';st.q='';$('#q').value='';
  st.sector='';st.country='';st.pea='';st.signal='';st.grade='';st.moat='';st.ai='';st.cap='';
  ['#fSector','#fCountry','#fPea','#fSignal','#fGrade','#fMoat','#fAI','#fCap'].forEach(s=>$(s).value='');
  if(kind==='theme'){setTheme(val);}else{$('#fTheme').value='';if(st.view==='themes'){st.view='essential';$('#view').value='essential';}}
  document.querySelectorAll('#presets .chip').forEach(x=>x.classList.toggle('on',x.dataset.k===st.preset));
  const iv=kind==='preset'&&val==='insb'; // cette sélection a ses propres colonnes
  if(iv&&VIEWS.own){st.view='own';st.sort='insb';st.dir=-1;}else if(st.view==='own'){st.view='essential';st.sort='mcap';st.dir=-1;}
  $('#view').value=st.view;
  st.nav=kind==='preset'?'preset:'+val:kind==='theme'?'theme:'+val:'list:all';
  switchTab('list',true);renderTable();
}
function listTitle(){const fl=st.flt&&svGet(st.flt,'f');if(fl)return dv(fl.n);if(st.crit.length&&!st.preset)return (st.watch?'Ma liste · ':'')+'Filtre personnalisé';const th=TBYID[st.theme],pr=PRESETS.find(p=>p.k===st.preset);return (st.watch?'Ma liste':'')+(th?(st.watch?' · ':'')+th.name:pr?(st.watch?' · ':'')+pr.t:(st.watch?'':'Toutes les actions'));}
function toggleSide(force){
  const mob=matchMedia('(max-width:900px)').matches;
  if(mob) document.body.classList.toggle('sideopen',force);
  else document.body.classList.toggle('sidecol',force===undefined?undefined:!force);
  if(!mob){store.set('sidecol',document.body.classList.contains('sidecol')?'1':'');setTimeout(()=>{if(st.tab==='map')renderMap();if(st.tab==='home')renderHome();},230);}
}

/* ============ recherche globale ============ */
/*CMDK>*/
// Palette de recherche : résultats purs (testés), sans DOM. rank(c,q) : classement de la recherche existante (rankQ).
const CK_KIND={co:'Société',page:'Page',act:'Action'};
function ckWords(x){return fold(x).split(/[\s·,&\/()-]+/).filter(Boolean);}
function ckMatch(item,f){
  if(!f) return true; const T=item.label+' '+(item.sub||'')+(typeof LANG!=='undefined'&&LANG!=='fr'?' '+tr(item.label)+' '+tr(item.sub||''):''); // en anglais : libellé traduit aussi cherchable
  const l=fold(T),b=noApos(f);
  return ckWords(T).some(w=>w.startsWith(f)||noApos(w).startsWith(b))||l.includes(f)||noApos(l).includes(b);
}
function ckFind(q,o){
  const f=fold(q),acts=(o.acts||[]).filter(x=>ckMatch(x,f)),pages=(o.pages||[]).filter(x=>ckMatch(x,f));
  const co=!f?[]:(o.co||[]).map(c=>[o.rank(c,f),c]).filter(x=>x[0]<9).sort((a,b)=>a[0]-b[0]||(b[1].mcap||b[1].aumu||0)-(a[1].mcap||a[1].aumu||0)).slice(0,8)
    .map(([_,c])=>c.etf?{t:'co',id:c.id,label:c.ticker,sub:c.name,etf:1}:{t:'co',id:c.id,label:c.ticker,sub:c.name});
  return acts.concat(co,pages).slice(0,14);
}
/*<CMDK*/
function ckPages(){
  const ix=k=>(DATA.indices||{})[k]||k,P=[{t:'page',key:'home',label:'Accueil'},{t:'page',key:'news',label:'Actualités'}];
  P.push({t:'page',key:'ALL/list:all',label:'Toutes les actions'},{t:'page',key:'ALL/map',label:'Carte du marché'},{t:'page',key:'ALL/sectors',label:'Secteurs'},...IXK.map(k=>({t:'page',key:k+'/list:all',label:ix(k),sub:'Actions'})));
  return P.concat([{t:'page',key:'pf',label:'Mon portefeuille'},{t:'page',key:'wn',label:'Quoi de neuf'},...(featOn('alerts')?[{t:'page',key:'al',label:'Alertes'}]:[]),{t:'page',key:'watch',label:'Ma liste'},
    {t:'page',key:'compare',label:'Comparateur'},{t:'page',key:'cal',label:'Calendrier des résultats'},{t:'page',key:'divs',label:'Dividendes à venir'},...(featOn('funds')&&FUNDS.length?[{t:'page',key:'funds',label:'Grands fonds'}]:[]),...(ETFS.length?[{t:'page',key:'etf',label:'ETF'},...(featOn('etfx')?[{t:'page',key:'etfx',label:"Chevauchement d'ETF"}]:[]),...(featOn('sim')?[{t:'page',key:'sim',label:"Et si j'avais investi"}]:[])]:[]),{t:'page',key:'method',label:'Méthodologie & glossaire'},{t:'page',key:'settings',label:'Paramètres'}]);
}
function ckActs(){
  const c=$('#drawer').classList.contains('open')&&window._dc; if(!c) return [];
  return [{t:'act',a:'wl',id:c.id,label:(WL.has(c.id)?'Retirer de ma liste : ':'Ajouter à ma liste : ')+c.ticker},
          {t:'act',a:'cmp',id:c.id,label:(CMP.includes(c.id)?'Retirer du comparateur : ':'Comparer : ')+c.ticker}];
}
let CK_OPENER=null,CKR=[],CKI=0;
function ckRender(){
  const L=$('#ckList'),inp=$('#ckIn');
  CKR=ckFind(inp.value,{co:SALL,pages:ckPages(),acts:ckActs(),rank:rankQ}); CKI=Math.min(CKI,Math.max(0,CKR.length-1));
  L.innerHTML=CKR.map((r,i)=>`<li id="ck${i}" role="option" aria-selected="${i===CKI}" data-i="${i}"><span class="k">${r.etf?'ETF':CK_KIND[r.t]}</span><b>${esc(r.label)}</b><span class="s">${esc(r.sub||'')}</span></li>`).join('')
    ||'<li class="none" role="option" aria-disabled="true" aria-selected="false">Aucun résultat</li>';
  inp.setAttribute('aria-activedescendant',CKR.length?'ck'+CKI:'');
}
function ckMove(d){if(!CKR.length)return;CKI=(CKI+d+CKR.length)%CKR.length;$('#ckList').querySelectorAll('li[role=option]').forEach((li,i)=>li.setAttribute('aria-selected',String(i===CKI)));
  $('#ckIn').setAttribute('aria-activedescendant','ck'+CKI);const li=$('#ck'+CKI);if(li)li.scrollIntoView({block:'nearest'});}
function ckOpen(){CK_OPENER=document.activeElement;hideTip();$('#cmdk').classList.add('open');$('#ckIn').value='';CKI=0;ckRender();$('#ckIn').focus();}
function ckClose(back){$('#cmdk').classList.remove('open');if(back!==false&&CK_OPENER&&CK_OPENER.isConnected)CK_OPENER.focus({preventScroll:true});CK_OPENER=null;}
function ckGo(r){
  if(!r) return; ckClose(r.t==='act');
  if(r.t==='co') openDetail(r.id);
  else if(r.t==='act'){if(r.a==='wl')toggleWL(r.id);else toggleCmp(r.id);}
  else if(r.key==='settings') setOpen(true);
  else {if($('#drawer').classList.contains('open'))closeDetail();navTo(r.key);}
}
const ckTyping=t=>!!(t&&t.closest&&t.closest('input,textarea,select,[contenteditable=""],[contenteditable="true"]'));
function ckKey(e){ // raccourcis globaux, désactivés quand on écrit dans un champ
  if($('#cmdk').classList.contains('open')||ckTyping(e.target)||e.altKey) return;
  if(((e.ctrlKey||e.metaKey)&&!e.shiftKey&&(e.key==='k'||e.key==='K'))||(e.key==='/'&&!e.ctrlKey&&!e.metaKey)){e.preventDefault();ckOpen();}
}
function gsearch(){
  const q=fold($('#gq').value),box=$('#gres');
  if(st.tab==='list'&&!$('#drawer').classList.contains('open')){ // dans la liste, le champ du haut la filtre ; les titres d'ailleurs ne sont proposés que si rien ne correspond
    if(st.q!==$('#gq').value){st.q=$('#gq').value;$('#q').value=st.q;renderTable();}
    if(window._rows&&_rows.length){box.innerHTML='';box.style.display='none';return;}
  }
  if(!q){box.style.display='none';return;}
  const L=SALL.map(c=>[rankQ(c,q),c])
    .filter(x=>x[0]<9).sort((a,b)=>a[0]-b[0]||szOf(b[1])-szOf(a[1])).slice(0,8);
  box.innerHTML=L.map(([_,c],i)=>`<a data-open="${esc(c.id)}" class="${i===0?'on':''}"><b>${esc(c.ticker)}</b><span class="mut" style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(c.name)}</span><small>${c.etf?'ETF':esc(IDXLAB[c.index])}</small></a>`).join('')||'<div class="mut" style="padding:10px 12px">Aucun titre trouvé.</div>';
  box.style.display='block';
}

