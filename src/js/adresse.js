/* ============ état de la vue dans l'adresse (hash), pour partager une vue précise ============ */
/*HASH>*/
// clé courte dans l'adresse -> champ de l'état ; seules les valeurs non vides et différentes du défaut sont écrites
const HKEYS = {ec:'etcat',er:'etreg',ez:'etz',ef:'etfee',ea:'etaum',ep:'etrep',ed:'etdis',eo:'etpea',eq:'etq',es:'ets',o:'ov',si:'simid',fd:'fund',lv:'cview',ld:'cday',lm:'cmine',li:'cidx',ls:'csec',nm:'nmine',nt:'ntype',ni:'nidx',ns:'nsec',nc:'nctry',nr:'nsrc',nq:'nq',t:'tab',ix:'idx',p:'preset',th:'theme',q:'q',sec:'sector',cty:'country',pea:'pea',sig:'signal',g:'grade',moat:'moat',ai:'ai',cap:'cap',cr:'crit',v:'view',s:'sort',d:'dir',f:'fiche',ft:'dtab',c:'cmp'};
const HDEF = {view:'essential',sort:'mcap',dir:-1};
function encodeState(o){
  const parts=[];
  for(const [k,n] of Object.entries(HKEYS)){
    let v=o[n]; if(Array.isArray(v)) v=v.join(',');
    if(v==null||v===''||v===HDEF[n]) continue;
    parts.push(k+'='+encodeURIComponent(String(v)).replace(/%2C/g,','));
  }
  return parts.length?'#'+parts.join('&'):'';
}
// Lecture tolérante : clés inconnues, valeurs mal encodées ou trop longues ignorées (jamais d'erreur)
function decodeState(h){
  const o={};
  String(h||'').replace(/^#/,'').split('&').forEach(kv=>{
    const i=kv.indexOf('='); if(i<1) return;
    const k=kv.slice(0,i); if(!Object.prototype.hasOwnProperty.call(HKEYS,k)) return;
    let v; try{v=decodeURIComponent(kv.slice(i+1).replace(/\+/g,' '));}catch(e){return;}
    const n=HKEYS[k];if(!v||v.length>(n==='crit'?600:200)) return;
    o[n] = n==='dir' ? (v==='1'?1:-1) : n==='cmp' ? v.split(',').filter(Boolean).slice(0,4) : n==='ov' ? v.split(',').filter(Boolean).slice(0,5) : v;
  });
  return o;
}
/*<HASH*/
let HASH_LOCK = true; // pas d'écriture pendant l'initialisation et la restauration
function currentState(){
  const t=st.watch?'watch':st.tab, o={tab:t==='home'?'':t};
  if(!GLOBAL_NAV.includes(t)) o.idx=st.idx;
  if(t==='list'||t==='watch') Object.assign(o,{preset:st.preset,theme:st.theme,q:st.q,sector:st.sector,country:st.country,pea:st.pea,signal:st.signal,grade:st.grade,moat:st.moat,ai:st.ai,cap:st.cap,crit:critStr(st.crit,st.ccy),view:st.view,sort:st.sort,dir:st.dir});
  if(t==='compare') o.cmp=CMP;
  if(t==='funds') o.fund=st.fund;
  if(t==='etf') Object.values(ETF_FK).forEach(k=>{o[k]=st[k];});
  if(t==='etfx') o.ov=st.ov;
  if(t==='sim') o.simid=st.simid;
  if(t==='cal') Object.assign(o,{cview:st.cview==='m'?'m':'',cday:st.cday===TODAY?'':st.cday});
  if(t==='cal'||t==='divs') Object.assign(o,{cmine:st.cmine,cidx:st.cidx,csec:st.csec});
  if(t==='news'&&featOn('newsf')) Object.assign(o,{nmine:st.nmine,ntype:st.ntype,nidx:st.nidx,nsec:st.nsec,nctry:st.nctry,nsrc:st.nsrc,nq:st.nq});
  if(window._dc&&$('#drawer').classList.contains('open')){o.fiche=window._dc.id;if(st.dtab&&st.dtab!=='gen')o.dtab=st.dtab;}
  return o;
}
function writeHash(){
  if(HASH_LOCK) return;
  const h=encodeState(currentState());
  if(h===location.hash||(!h&&!location.hash)) return;
  try{history.replaceState(null,'',h||location.pathname+location.search);}catch(e){}
}
function applyState(o){
  HASH_LOCK=true;
  try{
    if(IXK.includes(o.idx)&&o.idx!==st.idx){st.idx=o.idx;refreshAll();}
    const t=o.tab||'home', okP=PRESETS.some(p=>p.k===o.preset), okT=own(TBYID,o.theme);
    if(t==='list'||t==='watch'){
      if(t==='watch') goWatch(); else if(okP) goList('preset',o.preset); else if(okT) goList('theme',o.theme); else goList('all');
      if(okP&&st.preset!==o.preset){st.preset=o.preset;document.querySelectorAll('#presets .chip').forEach(x=>x.classList.toggle('on',x.dataset.k===st.preset));}
      if(okT&&st.theme!==o.theme) setTheme(o.theme);
      st.view=own(VIEWS,o.view)?o.view:HDEF.view; $('#view').value=st.view; // vue exacte du lien : défauts si absents
      if(o.q){st.q=o.q;$('#q').value=o.q;}
      fillSelects();
      [['#fSector','sector'],['#fCountry','country'],['#fPea','pea'],['#fSignal','signal'],['#fGrade','grade'],['#fMoat','moat'],['#fAI','ai'],['#fCap','cap']].forEach(([sel,k])=>{
        const v=k==='signal'?normSig(o[k]):o[k]; if(v&&[...$(sel).options].some(op=>op.value===v)){st[k]=v;$(sel).value=v;}});
      st.sort=own(COL,o.sort)?o.sort:HDEF.sort; st.dir=o.dir===1||o.dir===-1?o.dir:HDEF.dir;
      if(!okP&&o.crit)st.crit=critParse(o.crit,st.ccy,(DATA.fx||{}).EUR||1.08);CR.v++;
      if(!st.watch&&!okP){const q=canon(specNow()),m=svAll('f').find(([,x])=>canon(x.q)===q);if(m){st.flt=m[0];st.nav='flt:'+m[0];markSide();}}
      renderTable(); critTitle();
    } else if(TABS.includes(t)&&!(['etf','etfx','sim'].includes(t)&&!(featOn(t)&&ETFS.length))&&!(t==='al'&&!featOn('alerts'))){
      if(t==='compare'&&o.cmp){const ids=o.cmp.filter(id=>own(BYID,id));if(ids.length){CMP=ids;syncCmp();}} // non enregistré : la sélection locale reste
      if(t==='news'){const ok=(v,a)=>a.includes(v)?v:'';st.nmine=o.nmine==='1'?'1':'';st.ntype=ok(o.ntype,NTYPES.map(x=>x[0]));st.nidx=ok(o.nidx,Object.keys(DATA.indices));
        st.nsec=ok(o.nsec,ALL.map(c=>c.sector));st.nctry=ok(o.nctry,ALL.map(c=>c.country));st.nsrc=ok(o.nsrc,NEWS.map(x=>x.s));st.nq=o.nq||'';}
      if(t==='funds') st.fund=own(FUNDK,o.fund)?o.fund:'';
      if(t==='etf'){const ok=(v,a)=>a.includes(v)?v:'';st.etcat=ok(o.etcat,ET_CAT);st.etreg=ok(o.etreg,ETFS.map(e=>e.reg));st.etz=ok(o.etz,['US','EU']);st.etfee=ok(o.etfee,['0.1','0.2','0.4']);st.etaum=ok(o.etaum,['1','10','100']);
        st.etrep=ok(o.etrep,['P','S']);st.etdis=ok(o.etdis,['C','D']);st.etpea=ok(o.etpea,['1']);st.etq=o.etq||'';st.ets=ok(o.ets,ETCOL.map(c=>c[0]));}
      if(t==='etfx'&&o.ov){const ids=o.ov.filter(ovOK);if(ids.length)st.ov=ids;}
      if(t==='sim'&&own(BYID,o.simid)) st.simid=o.simid;
      if(t==='cal'||t==='divs'){const ok=(v,a)=>a.includes(v)?v:'';st.cview=o.cview==='m'?'m':'w';st.cday=/^20\d\d-\d\d-\d\d$/.test(o.cday||'')&&!isNaN(Date.parse(o.cday))?o.cday:TODAY;
        st.cmine=ok(o.cmine,['wl','pf','my']);st.cidx=ok(o.cidx,Object.keys(DATA.indices));st.csec=ok(o.csec,ALL.map(c=>c.sector));}
      st.nav=t; switchTab(t);
    }
    if(own(BYID,o.fiche)) {const dt=o.dtab==='growth'?'hist':o.dtab;openDetail(o.fiche, dt);}
    else closeDetail();
  } finally { HASH_LOCK=false; }
  writeHash();
}
async function copyLink(){
  writeHash();
  try{await navigator.clipboard.writeText(location.href);cmpTray('Lien de cette vue copié.');}
  catch(e){prompt('Copiez ce lien :',location.href);}
}

