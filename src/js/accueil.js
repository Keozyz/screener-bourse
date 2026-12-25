/* ============ actualités : outils ============ */
const NEWS=((DATA.news||{}).items||[]).filter(it=>/^https?:\/\//.test(it.u||''));
const NEWS_BY={}; NEWS.forEach(it=>(it.k||[]).forEach(id=>(NEWS_BY[id]=NEWS_BY[id]||[]).push(it)));
const CB_SRC=/Fed|BCE/;
const dfr=s=>{if(!s)return '—';const d=new Date(s+'T12:00:00');return d.toLocaleDateString(LOC,{day:'numeric',month:'short'});};
const timeAgo=ts=>{if(!ts)return '';const now=Date.now()/1000,d=now-ts;
  if(d<3600)return `il y a ${Math.max(1,Math.round(d/60))} min`;if(d<86400)return `il y a ${Math.round(d/3600)} h`;
  return new Date(ts*1000).toLocaleDateString(LOC,{day:'numeric',month:'short'})+' '+new Date(ts*1000).toLocaleTimeString(LOC,{hour:'2-digit',minute:'2-digit'});};
const dayKey=ts=>{const d=new Date(ts*1000),t=new Date();const y=new Date(Date.now()-864e5);
  if(d.toDateString()===t.toDateString())return "Aujourd'hui";if(d.toDateString()===y.toDateString())return 'Hier';
  return d.toLocaleDateString(LOC,{weekday:'long',day:'numeric',month:'long'});};
const dfrY=s=>{if(!s)return '—';return new Date(s+'T12:00:00').toLocaleDateString(LOC,{day:'numeric',month:'short',year:'numeric'});};
const safeUrl=u=>/^https?:\/\//.test(u||'')?u:'#';
function newsItem(it,o={}){
  const ks=(it.k||[]).filter(id=>BYID[id]);
  return `<div class="ni"><div class="top">${o.cat!==false&&it.c?`<span class="catb ${it.c}">${it.c==='macro'?'Macro':it.c==='eco'?'Économie':'Marchés'}</span>`:''}<span class="src notr">${esc(tl(it.s||''))}</span><span>${timeAgo(it.ts)}</span></div>
    <a class="tt" href="${esc(safeUrl(it.u))}" target="_blank" rel="noopener noreferrer">${orig(esc(it.t),it.l==='fr'?'fr':'en',1)}</a>
    ${o.desc&&it.d?`<div class="ds">${orig(esc(it.d),it.l==='fr'?'fr':'en')}</div>`:''}
    ${ks.length&&o.tk!==false?`<div class="tks">${ks.map(id=>`<span class="tkchip" data-open="${esc(id)}">${esc(BYID[id].ticker)}</span>`).join('')}</div>`:''}</div>`;
}
function companyNews(c){
  const seen=new Set(),out=[];
  [...(NEWS_BY[c.id]||[]),...(c.news||[])].forEach(it=>{const k=(it.t||'').toLowerCase().replace(/\W+/g,'').slice(0,70);if(!it.t||seen.has(k))return;seen.add(k);out.push(it)});
  return out.sort((a,b)=>(b.ts||0)-(a.ts||0));
}
const chgPill=v=>nul(v)?D:`<span class="chgpill ${v>=0?'up':'dn'}">${pct(v,2,true)}</span>`;
const lvlFmt=v=>nul(v)?'—':nfp(2).format(v);

/* ============ carte (générique) ============ */
/*LIVE>*/
// Cours en séance : data/live.json (cours en séance, relu toutes les 5 minutes) remplace le cours et la variation du jour
// d'un titre seulement si sa séance est plus récente que la dernière clôture collectée.
let LIVEQ={},LIVEAT=null,LIVET={};
const isLive=c=>{const q=LIVEQ[c.id];return !!(q&&q[2]>(c.last_date||''));};
const liveVal=(c,key)=>(key==='chg_1d'||key==='last_px')&&isLive(c)?LIVEQ[c.id][key==='chg_1d'?1:0]:c[key];
const liveMk=id=>/^\^/.test(id)?(id==='^GSPC'?'US':'EU'):!id.includes('.')||/\.(TO|V)$/.test(id)?'US':'EU'; // même règle que freshness.market_of
function liveApply(d,byId){
  const q=(d&&d.q)||{},nq={};
  for(const id in q){const c=byId[id],x=q[id];if(c&&Array.isArray(x)&&x.length===3&&x[0]>0&&typeof x[1]==='number'&&isFinite(x[1])&&typeof x[2]==='string'&&c.last_date&&x[2]>c.last_date)nq[id]=x;} // sans date de clôture connue, rien ne prouve que ce cours est plus récent
  const changed=JSON.stringify(nq)!==JSON.stringify(LIVEQ)||(d&&d.at)!==LIVEAT;
  LIVEQ=nq;LIVET=(d&&d.t)||{};LIVEAT=Object.keys(nq).length?(d&&d.at)||null:null;return changed;
}
const liveTime=id=>{const a=(id&&LIVET[liveMk(id)])||LIVEAT;if(!a)return '';const t=new Date(a.replace(' ','T')+':00Z');return isNaN(t)?'':t.toLocaleTimeString(LOC,{hour:'2-digit',minute:'2-digit'}).replace(':',LOC==='en-GB'?':':' h ');};
const liveAny=L=>!!LIVEAT&&L.some(isLive); // au moins un cours en séance parmi les titres affichés
const liveNote=()=>LIVEAT?`variation en séance, cours de ${liveTime()} (jusqu'à 15 min de décalage selon la place)`:'variation de la dernière séance';
/*<LIVE*/
const IDXQ={SP500:'^GSPC',STOXX600:'^STOXX',FR1B:'^FCHI'};
const mkt=k=>{const m=(DATA.markets||{})[k]||{},x={...m,id:IDXQ[k]};return {...m,live:isLive(x)?liveTime(x.id):'',last_px:liveVal(x,'last_px'),chg_1d:liveVal(x,'chg_1d')};};
const liveMap=()=>{const o=Object.create(BYID);for(const k in IDXQ){const m=(DATA.markets||{})[k];if(m)o[IDXQ[k]]=m;}return o;};
const dayV=c=>isLive(c)&&!fxActive()?liveVal(c,'chg_1d'):pv(c,'chg_1d'); // performances converties : clôture seulement
const pxNow=c=>nul(c.last_px)?'':`<div class="px">${pxFmt(liveVal(c,'last_px'),c)}</div><div class="pc">${chgPill(liveVal(c,'chg_1d'))}</div><div class="pd">${isLive(c)?`cours de ${liveTime(c.id)}`:`clôture du ${dfr(c.last_date)}`}</div>`;
// Nouveaux cours : la page affichée est mise à jour sur place (ni tri, ni défilement, ni saisie perdus)
function liveShow(){
  tgtNow(ALL);
  tblDirty();buildSide();markSide();
  if(st.tab==='map')renderMap();
  if(st.tab==='home'){const y=scrollY;renderHome();scrollTo(0,y);}
  if(st.tab==='etf'&&!/^(INPUT|SELECT)$/.test((document.activeElement||{}).tagName||''))renderEtf();
  const T=window._tbl;
  if(T){ROWC=new Map();document.querySelectorAll('#tbl tbody tr[data-id]').forEach(tr=>{const c=BYID[tr.dataset.id];if(c)T.cols.forEach((k,i)=>{if((k==='last_px'||k==='chg_1d'||k==='wl_perf'||k==='upside')&&tr.cells[i+1])tr.cells[i+1].innerHTML=COL[k].h(c);});});}
  const p=$('#drawer.open .dprice');if(p&&window._dc)p.innerHTML=pxNow(window._dc);
}
function drawMap(box,list,key,legendEl){
  const W=box.clientWidth,H=box.clientHeight,m=MAPS[key]; if(!W||!H) return;
  const dark=getComputedStyle(document.documentElement).colorScheme==='dark';
  const cw=capW(list),secs={}; list.forEach(c=>{if(c.mcap>0)(secs[c.sector]=secs[c.sector]||[]).push(c)});
  const sl=squarify(Object.entries(secs).map(([k,v])=>({k,v:v.reduce((s,c)=>s+cw(c),0),items:v})),0,0,W,H);
  let h='';
  for(const s of sl){
    const lab=s.w>=60&&s.h>=44; // titre seulement si la case peut le loger sans recouvrir les sociétés
    h+=`<div class="tm-sec" style="left:${s.x}px;top:${s.y}px;width:${s.w}px;height:${s.h}px"${lab?'':` title="${esc(s.k)}"`}><span>${lab?esc(s.k):''}</span></div>`;
    const top=lab?15:1;
    for(const t of squarify(s.items.map(c=>({c,v:cw(c)})),s.x+1,s.y+top,s.w-2,Math.max(1,s.h-top-1))){
      const c=t.c,v=liveVal(c,key),big=t.w>40&&t.h>22;
      h+=`<div class="tm-cell" data-id="${esc(c.id)}" style="left:${t.x}px;top:${t.y}px;width:${t.w}px;height:${t.h}px;background:${divColor(v,m)};color:${dark?'#fff':'#111'}">${big?`<b style="font-size:${(z=>z>=20?22:z>=17?18:z>=14?15:z>=12.5?13:z>=11.7||isPhone()?12:11)(Math.sqrt(t.w*t.h)/6.5)}px">${esc(c.ticker)}</b>${t.h>34?`<small>${plain(m.f(v))}</small>`:''}`:''}</div>`;
    }
  }
  box.innerHTML=h;
  if(legendEl){const cs=getComputedStyle(document.documentElement);legendEl.innerHTML=`<span>${plain(m.f(m.lo))}</span><span class="ramp" style="background:linear-gradient(90deg,${cs.getPropertyValue('--div-neg')},${cs.getPropertyValue('--div-mid')},${cs.getPropertyValue('--div-pos')})"></span><span>${plain(m.f(m.hi))}</span>`;}
  const lbl=(MAPLBL[key]||key);
  box.querySelectorAll('.tm-cell').forEach(el=>{const c=BYID[el.dataset.id];
    el.onmousemove=e=>showTip(e,`<div class="h">${esc(c.ticker)} · ${esc(c.name)}</div>${esc(c.sector)} · ${esc(c.country)} · ${plain(money(c.mcap))}<br>${lbl}${key==='chg_1d'&&LIVEQ[c.id]&&LIVEQ[c.id][2]>(c.last_date||'')?' (en séance, '+liveTime(c.id)+')':''} : <b>${plain(m.f(liveVal(c,key)))}</b>${key!=='chg_1d'&&!nul(c.chg_1d)?`<br>Variation du jour : <b>${plain(pct(c.chg_1d,2,true))}</b>`:''}<br>Tendance : ${c.trend||D}`);
    el.onmouseleave=hideTip; el.onclick=()=>openDetail(c.id);});
}
const MAPLBL={chg_1d:"Variation du jour",score:"Note fondamentale",perf_1w:"Performance 1 semaine",perf_1m:"Performance 1 mois",perf_ytd:"Depuis le 1er janvier",perf_1y:"Performance 1 an",rsi:"RSI 14",upside:"Potentiel analystes",s_valuation:"Note valorisation",s_growth:"Note croissance",s_profitability:"Note rentabilité",s_technical:"Timing technique"};

/* ============ accueil ============ */
st.hix='SP500';
function sessTxt(){
  const F=DATA.freshness||{},M=DATA.markets||{};
  const L=IXK.map(k=>(F[k]&&F[k].last_date)||(M[k]&&M[k].last_date)).filter(Boolean);
  if(L.length&&L.every(d=>d===L[0]))return `Séance du ${dfr(L[0])}`;  // même séance partout : dite une seule fois
  return IXK.map(k=>{const d=(F[k]&&F[k].last_date)||(M[k]&&M[k].last_date);return d?`${esc((DATA.indices||{})[k]||k)} : séance du ${dfr(d)}`:''}).filter(Boolean).join(' · ');
}
function freshBanner(){
  const F=DATA.freshness||{};
  const al=Object.entries(F).filter(([k,v])=>v&&v.alert);
  const R=DATA.refused,rb=R?`<div class="fresh-banner" role="status">Collecte complète du ${esc(dateFR(R.at))} refusée par le contrôle automatique : les comptes affichés sont ceux de la collecte précédente.</div>`:'';
  if(!al.length) return rb;
  return rb+`<div class="fresh-banner" role="status">${al.map(([k,v])=>`Cours ${esc(DATA.indices[k]||k)} : dernière séance ${v.last_date?dfr(v.last_date):'inconnue'}, alors que la séance du ${dfr(v.expected)} devrait être disponible${v.n_late?` (${v.n_late} titre${v.n_late>1?'s':''} en retard)`:''}.`).join(' ')} Les variations « du jour » peuvent porter sur une séance antérieure.</div>`;
}
function homeMaps(){if(!$('#hmSP'))return;drawMap($('#hmSP'),ALL.filter(c=>c.index==='SP500'),'chg_1d',$('#hmLeg'));drawMap($('#hmST'),ALL.filter(c=>inIx(c,'STOXX600')),'chg_1d');if($('#hmNote'))$('#hmNote').textContent=liveAny(ALL)?liveNote():'';}
function idxCard(k){
  const m=mkt(k),C=ALL.filter(c=>inIx(c,k)),V=c=>m.live?liveVal(c,'chg_1d'):c.chg_1d;
  const up=C.filter(c=>V(c)>0).length,dn=C.filter(c=>V(c)<0).length,fl=C.length-up-dn,a200=C.filter(c=>c.dist_sma200>0).length;
  const ch=m.chart,sp=ch&&ch.c?ch.c.slice(-64):m.spark;
  return `<div class="icard"><div class="nm2">${esc(DATA.indices[k])}${benchName(k)!==DATA.indices[k]?` <small class="mut">${esc(benchName(k))}</small>`:''}</div>
    <div class="lvl2"><span class="lv">${lvlFmt(m.last_px)}</span><span class="ch" style="color:${nul(m.chg_1d)?'inherit':m.chg_1d>=0?'var(--good-ink)':'var(--crit-ink)'}">${nul(m.chg_1d)?'':plain(pct(m.chg_1d,2,true))}</span>${m.live?`<span class="mut lvt" title="Cours de ${m.live}">${m.live}</span>`:''}</div>
    <div class="spk">${spark(sp,150,34)}<div class="mut" style="font-size:11px;text-align:right">3 mois</div></div>
    <div class="meta2"><span>Depuis janv. ${pctC(m.perf_ytd)}</span><span>1 sem. ${pctC(m.perf_1w)}</span><span>1 an ${pctC(m.perf_1y)}</span><span>RSI ${n(m.rsi,0)}</span></div>
    <div class="breadth" title="Titres en hausse / stables / en baisse aujourd'hui"><i style="flex:${up};background:var(--div-pos)"></i><i style="flex:${fl};background:var(--neutral)"></i><i style="flex:${dn};background:var(--div-neg)"></i></div>
    <div class="meta2 br3"><span style="color:var(--good-ink);font-weight:600">▲ ${up} en hausse</span><span class="neg" style="font-weight:600">▼ ${dn} en baisse</span><span>${C.length?Math.round(a200/C.length*100):0} % au-dessus MM200</span></div></div>`;
}
const hixSeg=()=>`<span class="sbtn hix">${IXK.map(k=>`<button data-hix="${k}" class="${st.hix===k?'on':''}">${esc(IDXLAB[k])}</button>`).join('')}</span>`;
function moversHTML(){
  const C=ALL.filter(c=>inIx(c,st.hix)&&!nul(c.chg_1d)).sort((a,b)=>liveVal(b,'chg_1d')-liveVal(a,'chg_1d'));
  const row=c=>`<div class="mvr" data-open="${esc(c.id)}"><span class="tk">${esc(c.ticker)}</span><span class="nm mut">${esc(c.name)}</span>${chgPill(liveVal(c,'chg_1d'))}</div>`;
  return `<div class="mv mv1"><div><h4>Plus fortes hausses</h4>${C.slice(0,7).map(row).join('')}</div><div><h4>Plus fortes baisses</h4>${C.slice(-7).reverse().map(row).join('')}</div></div>`;
}
function sectorsDayHTML(){
  const by={},L=ALL.filter(c=>inIx(c,st.hix)&&!nul(c.chg_1d)&&c.mcap>0),cw=capW(L);L.forEach(c=>{const o=by[c.sector]=by[c.sector]||{w:0,s:0};o.w+=cw(c);o.s+=cw(c)*liveVal(c,'chg_1d')});
  const rows=Object.entries(by).map(([s,o])=>[s,o.s/o.w]).sort((a,b)=>b[1]-a[1]);
  const mx=Math.max(.005,...rows.map(r=>Math.abs(r[1])));
  return `<div class="hbars">${rows.map(([s,v])=>{const w=Math.abs(v)/mx*50;return `<div class="hbar" style="cursor:pointer" data-gosec="${esc(s)}"><span class="mut" style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(s)}</span><span class="trk"><i style="${v>=0?`left:50%`:`right:50%`};width:${w}%;background:${v>=0?'var(--div-pos)':'var(--div-neg)'}"></i></span><b style="color:${v>=0?'var(--good-ink)':'var(--crit-ink)'}">${v>0?'+':''}${fr(v*100,2)} %</b></div>`}).join('')}</div>`;
}
function agendaHTML(){
  const today=TODAY,lim=new Date(Date.now()+30*864e5).toISOString().slice(0,10);
  const L=ALL.filter(c=>c.next_earnings&&c.next_earnings>=today&&c.next_earnings<=lim).sort((a,b)=>a.next_earnings.localeCompare(b.next_earnings)||(b.mcap||0)-(a.mcap||0)).slice(0,12);
  const fresh=ALL.filter(c=>c.sk_new).sort((a,b)=>(b.mcap||0)-(a.mcap||0)).slice(0,5);
  return (L.length?L.map(c=>`<div class="mvr" data-open="${esc(c.id)}"><span class="tk">${esc(c.ticker)}</span><span class="nm mut">${esc(c.name)} <small>· ${IDXSHORT[c.index]}</small></span><b style="font-size:12px">${dfr(c.next_earnings)}</b></div>`).join(''):'<div class="mut">Aucune publication annoncée dans les 30 prochains jours.</div>')
    +(fresh.length?`<h4 class="hsub">Résultats publiés cette semaine</h4>`+fresh.map(c=>`<div class="mvr" data-open="${esc(c.id)}"><span class="tk">${esc(c.ticker)}</span><span class="nm mut">${esc(c.name)}</span><span class="tag aiG">Nouveau</span></div>`).join(''):'');
}
function signalsHTML(){
  const C=ALL.filter(c=>inIx(c,st.hix));
  const gc=C.filter(c=>c.sma_cross&&c.sma_cross_days<=5).sort((a,b)=>a.sma_cross_days-b.sma_cross_days).slice(0,6);
  const os=C.filter(c=>!nul(c.rsi)&&c.rsi<30).sort((a,b)=>a.rsi-b.rsi).slice(0,5), ob=C.filter(c=>c.rsi>70).sort((a,b)=>b.rsi-a.rsi).slice(0,5);
  const row=(c,r)=>`<div class="mvr" data-open="${esc(c.id)}"><span class="tk">${esc(c.ticker)}</span><span class="nm mut">${esc(c.name)}</span>${r}</div>`;
  const h4=t=>`<h4 class="hsub">${t}</h4>`;
  return h4('Croisements de moyennes mobiles (5 dernières séances)')+(gc.map(c=>row(c,c.sma_cross==='golden'?'<span class="tag aiG">Golden cross</span>':'<span class="tag aiM">Death cross</span>')).join('')||'<div class="mut">Aucun.</div>')
    +h4('Survendues (RSI &lt; 30)')+(os.map(c=>row(c,`<b class="num">${n(c.rsi,0)}</b>`)).join('')||'<div class="mut">Aucune.</div>')
    +h4('Surachetées (RSI &gt; 70)')+(ob.map(c=>row(c,`<b class="num">${n(c.rsi,0)}</b>`)).join('')||'<div class="mut">Aucune.</div>');
}
function renderHome(){
  const mac=NEWS.filter(it=>it.c==='macro').slice(0,8), mar=NEWS.filter(it=>it.c==='marches').slice(0,8);
  const upd=(DATA.news||{}).updated;
  $('#tab-home').innerHTML=`
  <div class="hhead"><h1>Les marchés aujourd'hui</h1><span class="mut">${sessTxt()} · mis à jour le ${esc(dateFR(DATA.generated))}${upd?` · actualités ${timeAgo(upd)}`:''}</span></div>${freshBanner()}
  <div class="icards">${IXK.map(idxCard).join('')}</div>
  <div class="hgrid">
    <div class="hcard"><h3>S&amp;P 500 · variation du jour<span class="r"><a data-gomap="SP500">Carte détaillée ›</a></span></h3><div class="hmap" id="hmSP"></div></div>
    <div class="hcard"><h3>STOXX 600 · variation du jour<span class="r"><a data-gomap="STOXX600">Carte détaillée ›</a></span></h3><div class="hmap" id="hmST"></div></div>
  </div>
  <div class="legendbar" style="margin:-4px 2px 12px"><span class="legend" id="hmLeg"></span><span id="hmNote">${liveAny(ALL)?liveNote():''}</span></div>
  <div class="hdash">
    <div class="hcol">
      <div class="hcard"><h3>Macro-économie<span class="r"><a data-gonews="macro">Tout voir ›</a></span></h3><div class="nlist">${mac.map(it=>newsItem(it,{cat:false})).join('')||'<div class="mut">Pas encore d\'actualités.</div>'}</div></div>
      <div class="hcard"><h3>Secteurs du jour<span class="r">${hixSeg()}</span></h3>${sectorsDayHTML()}</div>
    </div>
    <div class="hcol">
      <div class="hcard"><h3>Marchés &amp; sociétés<span class="r"><a data-gonews="marches">Tout voir ›</a></span></h3><div class="nlist">${mar.map(it=>newsItem(it,{cat:false})).join('')||'<div class="mut">Pas encore d\'actualités.</div>'}</div></div>
      <div class="hcard agenda"><h3>Agenda des résultats${featOn('cal')?'<a class="lnk agl" href="#t=cal" data-nav="cal">Calendrier complet ›</a>':''}</h3>${agendaHTML()}</div>
    </div>
    <div class="hcol">
      <div class="hcard"><h3>Hausses &amp; baisses<span class="r">${hixSeg()}</span></h3>${moversHTML()}</div>
      <div class="hcard"><h3>Signaux techniques<span class="r">${hixSeg()}</span></h3>${signalsHTML()}</div>
    </div>
  </div>`;
  requestAnimationFrame(homeMaps);
  const H=$('#tab-home');
  H.querySelectorAll('[data-hix]').forEach(b=>b.onclick=()=>{st.hix=b.dataset.hix;renderHome();});
  H.querySelectorAll('[data-gonews]').forEach(a=>a.onclick=()=>{st.ncat=a.dataset.gonews;switchTab('news');});
  H.querySelectorAll('[data-gomap]').forEach(a=>a.onclick=()=>{$('#mapMetric').value='chg_1d';setIdx(a.dataset.gomap);switchTab('map');});
  H.querySelectorAll('[data-gosec]').forEach(a=>a.onclick=()=>{setIdx(st.hix);goList('all');st.sector=a.dataset.gosec;$('#fSector').value=st.sector;st.sort='chg_1d';st.dir=-1;renderTable();});
}

