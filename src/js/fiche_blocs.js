/* ============ fiche société : composants ============ */
const SECARR={};
function pctile(c,k,dir){
  if(!dir) return null; const v=c[k]; if(nul(v)) return null;
  const peers=(SECARR[uni(c)+'|'+c.sector]||[]).map(x=>x[k]).filter(x=>!nul(x)&&typeof x==='number');
  if(peers.length<6) return null;
  const worse=peers.filter(x=>dir>0?x<v:x>v).length;
  return worse/(peers.length-1);
}
// Rangées de chiffres : un tableau à colonnes, rempli de haut en bas ; « m » = valeur, position dans le secteur, médiane
function ktRows(root){root.querySelectorAll('.ktiles:not(.key6)').forEach(k=>{
  const N=k.children.length,m=!!k.querySelector('.kt.m');if(!N){k.remove();return;}
  const fit=x=>Math.ceil(N/Math.ceil(N/x)),n=fit(m?Math.min(N,3):N<=5?N:4),q=fit(Math.min(n,m?2:3)); // jamais de colonne vide
  k.classList.add(m?'ktm':'kts');k.style.cssText=`--n:${n};--r:${Math.ceil(N/n)};--q:${q};--s:${Math.ceil(N/q)}`;});
  const f=root.querySelector('.ktm .pb');if(f)f.closest('.ktiles').insertAdjacentHTML('afterend','<div class="ktl"><span class="pb" aria-hidden="true"><i style="left:80%"></i></span> <span>Trait : médiane du secteur ; à sa droite, mieux placé que la moitié du secteur.</span></div>');}
// Textes des graphiques : même taille à l'écran quelle que soit la largeur du dessin
function svgFit(root){if(!root)return;
  [...root.querySelectorAll('svg[viewBox][width="100%"]')].map(s=>[s,s.clientWidth?s.viewBox.baseVal.width/s.clientWidth:1]).forEach(([s,k])=>{
    const T=[...s.querySelectorAll('text')],put=f=>T.forEach(t=>{t.style.fontSize=f===null?'':f(+t.getAttribute('font-size')||11).toFixed(2)+'px';});
    if(k<=1){put(v=>Math.min(12,Math.max(11,v))*k);return;}
    // dessin réduit (téléphone) : on agrandit les textes tant qu'ils ne se touchent pas et restent dans le cadre
    const R=s.getBoundingClientRect(),ok=()=>{const r=T.map(t=>t.getBoundingClientRect());return r.every((a,i)=>a.left>=R.left-1&&a.right<=R.right+1&&a.top>=R.top-1&&a.bottom<=R.bottom+3&&r.every((b,l)=>l<=i||a.right<=b.left||b.right<=a.left||a.bottom-2<=b.top||b.bottom-2<=a.top));};
    if(![12,11,10,9].some(px=>{if(px*1.02<11/k)return false;put(()=>px*k);return ok();}))put(null);});}
if(typeof window!=='undefined'&&window.addEventListener)window.addEventListener('resize',()=>requestAnimationFrame(()=>['#dbody','#zoom','#tab-compare'].forEach(x=>svgFit($(x)))));
function ktile(c,k,label,fmt,o={}){
  const v=c[k],md=(SECMED[uni(c)+'|'+c.sector]||{})[k],g=G[k]||{},p=o.nop?null:pctile(c,k,g.dir);
  if(isND(fmt(v)))return '';  // valeur indisponible : pas de tuile
  return `<div class="kt m"><div class="kl">${label} ${G[k]?qi(k,c):''}</div><div class="kv2">${fmt(v)}</div>
    ${p===null?'<div></div>':`<div class="pb" role="img" title="mieux que ${Math.round(p*100)} % du secteur" aria-label="mieux que ${Math.round(p*100)} % du secteur"><i style="left:${(p*100).toFixed(0)}%"></i></div>`}
    <div class="ks"><span>${nul(md)||typeof md!=='number'||o.nomed?'':'méd. '+plain(fmt(md))}</span></div></div>`;
}
// Lot 2.4 : mode Débutant, 6 indicateurs clés expliqués chacun en une phrase
const KEY6=[['pe','PER',v=>xx(v,1),"Prix payé pour chaque unité de bénéfice annuel : plus il est bas, moins l'action est chère par rapport à ses profits."],
  ['rev_growth',"Croissance du chiffre d'affaires",v=>pctF(v,1),"Progression des ventes sur un an : elle montre si l'activité grandit."],
  ['op_margin','Marge opérationnelle',v=>pct(v,1),"Part des ventes qui reste une fois payés les coûts d'exploitation."],
  ['roic','Rentabilité du capital investi (ROIC)',v=>pct(v,1),"Ce que rapporte chaque année l'argent investi dans l'entreprise ; au-dessus d'environ 10 %, elle crée en général de la valeur."],
  ['fcf_yield','Rendement du free cash-flow',v=>pct(v,1),"Cash disponible chaque année, rapporté au prix de l'action, comme un rendement."],
  ['net_debt_ebitda','Dette nette / EBITDA',v=>nul(v)?D:v<0?'Tréso. nette':xx(v,1),"Années de résultat d'exploitation qu'il faudrait pour rembourser la dette nette ; « Tréso. nette » : plus de cash que de dettes."]];
