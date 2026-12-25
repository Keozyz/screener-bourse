/* ============ comparateur (2 à 4 sociétés) ============ */
/*COMPARE>*/
const CMP_MAX = 4, DAY = 86400000;
// Points (date en ms, cours) d'un historique compact {d0, dt[], c[]} ; cours <= 0 ou absents ignorés
function chartPts(ch){
  if(!ch||!ch.c||!ch.dt||!ch.d0) return [];
  const t0 = Date.parse(ch.d0+'T00:00:00Z');
  return ch.dt.map((d,i)=>[t0+d*DAY, ch.c[i]]).filter(p=>typeof p[1]==='number'&&p[1]>0);
}
// Base 100 au premier cours disponible à partir de start (ms) ; null si moins de 2 points
function rebase(pts, start){
  const w = pts.filter(p=>p[0]>=start); if(w.length<2) return null;
  const b = w[0][1]; return w.map(([t,v])=>[t, v/b*100]);
}
// Indices des meilleures valeurs d'une ligne (dir 1 : plus haut, -1 : plus bas) ; aucun si < 2 valeurs ou toutes égales
function cmpBest(vals, dir){
  const ok = vals.map((v,i)=>[v,i]).filter(([v])=>typeof v==='number'&&Number.isFinite(v));
  if(!dir||ok.length<2) return [];
  const xs = ok.map(([v])=>v), b = dir>0?Math.max(...xs):Math.min(...xs);
  if(xs.every(v=>v===b)) return [];
  return ok.filter(([v])=>v===b).map(([,i])=>i);
}
/*<COMPARE*/
let CMP = (()=>{try{const a=JSON.parse(store.get('compare')||'[]');return Array.isArray(a)?a.filter(id=>BYID[id]).slice(0,CMP_MAX):[];}catch(e){return [];}})();
const CMPCOL = ['#4a6fa5','#d09a3c','#2f8a78','#8e4a74'];
st.cmpRange = 365;
const cmpBtn = (c,big) => { const on=CMP.includes(c.id);
  return big ? `<button type="button" class="cmpbtn${on?' on':''}" data-cmp="${esc(c.id)}" aria-pressed="${on}" title="${on?'Retirer du':'Ajouter au'} comparateur">${on?'✓ ':''}<span>Comparer</span></button>`
             : `<button type="button" class="cmpb${on?' on':''}" data-cmp="${esc(c.id)}" title="${on?'Retirer du':'Ajouter au'} comparateur" aria-label="Comparateur : ${dv(esc(c.ticker))}">${on?'✓':'+'}</button>`; };