/* ============ page actualités ============ */
st.ncat='';st.nsrc='';st.nq='';st.nmine='';st.ntype='';st.nidx='';st.nsec='';st.nctry='';
/*NEWSF>*/
// Lot 2.3 : type d'actualité par mots-clés (français et anglais), sur le titre et l'extrait, sans accents ni majuscules
const NTYPES=[['res','Résultats',/\b(resultats?|benefices?|chiffre d'affaires|trimestr\w*|semestri\w*|bpa|previsions? (annuelles|de ventes)|perspectives annuelles|earnings|quarter(ly)?|q[1-4]|revenue|eps|results?|beats? (estimates|expectations)|miss(es)? (estimates|expectations)|guidance|outlook|profit warning|avertissement sur)\b/],
  ['ma','Acquisitions',/\b(acquisitions?|acquiert|acquerir|rachete|rachat (de|du|des) (la |l'|le )?(?!actions|ses actions)|fusion|fusionner|offre publique|opa|ope|cessions?|cede|scission|acquires?|acquired|acquiring|mergers?|merge|takeover|buyout|tender offer|bid for|deal to (buy|acquire)|stake in|divest\w*|spin-?off|spins? off)\b/],
  ['mgmt','Dirigeants',/\b(pdg|directeur general|directrice generale|president du conseil|president executif|demission\w*|nomme|nommee|nomination|succede|successeur|depart du|ceo|cfo|chief executive|chief financial|chairman|chairwoman|resigns?|resignation|steps? down|appoints?|appointed|named (as )?(chief|ceo|cfo|chair)|successor|board shake-?up)\b/],
  ['macro','Macro',/\b(inflation|pib|chomage|taux directeurs?|banque centrale|politique monetaire|emploi|recession|croissance economique|gdp|unemployment|payrolls?|cpi|interest rates?|rate (cut|hike)s?|central bank|monetary policy|treasury yields?|bond yields?)\b/],
  ['reg','Réglementation',/\b(regulat\w*|reglementation|regulateur|autorite de (la )?concurrence|amendes?|enquetes?|antitrust|sanctions?|proces|tribunal|justice|fda|sec|ftc|doj|commission europeenne|lawsuits?|fines?d?|probe|investigation|court|ruling|approvals?|approuve|autorisation|tariffs?|droits de douane)\b/]];
function newsTypes(it){const x=fold((it.t||'')+' '+(it.d||'')),r=NTYPES.filter(([k,,rx])=>rx.test(x)).map(([k])=>k);if(it.c==='macro'&&!r.includes('macro'))r.push('macro');return r;}
// titres quasi identiques (plusieurs sources) : mots significatifs communs à 60 % au moins, même langue
const NSTOP=new Set('les des une est pour sur dans par avec aux que qui son ses the and for with from that this its are was will has have after over into amid says said'.split(' '));
function newsWords(t){return [...new Set(fold(t).replace(/[^a-z0-9%]+/g,' ').split(' ').filter(w=>w.length>2&&!NSTOP.has(w)))];}
function newsSame(a,b){if((a.l||'')!==(b.l||''))return false;const A=a._w||(a._w=newsWords(a.t)),B=b._w||(b._w=newsWords(b.t));
  if(A.length<4||B.length<4)return A.join(' ')===B.join(' ')&&A.length>0;const sb=new Set(B);let n=0;A.forEach(w=>{if(sb.has(w))n++;});return n/(A.length+B.length-n)>=.6;}
function newsGroup(L){const out=[];L.forEach(it=>{const g=out.find(o=>newsSame(o,it));if(g){if(!g.also.some(x=>x.s===it.s)&&it.s!==g.s)g.also.push(it);g.k=[...new Set([...(g.k||[]),...(it.k||[])])];}else out.push(Object.assign({},it,{also:[],_w:it._w}));});return out;}
// filtre : f = {mine:Set|null, type, idx, sec, ctry, src, q} ; co(id) = société (ou null)
function newsMatch(it,f,co){
  if(f.type&&!newsTypes(it).includes(f.type))return false;
  if(f.src&&it.s!==f.src)return false;
  const ks=(it.k||[]).map(co).filter(Boolean);
  if(f.mine&&!ks.some(c=>f.mine.has(c.id)))return false;
  if(f.idx&&!ks.some(c=>(c.ix||[c.index]).includes(f.idx)))return false;
  if(f.sec&&!ks.some(c=>c.sector===f.sec))return false;
  if(f.ctry&&!ks.some(c=>c.country===f.ctry))return false;
  if(f.q){const x=fold((it.t||'')+' '+(it.d||''));if(!fold(f.q).split(' ').every(w=>x.includes(w)))return false;}
  return true;
}
/*<NEWSF*/
function myIds(){const m=new Set(WL.keys?[...WL.keys()]:[...WL]);(PF.data.ops||[]).forEach(o=>{if(o.sid)m.add(o.sid);});return m;}
function renderNews(){if(featOn('newsf'))return renderNews2();renderNews1();}
function renderNews2(){
  const mine=st.nmine?myIds():null;
  if(mine&&DATA.split){const need=[...mine].map(id=>BYID[id]).filter(c=>c&&!c._full).slice(0,40);if(need.length){Promise.all(need.map(c=>ensureDetail(c).catch(()=>null))).then(()=>{if(st.tab==='news')renderNews2();});}}
  let base=NEWS;
  if(mine){const ext=[];mine.forEach(id=>{const c=BYID[id];if(c&&c.news)c.news.forEach(it=>{if(/^https?:\/\//.test(it.u||''))ext.push(Object.assign({},it,{k:[id],l:it.l||'en'}));});});base=NEWS.concat(ext).sort((a,b)=>(b.ts||0)-(a.ts||0));}
  const f={mine,type:st.ntype,idx:st.nidx,sec:st.nsec,ctry:st.nctry,src:st.nsrc,q:st.nq};
  const L=newsGroup(base.filter(it=>newsMatch(it,f,id=>BYID[id]||null)));
  const srcs={};NEWS.forEach(it=>srcs[it.s]=(srcs[it.s]||0)+1);
  const cited={};NEWS.forEach(it=>(it.k||[]).forEach(id=>{if(BYID[id])cited[id]=(cited[id]||0)+1}));
  const top=Object.entries(cited).sort((a,b)=>b[1]-a[1]).slice(0,12);
  let feed='',last='';
  L.slice(0,250).forEach(it=>{const d=dayKey(it.ts);if(d!==last){feed+=`<div class="nday">${esc(d)}</div>`;last=d;}
    let h=newsItem(it,{desc:true});
    if(it.also.length)h=h.replace(/<\/div>\s*$/,`<div class="nalso">Aussi chez : ${it.also.map(a=>`<a href="${esc(safeUrl(a.u))}" target="_blank" rel="noopener noreferrer" class="notr">${esc(tl(a.s||''))}</a>`).join(' · ')}</div></div>`);
    feed+=h;});
  const opt=(v,t,cur)=>`<option value="${esc(v)}" ${cur===v?'selected':''}>${esc(t)}</option>`;
  const secs=[...new Set(ALL.map(c=>c.sector))].filter(Boolean).sort(),ctrs=[...new Set(ALL.map(c=>c.country))].filter(Boolean).sort();
  const nm=myIds().size,upd=(DATA.news||{}).updated;
  $('#tab-news').innerHTML=`<div class="hhead"><h1 class="sr">Actualités</h1><span class="mut">${NEWS.length} articles sur 7 jours · ${Object.keys(srcs).length} sources${upd?` · mis à jour ${timeAgo(upd)}`:''}</span></div>
  <div class="ntool"><button class="chip ${st.nmine?'on':''}" id="nmine" aria-pressed="${!!st.nmine}" ${nm?'':'disabled title="Ajoutez des sociétés à votre liste ou à votre portefeuille"'}>Mes sociétés <b>${nm}</b></button>
    <select id="ntype" aria-label="Type d'actualité">${opt('','Tous les types',st.ntype)}${NTYPES.map(([k,t])=>opt(k,t,st.ntype)).join('')}</select>
    <select id="nidx" aria-label="Indice">${opt('','Tous les indices',st.nidx)}${Object.entries(DATA.indices).map(([k,t])=>opt(k,t,st.nidx)).join('')}</select>
    <select id="nsec" aria-label="Secteur">${opt('','Tous les secteurs',st.nsec)}${secs.map(x=>opt(x,x,st.nsec)).join('')}</select>
    <select id="nctry" aria-label="Pays">${opt('','Tous les pays',st.nctry)}${ctrs.map(x=>opt(x,x,st.nctry)).join('')}</select>
    <select id="nsrc" aria-label="Source des actualités">${opt('','Toutes les sources',st.nsrc)}${Object.keys(srcs).sort().map(x=>`<option value="${esc(x)}" class="notr" ${st.nsrc===x?'selected':''}>${esc(tl(x))}</option>`).join('')}</select>
    <input type="search" id="nq" placeholder="Rechercher dans les titres…" aria-label="Rechercher dans les actualités" value="${esc(st.nq)}"><span class="count">${L.length} article${L.length>1?'s':''}</span>
    ${st.nmine||st.ntype||st.nidx||st.nsec||st.nctry||st.nsrc||st.nq?'<button class="chip" id="nreset">Effacer les filtres</button>':''}</div>

  <div class="ncols"><div class="nfeed">${feed||'<div class="mut">Aucun article ne correspond.</div>'}</div>
    <div class="nside"><div class="hcard"><h3>Sociétés les plus citées</h3>${top.map(([id,k])=>{const c=BYID[id];return `<div class="mvr" data-open="${esc(id)}"><span class="tk">${esc(c.ticker)}</span><span class="nm mut">${esc(c.name)}</span><b class="num">${k}</b></div>`}).join('')||'<div class="mut">—</div>'}</div>
    </div></div>`;
  const T=$('#tab-news'),go=()=>{renderNews2();writeHash();};
  if($('#nmine'))$('#nmine').onclick=()=>{st.nmine=st.nmine?'':'1';go();};
  [['#ntype','ntype'],['#nidx','nidx'],['#nsec','nsec'],['#nctry','nctry'],['#nsrc','nsrc']].forEach(([sel,k])=>$(sel).onchange=e=>{st[k]=e.target.value;go();});
  if($('#nreset'))$('#nreset').onclick=()=>{st.nmine=st.ntype=st.nidx=st.nsec=st.nctry=st.nsrc=st.nq='';go();};
  $('#nq').oninput=e=>{st.nq=e.target.value;clearTimeout(window._nqT);window._nqT=setTimeout(()=>{go();const i=$('#nq');i.focus();i.setSelectionRange(i.value.length,i.value.length);},250);};
}
function renderNews1(){
  const q=st.nq.toLowerCase();
  const L=NEWS.filter(it=>(!st.ncat||(st.ncat==='cb'?CB_SRC.test(it.s):st.ncat==='soc'?(it.k||[]).length:it.c===st.ncat))&&(!st.nsrc||it.s===st.nsrc)&&(!q||(it.t+' '+(it.d||'')).toLowerCase().includes(q)));
  const srcs={};NEWS.forEach(it=>srcs[it.s]=(srcs[it.s]||0)+1);
  const cited={};NEWS.forEach(it=>(it.k||[]).forEach(id=>{if(BYID[id])cited[id]=(cited[id]||0)+1}));
  const top=Object.entries(cited).sort((a,b)=>b[1]-a[1]).slice(0,12);
  let feed='',last='';
  L.slice(0,250).forEach(it=>{const d=dayKey(it.ts);if(d!==last){feed+=`<div class="nday">${esc(d)}</div>`;last=d;}feed+=newsItem(it,{desc:true});});
  const chips=[['','Toutes'],['macro','Macro-économie'],['cb','Banques centrales'],['marches','Marchés'],['soc','Sociétés citées'],['eco','Économie & société']];
  const upd=(DATA.news||{}).updated;
  $('#tab-news').innerHTML=`<div class="hhead"><h1 class="sr">Actualités</h1><span class="mut">${NEWS.length} articles sur 7 jours · ${Object.keys(srcs).length} sources${upd?` · mis à jour ${timeAgo(upd)}`:''}</span></div>
  <div class="ntool"><div class="chips" style="margin:0">${chips.map(([k,t])=>`<button class="chip ${st.ncat===k?'on':''}" data-ncat="${k}">${t}</button>`).join('')}</div>
    <select id="nsrc" aria-label="Source des actualités"><option value="">Toutes les sources</option>${Object.keys(srcs).sort().map(s=>`<option ${st.nsrc===s?'selected':''}>${esc(s)}</option>`).join('')}</select>
    <input type="search" id="nq" placeholder="Rechercher dans les titres…" value="${esc(st.nq)}"><span class="count">${L.length} article${L.length>1?'s':''}</span></div>
  <div class="ncols"><div class="nfeed">${feed||'<div class="mut">Aucun article ne correspond.</div>'}</div>
    <div class="nside"><div class="hcard"><h3>Sociétés les plus citées</h3>${top.map(([id,k])=>{const c=BYID[id];return `<div class="mvr" data-open="${esc(id)}"><span class="tk">${esc(c.ticker)}</span><span class="nm mut">${esc(c.name)}</span><b class="num">${k}</b></div>`}).join('')||'<div class="mut">—</div>'}</div>
    </div></div>`;
  const T=$('#tab-news');
  T.querySelectorAll('[data-ncat]').forEach(b=>b.onclick=()=>{st.ncat=b.dataset.ncat;renderNews();});
  $('#nsrc').onchange=e=>{st.nsrc=e.target.value;renderNews();};
  $('#nq').oninput=e=>{st.nq=e.target.value;clearTimeout(window._nqT);window._nqT=setTimeout(()=>{renderNews();const i=$('#nq');i.focus();i.setSelectionRange(i.value.length,i.value.length);},250);};
}