function keyCard(c){
  const t=KEY6.map(([k,l,f,why])=>{const h=ktile(c,k,l,f,{nomed:true});return h?h.replace(/<\/div>$/,`<div class="kwhy">${why}</div></div>`):'';}).join('');
  return t?`<div class="card full"><h4>L'essentiel</h4><div class="ktiles key6">${t}</div></div>`:'';
}
function bigBars(labels,vals,fmt,title){
  if(!vals||!vals.length||vals.every(nul)) return `<div class="chartc"><div class="ct">${title}</div><div class="mut">Données indisponibles.</div></div>`;
  const W=520,H=190,top=22,bot=24,N=vals.length,bw=Math.min(64,W/N-18);
  const nums=vals.filter(x=>!nul(x)),mx=Math.max(...nums,0),mn=Math.min(...nums,0),rng=(mx-mn)||1;
  const y=v=>top+(mx-v)/rng*(H-top-bot);
  let g=`<line x1="0" x2="${W}" y1="${y(0)}" y2="${y(0)}" stroke="var(--border-2)"/>`;
  vals.forEach((v,i)=>{const X=i*(W/N)+(W/N-bw)/2;g+=`<text x="${X+bw/2}" y="${H-6}" font-size="12" text-anchor="middle" fill="var(--text-3)">${esc(labels[i]||'')}</text>`;if(nul(v))return;
    const y0=y(Math.max(v,0)),h=Math.max(1.5,Math.abs(y(v)-y(0)));
    g+=`<rect x="${X}" y="${v>=0?y0:y(0)}" width="${bw}" height="${h}" rx="4" fill="${v<0?'var(--div-neg)':i===N-1?'var(--bar)':'var(--bar-2)'}"><title>${esc(labels[i]||'')} : ${plain(fmt(v))}</title></rect>`;
    if(i===N-1||i===0) g+=`<text x="${X+bw/2}" y="${v>=0?y0-6:y(v)+14}" font-size="12" font-weight="600" text-anchor="middle" fill="var(--text)">${plain(fmt(v))}</text>`;});
  const r=gcagr(vals,labels,0),cg=r?r.g:null;
  return `<div class="chartc"><div class="ct"><span>${title}</span>${nul(cg)?'':`<span class="mut">${plain(pct(cg,1,true))} par an</span>`}</div><svg viewBox="0 0 ${W} ${H}" width="100%">${g}</svg></div>`;
}
function hbarsCmp(rows,o){
  // rows : [label, valeur société, valeur référence, fmt]
  const W=520,rh=30,H=rows.length*rh+6,L=96,R=58;
  const all=rows.flatMap(r=>[r[1],r[2]]).filter(x=>!nul(x)),MX=Math.max(...all.map(Math.abs),1e-9),NEG=all.some(x=>x<0),POS=all.some(x=>x>0);
  // échelle commune : le zéro est au même endroit sur toutes les lignes, les longueurs sont comparables
  const lo=NEG?-MX:0,hi=POS?MX:0,sc=(W-L-R)/(hi-lo||1),zx=L-lo*sc;
  let g='';
  rows.forEach(([lab,a,b,fmt],i)=>{const y=i*rh+4;
    g+=`<text x="0" y="${y+15}" font-size="12" fill="var(--text-2)">${esc(lab)}</text><line x1="${zx}" x2="${zx}" y1="${y}" y2="${y+26}" stroke="var(--border-2)"/>`;
    [[a,'var(--bar)',0],[b,'var(--neutral)',13]].forEach(([v,col,dy])=>{if(nul(v))return;const w=Math.abs(v)*sc;const x=v>=0?zx:zx-w;
      g+=`<rect x="${x}" y="${y+dy}" width="${Math.max(1.5,w)}" height="11" rx="3" fill="${v<0&&col!=='var(--neutral)'?'var(--div-neg)':col}"><title>${lab} : ${plain(fmt(v))}</title></rect><text x="${v>=0?x+w+5:zx+5}" y="${y+dy+10}" font-size="11" text-anchor="start" fill="${dy?'var(--text-3)':'var(--text)'}" font-weight="${dy?400:700}">${plain(fmt(v))}</text>`;});
  });
  return `<svg viewBox="0 0 ${W} ${H}" width="100%">${g}</svg><div class="leg"><span><i style="background:var(--bar)"></i>${esc(o.a)}</span><span><i style="background:var(--neutral)"></i>${esc(o.b)}</span></div>`;
}
// Objectifs des analystes : tgt = [moyen, bas, haut] en prix (devise de cotation), tgt_d = date du relevé. Le potentiel suit le cours affiché.
// Données d'avant l'enregistrement des prix : seul le potentiel calculé à la collecte est connu.
const tgtFmt=(v,c)=>pxFmt(v,c).replace(/[.,]0+(?=\s)/,''); // 350 $ plutôt que 350,0 $
const tgtOf=c=>Array.isArray(c.tgt)&&c.tgt[0]>0?c.tgt:null;
function tgtNow(L){L.forEach(c=>{const g=tgtOf(c),p=g&&liveVal(c,'last_px');if(!(p>0))return;c.upside=g[0]/p-1;c.target_low=g[1]>0?g[1]/p-1:null;c.target_high=g[2]>0?g[2]/p-1:null;});}
function analystBox(c){
  tgtNow([c]);
  if(nul(c.upside)) return '<div class="mut">Pas de consensus d\'analystes disponible.</div>';
  const g=tgtOf(c),lo=Math.min(c.target_low??c.upside,0),hi=Math.max(c.target_high??c.upside,0),r=(hi-lo)||1,X=v=>((v-lo)/r*100).toFixed(1)+'%';
  const end=(k,v,p)=>nul(v)?'':`${k} ${g?`<b>${plain(tgtFmt(p,c))}</b> (${plain(pct(v,0,true))})`:plain(pct(v,0,true))}`;
  return `<div style="display:flex;gap:18px;flex-wrap:wrap;align-items:baseline"><div><div class="kl mut" style="font-size:12px">${g?'Objectif moyen':"Potentiel vers l'objectif moyen"}</div><div class="tgtv" style="font-size:22px;font-weight:600${g?'':`;color:${c.upside>=0?'var(--text)':'var(--crit-ink)'}`}">${g?`${plain(tgtFmt(g[0],c))} <span class="${c.upside>=0?'':'neg'}" style="font-size:18px">${plain(pct(c.upside,0,true))}</span>`:plain(pct(c.upside,0,true))}</div>${g&&c.tgt_d?`<div class="mut" style="font-size:12px">relevé du ${dfr(c.tgt_d)}</div>`:''}</div>
    <div><div class="mut" style="font-size:12px">Consensus</div><div style="font-size:18px;font-weight:600">${recoFR[c.reco]||'—'}</div><div class="mut" style="font-size:12px">${n(c.n_analysts,0)} analystes${nul(c.reco_mean)?'':` · note ${n(c.reco_mean,1)}/5`}${nul(c.reco_mean)?'':' (1 = achat fort)'}</div></div></div>
    <div class="tgtbar" style="position:relative;height:42px;margin:14px 6px 0"><div style="position:absolute;top:14px;left:0;right:0;height:6px;border-radius:3px;background:linear-gradient(90deg,var(--div-neg),var(--div-mid) ${X(0)},var(--div-pos))"></div>
      <div title="Cours actuel" style="position:absolute;left:${X(0)};top:6px;width:3px;height:22px;background:var(--text);border-radius:2px;transform:translateX(-50%)"></div>
      <div title="Objectif moyen" style="position:absolute;left:${X(c.upside)};top:9px;width:14px;height:14px;border-radius:50%;background:var(--accent-2);border:2px solid var(--surface);transform:translateX(-50%)"></div>
      <span class="mut" style="position:absolute;left:0;top:28px;font-size:11px">${end('bas',c.target_low,g&&g[1])}</span><span class="mut" style="position:absolute;right:0;top:28px;font-size:11px">${end('haut',c.target_high,g&&g[2])}</span>
      <span style="position:absolute;left:${X(0)};top:-6px;font-size:11px;transform:translateX(-50%)" class="mut">cours</span></div>`;
}
/*TT>*/
// Tableau technique dense : une ligne par donnée, en colonnes. Une valeur absente ne prend pas de place.
// Le nom de la donnée ouvre sa définition ; la couleur suit le signe, sinon l'écart avec la médiane du secteur (dite au survol).
function longPerf(ch,years){ // variation du cours sur n années, d'après les bougies hebdomadaires ; null si l'historique ne remonte pas assez loin
  const w=ch&&ch.w;if(!w||!w.c||w.c.length<2)return null;const d0=Date.parse(w.d0+'T12:00:00Z'),n=w.c.length,last=new Date(d0+w.dt[n-1]*864e5),from=new Date(last);from.setUTCFullYear(from.getUTCFullYear()-years);
  const lim=(from-d0)/864e5;if(w.dt[0]>lim+7)return null;let k=0;while(k<n-1&&w.dt[k+1]<=lim)k++;return w.c[k]>0&&w.c[n-1]>0?w.c[n-1]/w.c[k]-1:null;}
