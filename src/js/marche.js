/* ============ thèmes ============ */
function renderThemes(){
  const cats={}; THEMES.forEach(t=>(cats[t.cat]=cats[t.cat]||[]).push(t));
  const order=["Avantage concurrentiel","Structure de marché","Intelligence artificielle","Mégatendances","Qualité","Rendement","Défensif","Rentes & infrastructures","Situations spéciales"];
  let h=`<p class="mut" style="margin:0 0 4px;font-size:12px">Les thèmes <b>qualitatifs</b> (MOAT, structures de marché, exposition à l'IA, mégatendances) sont des analyses rédigées ; les thèmes <b>quantitatifs</b> (critères affichés) sont recalculés automatiquement à chaque mise à jour. Cliquez sur un thème pour voir ses sociétés et la raison de leur présence.</p>`;
  for(const cat of order.filter(c=>cats[c]).concat(Object.keys(cats).filter(c=>!order.includes(c)))){
    h+=`<div class="tcat">${esc(cat)}</div><div class="tgrid">`;
    for(const t of cats[cat]){
      const mem=U().filter(c=>c.id in t.members);
      const avg=k=>{const v=mem.map(c=>c[k]).filter(x=>!nul(x));return v.length?v.reduce((a,b)=>a+b,0)/v.length:null};
      const tops=[...mem].sort((a,b)=>(b.mcap||0)-(a.mcap||0)).slice(0,7);
      h+=`<div class="tcard" data-t="${t.id}"><h3>${esc(t.name)}<span class="n">${mem.length} ${plur(mem.length,'société')}</span></h3><p>${esc(t.desc)}</p>
        ${t.rule?`<div class="rule"><b>Critères :</b> ${esc(t.rule)}</div>`:''}
        <div class="rule"><b>Risques :</b> ${esc(t.risks||'—')}</div>
        <div class="tops">${tops.map(c=>`<span><b>${esc(c.ticker)}</b></span>`).join('')}</div>
        <div class="avg"><span>PER méd. <b>${plain(xx(median(mem.map(c=>c.pe))))}</b></span><span>ROIC méd. <b>${plain(pct(median(mem.map(c=>c.roic))))}</b></span><span>Perf. 1 an méd. <b>${plain(pct(median(mem.map(c=>c.perf_1y)),1,true))}</b></span></div></div>`;
    }
    h+='</div>';
  }
  $('#themesBox').innerHTML=h;
  document.querySelectorAll('.tcard').forEach(el=>el.onclick=()=>{switchTab('list');setTheme(el.dataset.t);});
}

/* ============ carte ============ */
function squarify(items,x,y,w,h){
  const out=[]; items=items.filter(i=>i.v>0).sort((a,b)=>b.v-a.v); let total=items.reduce((s,i)=>s+i.v,0);
  const worst=(row,len,sc)=>{const s=row.reduce((a,b)=>a+b.v,0)*sc;let mx=0;for(const r of row){const a=r.v*sc;mx=Math.max(mx,len*len*a/(s*s),(s*s)/(len*len*a))}return mx};
  while(items.length&&w>0&&h>0){
    const sc=(w*h)/total, len=Math.min(w,h); let row=[items[0]], i=1;
    while(i<items.length && worst(row.concat(items[i]),len,sc)<=worst(row,len,sc)){row.push(items[i]);i++}
    const rs=row.reduce((a,b)=>a+b.v,0)*sc, th=rs/len; let off=0;
    for(const r of row){const l=r.v*sc/th; out.push(w>=h?{...r,x,y:y+off,w:th,h:l}:{...r,x:x+off,y,w:l,h:th}); off+=l;}
    if(w>=h){x+=th;w-=th}else{y+=th;h-=th}
    total-=row.reduce((a,b)=>a+b.v,0); items=items.slice(i);
  }
  return out;
}
const MAPS={chg_1d:{lo:-.03,mid:0,hi:.03,f:v=>pct(v,2,true)},score:{lo:20,mid:50,hi:80,f:v=>n(v,0)},perf_1w:{lo:-.06,mid:0,hi:.06,f:v=>pct(v,1,true)},perf_1m:{lo:-.12,mid:0,hi:.12,f:v=>pct(v,1,true)},
  perf_ytd:{lo:-.4,mid:0,hi:.4,f:v=>pct(v,1,true)},perf_1y:{lo:-.4,mid:0,hi:.4,f:v=>pct(v,1,true)},rsi:{lo:25,mid:50,hi:75,f:v=>n(v,0)},
  upside:{lo:-.1,mid:.1,hi:.35,f:v=>pct(v,0,true)},s_valuation:{lo:15,mid:50,hi:85,f:v=>n(v,0)},s_growth:{lo:15,mid:50,hi:85,f:v=>n(v,0)},
  s_profitability:{lo:15,mid:50,hi:85,f:v=>n(v,0)},s_technical:{lo:15,mid:50,hi:85,f:v=>n(v,0)}};
