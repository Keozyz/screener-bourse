/* ============ indicateurs techniques ============ */
/*TA>*/
// Calculs purs, faits dans la page à partir des seules bougies du site (o, h, l, c, v) : aucun service extérieur.
// Une valeur sans assez d'historique vaut null. Mêmes définitions que la collecte (update_data.py) pour RSI, ADX, MACD, MFI…
const taN=x=>x==null||Number.isNaN(x);
const taMap=(a,f)=>a.map((x,i)=>{const r=f(x,i);return taN(r)||!isFinite(r)?null:r;});
function taRoll(a,n,f){return a.map((_,i)=>{if(i<n-1)return null;const w=a.slice(i-n+1,i+1);return w.some(taN)?null:f(w,i);});}
function taSma(a,n){let s=0,bad=0;return a.map((x,i)=>{if(taN(x))bad++;else s+=x;if(i>=n){const y=a[i-n];if(taN(y))bad--;else s-=y;}return i<n-1||bad?null:s/n;});}
// Moyenne exponentielle partant de la première valeur ; les n − 1 premières, encore peu fiables, sont masquées
function taExp(a,k,mask){let e=null,m=0;return a.map(x=>{if(taN(x))return null;e=e===null?x:e+k*(x-e);return ++m<=mask?null:e;});}
const taEma=(a,n)=>taExp(a,2/(n+1),n-1), taRma=(a,n)=>taExp(a,1/n,n-1);
const taEma0=(a,n)=>taExp(a,2/(n+1),0);
const taWma=(a,n)=>taRoll(a,n,w=>w.reduce((s,x,j)=>s+x*(j+1),0)/(n*(n+1)/2));
const taSd=(a,n)=>taRoll(a,n,w=>{const m=w.reduce((s,x)=>s+x,0)/n;return Math.sqrt(w.reduce((s,x)=>s+(x-m)**2,0)/(n-1));});
const taHi=(a,n)=>taRoll(a,n,w=>Math.max(...w)), taLo=(a,n)=>taRoll(a,n,w=>Math.min(...w));
const taSum=(a,n)=>taSma(a,n).map(x=>x===null?null:x*n);
const taOp=(a,b,f)=>taMap(a,(x,i)=>taN(x)||taN(b[i])?null:f(x,b[i]));
const taDiff=(a,n=1)=>taMap(a,(x,i)=>i<n||taN(x)||taN(a[i-n])?null:x-a[i-n]);
const taTP=S=>S.c.map((x,i)=>(S.h[i]+S.l[i]+x)/3);
const taTR=S=>S.c.map((_,i)=>i?Math.max(S.h[i]-S.l[i],Math.abs(S.h[i]-S.c[i-1]),Math.abs(S.l[i]-S.c[i-1])):S.h[i]-S.l[i]);
const taATR=(S,n)=>taRma(taTR(S),n);
function taRSI(a,n){const d=taDiff(a),u=taRma(d.map(x=>x===null?null:Math.max(x,0)),n),w=taRma(d.map(x=>x===null?null:Math.max(-x,0)),n);
  return taOp(u,w,(x,y)=>y===0?(x===0?50:100):100-100/(1+x/y));}
function taStochRaw(c,h,l,n){const H=taHi(h,n),L=taLo(l,n);return c.map((x,i)=>taN(x)||H[i]===null||L[i]===null?null:H[i]===L[i]?50:100*(x-L[i])/(H[i]-L[i]));}
function taMACD(a,f,s,g){const m=taOp(taEma0(a,f),taEma0(a,s),(x,y)=>x-y),sg=taExp(m,2/(g+1),0),cut=(v,k)=>v.map((x,i)=>i<k?null:x);
  return {m:cut(m,s-1),s:cut(sg,s+g-2),h:cut(taOp(m,sg,(x,y)=>x-y),s+g-2)};}