function ttLvl(ch,n,k){const a=ch&&ch[k];if(!a)return null;const v=a.slice(-n).filter(x=>x>0);return v.length?(k==='h'?Math.max(...v):Math.min(...v)):null;}
// ETF : la collecte ne garde que leurs bougies ; les indicateurs sont recalculés ici avec les formules de la collecte (update_data.py)
function ttFill(c){
  const R=c.chart?pgRows(c.chart):[],n=R.length-1;if(n<209)return c;const S=pgCols(R,'d'),x=S.c[n],L=a=>a[n],o={},A=taATR(S,14),D=taADX(S,14),M=taMACD(S.c,12,26,9),sd=taSd(S.c,20),m20=L(taSma(S.c,20)),O=taOBV(S);
  const m=k=>L(taSma(S.c,k)),up=k=>taSma(S.c,50)[n-k],hi=(a,b)=>Math.max(...S.h.slice(a,b)),lo=(a,b)=>Math.min(...S.l.slice(a,b)),m50=m(50),m200=m(200),N=n+1;
  o.from_high=x/hi(-252)-1;o.from_low=x/lo(-252)-1;o.range_pos=(x-lo(-252))/(hi(-252)-lo(-252));o.dist_res3m=x/hi(-63)-1;o.dist_sup3m=x/lo(-63)-1;
  o.breakout55=x>hi(N-56,N-1)?'haussière':x<lo(N-56,N-1)?'baissière':null;o.dist_sma20=x/m20-1;o.dist_sma50=x/m50-1;o.dist_sma200=x/m200-1;
  o.trend=x>m50&&x>m200&&m50>m200&&m50>up(20)?'Haussière forte':x>m200&&(x>m50||m50>up(20))?'Haussière':x<=m50&&x<=m200&&m50<m200&&m50<=up(20)?'Baissière forte':x<=m200?'Baissière':'Neutre';
  o.adx=L(D.a);o.di_pos=L(D.p)>L(D.m);o.rsi=L(taRSI(S.c,14));o.macd_pos=L(M.m)>L(M.s);
  const H=hi(-14),W=lo(-14);if(H>W){o.stoch=100*(x-W)/(H-W);o.willr=-100*(H-x)/(H-W);}
  if(L(sd)>0){o.pct_b=(x-(m20-2*L(sd)))/(4*L(sd));}o.atr_pct=L(A)/x;
  const mid=(k,e)=>(hi(e-k+1,e+1)+lo(e-k+1,e+1))/2,e=n-26,a=(mid(9,e)+mid(26,e))/2,b=mid(52,e);o.ichimoku=x>Math.max(a,b)?'au-dessus':x<Math.min(a,b)?'en dessous':'dans le nuage';
  if(S.vols){o.mfi=L(taMFI(S,14));const mv=(k)=>S.v.slice(-k).reduce((s,y)=>s+y,0)/k;o.vol_ratio=mv(50)?mv(5)/mv(50):null;o.obv_trend=mv(21)?(O[n]-O[n-20])/(mv(21)*20):null;}
  const out={...c};for(const k in o)if(nul(out[k])&&(typeof o[k]!=='number'||isFinite(o[k])))out[k]=o[k];return out;}
