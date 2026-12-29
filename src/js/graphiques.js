/* ============ fiche société ============ */
function kv(c,rows){
  const md=SECMED[uni(c)+'|'+c.sector]||{};
  return `<div class="kv">${rows.map(([k,l,f])=>{const v=c[k],m=md[k],d=(G[k]||{}).dir;let dot='';
    if(isND(f(v)))return '';  // valeur indisponible : la ligne n'est pas affichée
    if(d&&!nul(v)&&!nul(m)&&v!==m){const b=d>0?v>m:v<m;dot=`<span class="dot${b?'':' lo'}" title="${b?'Meilleur':'Moins bon'} que la médiane du secteur"></span>`;}
    return `<span class="k">${l} ${qi(k,c)}</span><span class="v">${dot}${f(v)}</span><span class="m">${nul(m)||typeof m!=='number'?'':'secteur '+plain(f(m))}</span>`}).join('')}</div>`;
}
function bars4(c,key,label,fmt){
  const s=c.series||{},v=(s[key]||[]),yrs=s.years||[];
  if(!v.length||v.every(nul)) return `<div><div class="lbl">${label}</div>${D}</div>`;
  const W=180,H=74,mx=Math.max(...v.filter(x=>!nul(x)).map(Math.abs),1e-9),bw=W/v.length-10;
  const hasNeg=v.some(x=>x<0),base=hasNeg?(H-12)/2:H-12;
  let g='';v.forEach((x,i)=>{if(nul(x))return;const hh=Math.abs(x)/mx*(hasNeg?(H-12)/2-2:H-16);const X=i*(W/v.length)+5;
    g+=`<rect x="${X}" y="${x>=0?base-hh:base}" width="${bw}" height="${Math.max(1,hh)}" rx="3" fill="${x>=0?(i===v.length-1?'var(--bar)':'var(--bar-2)'):'var(--critical)'}"><title>${yrs[i]||''} : ${plain(fmt(x))}</title></rect>`;
    g+=`<text x="${X+bw/2}" y="${H}" font-size="9.5" text-anchor="middle" fill="var(--text-3)">${yrs[i]||''}</text>`;});
  const last=v[v.length-1];
  return `<div><div class="lbl">${label} <span class="mut" style="text-transform:none;letter-spacing:0">· ${plain(fmt(last))}</span></div><svg width="100%" viewBox="0 0 ${W} ${H+2}" style="max-width:220px">${g}</svg></div>`;
}
function gauge(v,lo,hi,stops,labels){
  const p=Math.max(0,Math.min(100,(v-lo)/(hi-lo)*100));
  return `<div class="gauge" style="background:linear-gradient(90deg,${stops})"><i style="left:calc(${p}% - 2px)"></i></div><div class="gl">${labels.map(l=>`<span>${l}</span>`).join('')}</div>`;
}

/* ============ courbes ============ */
const CH={range:'1a',type:'k',s50:true,s200:true,bb:false,live:false,cmp:[],ki:null};
const MOIS=[...Array(12).keys()].map(m=>new Date(2026,m,15).toLocaleDateString(LOC,{month:'short'}));
const curSym=cc=>({USD:'$',EUR:'€',GBP:'£',GBp:'p',GBX:'p',CHF:'CHF',SEK:'SEK',DKK:'DKK',NOK:'NOK',PLN:'zł'}[cc]||cc);
const pxFmt=(v,c)=>{if(nul(v))return '—';const d=2;const cc=c.px_ccy||c.currency||'';
  const u=curSym(cc);return nfp(d).format(v)+' '+u;};