function taADX(S,n){const pd=[],md=[];S.c.forEach((_,i)=>{const u=i?S.h[i]-S.h[i-1]:0,d=i?S.l[i-1]-S.l[i]:0;pd.push(u>d&&u>0?u:0);md.push(d>u&&d>0?d:0);});
  const R=a=>taExp(a,1/n,0),atr=R(taTR(S)),p=taOp(R(pd),atr,(x,y)=>y?100*x/y:0),m=taOp(R(md),atr,(x,y)=>y?100*x/y:0),dx=taOp(p,m,(x,y)=>x+y?100*Math.abs(x-y)/(x+y):null),cut=(v,k)=>v.map((x,i)=>i<k?null:x);
  return {a:cut(R(dx),2*n-1),p:cut(p,n),m:cut(m,n)};}
function taMFI(S,n){const t=taTP(S),up=t.map((x,i)=>i&&x>t[i-1]?x*S.v[i]:0),dn=t.map((x,i)=>i&&x<t[i-1]?x*S.v[i]:0);return taOp(taSum(up,n),taSum(dn,n),(u,d)=>d<=1e-9?(u<=1e-9?50:100):100-100/(1+u/d)).map((x,i)=>i<n?null:x);}
const taOBV=S=>{let s=0;return S.c.map((x,i)=>i?s+=Math.sign(x-S.c[i-1])*S.v[i]:0);};
const taMFV=S=>S.c.map((x,i)=>S.h[i]===S.l[i]?0:((x-S.l[i])-(S.h[i]-x))/(S.h[i]-S.l[i])*S.v[i]);
const taCum=a=>{let s=0;return a.map(x=>s+=x);};
function taSAR(S,st,mx){const n=S.c.length,out=new Array(n).fill(null);if(n<3)return out;let up=S.c[1]>=S.c[0],af=st,ep=up?S.h[0]:S.l[0],s=up?S.l[0]:S.h[0];
  for(let i=1;i<n;i++){s+=af*(ep-s);const a=i-1,b=Math.max(0,i-2);
    if(up){s=Math.min(s,S.l[a],S.l[b]);if(S.l[i]<s){up=false;s=ep;ep=S.l[i];af=st;}else if(S.h[i]>ep){ep=S.h[i];af=Math.min(mx,af+st);}}
    else{s=Math.max(s,S.h[a],S.h[b]);if(S.h[i]>s){up=true;s=ep;ep=S.h[i];af=st;}else if(S.l[i]<ep){ep=S.l[i];af=Math.min(mx,af+st);}}
    out[i]=s;}
  return out;}
function taSuper(S,n,k){const a=taATR(S,n),up=[],dn=[];let U=null,L=null,t=1;S.c.forEach((x,i)=>{if(a[i]===null){up.push(null);dn.push(null);return;}
    const m=(S.h[i]+S.l[i])/2,u=m+k*a[i],l=m-k*a[i],pc=S.c[i-1];U=U===null||u<U||pc>U?u:U;L=L===null||l>L||pc<L?l:L;if(x>U)t=1;else if(x<L)t=-1;
    if(t>0&&x<L||t<0&&x>U)t=-t;up.push(t>0?L:null);dn.push(t<0?U:null);});return {up,dn};}
const taHull=(a,n)=>taWma(taOp(taWma(a,Math.max(1,Math.round(n/2))),taWma(a,n),(x,y)=>2*x-y),Math.max(1,Math.round(Math.sqrt(n))));
function taKama(a,n){let k=null;return a.map((x,i)=>{if(i<n)return null;let v=0;for(let j=i-n+1;j<=i;j++)v+=Math.abs(a[j]-a[j-1]);const er=v?Math.abs(x-a[i-n])/v:0,sc=(er*(2/3-2/31)+2/31)**2;k=k===null?a[i-1]+sc*(x-a[i-1]):k+sc*(x-k);return k;});}
// Régression linéaire sur [i0, i1] : droite et écart type des écarts
function taReg(a,i0,i1){const n=i1-i0+1;if(n<3)return null;let sx=0,sy=0,sxy=0,sxx=0;for(let i=0;i<n;i++){const y=a[i0+i];sx+=i;sy+=y;sxy+=i*y;sxx+=i*i;}
  const b=(n*sxy-sx*sy)/(n*sxx-sx*sx),m=(sy-b*sx)/n;let e=0;for(let i=0;i<n;i++)e+=(a[i0+i]-m-b*i)**2;return {m,b,sd:Math.sqrt(e/n)};}