/*<TT*/
function techTable(c){
  if(c.etf)c=ttFill(c);
  const md=SECMED[uni(c)+'|'+c.sector]||{},ch=c.chart,m=(DATA.markets||{})[c.index]||{},mm={last_date:m.last_date,...m},ix=c.etf?'':benchName(c.index),fx=fxActive(),px=v=>nul(v)?'':plain(pxFmt(v,c)),GR={};let R;
  const grp=k=>{R=GR[k]=GR[k]||[];};
  const add=(k,l,v,o={})=>{if(isND(v))return;const s=md[k],t=o.t||(typeof s==='number'&&o.f?'secteur '+plain(o.f(s)):'');
    R.push(`<div class="tt1"><span class="qi ql" role="button" tabindex="0"${G[k]?` data-g="${k}" data-c="${esc(c.id)}"`:''}>${l}</span><span class="ttv"${t?` title="${esc(t)}"`:''}>${v}</span></div>`);};
  const two=(a,b)=>nul(b)?'':`${a?`${a} `:''}${pctC(b)}`,num=(k,l,f)=>add(k,l,f(c[k]),{f}),P=(k,l)=>{const v=pv(c,k);if(nul(v))return;const b=ix?pv(mm,k,IDX_CCY[c.index]):null;add('perf_cmp',l,`${pctC(v)}${nul(b)?'':` <small>${plain(pct(b,1,true))}</small>`}`,{t:nul(b)?'':`${ix} ${plain(pct(b,1,true))}`});};
  const last=c.last_px,prev=!nul(last)&&!nul(c.chg_1d)?last/(1+c.chg_1d):null,g=tgtOf(c);tgtNow([c]);
  grp('Cours');add('last_px','Clôture',px(last));add('last_px','Clôture précédente',px(prev));
  add('from_high','Plus haut 52 sem.',two(px(ttLvl(ch,252,'h')),c.from_high));add('from_low','Plus bas 52 sem.',two(px(ttLvl(ch,252,'l')),c.from_low));add('range_pos','Position 52 sem.',pct(c.range_pos,0));
  add('dist_res3m','Résistance 3 mois',two(px(ttLvl(ch,63,'h')),c.dist_res3m));add('dist_sup3m','Support 3 mois',two(px(ttLvl(ch,63,'l')),c.dist_sup3m));
  if(!c.etf)P('chg_1d','Perf. jour');
  grp('Tendance');add('trend','Tendance',trendTxt(c.trend));
  add('breakout55','Canal de 55 séances',c.breakout55?`<span class="${c.breakout55==='haussière'?'pos':'neg'}">${c.breakout55==='haussière'?'Cassure à la hausse':'Cassure à la baisse'}</span>`:nul(c.adx)?'':'Dans le canal');
  grp('Performance');if(!c.etf){P('perf_1w','Perf. 1 semaine');P('perf_1m','Perf. 1 mois');P('perf_3m','Perf. 3 mois');P('perf_6m','Perf. 6 mois');P('perf_ytd','Perf. depuis janv.');P('perf_1y','Perf. 1 an');
    if(!fx)for(const y of [3,5,10])add('perf_cmp',`Perf. ${y} ans`,pctC(longPerf(ch,y),0));
    add('perf_cmp','Dividendes réinvestis, 1 an',pctC(pv(c,'tr_1y')));add('perf_cmp','Dividendes réinvestis, janv.',pctC(pv(c,'tr_ytd')));}
  grp('Tendance');add('dist_sma20','Écart MM20',pctC(c.dist_sma20));add('dist_sma50','Écart MM50',pctC(c.dist_sma50));add('dist_sma200','Écart MM200',pctC(c.dist_sma200));
  add('sma_cross','Croisement MM50/200',c.sma_cross?`<span class="${c.sma_cross==='golden'?'pos':'neg'}">${c.sma_cross==='golden'?'Golden':'Death'}</span> <small>il y a ${c.sma_cross_days} j</small>`:'');
  add('adx','ADX 14',nul(c.adx)?'':`${n(c.adx,0)} <small class="${c.di_pos?'pos':'neg'}">${c.di_pos?'+DI':'-DI'}</small>`);
  add('ichimoku','Nuage Ichimoku',c.ichimoku?`<span class="${c.ichimoku==='au-dessus'?'pos':c.ichimoku==='en dessous'?'neg':''}">${{'au-dessus':'Au-dessus','en dessous':'En dessous','dans le nuage':'Dans le nuage'}[c.ichimoku]||''}</span>`:'');
  if(!BEG)add('macd','MACD et signal',nul(c.macd_pos)?'':`<span class="${c.macd_pos?'pos':'neg'}">${c.macd_pos?'Au-dessus':'En dessous'}</span>`);
  grp('Oscillateurs');add('rsi','RSI 14',nul(c.rsi)?'':`${n(c.rsi,1)}${!nul(c.rsi)&&c.rsi>70?' <small>suracheté</small>':!nul(c.rsi)&&c.rsi<30?' <small>survendu</small>':''}`);
  add('stoch','Stochastique',n(c.stoch,0));add('willr','Williams %R',n(c.willr,0));add('mfi','MFI 14',n(c.mfi,0));
  if(!BEG)add('pct_b','Bollinger %B',n(c.pct_b,2));
  grp('Volatilité');if(!BEG)add('bb_squeeze','Compression Bollinger',n(c.bb_squeeze,2));
  add('atr_pct','ATR 14',nul(c.atr_pct)||nul(last)?'':`${px(c.atr_pct*last)} <small>${pct(c.atr_pct,1)}</small>`);
  add('vol_regime','Régime de volatilité',xx(c.vol_regime,2));
  grp('Volumes');{const V=ch&&ch.v?ch.v.slice(-50):[],av=V.length===50?V.reduce((s,x)=>s+(x||0),0)/50:0,lv=V[V.length-1];if(lv>0)add('vol_ratio','Volume',pgBig(lv));if(av>0)add('vol_ratio','Volume moyen 50 j',pgBig(av));}
  add('vol_ratio','Volume relatif',xx(c.vol_ratio,2));add('obv_trend','OBV 1 mois',nul(c.obv_trend)?'':`<span class="${c.obv_trend>0?'pos':'neg'}">${c.obv_trend>0?'En hausse':'En baisse'}</span>`);
  grp('Risque et momentum');num('volatility','Volatilité annualisée',v=>pct(v,0));num('beta','Bêta',v=>n(v,2));num('corr',"Corrélation à l'indice",v=>n(v,2));num('sharpe','Sharpe 1 an',v=>n(v,2));num('sortino','Sortino 1 an',v=>n(v,2));
  add('max_dd','Baisse maximale 1 an',pctC(c.max_dd));add('mom_12_1','Momentum 12-1',pctC(c.mom_12_1));add('rs_6m','Force relative 6 mois',pctC(c.rs_6m));
  grp('Analystes et détention');if(!c.etf){num('short_float','Vente à découvert',v=>pct(v,1));num('institutions','Institutions',v=>pct(v,0));
    add('upside','Objectif moyen',g?`${plain(tgtFmt(g[0],c))} ${pctF(c.upside,0)}`:pctF(c.upside,0),{t:c.tgt_d?`relevé du ${dfr(c.tgt_d)}`:''});
    if(g&&g[1]>0&&g[2]>0)add('upside','Objectifs bas et haut',`${plain(tgtFmt(g[1],c)).replace(/[\s\u00a0\u202f][^\s\d]+$/,'')} – ${plain(tgtFmt(g[2],c))}`);
    if(recoFR[c.reco]&&c.reco!=='none')add('upside','Consensus',`<span>${recoFR[c.reco]}</span>${nul(c.n_analysts)?'':` <small>${n(c.n_analysts,0)} avis</small>`}`);}
  // colonnes équilibrées : les groupes courts partagent une colonne, puis les deux plus petites se rejoignent tant qu'elles ne dépassent pas la plus longue
  const H=k=>GR[k]&&GR[k].length?`<h5>${k}</h5>${GR[k].join('')}`:'',len=L=>L.reduce((a,k)=>a+GR[k].length+1,0);
  let C=[['Cours'],['Performance'],['Tendance'],['Oscillateurs','Volatilité'],['Risque et momentum'],['Volumes','Analystes et détention']].map(L=>L.filter(k=>GR[k]&&GR[k].length)).filter(L=>L.length);
  while(C.length>1){const mx=Math.max(...C.map(len)),o=[...C].sort((a,b)=>len(a)-len(b));if(len(o[0])+len(o[1])>mx)break;const i=Math.min(C.indexOf(o[0]),C.indexOf(o[1]));const j=Math.max(C.indexOf(o[0]),C.indexOf(o[1]));C[i]=C[i].concat(C[j]);C.splice(j,1);}
  return C.length?`<div class="card full ttc"><div class="ttab" role="group" aria-label="Données techniques" style="--n:${C.length};--m:${C.length>4?3:C.length>3?2:C.length}">${C.map(L=>`<div class="ttcol">${L.map(H).join('')}</div>`).join('')}</div></div>`:'';
}