// Texte des graphiques : un dessin étiré à la largeur de sa carte étirait aussi ses lettres (14 à 16 px). --k annule l'échelle, la feuille
// de style écrit donc des tailles réelles.
const SVGK=typeof ResizeObserver==='function'?new ResizeObserver(L=>L.forEach(x=>svgK(x.target))):null;
function svgK(e){const b=e.viewBox.baseVal,w=e.getBoundingClientRect().width;if(b&&b.width&&w)e.style.setProperty('--k',(b.width/w).toFixed(4));}
const SVGS=new WeakSet();
function svgTxt(){document.querySelectorAll('.main svg[viewBox],#drawer svg[viewBox],#zoom svg[viewBox]').forEach(e=>{if(!SVGS.has(e)&&e.querySelector('text')){SVGS.add(e);svgK(e);if(SVGK)SVGK.observe(e);}});}
if(SVGK&&typeof MutationObserver==='function'&&document.body){let q=0;new MutationObserver(()=>{if(!q)q=requestAnimationFrame(()=>{q=0;svgTxt();});}).observe(document.body,{childList:true,subtree:true});}
const pxCell=(v,c)=>{const t=pxFmt(v,c),i=t.lastIndexOf(' ');return i<0?t:`<b class="num">${t.slice(0,i)}</b> <span class="cur">${t.slice(i+1)}</span>`;}; // colonne Cours : montant, puis devise à part
const dOf=(ch,i)=>{const d=new Date(ch.d0+'T12:00:00');d.setDate(d.getDate()+ch.dt[i]);return d;};
function sectorKpiCard(c){
  const g=SKG[c.sk_group];
  if(!g) return `<div class="card full"><h4>KPI sectoriels</h4><div class="mut">Comptes trimestriels et annuels indisponibles pour ce titre.</div></div>`;
  const md=GRPMED[uni(c)+'|'+c.sk_group]||{};
  const rows=g.kpis.map(id=>{const v=c['k_'+id],p=c['k_'+id+'_p'],m=md['k_'+id],d=(SKD[id]||{}).dir;
    let dot='';if(d&&!nul(v)&&!nul(m)&&v!==m){const b=d>0?v>m:v<m;dot=`<span class="dot${b?'':' lo'}" title="${b?'Meilleur':'Moins bon'} que la médiane des pairs"></span>`}
    return `<span class="k">${esc((SKD[id]||{}).n||id)} ${qi('k_'+id,c)}</span><span class="v">${dot}${skFmt(id,v)} ${skDelta(id,v,p,c)}</span><span class="m">${nul(p)?'':(isAnn(c)?'ex. préc. ':'trim. préc. ')+plain(skFmt(id,p))}</span><span class="m">${nul(m)?'':'pairs '+plain(skFmt(id,m))}</span>`}).join('');
  return `<div class="card full"><h4>KPI sectoriels · ${esc(g.name)}<span class="r" style="font-weight:500">${isAnn(c)?'Dernier exercice':'Dernier bilan'} : <b>${isAnn(c)?c.sk_last_q.slice(0,4):qDate(c.sk_last_q)}</b>${annTag(c)}${c.sk_new?' <span class="tag aiG">Nouveau cette semaine</span>':''}${c.next_earnings?` · prochain : ${dfr(c.next_earnings)}`:''}</span></h4>
    <div style="display:grid;grid-template-columns:minmax(0,1.25fr) minmax(0,1fr);gap:24px;align-items:start">
      <div class="kv" style="grid-template-columns:1fr auto auto auto">${rows}</div>
      <div>${qBars(c)}</div>
    </div>
    ${isAnn(c)?'<div class="help"><b>Comptes annuels :</b> cette société ne publie pas de comptes trimestriels.</div>':''}</div>`;
}
function qBars(c){
  const q=c.qseries; if(!q||!q.rev||!q.rev.length) return '';const A=isAnn(c),lb=d=>A?d.slice(0,4):qDate(d);
  const N=q.rev.length,W=360,H=150,top=18,bh=H-top-30,mx=Math.max(...q.rev.filter(x=>!nul(x)).map(Math.abs),1),bw=W/N-8;
  const om=q.opm.filter(x=>!nul(x)),olo=Math.min(0,...om),ohi=Math.max(...om,0.01);
  let g=`<text x="0" y="11" font-size="10.5" font-weight="600" fill="var(--text-2)">CA PAR ${A?'EXERCICE':'TRIMESTRE'}</text><text x="${W}" y="11" font-size="10.5" text-anchor="end" fill="#d09a3c" font-weight="600">— marge opérationnelle</text>`, pts=[];
  q.rev.forEach((v,i)=>{const X=i*(W/N)+4;if(!nul(v)){const h=Math.abs(v)/mx*bh;g+=`<rect x="${X}" y="${top+bh-h}" width="${bw}" height="${h}" rx="3" fill="${i===N-1?'var(--bar)':'var(--bar-2)'}"><title>${A?'Exercice '+lb(q.dates[i]):lb(q.dates[i])} : CA ${plain(money(v))}, bénéfice ${plain(money(q.ni[i]))}, marge op. ${plain(pct(q.opm[i]))}</title></rect>`}
    g+=`<text x="${X+bw/2}" y="${H-14}" font-size="9.5" text-anchor="middle" fill="var(--text-3)">${lb(q.dates[i]).replace(' ',' ')}</text>`;
    if(!nul(q.opm[i]))pts.push([X+bw/2,top+bh-(q.opm[i]-olo)/((ohi-olo)||1)*bh*.9]);});
  if(pts.length>1) g+=`<polyline points="${pts.map(p=>p.join(',')).join(' ')}" fill="none" stroke="#d09a3c" stroke-width="2"/>`+pts.map(p=>`<circle cx="${p[0]}" cy="${p[1]}" r="3" fill="#d09a3c" stroke="var(--surface)" stroke-width="1.5"/>`).join('');
  const last=N-1,L=A?1:4,yoy=N>L&&q.rev[last-L]?q.rev[last]/q.rev[last-L]-1:null;
  return `<svg viewBox="0 0 ${W} ${H}" width="100%">${g}</svg><div class="help" style="margin-top:2px">${A?'Dernier exercice':'Dernier trimestre'} : CA <b>${plain(money(q.rev[last]))}</b>${nul(yoy)?'':` (${plain(pct(yoy,1,true))} sur un an)`}, marge op. <b>${plain(pct(q.opm[last]))}</b>.</div>`;
}
/*CANDLE>*/
// Graphique de la fiche : bougies quotidiennes (jusqu'à 1 an) ou hebdomadaires (2 à 10 ans).
// Sur les semaines, moyennes mobiles, Bollinger, RSI et MACD sont recalculés ici à partir des clôtures hebdomadaires.
const CHR=featOn('chart2')?{'1m':['d',21,'1 mois'],'3m':['d',63,'3 mois'],'6m':['d',126,'6 mois'],'1a':['d',252,'1 an'],'5a':['w',261,'5 ans'],'max':['w',1e6,'Max']}
  :{'3m':['d',63,'3 mois'],'6m':['d',126,'6 mois'],'1a':['d',252,'1 an'],'2a':['w',104,'2 ans'],'5a':['w',261,'5 ans'],'10a':['w',522,'10 ans']};
/*SERIES>*/
// Lot 2.2 / 2.5 : séries longues à la demande (indices en hebdomadaire, euro en dollars au jour le jour)
const dayN=(ch,i)=>Math.round(Date.parse(ch.d0+'T12:00:00Z')/864e5)+ch.dt[i];
// valeur d'une série à une date (jour n) : dernière cotation connue à cette date, sans aller chercher au-delà de 10 jours
function valAt(ch,arr,n){const d0=Math.round(Date.parse(ch.d0+'T12:00:00Z')/864e5),dt=ch.dt;let lo=0,hi=dt.length-1,k=-1;
  while(lo<=hi){const m=(lo+hi)>>1;if(d0+dt[m]<=n){k=m;lo=m+1;}else hi=m-1;}
  if(k<0||n-(d0+dt[k])>10)return null;const v=arr[k];return v==null||!(v>0)?null:v;}