// Profil de volume : volume échangé par tranche de prix sur [i0, i1], réparti entre plus bas et plus haut de chaque bougie
function taProfile(S,i0,i1,nb){let lo=Infinity,hi=-Infinity;for(let i=i0;i<=i1;i++){lo=Math.min(lo,S.l[i]);hi=Math.max(hi,S.h[i]);}if(!(hi>lo))return null;
  const st=(hi-lo)/nb,b=new Array(nb).fill(0);for(let i=i0;i<=i1;i++){const a=Math.min(nb-1,Math.floor((S.l[i]-lo)/st)),z=Math.min(nb-1,Math.floor((S.h[i]-lo)/st));for(let k=a;k<=z;k++)b[k]+=S.v[i]/(z-a+1);}
  return {lo,st,b,mx:Math.max(...b)};}
// Points pivots classiques du mois précédant la dernière bougie. mo[i] : numéro de mois de chaque bougie
function taPivots(S,mo){const n=S.c.length,m=mo[n-1];let e=n-1;while(e>=0&&mo[e]===m)e--;if(e<0)return null;let s=e;while(s>0&&mo[s-1]===mo[e])s--;if(s===0)return null; // mois précédent entier seulement
  const H=Math.max(...S.h.slice(s,e+1)),L=Math.min(...S.l.slice(s,e+1)),P=(H+L+S.c[e])/3;return {P,R1:2*P-L,S1:2*P-H,R2:P+H-L,S2:P-(H-L),R3:H+2*(P-L),S3:L-2*(H-P)};}
function taAroon(S,n){const f=(a,cmp)=>a.map((_,i)=>{if(i<n)return null;let k=i-n;for(let j=i-n+1;j<=i;j++)if(cmp(a[j],a[k]))k=j;return 100*(n-(i-k))/n;});return {u:f(S.h,(x,y)=>x>=y),d:f(S.l,(x,y)=>x<=y)};}
function taUO(S,a,b,d){const bp=[],tr=[];S.c.forEach((x,i)=>{if(!i){bp.push(null);tr.push(null);return;}const lo=Math.min(S.l[i],S.c[i-1]),hi=Math.max(S.h[i],S.c[i-1]);bp.push(x-lo);tr.push(hi-lo);});
  const r=n=>taOp(taSum(bp,n),taSum(tr,n),(x,y)=>y?x/y:null),A=r(a),B=r(b),C=r(d);return A.map((x,i)=>x===null||B[i]===null||C[i]===null?null:100*(4*x+2*B[i]+C[i])/7);}
function taTrix(a,n){const e=taEma0(taEma0(taEma0(a,n),n),n);return e.map((x,i)=>i<3*n?null:100*(x/e[i-1]-1));}
function taCCI(S,n){const t=taTP(S),m=taSma(t,n);return t.map((x,i)=>{if(m[i]===null)return null;let d=0;for(let j=i-n+1;j<=i;j++)d+=Math.abs(t[j]-m[i]);d/=n;return d?(x-m[i])/(.015*d):0;});}
function taVortex(S,n){const p=[],m=[],t=taTR(S);S.c.forEach((_,i)=>{p.push(i?Math.abs(S.h[i]-S.l[i-1]):null);m.push(i?Math.abs(S.l[i]-S.h[i-1]):null);});t[0]=null;const T=taSum(t,n),r=a=>taOp(taSum(a,n),T,(x,y)=>y?x/y:null);return {p:r(p),m:r(m)};}
function taChop(S,n){const t=taSum(taTR(S),n),H=taHi(S.h,n),L=taLo(S.l,n);return t.map((x,i)=>x===null||H[i]===L[i]?null:100*Math.log10(x/(H[i]-L[i]))/Math.log10(n));}
const taVol=(a,n,y)=>{const r=taMap(a,(x,i)=>i&&a[i-1]>0&&x>0?Math.log(x/a[i-1]):null);return taSd(r,n).map(x=>x===null?null:100*x*Math.sqrt(y));};
/*<TA*/