const hex2rgb=h=>{h=h.trim().replace('#','');return [0,2,4].map(i=>parseInt(h.substr(i,2),16))};
const mix=(a,b,t)=>`rgb(${a.map((v,i)=>Math.round(v+(b[i]-v)*t)).join(',')})`;
function divColor(v,m){const cs=getComputedStyle(document.documentElement);const ng=hex2rgb(cs.getPropertyValue('--div-neg')),md=hex2rgb(cs.getPropertyValue('--div-mid')),ps=hex2rgb(cs.getPropertyValue('--div-pos'));
  if(nul(v)) return cs.getPropertyValue('--surface-3'); return v>=m.mid?mix(md,ps,Math.min(1,(v-m.mid)/(m.hi-m.mid))):mix(md,ng,Math.min(1,(m.mid-v)/(m.mid-m.lo)));}
function renderMap(){const k=$('#mapMetric').value;drawMap($('#treemap'),U(),k,$('#mapLegend'));const ml=$('#mapLive');if(ml)ml.textContent=k==='chg_1d'&&liveAny(U())?'· en séance : cours de '+liveTime():'';}
function showTip(e,h){const t=$('#tip');t.innerHTML=h;t.style.display='block';const r=t.getBoundingClientRect();t.style.left=Math.max(6,Math.min(e.clientX+14,innerWidth-r.width-10))+'px';t.style.top=(e.clientY+14+r.height>innerHeight?Math.max(6,e.clientY-r.height-10):e.clientY+14)+'px'}
function hideTip(){$('#tip').style.display='none'}
/*STIP>*/
// Infobulles des graphiques : chaque marque porte data-tr="n" data-i data-j ; TTR[n](i,j) fabrique le contenu au survol
const TTR=[];
const ttReg=f=>TTR.push(f)-1;
const ttAttr=(id,i,j)=>` data-tr="${id}" data-i="${i}" data-j="${j??0}"`;
// Une couleur d'une barre empilée : montant, part du total, et le détail de la colonne
function segTip(head,items,k,total,totName,fmt){
  const pc=v=>total>0&&v>0?fr(v/total*100,1)+PSP+'%':'';
  const it=items[k]||{},rows=items.map((x,j)=>x.v>0?`<div class="tr${j===k?' on':''}"><i style="background:${x.c}"></i><span>${esc(x.n)}</span><b>${plain(fmt(x.v))}</b><em>${pc(x.v)}</em></div>`:'').join('');
  return `<div class="h">${esc(it.n||'')} · ${esc(String(head))}</div><div class="tl"><b>${plain(fmt(it.v))}</b>${pc(it.v)?` · <b>${pc(it.v)}</b> ${esc(totName)}`:''}</div>`+
    `<div class="tt">${rows}<div class="tr tot"><i></i><span>${esc(totName==='du chiffre d\'affaires'?'Chiffre d\'affaires':'Total')}</span><b>${total>0?plain(fmt(total)):'—'}</b><em>${total>0&&totName!=='du chiffre d\'affaires'?'100 %':''}</em></div></div>`;
}
/*<STIP*/