function saveCmp(){try{store.set('compare',JSON.stringify(CMP));}catch(e){}}
function toggleCmp(id){
  if(!BYID[id]) return;
  if(CMP.includes(id)) CMP=CMP.filter(x=>x!==id);
  else if(CMP.length>=CMP_MAX){cmpTray(`${CMP_MAX} titres au maximum : retirez-en un d'abord.`);return;}
  else CMP=[...CMP,id];
  saveCmp(); syncCmp();
}
function syncCmp(){
  tblDirty();
  document.querySelectorAll('.cmpb[data-cmp],.cmpbtn[data-cmp]').forEach(b=>{const c=BYID[b.dataset.cmp];if(c)b.outerHTML=cmpBtn(c,b.classList.contains('cmpbtn'));});
  buildSide(); cmpTray(); if(st.tab==='compare') renderCompare();
  writeHash();
}
function cmpTray(msg,note){
  const t=$('#cmpTray'); if(!t) return;
  const show=CMP.length&&st.tab!=='compare';
  t.classList.toggle('show',!!show||!!msg);t.classList.toggle('msg',!!msg); document.body.classList.toggle('hastray',!!show);
  t.innerHTML = (msg?`<span class="mut">${esc(msg)}</span>`+(note?`<button type="button" class="clr" data-note="${esc(note)}">Écrire une note</button>`:''):'')+(CMP.length?`<b class="tl">Comparateur</b><span class="tcs">${CMP.map(id=>`<span class="tchip">${esc(BYID[id].ticker)}<button type="button" data-cmp="${esc(id)}" aria-label="Retirer ${dv(esc(BYID[id].ticker))}">×</button></span>`).join('')}</span>
    <button type="button" class="go" data-nav-cmp="1" ${CMP.length<2?'disabled title="Ajoutez au moins 2 sociétés"':''}>Comparer (${CMP.length})</button><button type="button" class="clr" data-cmp-clear="1">Vider</button>`:'');
  if(msg){clearTimeout(window._ctm);window._ctm=setTimeout(()=>cmpTray(),note?7000:2600);}
}
const CMPROWS = [
  ['Valorisation', [['pe',0,-1],['fpe',0,-1],['peg',0,-1],['ev_ebitda',0,-1],['ps',0,-1],['pb',0,-1],['fcf_yield',0,1],['div_yield',0,1],['tgt','Objectif de cours moyen',0,c=>tgtOf(c)?tgtFmt(c.tgt[0],c):D],['upside',0,1]]],
  ['Croissance', [['rev_growth',0,1],['rev_cagr3',0,1],['eps_growth',0,1],['eps_fwd_growth',0,1],['ni_cagr3',0,1]]],
  ['Marges & rentabilité', [['gross_margin',0,1],['op_margin',0,1],['net_margin',0,1],['fcf_margin',0,1],['roic',0,1],['roe',0,1]]],
  ['Bilan & risque', [['debt_eq',0,-1],['net_debt_ebitda',0,-1],['interest_cov',0,1],['piotroski',0,1],['altman_z',0,1],['volatility',0,-1],['max_dd',0,1]]],
  ['Performance', [['perf_1m',0,1],['perf_6m',0,1],['perf_ytd',0,1],['perf_1y',0,1]]],
  ['Taille', [['mcap','Capitalisation',0,c=>money(c.mcap)],['revenue',"Chiffre d'affaires",0,c=>money(c.revenue)]]],
];
function cmpTable(cs){
  let h=`<div class="cmpwrap"><table class="cmp${cs.length>2?' many':''}" style="--n:${cs.length}"><thead><tr><th></th>${cs.map((c,i)=>`<th><div class="cmphd"><span class="tt"><i style="display:inline-block;width:10px;height:10px;border-radius:3px;background:${CMPCOL[i]}"></i>${logoHTML(c,22)}<a href="#" class="tk" data-open="${esc(c.id)}">${esc(c.ticker)}</a><button type="button" class="x" data-cmp="${esc(c.id)}" title="Retirer" aria-label="Retirer ${dv(esc(c.ticker))} du comparateur">×</button></span><span class="nm" title="${esc(c.name)}">${esc(c.name)}</span><span class="nm"><span>${c.etf?'ETF':esc(IDXSHORT[c.index]||'')}</span> · <span>${esc(c.sector||c.cat||'')}</span></span><span>${c.etf?'':cycTag(c)}</span></div></th>`).join('')}</tr></thead><tbody>`;
  for(const [g,rows] of cmpRows(cs)){
    h+=`<tr class="grp"><td colspan="${cs.length+1}">${esc(g)}</td></tr>`;
    for(const [k,lab,dir,f] of rows){
      const label=lab||(MET[k]?((G[k]||{}).n||MET[k][0]):k), fmt=f||(c=>MET[k][1](c[k]));
      const vals=cs.map(c=>c[k]), best=cmpBest(k==='net_debt_ebitda'?cs.map(c=>nul(c[k])?null:Math.max(c[k],-1)):vals, dir);
      h+=`<tr><td>${esc(label)} ${qi(k)}</td>${cs.map((c,i)=>`<td class="${best.includes(i)?'best':''}">${fmt(c)}</td>`).join('')}</tr>`;
    }
  }
  return h+`</tbody></table></div><div class="help mut" style="font-size:12px;margin-top:4px">Case surlignée : meilleure valeur de la ligne (plus basse pour les multiples, l'endettement et la volatilité). « n.d. » : donnée indisponible ou écartée. Les multiples des sociétés cycliques sont à lire avec prudence (bénéfices de haut de cycle).</div>`;
}
function cmpChart(cs){
  const ser=cs.map(c=>chartPts(c.chart)), end=Math.max(...ser.map(p=>p.length?p[p.length-1][0]:0));
  if(!end) return `<div class="mut">Historique de cours indisponible.</div>`;
  const start=end-st.cmpRange*DAY, rb=ser.map(p=>rebase(p,start)), ok=rb.filter(Boolean);
  const btns=[[91,'3 mois'],[182,'6 mois'],[365,'1 an']].map(([d,t])=>`<button type="button" class="${st.cmpRange===d?'on':''}" data-cmprange="${d}">${t}</button>`).join('');
  let svg='';
  if(ok.length){
    const W=isPhone()?350:820,H=isPhone()?220:280,L=44,R=12,T=10,B=26, all=ok.flat().map(p=>p[1]);
    let lo=Math.min(100,...all),hi=Math.max(100,...all); const pad=(hi-lo)*.06||5; lo-=pad; hi+=pad;
    const X=t=>L+(t-start)/(end-start)*(W-L-R), Y=v=>T+(hi-v)/(hi-lo)*(H-T-B);
    const step=[5,10,20,25,50,100].find(s=>(hi-lo)/s<=6)||200;
    for(let v=Math.ceil(lo/step)*step;v<=hi;v+=step) svg+=`<line x1="${L}" x2="${W-R}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--border)" ${v===100?'stroke-width="1.6" stroke="var(--border-2)"':''}/><text x="${L-6}" y="${Y(v)+4}" font-size="10.5" text-anchor="end" fill="var(--text-3)">${v}</text>`;
    [start,(start+end)/2,end].forEach((t,i)=>{const d=new Date(t);svg+=`<text x="${X(t)}" y="${H-6}" font-size="10.5" text-anchor="${['start','middle','end'][i]}" fill="var(--text-3)">${d.toLocaleDateString(LOC,{day:'numeric',month:'short',year:'2-digit'})}</text>`;});
    rb.forEach((p,i)=>{if(p)svg+=`<polyline fill="none" stroke="${CMPCOL[i]}" stroke-width="2" stroke-linejoin="round" points="${p.map(([t,v])=>X(t).toFixed(1)+','+Y(v).toFixed(1)).join(' ')}"/>`;});
    svg=`<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="Performance comparée, base 100">${svg}</svg>`;
  }
  const leg=cs.map((c,i)=>{const p=rb[i];return `<span><i style="background:${CMPCOL[i]}"></i><b>${esc(c.ticker)}</b> ${p?pctC(p[p.length-1][1]/100-1):'<span class="mut">historique indisponible</span>'}</span>`}).join('');
  return `<div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap"><div class="cmpleg">${leg}</div><span class="sopt" style="margin-left:auto;min-width:220px">${btns}</span></div>${svg}
    <div class="mut" style="font-size:12px">Base 100 au premier cours de la période pour chaque société ; performance hors dividendes, dans la devise de cotation de chaque titre (pas de conversion de change).</div>`;
}
function renderCompare(){
  const box=$('#cmpBox'), cs=CMP.map(id=>BYID[id]).filter(Boolean);
  const add=`<div class="cmpadd"><input type="search" id="cmpQ" aria-label="Ajouter une société (ticker ou nom)…" placeholder="${cs.length>=CMP_MAX?CMP_MAX+' titres au maximum':(ETFS.length?'Ajouter une action ou un ETF…':'Ajouter une société (ticker ou nom)…')}" ${cs.length>=CMP_MAX?'disabled':''} autocomplete="off"><div class="cmpres" id="cmpRes" hidden></div></div>`;
  if(cs.length<2){
    box.innerHTML=`<div class="card"><h4>Comparateur</h4><p class="summary" style="margin:0 0 12px">Choisissez 2 à ${CMP_MAX} sociétés : bouton « Comparer » dans une fiche, case « + » devant le nom dans les listes, ou recherche ci-dessous.${cs.length?` Sélection actuelle : <b>${esc(cs[0].ticker)}</b>.`:''}</p>${add}</div>`;
    bindCmpAdd(); return;
  }
  box.innerHTML=`${add}<div class="card" style="margin-bottom:12px"><h4>Performance comparée</h4><div id="cmpChart"><div class="mut">Chargement des historiques…</div></div></div>${cmpTable(cs)}`;
  bindCmpAdd();
  const draw=()=>{const el=$('#cmpChart');if(el)el.innerHTML=cmpChart(cs);};
  if(DATA.split) Promise.all(cs.map(c=>ensureDetail(c).catch(()=>c))).then(draw); else draw();
}
function bindCmpAdd(){
  const q=$('#cmpQ'), res=$('#cmpRes'); if(!q) return;
  q.oninput=()=>{const s=fold(q.value.trim()); if(!s){res.hidden=true;return;}
    const hits=SALL.filter(c=>!CMP.includes(c.id)&&rankQ(c,s)<9).sort((a,b)=>rankQ(a,s)-rankQ(b,s)||szOf(b)-szOf(a)).slice(0,8);
    res.innerHTML=hits.map(c=>`<button type="button" data-cmp="${esc(c.id)}"><b>${esc(c.ticker)}</b><span class="mut">${esc(c.name)} · ${c.etf?'ETF':esc(IDXSHORT[c.index]||'')}</span></button>`).join('')||'<div class="mut" style="padding:8px 12px">Aucun résultat</div>';
    res.hidden=false;};
}
/*ETF>*/
// Lot 6 : calculs purs sur les ETF (testés). Composition : [[clé de l'émetteur, nom, fiche du screener ou 0, poids en % de l'actif], …]
function etfPass(e,f){
  return (!f.cat||e.cat===f.cat)&&(!f.reg||e.reg===f.reg)&&(!f.z||e.z===f.z)&&(!f.rep||e.rep===f.rep)&&(!f.dis||(e.dis||'').includes(f.dis))
    &&(!f.pea||e.pea==='oui')&&(!(f.fee>0)||(e.fee!=null&&e.fee<=f.fee/100+1e-9))&&(!(f.aum>0)||e.aumu>=f.aum*1e9);
}
const ovMap=r=>{const m=new Map();(r||[]).forEach(x=>m.set(x[0],(m.get(x[0])||0)+x[3]));return m;};
// Taux de chevauchement de deux ETF : somme, sur les sociétés communes, du plus petit des deux poids (en %)
function ovRate(a,b){let s=0,n=0;const [x,y]=a.size<=b.size?[a,b]:[b,a];x.forEach((w,k)=>{const v=y.get(k);if(v>0&&w>0){s+=Math.min(w,v);n++;}});return {rate:s,n};}
// Exposition totale par société pour une répartition donnée entre les ETF : [{k,n,id,w:[poids dans chaque ETF],tot,nb}]
function ovExpo(H,parts){
  const T=parts.reduce((s,x)=>s+(x>0?x:0),0)||1,m=new Map();
  H.forEach((r,i)=>r.forEach(([k,n,id,w])=>{let o=m.get(k);if(!o)m.set(k,o={k,n,id,w:H.map(()=>0),tot:0,nb:0});if(!o.w[i])o.nb++;o.w[i]+=w;o.tot+=w*(parts[i]>0?parts[i]:0)/T;}));
  return [...m.values()].sort((a,b)=>b.tot-a.tot);
}
// Transparence du portefeuille : positions directes + part de chaque ETF. rows : lignes de pfRows ; holds : {etf: composition} ; alias : classes d'actions réunies
function pfLook(rows,holds,alias){
  const m=new Map(),T=rows.reduce((s,r)=>s+(r.open&&r.val>0?r.val:0),0),miss=[];let etf=0,cov=0;
  const add=(k,n,id)=>{let o=m.get(k);if(!o)m.set(k,o={k,n,id,dir:0,via:0,by:[]});return o;};
  rows.forEach(r=>{if(!r.open||!(r.val>0)||!r.c)return;
    if(!r.c.etf){const id=(alias||{})[r.sid]||r.sid;add('i:'+id,r.c.name,id).dir+=r.val;return;}
    etf+=r.val;const h=holds[r.sid];if(!h){miss.push(r.sid);return;}cov+=r.val;
    h.forEach(([k,n,id,w])=>{const o=add(id?'i:'+id:'k:'+k,n,id),v=r.val*w/100;o.via+=v;o.by.push([r.sid,v]);});});
  const L=[...m.values()].map(o=>Object.assign(o,{tot:o.dir+o.via,w:T>0?(o.dir+o.via)/T:0,wv:T>0?o.via/T:0})).sort((a,b)=>b.tot-a.tot);
  return {rows:L,T,etf,cov,miss};
}
/*<ETF*/
/*SIM>*/
// « Et si j'avais investi » : série mensuelle mo = {m0:'AAAA-MM', c:[cours de clôture], d:[[rang, dividende par titre]], e: date du dernier cours}
const mIdx=s=>+String(s).slice(0,4)*12+ +String(s).slice(5,7)-1, mKey=i=>`${Math.floor(i/12)}-${String(i%12+1).padStart(2,'0')}`, mEnd=i=>Date.UTC(Math.floor(i/12),i%12+1,0);
// Valeur en dollars d'une unité de devise au mois i (taux mensuels) ; null si inconnue
function simUsd(fx,cur,i){if(cur==='USD')return 1;if(cur==='GBp'||cur==='GBX'){const v=simUsd(fx,'GBP',i);return v==null?null:v/100;}
  const s=(fx||{})[cur];if(!s)return null;let k=Math.min(i-mIdx(s.m0),s.c.length-1);if(k<0)return null;while(k>=0&&s.c[k]==null)k--;return k<0?null:s.c[k];}