/*TAI>*/
// Couleurs lisibles sur fond clair et sur fond sombre
const TC={b:'#5b8fd6',a:'#d09a3c',p:'#b0689a',t:'#2fa39a',g:'#2fa866',r:'#e05555',v:'#8f7ae5',o:'#e07b39',x:'#8a94a6'};
// n : nom ; g : famille ; p : réglages [nom, valeur, minimum, maximum] ; o : tracé sur le cours ; w : dépend de la période affichée ; vol : exige des volumes
// f(S, réglages, première bougie visible, dernière) -> tracés : {v, c, t} ligne ; k:'h' barres ; k:'d' points ; k:'f' zone entre a et b ; k:'l' niveau ; k:'vp' profil
// lim : bornes fixes de l'échelle ; ref : repères horizontaux
const TAG=[['m','Moyennes mobiles'],['c','Canaux et enveloppes'],['s','Tendance et niveaux'],['q','Oscillateurs'],['f','Force de la tendance'],['w','Volumes'],['y','Volatilité et risque']];
const N1=d=>[['Période',d,2,400]];
const maDef=(n,d,c,f)=>({n,g:'m',o:1,p:N1(d),f:(S,p)=>[{v:f(S,p[0]),c}]});
const TAI={
  sma1:maDef('Moyenne simple (1)',20,TC.t,(S,n)=>taSma(S.c,n)),sma2:maDef('Moyenne simple (2)',50,TC.a,(S,n)=>taSma(S.c,n)),sma3:maDef('Moyenne simple (3)',200,TC.p,(S,n)=>taSma(S.c,n)),
  ema1:maDef('Moyenne exponentielle (1)',9,TC.g,(S,n)=>taEma(S.c,n)),ema2:maDef('Moyenne exponentielle (2)',21,TC.o,(S,n)=>taEma(S.c,n)),ema3:maDef('Moyenne exponentielle (3)',50,TC.v,(S,n)=>taEma(S.c,n)),
  wma:maDef('Moyenne pondérée',20,TC.r,(S,n)=>taWma(S.c,n)),hull:maDef('Moyenne de Hull',20,TC.b,(S,n)=>taHull(S.c,n)),
  dema:maDef('Double exponentielle (DEMA)',20,TC.x,(S,n)=>{const e=taEma0(S.c,n),f=taEma0(e,n);return e.map((x,i)=>i<2*n-2?null:2*x-f[i]);}),
  tema:maDef('Triple exponentielle (TEMA)',20,TC.g,(S,n)=>{const e=taEma0(S.c,n),f=taEma0(e,n),h=taEma0(f,n);return e.map((x,i)=>i<3*n-3?null:3*x-3*f[i]+h[i]);}),
  kama:maDef('Adaptative de Kaufman',10,TC.o,(S,n)=>taKama(S.c,n)),
  vwma:{...maDef('Pondérée par les volumes',20,TC.v,(S,n)=>taOp(taSum(S.c.map((x,i)=>x*S.v[i]),n),taSum(S.v,n),(x,y)=>y>0?x/y:null)),vol:1},
  vwap:{n:'VWAP depuis le début de la période',g:'m',o:1,w:1,vol:1,f:(S,p,i0,i1)=>{const t=taTP(S);let a=0,b=0;return [{v:S.c.map((_,i)=>{if(i<i0||i>i1)return null;a+=t[i]*S.v[i];b+=S.v[i];return b>0?a/b:null;}),c:TC.b,dash:1}];}},
  bb:{n:'Bandes de Bollinger',g:'c',o:1,p:[['Période',20,2,200],['Écarts types',2,.5,5]],f:(S,p)=>{const m=taSma(S.c,p[0]),s=taSd(S.c,p[0]),u=taOp(m,s,(x,y)=>x+p[1]*y),l=taOp(m,s,(x,y)=>x-p[1]*y);return [{k:'f',a:u,b:l,c:TC.x},{v:u,c:TC.x},{v:m,c:TC.x,dash:1},{v:l,c:TC.x}];}},
  kelt:{n:'Canal de Keltner',g:'c',o:1,p:[['Période',20,2,200],['ATR',2,.5,6]],f:(S,p)=>{const m=taEma(S.c,p[0]),a=taATR(S,p[0]),u=taOp(m,a,(x,y)=>x+p[1]*y),l=taOp(m,a,(x,y)=>x-p[1]*y);return [{k:'f',a:u,b:l,c:TC.t},{v:u,c:TC.t},{v:m,c:TC.t,dash:1},{v:l,c:TC.t}];}},
  donch:{n:'Canal de Donchian',g:'c',o:1,p:N1(20),f:(S,p)=>{const u=taHi(S.h,p[0]),l=taLo(S.l,p[0]);return [{k:'f',a:u,b:l,c:TC.b},{v:u,c:TC.b},{v:l,c:TC.b}];}},
  env:{n:'Enveloppes',g:'c',o:1,p:[['Période',20,2,200],['%',5,.5,30]],f:(S,p)=>{const m=taSma(S.c,p[0]);return [{v:taMap(m,x=>x===null?null:x*(1+p[1]/100)),c:TC.o},{v:taMap(m,x=>x===null?null:x*(1-p[1]/100)),c:TC.o}];}},
  reg:{n:'Canal de régression (période affichée)',g:'c',o:1,w:1,f:(S,p,i0,i1)=>{const r=taReg(S.c,i0,i1);if(!r)return [];const L=k=>S.c.map((_,i)=>i<i0||i>i1?null:r.m+r.b*(i-i0)+k*r.sd);return [{v:L(2),c:TC.v},{v:L(0),c:TC.v,dash:1},{v:L(-2),c:TC.v}];}},
  ichi:{n:'Nuage Ichimoku',g:'s',o:1,p:[['Tenkan',9,2,100],['Kijun',26,2,200],['Senkou',52,2,400]],f:(S,p)=>{const md=n=>taOp(taHi(S.h,n),taLo(S.l,n),(x,y)=>(x+y)/2),t=md(p[0]),k=md(p[1]),b=md(p[2]),sh=a=>a.map((_,i)=>i<p[1]?null:a[i-p[1]]),A=sh(taOp(t,k,(x,y)=>(x+y)/2)),B=sh(b);
    return [{k:'f',a:A,b:B,c:TC.g,c2:TC.r},{v:A,c:TC.g,t:'A'},{v:B,c:TC.r,t:'B'},{v:t,c:TC.b,t:'T'},{v:k,c:TC.o,t:'K'}];}},
  sar:{n:'SAR parabolique',g:'s',o:1,p:[['Pas',.02,.005,.2],['Maximum',.2,.05,1]],f:(S,p)=>[{k:'d',v:taSAR(S,p[0],p[1]),c:TC.b}]},
  sup:{n:'Supertrend',g:'s',o:1,p:[['Période',10,2,100],['ATR',3,.5,10]],f:(S,p)=>{const r=taSuper(S,p[0],p[1]);return [{v:r.up,c:TC.g},{v:r.dn,c:TC.r}];}},
  piv:{n:'Points pivots (mois précédent)',g:'s',o:1,w:1,f:S=>{const r=S.mo&&taPivots(S,S.mo);return r?['R3','R2','R1','P','S1','S2','S3'].map(k=>({k:'l',y:r[k],t:k,c:k==='P'?TC.x:k[0]==='R'?TC.r:TC.g})):[];}},
  fib:{n:'Retracements de Fibonacci (période affichée)',g:'s',o:1,w:1,f:(S,p,i0,i1)=>{let a=i0,b=i0;for(let i=i0;i<=i1;i++){if(S.h[i]>S.h[a])a=i;if(S.l[i]<S.l[b])b=i;}const H=S.h[a],L=S.l[b],up=b<a;return H>L?[0,.236,.382,.5,.618,.786,1].map(k=>({k:'l',y:up?H-k*(H-L):L+k*(H-L),t:String(+(k*100).toFixed(1)),c:TC.a})):[];}},
  hl52:{n:'Plus haut et plus bas sur 52 semaines',g:'s',o:1,f:S=>{const n=S.py;return [{v:taHi(S.h,n),c:TC.g,dash:1},{v:taLo(S.l,n),c:TC.r,dash:1}];}},
  vp:{n:'Profil de volume (période affichée)',g:'s',o:1,w:1,vol:1,p:[['Tranches',40,10,100]],f:(S,p,i0,i1)=>{const r=taProfile(S,i0,i1,Math.round(p[0]));return r?[{k:'vp',r,c:TC.b}]:[];}},
  rsi:{n:'RSI',g:'q',p:N1(14),lim:[0,100],ref:[30,70],f:(S,p)=>[{v:taRSI(S.c,p[0]),c:TC.b}]},
  macd:{n:'MACD',g:'q',p:[['Rapide',12,2,100],['Lente',26,3,200],['Signal',9,2,100]],ref:[0],f:(S,p)=>{const r=taMACD(S.c,p[0],p[1],p[2]);return [{k:'h',v:r.h},{v:r.m,c:TC.b},{v:r.s,c:TC.a}];}},
  sto:{n:'Stochastique',g:'q',p:[['%K',14,2,100],['Lissage',3,1,50],['%D',3,1,50]],lim:[0,100],ref:[20,80],f:(S,p)=>{const k=taSma(taStochRaw(S.c,S.h,S.l,p[0]),p[1]);return [{v:k,c:TC.b,t:'K'},{v:taSma(k,p[2]),c:TC.a,t:'D'}];}},
  srsi:{n:'RSI stochastique',g:'q',p:[['RSI',14,2,100],['Période',14,2,100],['Lissage',3,1,50]],lim:[0,100],ref:[20,80],f:(S,p)=>{const r=taRSI(S.c,p[0]),k=taSma(taStochRaw(r,r,r,p[1]),p[2]);return [{v:k,c:TC.b,t:'K'},{v:taSma(k,p[2]),c:TC.a,t:'D'}];}},
  willr:{n:'Williams %R',g:'q',p:N1(14),lim:[-100,0],ref:[-80,-20],f:(S,p)=>[{v:taMap(taStochRaw(S.c,S.h,S.l,p[0]),x=>x===null?null:x-100),c:TC.p}]},
  cci:{n:'CCI',g:'q',p:N1(20),ref:[-100,100],f:(S,p)=>[{v:taCCI(S,p[0]),c:TC.t}]},
  roc:{n:'Taux de variation (ROC)',g:'q',p:N1(12),ref:[0],u:'%',f:(S,p)=>[{v:taMap(S.c,(x,i)=>i<p[0]?null:100*(x/S.c[i-p[0]]-1)),c:TC.b}]},
  mom:{n:'Momentum',g:'q',p:N1(10),ref:[0],f:(S,p)=>[{v:taDiff(S.c,p[0]),c:TC.v}]},
  ppo:{n:'PPO',g:'q',p:[['Rapide',12,2,100],['Lente',26,3,200],['Signal',9,2,100]],ref:[0],u:'%',f:(S,p)=>{const e=taEma0(S.c,p[1]),r=taMACD(S.c,p[0],p[1],1).m,m=taMap(r,(x,i)=>x===null?null:100*x/e[i]),s=taEma(m,p[2]);return [{k:'h',v:taOp(m,s,(x,y)=>x-y)},{v:m,c:TC.b},{v:s,c:TC.a}];}},
  trix:{n:'TRIX',g:'q',p:[['Période',15,2,100],['Signal',9,2,50]],ref:[0],u:'%',f:(S,p)=>{const t=taTrix(S.c,p[0]);return [{v:t,c:TC.b},{v:taEma(t,p[1]),c:TC.a}];}},
  ao:{n:'Awesome Oscillator',g:'q',p:[['Rapide',5,2,50],['Lente',34,3,200]],ref:[0],f:(S,p)=>{const m=S.h.map((x,i)=>(x+S.l[i])/2);return [{k:'h',v:taOp(taSma(m,p[0]),taSma(m,p[1]),(x,y)=>x-y)}];}},
  uo:{n:'Ultimate Oscillator',g:'q',p:[['Court',7,2,50],['Moyen',14,2,100],['Long',28,2,200]],lim:[0,100],ref:[30,70],f:(S,p)=>[{v:taUO(S,...p),c:TC.o}]},
  dpo:{n:'Oscillateur sans tendance (DPO)',g:'q',p:N1(20),ref:[0],f:(S,p)=>{const m=taSma(S.c,p[0]),k=Math.floor(p[0]/2)+1;return [{v:S.c.map((_,i)=>i<k||m[i]===null?null:S.c[i-k]-m[i]),c:TC.t}];}},
  adx:{n:'ADX et ±DI',g:'f',p:N1(14),ref:[25],f:(S,p)=>{const r=taADX(S,p[0]);return [{v:r.a,c:TC.a,t:'ADX'},{v:r.p,c:TC.g,t:'+DI'},{v:r.m,c:TC.r,t:'-DI'}];}},
  aroon:{n:'Aroon',g:'f',p:N1(25),lim:[0,100],ref:[50],f:(S,p)=>{const r=taAroon(S,p[0]);return [{v:r.u,c:TC.g},{v:r.d,c:TC.r}];}},
  vtx:{n:'Vortex',g:'f',p:N1(14),ref:[1],f:(S,p)=>{const r=taVortex(S,p[0]);return [{v:r.p,c:TC.g},{v:r.m,c:TC.r}];}},
  chop:{n:'Choppiness',g:'f',p:N1(14),lim:[0,100],ref:[38.2,61.8],f:(S,p)=>[{v:taChop(S,p[0]),c:TC.v}]},
  elder:{n:'Elder Ray (hausse et baisse)',g:'f',p:N1(13),ref:[0],f:(S,p)=>{const e=taEma(S.c,p[0]);return [{v:taOp(S.h,e,(x,y)=>x-y),c:TC.g},{v:taOp(S.l,e,(x,y)=>x-y),c:TC.r}];}},
  rs:{n:"Force relative face à l'indice (base 100)",g:'f',w:1,ref:[100],f:(S,p,i0,i1)=>{if(!S.bx)return [];let b=null;return [{v:S.c.map((x,i)=>{if(i<i0||i>i1||taN(S.bx[i]))return null;const r=x/S.bx[i];b=b===null?r:b;return 100*r/b;}),c:TC.b}];}},
  vol:{n:'Volumes',g:'w',vol:1,p:[['Moyenne',20,2,200]],lim:[0,null],big:1,f:(S,p)=>[{k:'h',v:S.v,up:1},{v:taSma(S.v,p[0]),c:TC.a}]},
  rvol:{n:'Volume relatif',g:'w',vol:1,p:N1(50),lim:[0,null],ref:[1],f:(S,p)=>[{v:taOp(S.v,taSma(S.v,p[0]),(x,y)=>y>0?x/y:null),c:TC.b}]},
  obv:{n:'OBV',g:'w',vol:1,big:1,f:S=>[{v:taOBV(S),c:TC.b}]},
  ad:{n:'Accumulation / distribution',g:'w',vol:1,big:1,f:S=>[{v:taCum(taMFV(S)),c:TC.t}]},
  cmf:{n:'Flux monétaire de Chaikin (CMF)',g:'w',vol:1,p:N1(20),ref:[0],f:(S,p)=>[{v:taOp(taSum(taMFV(S),p[0]),taSum(S.v,p[0]),(x,y)=>y>0?x/y:null),c:TC.g}]},
  cho:{n:'Oscillateur de Chaikin',g:'w',vol:1,big:1,p:[['Rapide',3,2,50],['Lente',10,3,100]],ref:[0],f:(S,p)=>{const a=taCum(taMFV(S));return [{v:taOp(taEma0(a,p[0]),taEma(a,p[1]),(x,y)=>x-y),c:TC.o}];}},
  mfi:{n:'MFI (flux monétaire)',g:'w',vol:1,p:N1(14),lim:[0,100],ref:[20,80],f:(S,p)=>[{v:taMFI(S,p[0]),c:TC.p}]},
  force:{n:'Force Index',g:'w',vol:1,big:1,p:N1(13),ref:[0],f:(S,p)=>[{v:taEma(taMap(S.c,(x,i)=>i?(x-S.c[i-1])*S.v[i]:null),p[0]),c:TC.v}]},
  atr:{n:'ATR',g:'y',p:N1(14),f:(S,p)=>[{v:taATR(S,p[0]),c:TC.o}]},
  natr:{n:'ATR en % du cours',g:'y',p:N1(14),u:'%',f:(S,p)=>[{v:taOp(taATR(S,p[0]),S.c,(x,y)=>100*x/y),c:TC.a}]},
  hv:{n:'Volatilité historique annualisée',g:'y',p:N1(20),u:'%',f:(S,p)=>[{v:taVol(S.c,p[0],S.py),c:TC.r}]},
  pctb:{n:'Bollinger %B',g:'y',p:[['Période',20,2,200],['Écarts types',2,.5,5]],ref:[0,1],f:(S,p)=>{const m=taSma(S.c,p[0]),s=taSd(S.c,p[0]);return [{v:S.c.map((x,i)=>!s[i]?null:(x-m[i]+p[1]*s[i])/(2*p[1]*s[i])),c:TC.b}];}},
  bbw:{n:'Largeur des bandes de Bollinger',g:'y',p:[['Période',20,2,200],['Écarts types',2,.5,5]],u:'%',f:(S,p)=>{const m=taSma(S.c,p[0]),s=taSd(S.c,p[0]);return [{v:taOp(s,m,(x,y)=>200*p[1]*x/y),c:TC.x}];}},
  dd:{n:'Baisse depuis le plus haut',g:'y',lim:[null,0],u:'%',f:S=>{let m=-Infinity;return [{v:S.c.map(x=>{m=Math.max(m,x);return 100*(x/m-1);}),c:TC.r}];}},
};
// Modèles : ensembles prêts à l'emploi
const TAM={ess:['Essentiel',['sma2','sma3','vol','rsi','macd']],tr:['Tendance',['ema2','ema3','sma3','ichi','sup','vol','adx','aroon','macd']],osc:['Oscillateurs',['sma2','rsi','sto','srsi','willr','cci','macd','uo']],
  volu:['Volumes',['vwap','vp','vol','obv','ad','cmf','mfi','force']],vola:['Volatilité',['bb','kelt','donch','natr','hv','pctb','bbw','dd']],max:['Maximum',['sma1','sma2','sma3','ema2','bb','ichi','sar','piv','vp','vol','rsi','macd','sto','adx','cci','mfi','obv','cmf','natr','hv','roc','dd','rs']]};
// Réglages enregistrés sur l'appareil : {clé: [valeurs]} ; tout ce qui est inconnu ou hors bornes est ignoré
function taNorm(o){const r={};if(o&&typeof o==='object'&&!Array.isArray(o))for(const k of Object.keys(TAI)){if(!Object.prototype.hasOwnProperty.call(o,k))continue;const P=TAI[k].p||[],v=Array.isArray(o[k])?o[k]:[];
    r[k]=P.map(([,d,lo,hi],i)=>typeof v[i]==='number'&&v[i]>=lo&&v[i]<=hi?(Number.isInteger(d)&&Number.isInteger(lo)?Math.round(v[i]):v[i]):d);}return r;}
const taSet=L=>taNorm(Object.fromEntries(L.map(k=>[k,[]])));
/*<TAI*/