/* ============ secteurs ============ */
function median(a){a=a.filter(v=>!nul(v)).sort((x,y)=>x-y);if(!a.length)return null;const m=a.length>>1;return a.length%2?a[m]:(a[m-1]+a[m])/2}
/*TAX>*/
// Lot 4.2 : rendement net pour un résident fiscal français. Taux : retenue_source.json (DATA.tax), jamais dans le code.
function divNet(c,tax){
  const r=tax&&c.txc?tax.pays[c.txc]:null,y=c.div_yield;
  if(!r||r.w==null||!(y>0)) return null;
  const after=y*(1-r.w);
  if(r.cap==null&&r.w>0) return {r,after,fr:null};
  const credit=Math.min(r.w,r.cap||0,tax.pfu.ir); // crédit d'impôt : plafonné par la convention, puis par l'impôt français
  return {r,after,fr:y*(1-r.w-tax.pfu.ps-(tax.pfu.ir-credit))};
}
/*<TAX*/
if(featOn('divnet')) ALL.forEach(c=>{const d=divNet(c,DATA.tax);c.div_net=d?d.after:null;c.div_fr=d?d.fr:null;});
const peaOK = c => featOn('pea')&&c.pea===true, PEA_T = 'Éligible PEA (indicatif), à vérifier auprès de votre courtier';
const peaTag = c => peaOK(c)?`<span class="tag aiG" title="${PEA_T}">PEA</span>`:'';
function netTiles(c){
  const d=featOn('divnet')?divNet(c,DATA.tax):null;if(!d)return '';
  const P=v=>{const x=+(v*100).toFixed(2);return pct(v,(String(x).split('.')[1]||'').length);},r=d.r;
  const t=(k,l,v,sub)=>nul(v)?'':`<div class="kt ksub" role="row"><div class="kl" role="rowheader">${l} ${qi(k,c)}</div><div role="cell" class="kv2">${pct(v,2)}</div><div class="ks" role="cell"><span>${sub}</span></div></div>`;
  return (r.w>0?t('div_net','Après retenue étrangère',d.after,`<span>Retenue ${P(r.w)}</span>${r.r&&r.cap<r.w?` · <span>${P(r.w-r.cap)} récupérables</span>`:''}`):'')
    +t('div_fr','Après impôt français',d.fr,'Estimation, hors situation personnelle');
}
const SECMED={};
const GRPMED={};
function computeGroupMedians(){
  const by={};ALL.forEach(c=>{if(c.sk_group)ixOf(c).forEach(i=>{const k=i+'|'+c.sk_group;(by[k]=by[k]||[]).push(c)})});
  for(const [g,arr] of Object.entries(by)){GRPMED[g]={};Object.keys(SKD).forEach(id=>GRPMED[g]['k_'+id]=median(arr.map(c=>c['k_'+id])))}
}
function computeMedians(){
  const by={}; ALL.forEach(c=>ixOf(c).forEach(i=>{const k=i+'|'+c.sector;(by[k]=by[k]||[]).push(c)}));
  for(const [s,arr] of Object.entries(by)){SECARR[s]=arr;SECMED[s]={};const keys=new Set();arr.forEach(c=>Object.keys(c).forEach(k=>{if(typeof c[k]==='number')keys.add(k)}));
    for(const k of keys)SECMED[s][k]=median(arr.map(c=>c[k]).filter(v=>typeof v==='number'))}
}
function renderSectors(){
  const cw=capW(U()),by={}; U().forEach(c=>(by[c.sector]=by[c.sector]||[]).push(c));
  const list=Object.entries(by).map(([s,a])=>({s,a,cap:a.reduce((t,c)=>t+cw(c),0)})).sort((a,b)=>b.cap-a.cap);
  const order=["Très positive","Positive","Neutre","Négative","Très négative"],colr={"Très positive":"var(--good)","Positive":"var(--good)","Neutre":"var(--neutral)","Négative":"var(--critical)","Très négative":"var(--critical)"};
  $('#secgrid').innerHTML=list.map(({s,a})=>{
    const sig={}; a.forEach(c=>sig[c.signal]=(sig[c.signal]||0)+1);
    const md=k=>median(a.map(c=>c[k]));
    const top=[...a].sort((x,y)=>(y.mcap||0)-(x.mcap||0)).slice(0,4);
    return `<div class="sec" data-sec="${esc(s)}"><h3>${esc(s)} <span class="mut" style="margin-left:auto;font-weight:500;font-size:12px">${a.length} soc. · ${plain(money(a.reduce((t,c)=>t+cw(c),0)))}</span></h3>
      <div class="prow"><span class="mut">Variation du jour ${qi('chg_1d')}</span><b class="num">${plain(pct(md('chg_1d'),2,true))}</b></div><div class="prow"><span class="mut">Depuis le 1er janvier ${qi('perf_ytd')}</span><b class="num">${plain(pct(md('perf_ytd'),1,true))}</b></div>
      <div class="mut" style="margin-top:8px;font-size:12px">Médianes · PER <b>${plain(xx(md('pe')))}</b> · ROIC <b>${plain(pct(md('roic')))}</b> · Croiss. CA <b>${plain(pct(md('rev_growth')))}</b> · Mg op. <b>${plain(pct(md('op_margin')))}</b> · Perf 1 an <b>${plain(pct(md('perf_1y'),1,true))}</b></div>
      <div style="margin-top:8px;font-size:12px">Plus grosses capitalisations : ${top.map(c=>`<b>${esc(c.ticker)}</b>`).join(' · ')}</div></div>`}).join('');
  document.querySelectorAll('.sec').forEach(el=>el.onclick=()=>{st.sector=el.dataset.sec;$('#fSector').value=st.sector;switchTab('list');renderTable();});
}

