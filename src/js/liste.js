/* ============ filtres & tableau ============ */
function filtered(){
  const q=fold(st.q), pr=PRESETS.find(p=>p.k===st.preset), th=TBYID[st.theme];
  return U().filter(c=>{
    if(q && !matchQ(c,q)) return false;
    if(th && !(c.id in th.members)) return false;
    if(st.sector && c.sector!==st.sector) return false;
    if(st.country && c.country!==st.country) return false;
    if(st.pea && !peaOK(c)) return false;
    if(st.moat==='any' && !c.moat) return false;
    if(st.moat==='none' && c.moat_eval!=='Aucun') return false;
    if(st.moat==='ne' && (c.moat||c.moat_eval)) return false;
    if(st.moat==='Large' && !(c.moat&&c.moat.w==='Large')) return false;
    if(st.ai && !(c.ai&&c.ai.e===st.ai)) return false;
    if(st.cap){const v=+st.cap*(1/fxv()); if(v>0? !(c.mcap>v) : !(c.mcap<-v)) return false;}
    if(pr && !pr.f(c)) return false;
    if(st.crit.length && !critOk(st.crit,k=>FV(c,k))) return false;
    return true;
  });
}
/*ROWS>*/
// U1 : la liste n'affiche d'abord que ROWS_FIRST lignes, puis ROWS_STEP de plus à l'approche du bas (IntersectionObserver).
// Le HTML des cellules d'une société est gardé tant que rien de ce qu'il affiche ne change (TBLV : pondérations, devise,
// « Ma liste », comparateur ; plus l'indice, la vue et les colonnes dans la clé).
const ROWS_FIRST = 100, ROWS_STEP = 200;
let TBLV = 0, ROWK = '', ROWC = new Map(), ROWIO = null;
const tblDirty = () => { TBLV++; };
function rowCells(c, cols){
  let h = ROWC.get(c.id);
  if(h===undefined){ h = cols.map(k=>`<td class="${COL[k].cls||''}">${cellOf(k,c)}</td>`).join(''); ROWC.set(c.id,h); }
  return h;
}
// une valeur absente laisse la case vide
const cellOf = (k,c) => { const h=COL[k].h(c); return h===D?'':h; };
const rowHTML = (c,i,cols) => `<tr data-id="${esc(c.id)}" tabindex="0"><td class="c mut">${i+1}</td>${rowCells(c,cols)}</tr>`;
function rowsChunk(rows, cols, from, to){ let h=''; for(let i=from;i<Math.min(to,rows.length);i++) h+=rowHTML(rows[i],i,cols); return h; }
function moreRows(){ // ajoute la tranche suivante sous les lignes déjà affichées
  const tb=$('#tbl tbody'), s=tb.querySelector('tr.more'), T=window._tbl; if(!s||!T) return;
  const from=+s.dataset.n, to=from+ROWS_STEP;
  s.insertAdjacentHTML('beforebegin', rowsChunk(T.rows,T.cols,from,to));
  if(to>=T.rows.length){ s.remove(); } else { s.dataset.n=to; }
}
function watchMore(){
  const s=$('#tbl tbody tr.more'); if(!s) return;
  if(!('IntersectionObserver' in window)){ while($('#tbl tbody tr.more')) moreRows(); return; }
  if(!ROWIO) ROWIO=new IntersectionObserver(es=>{ if(es.some(e=>e.isIntersecting)){ moreRows(); const n=$('#tbl tbody tr.more'); ROWIO.disconnect(); if(n) ROWIO.observe(n); } },{rootMargin:'600px 0px'});
  ROWIO.disconnect(); ROWIO.observe(s);
}
const showAllRows = () => { while($('#tbl tbody tr.more')) moreRows(); }; // impression, recherche dans la page, tests
// Repli si l'observateur ne se déclenche pas (onglet en arrière-plan, ancien navigateur) : contrôle au défilement
function nearMore(){ const m=$('#tbl tbody tr.more'); if(m&&m.getBoundingClientRect().top<innerHeight+600){ moreRows(); watchMore(); } }
/*<ROWS*/
// nombre de filtres actifs, écrit sur le bouton « Filtres » (téléphone) : ils sont repliés dessous
function fBtnDraw(){const n=[st.q,st.idx!=='ALL',st.preset,st.theme,st.sector,st.country,st.pea,st.moat,st.ai,st.cap].filter(Boolean).length;$('#fBtn').innerHTML=`<span>Filtres</span>${n?`<b class="notr">${n}</b>`:''}`;}
function renderTable(){
  wlBanner();
  if(!COL[st.sort]){st.sort='mcap';st.dir=-1;}
  const cols=viewCols(), rows=filtered(), col=COL[st.sort];
  const key=[TBLV,st.idx,st.watch?1:0,st.ccy,st.view,cols.join(',')].join('|'); if(key!==ROWK){ROWK=key;ROWC=new Map();}
  const keyed=rows.map(c=>[col.v(c),c]); // une seule lecture de la valeur triée par société
  keyed.sort((x,y)=>{const va=x[0],vb=y[0]; if(nul(va)&&nul(vb))return 0; if(nul(va))return 1; if(nul(vb))return -1; return (va>vb?1:va<vb?-1:0)*st.dir;});
  for(let i=0;i<keyed.length;i++) rows[i]=keyed[i][1];
  $('#tbl').classList.toggle('ess',st.view==='essential');
  $('#tbl thead').innerHTML='<tr><th class="c">#</th>'+cols.map(k=>{const c=COL[k];return `<th data-k="${k}" class="${c.cls||''}" ${c.g&&G[c.g]?`data-g="${c.g}"`:''} ${c.tip?`title="${esc(c.tip)}"`:''}>${c.t}${st.sort===k?`<span class="arr">${st.dir<0?'▼':'▲'}</span>`:''}</th>`}).join('')+'</tr>';
  window._tbl={rows,cols};
  $('#tbl tbody').innerHTML=(rows.length?rowsChunk(rows,cols,0,ROWS_FIRST)+(rows.length>ROWS_FIRST?`<tr class="more" data-n="${ROWS_FIRST}" aria-hidden="true"><td colspan="${cols.length+1}"></td></tr>`:''):'')
    ||`<tr class="empty"><td colspan="${cols.length+1}" style="text-align:left;padding:12px 8px;cursor:default" class="mut">${st.watch&&!wlShown().length?'<p>Aucune action dans votre liste.</p><button type="button" class="abtn" data-nav-go="ALL/list:all">Parcourir les actions</button>':`<p>Aucune société ne correspond à ces critères. Élargissez la recherche ou retirez un filtre.</p><button type="button" class="abtn sec" data-nav-go="${st.watch?'watch':'ALL/list:all'}">Effacer les filtres</button>`}</td></tr>`;
  {const gq=$('#gq');if(st.tab==='list'&&document.activeElement!==gq)gq.value=st.q;}
  $('#count').textContent=`${rows.length} ${plur(rows.length,'société')} sur ${U().length}`+(fxActive()?` · performances en ${st.ccy}, effet de change inclus`:'');
  fBtnDraw();
  $('#skHint').style.display=st.view==='sector'&&!st.sector?'flex':'none';
  window._rows=rows;critSync(rows);
  watchMore();
  writeHash();
  const th=TBYID[st.theme];
  $('#activeTheme').classList.toggle('on',!!th);
  if(th) $('#activeTheme').innerHTML=`<b style="white-space:nowrap">Thème : ${esc(th.name)}</b><span class="mut">${esc(th.desc)}</span><button onclick="setTheme('')">✕ Retirer</button>`;
}
function setTheme(id){st.theme=id;$('#fTheme').value=id;if(id&&st.view==='essential'&&!isPhone()){st.view='themes';$('#view').value='themes';}st.nav=id?'theme:'+id:(st.preset?'preset:'+st.preset:'list:all');if(st.tab==='list'){$('#ptitle').textContent=ixT()+listTitle();markSide();}renderTable();}

/* ============ bandeau marché ============ */
function renderMarket(){}