// taux de conversion d'un cours vers la devise affichée, à une date : USD -> EUR (÷ EUR/USD) ou EUR -> USD (× EUR/USD)
function fxRate(fx,mode,n){if(!fx||!mode)return 1;const r=valAt(fx,fx.v,n);return r==null?null:mode==='u2e'?1/r:r;}
function fxModeOf(cur,ccy){return cur==='USD'&&ccy==='EUR'?'u2e':cur==='EUR'&&ccy==='USD'?'e2u':null;}
// série de cours convertie (clôture, ouverture, plus haut, plus bas) ; null là où le taux du jour manque
function fxConv(S,fx,mode){const out=Object.assign({},S);['c','o','h','l'].forEach(k=>{if(S[k])out[k]=S[k].map((v,i)=>{if(v==null)return null;const r=fxRate(fx,mode,dayN(S,i));return r==null?null:v*r;});});return out;}
// base 100 au premier point commun de la période
function base100(a,i0,N){let b=null;const out=new Array(a.length).fill(null);for(let i=i0;i<N;i++){const v=a[i];if(v==null)continue;if(b==null)b=v;out[i]=v/b*100;}return out;}
/*<SERIES*/
let EXT=null,EXT_P=null;
function extLoad(){if(EXT)return Promise.resolve(EXT);
  if(!DATA.split){EXT={idx_w:{},fx:DATA.fx_hist||null,fx_d:DATA.fx_d||null,fx_m:DATA.fx_m||{}};Object.entries(DATA.markets||{}).forEach(([k,m])=>{if(m.chart&&m.chart.w)EXT.idx_w[k]=m.chart.w;});return Promise.resolve(EXT);}
  if(!(DATA.ext||[]).length||!window.__fetchJSON){EXT={};return Promise.resolve(EXT);}
  return EXT_P||(EXT_P=window.__fetchJSON('data/ext.json',DATA.generated).then(d=>EXT=d||{},()=>EXT={}));}
const IDX_CCY={SP500:'USD',STOXX600:'EUR',FR1B:'EUR'};
const smaA=(a,n)=>a.map((_,i)=>{if(i<n-1)return null;let s=0;for(let j=i-n+1;j<=i;j++){if(a[j]==null)return null;s+=a[j]}return s/n});
const sdA=(a,n,m)=>a.map((_,i)=>{if(m[i]==null)return null;let s=0;for(let j=i-n+1;j<=i;j++)s+=(a[j]-m[i])**2;return Math.sqrt(s/(n-1))});
const emaA=(a,n)=>{const k=2/(n+1);let e=null;return a.map(v=>{if(v==null)return e;e=e===null?v:e+k*(v-e);return e})};
function rsiA(a,n){n=n||14;let up=null,dn=null;return a.map((v,i)=>{if(i===0||v==null||a[i-1]==null)return null;const d=v-a[i-1];
  up=up===null?Math.max(d,0):up+(Math.max(d,0)-up)/n;dn=dn===null?Math.max(-d,0):dn+(Math.max(-d,0)-dn)/n;return i<n?null:dn===0?100:Math.round(100-100/(1+up/dn))})}