const simRate=(fx,from,to,i)=>{if(from===to)return 1;const a=simUsd(fx,from,i),b=simUsd(fx,to,i);return a==null||b==null||!(b>0)?null:a/b;};
// Taux de rendement interne annuel (base 365 jours) de flux datés [[temps en ms, montant]] : versements négatifs, encaissements positifs
function xirr(fl){
  if(!fl.some(x=>x[1]>0)||!fl.some(x=>x[1]<0))return null;
  const t0=fl[0][0],f=r=>fl.reduce((s,[t,a])=>s+a/Math.pow(1+r,(t-t0)/31536e6),0);
  let lo=-.9999,hi=1;while(f(hi)>0&&hi<1e9)hi*=4;if(!(f(lo)>0)||f(hi)>0)return null;
  for(let i=0;i<200;i++){const m=(lo+hi)/2;if(f(m)>0)lo=m;else hi=m;}
  return (lo+hi)/2;
}
// Premier mois où le cours et le taux de change sont connus
function simFirst(mo,rate){const a=mIdx(mo.m0);for(let k=0;k<mo.c.length;k++)if(mo.c[k]>0&&rate(a+k)>0)return a+k;return null;}
// o : {start, init, monthly, reinv, feePct (%), feeFix, rate(i)}. Achats à la clôture de fin de mois, du mois de départ à l'avant-dernier mois ; un ordre par mois.
function simRun(mo,o){
  const a=mIdx(mo.m0),e=a+mo.c.length-1,f=simFirst(mo,o.rate);if(f==null)return null;
  const s=Math.max(mIdx(o.start),f);if(s>=e||!(o.init>0||o.monthly>0))return null;
  const dv=new Map(mo.d||[]),tl=mo.e?Date.parse(mo.e+'T00:00:00Z'):mEnd(e),at=i=>i===e?tl:mEnd(i);
  let sh=0,cash=0,inv=0,fees=0,px=null;const fl=[],pts=[];
  for(let i=s;i<=e;i++){
    const c=mo.c[i-a];if(c>0)px=c;const q=o.rate(i),p=px*q;if(!(p>0))return null;
    const d=i>s?dv.get(i-a):0;
    if(d>0&&sh>0){const v=sh*d*q;if(o.reinv)sh+=v/p;else{cash+=v;fl.push([at(i),v]);}}
    const amt=i<e?(i===s&&o.init>0?o.init:0)+(o.monthly>0?o.monthly:0):0;
    if(amt>0){const fee=Math.min(amt,amt*(o.feePct>0?o.feePct:0)/100+(o.feeFix>0?o.feeFix:0));sh+=(amt-fee)/p;inv+=amt;fees+=fee;fl.push([at(i),-amt]);}
    pts.push({i,inv,val:sh*p+cash});
  }
  const val=pts[pts.length-1].val;fl.push([tl,val-cash]);
  return {start:s,end:e,inv,val,cash,fees,gain:val-inv,irr:tl-mEnd(s)>=31536e6?xirr(fl):null,pts};
}
/*<SIM*/
