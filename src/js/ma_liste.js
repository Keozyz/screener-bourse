/* ============ ma liste (watchlist, gardée dans le navigateur) ============ */
/*WATCH>*/
// Note personnelle : n = texte (500 caractères au plus), nd = moment de la dernière modification (ISO), np = cours ce jour-là. Note effacée : n vide.
const NOTE_MAX=500;
function wlNote(x){
  if(!x||typeof x.n!=='string'||!/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z$/.test(x.nd||''))return {};
  return {n:[...x.n].slice(0,NOTE_MAX).join(''),nd:x.nd,...(typeof x.np==='number'&&x.np>0&&x.np<1e12?{np:x.np}:{})};
}
// Stockage : [{id, d: date d'ajout AAAA-MM-JJ, px: cours à l'ajout (devise de cotation)}] ; tolère l'ancien format [id, …]
function wlParse(raw){
  let a; try{a=JSON.parse(raw||'[]');}catch(e){return [];}
  if(!Array.isArray(a)) return [];
  const seen=new Set(), out=[];
  for(const x of a){
    const e=typeof x==='string'?{id:x}:(x&&typeof x.id==='string'?{id:x.id,d:typeof x.d==='string'?x.d:null,px:typeof x.px==='number'&&x.px>0?x.px:null,...wlNote(x)}:null);
    if(e&&!seen.has(e.id)){seen.add(e.id);out.push({id:e.id,d:e.d||null,px:e.px||null,...wlNote(e)});}
  }
  return out;
}
// Performance depuis l'ajout (même devise de cotation) ; null si cours d'ajout ou cours actuel inconnu
const wlAt=(e,c)=>e&&e.px>0?{px:e.px/splitK(c&&c.spl,e.d||'9999')}:e; // cours à l'ajout, corrigé des divisions intervenues depuis
const wlPerf = (e, px) => e&&e.px>0&&typeof px==='number'&&px>0 ? px/e.px-1 : null;
/*<WATCH*/
const WL = new Map(); // id -> {id,d,px}, ordre d'ajout ; sociétés sorties des indices gardées mais non affichées
(()=>{let raw=null;try{raw=store.get('watchlist');}catch(e){} wlParse(raw).forEach(e=>WL.set(e.id,e));})();
st.watch=false;
const wlShown = () => ALL.filter(c=>WL.has(c.id));
function saveWL(noPush){if(!noPush){const L=wlMerge([...WL.values()],wlParse(store.get('watchlist')),wlLogGet().m);WL.clear();L.forEach(e=>WL.set(e.id,e));} // gestes faits dans un autre onglet
  try{store.set('watchlist',JSON.stringify([...WL.values()]));}catch(e){cmpTray("Liste non enregistrée : le stockage local du navigateur est indisponible.");}if(!noPush)acctQueue();}
const wlBtn = (c,big) => { const on=WL.has(c.id);
  return big ? `<button type="button" class="cmpbtn wlbtn${on?' on':''}" data-wl="${esc(c.id)}" aria-pressed="${on}" title="${on?'Retirer de':'Ajouter à'} ma liste">${on?'★':'☆'} <span>Ma liste</span></button>`
             : `<button type="button" class="wlb${on?' on':''}" data-wl="${esc(c.id)}" title="${on?'Retirer de':'Ajouter à'} ma liste" aria-label="Ma liste : ${dv(esc(c.ticker))}" aria-pressed="${on}">${on?'★':'☆'}</button>`; };
function toggleWL(id){
  const c=BYID[id]; if(!c) return;
  wlLogAdd([id],!WL.has(id));
  if(WL.has(id)) WL.delete(id); else WL.set(id,{id,d:TODAY,px:typeof c.last_px==='number'&&c.last_px>0?c.last_px:null});
  saveWL(); syncWL(); noteFiche();
  if(WL.has(id)&&featOn('notes'))cmpTray(dv(c.ticker)+' ajouté à votre liste.',id);
}
function wlClear(){wlLogAdd([...WL.keys()],false);WL.clear();saveWL();syncWL();}
function syncWL(){
  tblDirty(); AL.ids=null;
  document.querySelectorAll('.wlb[data-wl],.wlbtn[data-wl]').forEach(b=>{const c=BYID[b.dataset.wl];if(c)b.outerHTML=wlBtn(c,b.classList.contains('wlbtn'));});
  buildSide(); markSide(); wlBanner();
  if(st.watch){fillSelects();renderTable();}
}
function wlBanner(){
  const el=$('#wlBanner'); if(!el) return;
  wlEtfDraw();
  if(!st.watch){el.innerHTML='';return;}
  const n=wlShown().length, ne=wlEtfs().length, gone=WL.size-n-ne;
  el.innerHTML=`<div class="wlbanner"><span><b>Ma liste</b> <span>· ${n} société${n>1?'s':''}</span>${ne?` <span class="notr">· ${ne} ETF</span>`:''}${gone>0?` <span>· ${gone} ne figure${gone>1?'nt':''} plus dans les indices</span>`:''}${n||ne?'':' <span>· Ajoutez des titres avec ☆ devant un nom ou « ☆ Ajouter à ma liste » dans une fiche.</span>'} <span>· ${ACCT.s?'Enregistrée dans votre compte.':'Gardée dans ce navigateur.'}</span></span><span class="sp"></span>${n?`<button type="button" data-wl-csv="1">⇩ Exporter en CSV</button><button type="button" data-wl-clear="1">Vider</button>`:''}</div>`;
}
function exportWatch(){
  const list=wlShown(); if(!list.length){cmpTray('Ma liste est vide.');return;}
  exportCSV(list,'ma_liste',[['Ajoutée le',c=>WL.get(c.id).d],['Cours à l\'ajout',c=>WL.get(c.id).px],['Performance depuis l\'ajout (%)',c=>{const p=wlPerf(wlAt(WL.get(c.id),c),c.last_px);return nul(p)?null:p*100;}],...(featOn('notes')?[['Note',c=>(noteOf(c.id)||{}).n||null],['Date de la note',c=>((noteOf(c.id)||{}).nd||'').slice(0,10)||null]]:[])]);
}
COL.wl_d={t:"Ajoutée le",cls:"c",v:c=>(WL.get(c.id)||{}).d||null,h:c=>{const d=(WL.get(c.id)||{}).d;return d?`<span class="mut">${dfr(d)}</span>`:D;}};
COL.wl_perf={t:"Depuis l'ajout",tip:"Variation du cours depuis l'ajout à la liste (devise de cotation, hors dividendes)",v:c=>wlPerf(wlAt(WL.get(c.id),c),liveVal(c,'last_px')),h:c=>pctC(wlPerf(wlAt(WL.get(c.id),c),liveVal(c,'last_px')))};

COL.wl_note={t:"Ma note",tip:"Votre note, sa date et la variation du cours depuis (hors dividendes)",v:c=>(WL.get(c.id)||{}).nd&&WL.get(c.id).n?WL.get(c.id).nd:null,h:c=>noteCell(c)};