function wkSeries(w){
  if(w._s) return w._s;
  const c=w.c,m=smaA(c,20),sd=sdA(c,20,m),e12=emaA(c,12),e26=emaA(c,26);
  const macd=c.map((_,i)=>e12[i]==null||e26[i]==null?null:e12[i]-e26[i]),sig=emaA(macd,9),warm=(a,k)=>a.map((x,i)=>i<k?null:x); // premières semaines de calcul masquées
  return w._s=Object.assign({},w,{s50:smaA(c,10),s200:smaA(c,40),bu:m.map((x,i)=>x==null?null:x+2*sd[i]),bl:m.map((x,i)=>x==null?null:x-2*sd[i]),rsi:rsiA(c),macd:warm(macd,25),sig:warm(sig,33)});
}
const chRanges=ch=>Object.keys(CHR).filter(k=>CHR[k][0]==='d'||(ch&&ch.w&&ch.w.c&&ch.w.c.length));
function chartView(ch,key){
  const r=CHR[key]||CHR['1a'],wk=r[0]==='w'&&!!(ch.w&&ch.w.c&&ch.w.c.length),S=wk?wkSeries(ch.w):ch,N=S.c.length;
  return {S,wk,N,i0:Math.max(0,N-r[1])};
}
const hasOHLC=S=>!!(S.o&&S.h&&S.l&&S.o.length===S.c.length);
/*<CANDLE*/
function chartCard(c){
  if(!c.chart) return `<div class="card full"><h4>Graphique</h4><div class="mut">Historique de cours indisponible pour ce titre.</div></div>`;
  const rk=chRanges(c.chart); if(!rk.includes(CH.range)) CH.range='1a';
  return `<div class="card full">  <div class="ctool">
    <span class="sbtn" id="chRange" role="group" aria-label="Durée du graphique">${rk.map(k=>`<button data-v="${k}" class="${CH.range===k?'on':''}">${CHR[k][2]}</button>`).join('')}</span>
    <span class="sbtn" id="chType" role="group" aria-label="Type de graphique"><button data-t="k" class="${CH.type==='k'?'on':''}">Bougies</button><button data-t="l" class="${CH.type==='l'?'on':''}">Ligne</button></span>
    <span class="tg ${CH.s50?'':'off'}" data-k="s50"><i style="background:#d09a3c"></i><span id="lab50">MM50</span></span>
    <span class="tg ${CH.s200?'':'off'}" data-k="s200"><i style="background:#8e4a74"></i><span id="lab200">MM200</span></span>
    <span class="tg ${CH.bb?'':'off'}${BEG?' adv':''}" data-k="bb"><i style="background:var(--text-3);height:8px;opacity:.5"></i>Bollinger</span>
    ${featOn('chart2')?`<span class="cmpw"><button type="button" class="tbtn" id="chCmpBtn" aria-expanded="false" aria-controls="chCmpPop">Comparer à…</button><div id="chCmpPop" class="cmppop" hidden></div></span>`:''}
    <button type="button" class="pgo" id="pgBtn">Plein graphique</button>
    <button class="live" id="liveBtn"><span class="pulse"></span>${CH.live?'Revenir aux courbes':'Graphique en temps réel'}</button>
  </div>
  <div id="chartBox"${featOn('chart2')?' tabindex="0" aria-describedby="chKeys"':''}></div>${featOn('chart2')?'<div class="sr" id="chKeys">Flèches gauche et droite : parcourir les cours ; Origine et Fin : début et fin de la période.</div><div class="sr" id="chLive" aria-live="polite"></div>':''}
  <div class="help" id="chartHelp"></div></div>`;
}
function tvSymbol(c){
  const SPEC={'ROP.SW':'SIX:ROG','RO.SW':'SIX:RO'}; if(SPEC[c.id]) return SPEC[c.id];
  const m=c.id.match(/^(.*)\.([A-Z]{1,3})$/);
  if(!m) return c.id.replace(/-/g,'.');
  const EX={PA:'EURONEXT',AS:'EURONEXT',BR:'EURONEXT',LS:'EURONEXT',IR:'EURONEXT',DE:'XETR',F:'FWB',L:'LSE',SW:'SIX',MI:'MIL',MC:'BME',ST:'OMXSTO',CO:'OMXCOP',HE:'OMXHEL',OL:'OSL',VI:'VIE',WA:'GPW',AT:'ATHEX'};
  let b=m[1]; if(['ST','CO','HE'].includes(m[2])) b=b.replace(/-/g,'_'); else b=b.replace(/-/g,'.');
  return EX[m[2]]?`${EX[m[2]]}:${b}`:b;
}
function drawChart(c,first){
  const box=$('#chartBox'); if(!box) return; if(!first)hideTip(); // premier dessin : une bulle ouverte entre-temps reste
  const dark=getComputedStyle(document.documentElement).colorScheme==='dark';
  if(CH.live){
    const sym=tvSymbol(c);
    const url=`https://s.tradingview.com/widgetembed/?symbol=${encodeURIComponent(sym)}&interval=D&theme=${dark?'dark':'light'}&style=1&locale=fr&timezone=Europe%2FParis&withdateranges=1&hide_side_toolbar=0&allow_symbol_change=1&saveimage=0&studies=${encodeURIComponent('["RSI@tv-basicstudies","MACD@tv-basicstudies"]')}`;
    box.innerHTML=`<iframe class="tvframe" src="${url}" referrerpolicy="no-referrer" title="Graphique en temps réel ${esc(c.ticker)}"></iframe>`;
    $('#chartHelp').innerHTML=`Graphique TradingView en direct (symbole <b>${esc(sym)}</b>) : nécessite une connexion internet ; certaines places européennes peuvent être différées de 15 min. Si le symbole n'est pas reconnu, changez-le dans le coin supérieur gauche du graphique. <a href="https://www.tradingview.com/chart/?symbol=${encodeURIComponent(sym)}" target="_blank" rel="noopener">Ouvrir sur TradingView ↗</a>`;
    return;
  }
  let {S,wk,N,i0}=chartView(c.chart,CH.range);const NP=Math.max(1,N-i0),X2=featOn('chart2');
  // Lot 2.5 : cours convertis dans la devise affichée (taux du jour de chaque séance) ; Lot 2.2 : comparaison en base 100
  const fxk=X2&&fxOn()?fxModeOf(c.px_ccy||c.currency,st.ccy):null, need=(fxk||(wk&&CH.cmp.includes('idx')))&&!EXT;
  if(need){extLoad().then(()=>{if($('#chartBox')&&window._dc===c)drawChart(c);});}
  if(fxk&&EXT&&EXT.fx)S=fxConv(S,EXT.fx,fxk);
  const fxOk=!!(fxk&&EXT&&EXT.fx), pc=fxOk?{px_ccy:st.ccy}:c;
  const cmpL=X2?cmpSeries(c,S,wk,i0,N,fxOk?st.ccy:null):[], b100=cmpL.length>0, M100=b100?base100(S.c,i0,N):null;
  const cdl=CH.type==='k'&&hasOHLC(S)&&!b100, sh50=CH.s50&&!b100&&!fxOk, sh200=CH.s200&&!b100&&!fxOk, shbb=CH.bb&&!BEG&&!b100&&!fxOk;
  const l50=wk?'MM 10 sem.':'MM50', l200=wk?'MM 40 sem.':'MM200';
  if($('#lab50'))$('#lab50').textContent=l50; if($('#lab200'))$('#lab200').textContent=l200;
  const W=Math.max(320,box.clientWidth), L=6, R=62, PW=W-L-R;
  const hp=innerWidth<=700?210:Math.max(170,Math.min(360,innerHeight-690)), P={price:[8,hp],vol:[hp+12,38],rsi:[hp+58,54],macd:[hp+120,56]}, PB=BEG?P.rsi[0]+P.rsi[1]:P.macd[0]+P.macd[1], H=PB+22; // Débutant : pas de MACD
  const X=i=>L+(i-i0+.5)*PW/NP;
  const rng=(arrs)=>{let lo=Infinity,hi=-Infinity;arrs.forEach(a=>{for(let i=i0;i<N;i++){const v=a[i];if(!nul(v)){lo=Math.min(lo,v);hi=Math.max(hi,v)}}});if(lo===Infinity)return [0,1];const p=(hi-lo)*.06||1;return [lo-p,hi+p]};
  const pa=b100?[M100,...cmpL.map(x=>x.v)]:[S.c]; if(cdl)pa.push(S.h,S.l); if(sh50)pa.push(S.s50); if(sh200)pa.push(S.s200); if(shbb){pa.push(S.bu,S.bl)}
  const [plo,phi]=rng(pa), Y=(v,[t,h],lo,hi)=>t+h-(v-lo)/((hi-lo)||1)*h, YP=v=>Y(v,P.price,plo,phi);
  const path=(a,pn,lo,hi)=>{let d='',pen=false;for(let i=i0;i<N;i++){const v=a[i];if(nul(v)){pen=false;continue}d+=(pen?'L':'M')+X(i).toFixed(1)+','+Y(v,pn,lo,hi).toFixed(1);pen=true}return d};
  const ticks=(lo,hi,k)=>{const st=Math.pow(10,Math.floor(Math.log10((hi-lo)/k))),m=[1,2,2.5,5,10].find(f=>(hi-lo)/(st*f)<=k)*st;const out=[];for(let v=Math.ceil(lo/m)*m;v<=hi;v+=m)out.push(v);return out};
  const grid='var(--border)';
  let g='';
  // grilles prix
  {const tk=ticks(plo,phi,5),stp=tk.length>1?tk[1]-tk[0]:1,dd=stp>=1?0:stp>=.1?1:2;tk.forEach(v=>{const y=YP(v);g+=`<line x1="${L}" x2="${L+PW}" y1="${y}" y2="${y}" stroke="${grid}"/><text x="${L+PW+6}" y="${y+3.5}">${nfp(dd).format(v)}</text>`})}
  // repères de temps : mois (jusqu'à 2 ans) ou années (5 et 10 ans)
  {const yrs=(S.dt[N-1]-S.dt[i0])>3*366;let lastK=null,lastX=-1e9,need=0;
   for(let i=i0;i<N;i++){const d=dOf(S,i),k=yrs?d.getFullYear():d.getFullYear()*12+d.getMonth();if(k===lastK)continue;const first=lastK===null;lastK=k;
     const x=X(i),lab=yrs?String(d.getFullYear()):MOIS[d.getMonth()]+(d.getMonth()===0?' '+d.getFullYear():'');
     if(first||x-lastX<need)continue;
     g+=`<line x1="${x}" x2="${x}" y1="${P.price[0]}" y2="${PB}" stroke="${grid}" stroke-dasharray="2 3"/><text x="${x+3}" y="${H-6}">${lab}</text>`;lastX=x;need=lab.length*6.5+10}}
  if(shbb){let up='',lo='';for(let i=i0;i<N;i++){if(nul(S.bu[i])||nul(S.bl[i]))continue;up+=(up?'L':'M')+X(i).toFixed(1)+','+YP(S.bu[i]).toFixed(1)}
    for(let i=N-1;i>=i0;i--){if(nul(S.bl[i])||nul(S.bu[i]))continue;lo+='L'+X(i).toFixed(1)+','+YP(S.bl[i]).toFixed(1)}
    if(up)g+=`<path d="${up}${lo}Z" fill="var(--text-3)" opacity=".13"/>`;}
  if(sh200) g+=`<path d="${path(S.s200,P.price,plo,phi)}" fill="none" stroke="#8e4a74" stroke-width="1.5"/>`;
  if(sh50) g+=`<path d="${path(S.s50,P.price,plo,phi)}" fill="none" stroke="#d09a3c" stroke-width="1.5"/>`;
  const up=S.c[N-1]>=S.c[i0];
  if(cdl){
    // bougies : corps entre ouverture et clôture (vert si la clôture est au-dessus), mèche entre plus bas et plus haut
    const bw=Math.max(1,Math.min(12,PW/NP*.68));let wu='',wd='',bu='',bd='';
    for(let i=i0;i<N;i++){const o=S.o[i],cl=S.c[i];if(nul(o)||nul(cl))continue;
      const hh=nul(S.h[i])?Math.max(o,cl):S.h[i],ll=nul(S.l[i])?Math.min(o,cl):S.l[i],x=X(i),yo=YP(o),yc=YP(cl),top=Math.min(yo,yc),ht=Math.max(1,Math.abs(yc-yo));
      const wick=`M${x.toFixed(1)},${YP(hh).toFixed(1)}V${YP(ll).toFixed(1)}`,body=`M${(x-bw/2).toFixed(1)},${top.toFixed(1)}h${bw.toFixed(1)}v${ht.toFixed(1)}h${(-bw).toFixed(1)}Z`;
      if(cl>=o){wu+=wick;bu+=body}else{wd+=wick;bd+=body}}
    g+=`<path d="${wu}" stroke="var(--good)" stroke-width="1" fill="none"/><path d="${wd}" stroke="var(--critical)" stroke-width="1" fill="none"/><path d="${bu}" fill="var(--good)"/><path d="${bd}" fill="var(--critical)"/>`;
  }else if(b100){
    cmpL.forEach(x=>{g+=`<path d="${path(x.v,P.price,plo,phi)}" fill="none" stroke="${x.col}" stroke-width="1.6" stroke-linejoin="round"/>`;});
    g+=`<path d="${path(M100,P.price,plo,phi)}" fill="none" stroke="var(--accent-2)" stroke-width="2" stroke-linejoin="round"/>`;
  }else{
    g+=`<path d="${path(S.c,P.price,plo,phi)}L${X(N-1)},${P.price[0]+P.price[1]}L${X(i0)},${P.price[0]+P.price[1]}Z" fill="var(--accent-2)" opacity=".07"/>`;
    g+=`<path d="${path(S.c,P.price,plo,phi)}" fill="none" stroke="var(--accent-2)" stroke-width="2" stroke-linejoin="round"/>`;
  }
  const lastV=b100?M100[N-1]:S.c[N-1],ly=YP(lastV);
  if(!nul(lastV))g+=`<rect x="${L+PW+2}" y="${ly-9}" width="${R-4}" height="18" rx="4" fill="var(--accent-2)"/><text x="${L+PW+6}" y="${ly+3.5}" style="fill:var(--on-accent);font-weight:600">${b100?fr(lastV,1):plain(pxFmt(lastV,pc)).replace(/ [^ ]+$/,'')}</text>`;
  const firstC=S.c.slice(i0).find(v=>v!=null),chg0=nul(firstC)||nul(S.c[N-1])?null:S.c[N-1]/firstC-1;
  g+=b100?`<text class="plab" x="${L+4}" y="${P.price[0]+11}">Base 100 · <tspan style="fill:var(--accent-2)">${esc(c.ticker)} ${plain(pct(chg0,1,true))}</tspan>${cmpL.map(x=>` · <tspan style="fill:${x.col}">${esc(x.lab)} ${plain(pct(x.chg,1,true))}</tspan>`).join('')}</text>`
    :`<text class="plab" x="${L+4}" y="${P.price[0]+11}">Cours${fxOk?' en '+st.ccy:''} ${chg0>=0?'▲':'▼'} ${plain(pct(chg0,1,true))}</text>`;
  // volumes
  let vmax=0;for(let i=i0;i<N;i++)vmax=Math.max(vmax,S.v[i]||0);
  const vw=Math.max(1,PW/NP-1);
  for(let i=i0;i<N;i++){const h=(S.v[i]||0)/(vmax||1)*P.vol[1];const upd=cdl?S.c[i]>=S.o[i]:i>0&&S.c[i]>=S.c[i-1];g+=`<rect x="${X(i)-vw/2}" y="${P.vol[0]+P.vol[1]-h}" width="${vw}" height="${h}" fill="${upd?'var(--bar-2)':'var(--neutral)'}" opacity=".85"/>`}
  g+=`<text class="plab" x="${L+4}" y="${P.vol[0]+10}">Volumes${wk?' hebdomadaires':''}</text>`;
  // RSI
  [[70,'#e5bcb6'],[30,'#b9cbe2']].forEach(([v,col])=>{const y=Y(v,P.rsi,0,100);g+=`<line x1="${L}" x2="${L+PW}" y1="${y}" y2="${y}" stroke="${col}" stroke-dasharray="4 3"/><text x="${L+PW+6}" y="${y+3.5}">${v}</text>`});
  g+=`<rect x="${L}" y="${Y(70,P.rsi,0,100)}" width="${PW}" height="${Y(30,P.rsi,0,100)-Y(70,P.rsi,0,100)}" fill="var(--text-3)" opacity=".06"/>`;
  g+=`<path d="${path(S.rsi,P.rsi,0,100)}" fill="none" stroke="var(--text)" stroke-width="1.5"/>`;
  g+=`<text class="plab" x="${L+4}" y="${P.rsi[0]+10}">RSI 14${wk?' semaines':''} · ${n(S.rsi[N-1],0)}</text>`;
  // MACD
  if(!BEG){const [mlo,mhi]=rng([S.macd,S.sig]); const mlo2=Math.min(mlo,-Math.abs(mhi)*.1), mhi2=Math.max(mhi,Math.abs(mlo)*.1);
  const y0=Y(0,P.macd,mlo2,mhi2);
  g+=`<line x1="${L}" x2="${L+PW}" y1="${y0}" y2="${y0}" stroke="var(--border-2)"/>`;
  for(let i=i0;i<N;i++){if(nul(S.macd[i])||nul(S.sig[i]))continue;const hv=S.macd[i]-S.sig[i],y=Y(hv,P.macd,mlo2,mhi2);g+=`<rect x="${X(i)-vw/2}" y="${Math.min(y,y0)}" width="${vw}" height="${Math.max(.5,Math.abs(y-y0))}" fill="${hv>=0?'var(--good)':'var(--critical)'}" opacity=".55"/>`}
  g+=`<path d="${path(S.macd,P.macd,mlo2,mhi2)}" fill="none" stroke="var(--accent-2)" stroke-width="1.5"/><path d="${path(S.sig,P.macd,mlo2,mhi2)}" fill="none" stroke="#d09a3c" stroke-width="1.3"/>`;
  g+=`<text class="plab" x="${L+4}" y="${P.macd[0]+10}">MACD (12,26,9)${wk?' semaines':''}</text>`;}
  // survol
  g+=`<line id="chX" x1="0" x2="0" y1="${P.price[0]}" y2="${PB}" stroke="var(--text-2)" stroke-width="1" visibility="hidden"/><circle id="chD" r="4.5" fill="var(--accent-2)" stroke="var(--surface)" stroke-width="2" visibility="hidden"/>`;
  g+=`<rect id="chHit" x="${L}" y="0" width="${PW}" height="${H}" fill="transparent" style="cursor:crosshair"/>`;
  box.innerHTML=`<svg width="${W}" height="${H}" style="display:block" role="img" aria-label="Graphique ${dv(esc(c.ticker))}, ${CHR[CH.range]?CHR[CH.range][2]:'1 an'}">${g}</svg>`;
  const hit=$('#chHit');
  hit.style.touchAction='pan-y';
  // curseur : souris, doigt (appui puis glissement) et clavier (← →, Origine, Fin) ; même contenu partout
  const startV=S.c.slice(i0).find(v=>v!=null);
  const showAt=(bi,cx,cy)=>{
    const x=X(bi),yv=b100?M100[bi]:S.c[bi];$('#chX').setAttribute('x1',x);$('#chX').setAttribute('x2',x);$('#chX').setAttribute('visibility','visible');
    if(!nul(yv)){$('#chD').setAttribute('cx',x);$('#chD').setAttribute('cy',YP(yv));$('#chD').setAttribute('visibility','visible');}else $('#chD').setAttribute('visibility','hidden');
    const d=dOf(S,bi), row=(l,v)=>`<div style="display:flex;justify-content:space-between;gap:16px"><span class="mut">${l}</span><b>${v}</b></div>`;
    const since=nul(S.c[bi])||nul(startV)?null:S.c[bi]/startV-1;
    const px4=cdl?row('Ouverture',pxFmt(S.o[bi],pc))+row('Plus haut',pxFmt(S.h[bi],pc))+row('Plus bas',pxFmt(S.l[bi],pc))+row('Clôture',pxFmt(S.c[bi],pc)):row('Cours',pxFmt(S.c[bi],pc));
    const cm=b100?cmpL.map(x2=>row(esc(x2.lab),nul(x2.v[bi])?'—':plain(pct(x2.v[bi]/100-1,1,true)))).join(''):'';
    const ds=d.toLocaleDateString(LOC,{day:'numeric',month:'long',year:'numeric'});
    showTip({clientX:cx,clientY:cy},`<div class="h">${wk?'Semaine du ':''}${ds}</div>${px4}${row('Depuis le début de la période',nul(since)?'—':plain(pctC(since,1)))}${cm}${sh50?row(l50,pxFmt(S.s50[bi],pc)):''}${sh200?row(l200,pxFmt(S.s200[bi],pc)):''}${shbb?row('Bollinger',pxFmt(S.bl[bi],pc)+' – '+pxFmt(S.bu[bi],pc)):''}${b100?'':row('Volume',nul(S.v[bi])?'—':(S.v[bi]*1000).toLocaleString(LOC))+row('RSI 14',n(S.rsi[bi],0))+(BEG?'':row('MACD − signal',nul(S.macd[bi])||nul(S.sig[bi])?'—':(S.macd[bi]-S.sig[bi]>=0?'<span class="pos">positif</span>':'<span class="neg">négatif</span>')))}`);
    CH.ki=bi;const lv=$('#chLive');if(lv)lv.textContent=`${ds} : ${plain(pxFmt(S.c[bi],pc))}${nul(since)?'':', '+plain(pct(since,1,true))+' depuis le début de la période'}`;};
  const biOf=e=>{const r=hit.getBoundingClientRect(),px=(e.clientX-r.left)*(PW/(r.width||PW))+L;return Math.max(i0,Math.min(N-1,i0+Math.floor((px-L)/(PW/NP))));};
  hit.onpointermove=e=>showAt(biOf(e),e.clientX,e.clientY);
  hit.onpointerdown=e=>showAt(biOf(e),e.clientX,e.clientY);
  hit.onpointerleave=e=>{if(e.pointerType==='touch')return;hideTip();$('#chX').setAttribute('visibility','hidden');$('#chD').setAttribute('visibility','hidden')};
  if(X2){CH.ki=null;box.onkeydown=e=>{const k=e.key;if(!['ArrowLeft','ArrowRight','Home','End'].includes(k))return;e.preventDefault();
      let bi=CH.ki==null?N-1:CH.ki;bi=k==='Home'?i0:k==='End'?N-1:bi+(k==='ArrowLeft'?-1:1)*(e.shiftKey?10:1);bi=Math.max(i0,Math.min(N-1,bi));
      const r=hit.getBoundingClientRect(),sx=r.left+(X(bi)-L)*(r.width/PW),yv=b100?M100[bi]:S.c[bi],sy=r.top+(nul(yv)?P.price[1]/2:YP(yv))*(r.height/H);showAt(bi,sx,sy);};
    box.onblur=()=>{hideTip();$('#chX')&&$('#chX').setAttribute('visibility','hidden');$('#chD')&&$('#chD').setAttribute('visibility','hidden');CH.ki=null;};}
  $('#chartHelp').innerHTML=`${fxOk?` <b>Cours en ${st.ccy}, effet de change inclus</b> : chaque séance convertie au taux EUR/USD du jour ; moyennes mobiles et Bollinger masquées dans ce mode.`:fxk&&EXT?' Taux de change historiques indisponibles : cours en devise de cotation.':''}${b100?' <b>Base 100</b> : chaque courbe vaut 100 au premier jour de la période ; l\'écart entre les courbes est la différence de performance (hors dividendes).':''}`;
}
// Lot 2.2 : séries comparées (indice de la société, puis une société au choix), en base 100 sur la période affichée,
// alignées date par date sur la société ; converties dans la devise affichée si l'option est active
const CMP_COL=['#d09a3c','#8e4a74'];
function cmpSeries(c,S,wk,i0,N,ccy){
  const out=[];CH.cmp.slice(0,2).forEach((k,j)=>{let ch=null,lab='',cur='';
    if(k==='idx'){lab=benchName(c.index);cur=IDX_CCY[c.index]||'';const m=(DATA.markets||{})[c.index];ch=wk?EXT&&EXT.idx_w&&EXT.idx_w[c.index]:m&&m.chart;}
    else{const o=BYID[k];if(!o||o.id===c.id)return;lab=o.ticker;cur=o.px_ccy||o.currency||'';ch=o.chart?(wk?o.chart.w:o.chart):null;}
    if(!ch||!ch.c||!ch.c.length)return;
    const mode=ccy?fxModeOf(cur,ccy):null, fx=EXT&&EXT.fx;
    const raw=new Array(N).fill(null);for(let i=i0;i<N;i++){const n=dayN(S,i),v=valAt(ch,ch.c,n);if(v==null)continue;const r=mode?fxRate(fx,mode,n):1;raw[i]=r==null?null:v*r;}
    const v=base100(raw,i0,N),last=[...v].reverse().find(x=>x!=null);
    out.push({lab,col:CMP_COL[j],v,chg:last==null?null:last/100-1});});
  return out;}
function cmpPop(c){
  const pop=$('#chCmpPop');if(!pop)return;const has=k=>CH.cmp.includes(k),ix=benchName(c.index);
  pop.innerHTML=`<div class="cmpp-h">Comparer en base 100</div>
    <button type="button" class="tbtn ${has('idx')?'on':''}" data-cmpk="idx" aria-pressed="${has('idx')}">${esc(ix)} (indice)</button>
    ${CH.cmp.filter(k=>k!=='idx').map(k=>BYID[k]?`<button type="button" class="tbtn on" data-cmpk="${esc(k)}" aria-pressed="true">${esc(BYID[k].ticker)} ✕</button>`:'').join('')}
    <input type="search" id="chCmpQ" placeholder="Une société : ticker ou nom" aria-label="Comparer à une société" autocomplete="off"><div id="chCmpR" role="listbox" aria-label="Sociétés"></div>
    ${CH.cmp.length?'<button type="button" class="tbtn" data-cmpk="__clear">Retirer les comparaisons</button>':''}`;
  const go=()=>{cmpPop(c);if(!CH.live)drawChart(c);};
  const late=()=>{const v=($('#chCmpQ')||{}).value;go();const n=$('#chCmpQ');if(n&&v){n.value=v;n.oninput();n.focus();}}; // données arrivées pendant la frappe : la recherche reste
  const toggle=k=>{if(k==='__clear')CH.cmp=[];else if(has(k))CH.cmp=CH.cmp.filter(x=>x!==k);else{CH.cmp=[...CH.cmp.filter(x=>x==='idx'||k==='idx'),k].slice(-2);
      if(k!=='idx'&&BYID[k]&&DATA.split&&!BYID[k]._full)ensureDetail(BYID[k]).then(late,late);}
    if(k==='idx'&&!EXT)extLoad().then(late);go();const q=$('#chCmpQ');if(q)q.focus();};
  pop.querySelectorAll('[data-cmpk]').forEach(b=>b.onclick=()=>toggle(b.dataset.cmpk));
  const q=$('#chCmpQ'),res=$('#chCmpR');
  q.oninput=()=>{const L=q.value.trim()?ckFind(q.value,{co:SALL.filter(o=>o.id!==c.id),pages:[],acts:[],rank:rankQ}).filter(r=>r.t==='co').slice(0,6):[];
    res.innerHTML=L.map(r=>`<button type="button" role="option" class="cmpr" data-cmpk="${esc(r.id)}"><b>${esc(BYID[r.id].ticker)}</b> <span class="mut notr">${esc(BYID[r.id].name)}</span></button>`).join('');
    res.querySelectorAll('[data-cmpk]').forEach(b=>b.onclick=()=>toggle(b.dataset.cmpk));};
  q.onkeydown=e=>{if(e.key==='Enter'){const b=res.querySelector('[data-cmpk]');if(b){e.preventDefault();b.click();}}};
}
function wireChart(c){
  const cb=$('#chCmpBtn');if(cb){const pop=$('#chCmpPop');
    cb.onclick=()=>{const open=pop.hidden;pop.hidden=!open;cb.setAttribute('aria-expanded',open);if(open){cmpPop(c);$('#chCmpQ').focus();}};
    pop.onkeydown=e=>{if(e.key==='Escape'){e.stopPropagation();pop.hidden=true;cb.setAttribute('aria-expanded','false');cb.focus();}};}
  const r=$('#chRange'); if(!r) return;
  const back=()=>{if(CH.live){CH.live=false;$('#liveBtn').lastChild.textContent='Graphique en temps réel'}};
  r.onclick=e=>{const b=e.target.closest('button');if(!b)return;CH.range=b.dataset.v;r.querySelectorAll('button').forEach(x=>x.classList.toggle('on',x===b));back();drawChart(c)};
  const t=$('#chType'); if(t) t.onclick=e=>{const b=e.target.closest('button');if(!b)return;CH.type=b.dataset.t;t.querySelectorAll('button').forEach(x=>x.classList.toggle('on',x===b));back();drawChart(c)};
  document.querySelectorAll('.tg[data-k]').forEach(t=>t.onclick=()=>{CH[t.dataset.k]=!CH[t.dataset.k];t.classList.toggle('off',!CH[t.dataset.k]);if(!CH.live)drawChart(c)});
  $('#liveBtn').onclick=()=>{CH.live=!CH.live;$('#liveBtn').lastChild.textContent=CH.live?'Revenir aux courbes':'Graphique en temps réel';drawChart(c)};
  $('#pgBtn').onclick=()=>pgOpen(c);
  // boutons branchés tout de suite (un clic immédiat n'est pas perdu) ; le dessin attend que la fiche ait sa taille
  requestAnimationFrame(()=>{if($('#chRange')===r)drawChart(c,true);});
}
function openZoom(el){ZOOM_OPENER=el; // agrandit un graphique de la fiche ; les réglages et infobulles restent actifs
  const z=$('#zoom'),t=el.dataset.ztitle?`<div class="ct" style="margin-bottom:8px">${el.dataset.ztitle}</div>`:'';
  hideTip();z.innerHTML=`<div class="zbox"><button class="zclose" title="Fermer (Échap)" aria-label="Fermer le graphique agrandi">✕</button>${el.classList.contains('chartc')?el.outerHTML:`<div class="chartc">${t}${el.innerHTML}</div>`}</div>`;
  z.classList.add('open');svgTxt();z.querySelector('.zclose').focus();
}
function closeZoom(){const z=$('#zoom'),was=z.classList.contains('open');z.classList.remove('open');z.innerHTML='';hideTip();
  if(was&&ZOOM_OPENER&&ZOOM_OPENER.isConnected){const o=ZOOM_OPENER;o.tabIndex=o.tabIndex<0?-1:o.tabIndex;o.focus({preventScroll:true});}ZOOM_OPENER=null;}
let ZOOM_OPENER=null;
/*FOCUS>*/
// U3 : à la fermeture d'une fiche, le focus revient sur ce qui l'a ouverte (ou sur la ligne de la même société si la liste a été redessinée)
let OPENER = null;
function focusBack(o){
  if(!o) return;
  let el = o.el && o.el.isConnected ? o.el : null;
  if(!el && o.id){ const q = String(o.id).replace(/["\\]/g,'\\$&'); el = document.querySelector(`tr[data-id="${q}"]`) || document.querySelector(`[data-open="${q}"]`); }
  if(el && el.focus) el.focus();
}
// Fenêtre ouverte (connexion, graphique agrandi, fiche, paramètres) : Tab et Maj+Tab restent à l'intérieur
const MODALS = ['#cmdk.open','#colDlg.open','#noteDlg.open','#acctDlg.open','#pg.open','#zoom.open','#drawer.open','#setp.open'];
const openModal = () => { for(const q of MODALS){ const m=document.querySelector(q); if(m) return m; } return null; };
const FOCUSABLE = 'a[href],area[href],button:not([disabled]),input:not([disabled]):not([type=hidden]),select:not([disabled]),textarea:not([disabled]),iframe,[tabindex]:not([tabindex="-1"])';
function trapTab(e){
  if(e.key!=='Tab') return; const m=openModal(); if(!m) return;
  const f=[...m.querySelectorAll(FOCUSABLE)].filter(x=>x.getClientRects().length&&getComputedStyle(x).visibility!=='hidden');
  if(!f.length){ e.preventDefault(); return; }
  const a=document.activeElement, i=f.indexOf(a);
  if(!m.contains(a)){ e.preventDefault(); (e.shiftKey?f[f.length-1]:f[0]).focus(); }
  else if(e.shiftKey&&i<=0){ e.preventDefault(); f[f.length-1].focus(); }
  else if(!e.shiftKey&&i===f.length-1){ e.preventDefault(); f[0].focus(); }
}
// Tout ce qui ouvre une fiche est atteignable au clavier : lignes de la liste (tabindex posé au rendu) et éléments [data-open]
function kbdify(root){
  const one=x=>{ if(x.tagName!=='BUTTON'&&!x.hasAttribute('href')&&!x.hasAttribute('tabindex')){ x.tabIndex=0; x.setAttribute('role','link'); } };
  if(root.matches&&root.matches('[data-open]')) one(root);
  if(root.querySelectorAll) root.querySelectorAll('[data-open]').forEach(one);
}
function kbdOpen(e){
  if(e.key!=='Enter'&&e.key!==' ') return; const t=e.target; if(!t||!t.matches) return;
  if(t.matches('tr[data-id]') || (t.matches('[data-open]') && t.tagName!=='BUTTON' && !(e.key==='Enter'&&t.hasAttribute('href')))){ e.preventDefault(); t.click(); }
}
/*<FOCUS*/
function closeDetail(){const was=$('#drawer').classList.contains('open');closeZoom();pgClose();document.body.classList.remove('dopen','sidepeek');$('#drawer').classList.remove('open');$('#ov').classList.remove('open');hideTip();writeHash();
  if(was){const o=OPENER;OPENER=null;focusBack(o);}}

