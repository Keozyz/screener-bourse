/* ============ plein graphique : tous les indicateurs, calculés dans la page ============ */
const PG={c:null,on:null,iv:'d',ty:'k',log:0,rg:'1a',S:null,i0:0,i1:0,cur:null,ca:new Map(),R:null,raf:0};
const PG_RG=[['1m','1 mois',31],['3m','3 mois',92],['6m','6 mois',183],['1a','1 an',365],['2a','2 ans',731],['5a','5 ans',1827],['max','Max',1e6]];
const PG_IV=[['d','Jour'],['w','Semaine'],['m','Mois']];
function pgLoad(){let o={};try{o=JSON.parse(store.get('pg')||'{}')||{};}catch(e){}PG.on=o.on?taNorm(o.on):taSet(TAM.ess[1]);PG.ty=o.ty==='l'?'l':'k';PG.log=o.log?1:0;PG.side=o.side===0?0:1;}
function pgSave(){store.set('pg',JSON.stringify({on:PG.on,ty:PG.ty,log:PG.log,side:PG.side}));}
/*PGS>*/
// Bougies propres (séance sans clôture écartée) à partir des séries compactes {d0, dt, o, h, l, c, v}
function pgRows(ch){const d=Math.floor(Date.parse(ch.d0+'T00:00:00Z')/864e5),R=[];ch.c.forEach((c,i)=>{if(!(c>0))return;const g=(k,z)=>ch[k]&&ch[k][i]>0?ch[k][i]:z,o=g('o',c);
  R.push([d+ch.dt[i],o,Math.max(g('h',c),o,c),Math.min(g('l',c),o,c),c,(ch.v&&ch.v[i])||0]);});return R;}
const pgMo=t=>{const d=new Date(t*864e5);return d.getUTCFullYear()*12+d.getUTCMonth();};
function pgMonths(R){const O=[];let k=null;R.forEach(r=>{const m=pgMo(r[0]);if(m!==k){k=m;O.push([...r]);}else{const x=O[O.length-1];x[2]=Math.max(x[2],r[2]);x[3]=Math.min(x[3],r[3]);x[4]=r[4];x[5]+=r[5];}});return O;}
function pgMerge(p,ch){const B=pgRows(ch);if(!p||!p.c)return B;const f=B.length?B[0][0]:Infinity;return pgRows(p).filter(r=>r[0]<f).concat(B);}
function pgCols(R,iv){const g=k=>R.map(r=>r[k]);return {t:g(0),o:g(1),h:g(2),l:g(3),c:g(4),v:g(5),mo:iv==='d'?R.map(r=>pgMo(r[0])):null,py:iv==='d'?252:iv==='w'?52:12,vols:R.some(r=>r[5]>0)};}
// Fenêtre visible : au moins 12 bougies, jamais hors des données
function pgClamp(a,b,n){let w=Math.max(Math.min(12,n),Math.min(n,Math.round(b)-Math.round(a)+1)),i=Math.round(a);i=Math.max(0,Math.min(n-w,i));return [i,i+w-1];}
/*<PGS*/
function pgSeries(c,iv){
  const ch=c.chart,R=iv==='d'?pgMerge(ch.p,ch):iv==='w'?pgRows(ch.w):pgMonths(pgRows(ch.w)),S=pgCols(R,iv);
  const m=(DATA.markets||{})[c.index],ix=iv==='d'?m&&m.chart:EXT&&EXT.idx_w&&EXT.idx_w[c.index];
  S.bx=ix&&ix.c?S.t.map((t,i)=>valAt(ix,ix.c,(iv==='m'&&S.t[i+1]?S.t[i+1]-1:t)+1)):null;
  return S;
}
const pgHasW=c=>!!(c.chart.w&&c.chart.w.c&&c.chart.w.c.length>1);
function pgRange(k){
  const r=PG_RG.find(x=>x[0]===k)||PG_RG[3],iv=r[2]>800&&pgHasW(PG.c)?(PG.iv==='m'?'m':'w'):'d';PG.rg=r[0];pgIv(iv,true);
  const S=PG.S,t=S.t[S.t.length-1]-r[2];let i=S.t.findIndex(x=>x>=t);if(i<0)i=0;[PG.i0,PG.i1]=pgClamp(i,S.t.length-1,S.t.length);
}
function pgIv(iv,noWin){ // change l'unité de temps en gardant la même période à l'écran
  const O=PG.S,a=O&&O.t[PG.i0],b=O&&O.t[PG.i1];PG.iv=iv;PG.S=pgSeries(PG.c,iv);PG.ca.clear();PG.cur=null;
  if(noWin||!O)return;const T=PG.S.t;let i=T.findIndex(x=>x>=a),j=T.length-1;while(j>0&&T[j]>b)j--;[PG.i0,PG.i1]=pgClamp(i<0?0:i,j,T.length);PG.rg='';
}
function pgOpen(c){
  if(!c||!c.chart)return;hideTip();pgLoad();PG.c=c;PG.S=null;PG.op=document.activeElement;
  const box=$('#pg'),b=(a,v,t,on)=>`<button type="button" data-${a}="${v}" class="${on?'on':''}" aria-pressed="${!!on}">${t}</button>`,W=pgHasW(c),old=c.chart.p&&c.chart.p.c&&c.chart.p.c.length>200;
  if(innerWidth<=900)PG.side=0;
  box.innerHTML=`<div class="pgh"><div class="pgt"><b class="notr">${esc(c.ticker)}</b> <span class="mut notr">${esc(c.name)}</span></div>
    <span class="sbtn" id="pgRg" role="group" aria-label="Durée du graphique">${PG_RG.filter(r=>r[0]==='2a'?old:r[2]<800||W).map(r=>b('pgr',r[0],r[1])).join('')}</span>
    <span class="sbtn" id="pgIv" role="group" aria-label="Unité de temps">${PG_IV.filter(x=>x[0]==='d'||W).map(x=>b('pgi',x[0],x[1])).join('')}</span>
    <span class="sbtn" role="group" aria-label="Type de graphique">${b('pgt','k','Bougies',PG.ty==='k')}${b('pgt','l','Ligne',PG.ty==='l')}</span>
    <span class="sbtn">${b('pgl','1','Échelle log',PG.log)}</span>
    <span class="sbtn" role="group" aria-label="Zoom"><button type="button" data-pgz="1.35" aria-label="Zoom arrière">−</button><button type="button" data-pgz="0.74" aria-label="Zoom avant">+</button></span>
    <button type="button" class="cmpbtn" id="pgSideB" aria-controls="pgSide" aria-expanded="false"></button>
    <button type="button" class="pgx" id="pgX" title="Fermer (Échap)" aria-label="Fermer le plein graphique">✕</button></div>
    <div class="pgb"><div id="pgBox" tabindex="0" role="img" aria-describedby="pgK"><canvas id="pgC1"></canvas><canvas id="pgC2"></canvas></div><div id="pgSide"></div></div>
    <div class="sr" id="pgK">Flèches gauche et droite : parcourir les cours ; plus et moins : zoomer ; Origine et Fin : début et fin de la période.</div><div class="sr" id="pgLive" aria-live="polite"></div>`;
  box.classList.add('open');document.documentElement.classList.add('pgopen');$('#pgBox').setAttribute('aria-label',`${dv('Graphique')} ${dv(c.ticker)}`);
  pgRange(chRanges(c.chart).includes(CH.range)?CH.range:'1a');pgSide();pgWire();pgMark();pgAsk();{const o=$('#pgRg .on');if(o&&innerWidth<=700)o.closest('.pgh').scrollLeft=o.offsetLeft-150;}$('#pgBox').focus({preventScroll:true});
  if(!EXT)extLoad().then(()=>{if(PG.c===c&&$('#pg').classList.contains('open')){const a=PG.i0,z=PG.i1;PG.S=pgSeries(c,PG.iv);PG.ca.clear();PG.i0=a;PG.i1=z;pgAsk();}});
}
function pgClose(){const b=$('#pg');if(!b.classList.contains('open'))return;b.classList.remove('open');document.documentElement.classList.remove('pgopen');b.innerHTML='';cancelAnimationFrame(PG.raf);PG.raf=0;PG.S=null;PG.c=null;PG.R=null;PG.ca.clear();if(PG.ro)PG.ro.disconnect();
  const o=PG.op;PG.op=null;if(o&&o.isConnected)o.focus({preventScroll:true});}
function pgMark(){const m=(a,v)=>document.querySelectorAll(`#pg [data-${a}]`).forEach(x=>{const on=x.dataset[a]===v;x.classList.toggle('on',on);x.setAttribute('aria-pressed',on);});m('pgr',PG.rg);m('pgi',PG.iv);m('pgt',PG.ty);m('pgl',PG.log?'1':'');
  const s=$('#pgSideB');s.innerHTML=`<span>Indicateurs</span> <b class="notr">${Object.keys(PG.on).length}</b>`;s.setAttribute('aria-expanded',!!PG.side);$('#pg').classList.toggle('side',!!PG.side);}
const pgNum=v=>{const a=Math.abs(v);return fr(v,a>=1000?0:a>=100?1:a>=1?2:a>=.1?3:4);};
function pgBig(v){const U=LANG==='en'?['','k','M','bn','tn']:['','k','M','Md','Bn'];let x=v*1000,i=0;while(Math.abs(x)>=1000&&i<4){x/=1000;i++;}return fr(x,Math.abs(x)>=100||!i?0:1)+(U[i]?NBSP+U[i]:'');}
const pgVal=(d,v)=>nul(v)?'—':d.big?pgBig(v):pgNum(v)+(d.u||'');
const pgOk=(k,S)=>!(TAI[k].vol&&!S.vols)&&!(k==='rs'&&!S.bx)&&!(k==='piv'&&!S.mo);
function pgSide(){
  const S=PG.S,q=PG.q||'',f=fold(q),row=k=>{const d=TAI[k],on=own(PG.on,k),ok=pgOk(k,S);
    return `<div class="pgi${ok?'':' off'}"><label><input type="checkbox" data-pgk="${k}" ${on?'checked':''}> <span>${esc(d.n)}</span></label>${on&&d.p?`<span class="pgp">${d.p.map(([n,,lo,hi],i)=>`<input type="number" data-pgp="${k}" data-i="${i}" min="${lo}" max="${hi}" step="${Number.isInteger(lo)&&Number.isInteger(d.p[i][1])?1:lo<.1?.005:.5}" value="${PG.on[k][i]}" title="${esc(n)}" aria-label="${esc(dv(d.n)+' : '+dv(n))}">`).join('')}</span>`:''}</div>`;};
  const G2=TAG.map(([g,t])=>{const L=Object.keys(TAI).filter(k=>TAI[k].g===g&&(!f||fold(TAI[k].n+' '+tr(TAI[k].n)).includes(f)));return L.length?`<h5>${t}</h5>${L.map(row).join('')}`:'';}).join('');
  if(!$('#pgList')){$('#pgSide').innerHTML=`<div class="pgm" role="group" aria-label="Modèles">${Object.entries(TAM).map(([k,[t]])=>`<button type="button" class="chip" data-pgm="${k}">${t}</button>`).join('')}<button type="button" class="chip" data-pgm="">Tout retirer</button></div>
    <input type="search" id="pgQ" placeholder="Chercher un indicateur" aria-label="Chercher un indicateur" autocomplete="off"><div id="pgList"></div>`;}
  $('#pgList').innerHTML=G2||'<div class="mut">Aucun indicateur trouvé.</div>';
}
function pgWire(){
  const P=$('#pg'),B=$('#pgBox'),L=new Map();let drag=null,pinch=null;
  P.onclick=e=>{const b=e.target.closest('button');if(!b)return;const d=b.dataset;
    if(b.id==='pgX'){pgClose();return;}
    if(b.id==='pgSideB'){PG.side=PG.side?0:1;pgSave();pgMark();pgAsk();return;}
    if(d.pgr)pgRange(d.pgr);else if(d.pgi)pgIv(d.pgi);else if(d.pgt)PG.ty=d.pgt;else if(d.pgl)PG.log=PG.log?0:1;else if(d.pgz)pgZoom(+d.pgz);
    else if(d.pgm!==undefined){PG.on=d.pgm?taSet(TAM[d.pgm][1]):{};pgSide();}else return;
    if(d.pgr||d.pgi)pgSide();pgSave();pgMark();pgAsk();};
  P.oninput=e=>{const x=e.target;if(x.id==='pgQ'){PG.q=x.value;pgSide();return;}
    if(x.dataset.pgp){const k=x.dataset.pgp,i=+x.dataset.i,[,,lo,hi]=TAI[k].p[i],v=+x.value,bad=x.value===''||!(v>=lo&&v<=hi);x.setAttribute('aria-invalid',bad);if(bad)return;const a=[...PG.on[k]];a[i]=v;PG.on=taNorm({...PG.on,[k]:a});pgSave();pgAsk();}};
  P.onchange=e=>{const k=e.target.dataset.pgk;if(!k)return;if(e.target.checked)PG.on={...PG.on,[k]:taSet([k])[k]};else{const o={...PG.on};delete o[k];PG.on=o;}
    pgSave();pgSide();pgMark();pgAsk();const n=$(`#pgList [data-pgk="${k}"]`);if(n)n.focus({preventScroll:true});};
  const at=e=>{const R=PG.R;if(!R)return null;const r=B.getBoundingClientRect();return {x:e.clientX-r.left,y:e.clientY-r.top+B.scrollTop,i:Math.max(PG.i0,Math.min(PG.i1,PG.i0+Math.floor((e.clientX-r.left-R.L)/R.bw)))};};
  B.onpointerdown=e=>{L.set(e.pointerId,e.clientX);const p=at(e);if(!p)return;if(L.size===2){const v=[...L.values()];pinch={d:Math.abs(v[0]-v[1])||1,a:PG.i0,b:PG.i1};drag=null;}else{drag={x:e.clientX,a:PG.i0,b:PG.i1,m:0};try{B.setPointerCapture(e.pointerId);}catch(x){}}PG.cur=p;pgOver();};
  B.onpointermove=e=>{const p=at(e);if(!p)return;if(L.has(e.pointerId))L.set(e.pointerId,e.clientX);
    if(pinch&&L.size===2){const v=[...L.values()],k=pinch.d/Math.max(10,Math.abs(v[0]-v[1])),m=(pinch.a+pinch.b)/2,h=(pinch.b-pinch.a)/2*k;[PG.i0,PG.i1]=pgClamp(m-h,m+h,PG.S.t.length);PG.rg='';pgMark();pgAsk();return;}
    if(drag&&e.buttons){const k=Math.round((drag.x-e.clientX)/PG.R.bw);if(k!==drag.m){drag.m=k;[PG.i0,PG.i1]=pgClamp(drag.a+k,drag.b+k,PG.S.t.length);PG.rg='';pgMark();pgAsk();}}
    PG.cur=at(e);if(!PG.raf)pgOver();};
  const up=e=>{L.delete(e.pointerId);if(L.size<2)pinch=null;drag=null;};B.onpointerup=up;B.onpointercancel=up;
  B.onpointerleave=e=>{if(e.pointerType==='touch')return;PG.cur=null;pgOver();};
  B.addEventListener('wheel',e=>{const over=B.scrollHeight>B.clientHeight+2;if(Math.abs(e.deltaX)>Math.abs(e.deltaY)){e.preventDefault();const k=Math.sign(e.deltaX)*Math.max(1,Math.round(Math.abs(e.deltaX)/PG.R.bw));[PG.i0,PG.i1]=pgClamp(PG.i0+k,PG.i1+k,PG.S.t.length);PG.rg='';pgMark();pgAsk();return;}
    if(over&&!e.ctrlKey&&!e.metaKey)return;e.preventDefault();const p=at(e);pgZoom(e.deltaY>0?1.12:.89,p&&p.i);pgMark();pgAsk();},{passive:false});
  B.onkeydown=e=>{const k=e.key,n=PG.i1;let i=PG.cur?PG.cur.i:n;if(k==='+'||k==='='||k==='-'){e.preventDefault();pgZoom(k==='-'?1.35:.74);pgMark();pgAsk();return;}
    if(!['ArrowLeft','ArrowRight','Home','End'].includes(k))return;e.preventDefault();i=k==='Home'?PG.i0:k==='End'?n:i+(k==='ArrowLeft'?-1:1)*(e.shiftKey?10:1);
    if(i<PG.i0||i>PG.i1){const s=i<PG.i0?i-PG.i0:i-PG.i1;[PG.i0,PG.i1]=pgClamp(PG.i0+s,PG.i1+s,PG.S.t.length);PG.rg='';pgMark();pgDraw();}
    i=Math.max(PG.i0,Math.min(PG.i1,i));PG.cur={i,x:null,y:null};pgOver();$('#pgLive').textContent=`${pgDate(PG.S.t[i])} : ${plain(pxFmt(PG.S.c[i],PG.c))}. ${PG.R.leg.slice(0,4).map(g=>g(i).map(x=>x[0]).join(' ')).join(', ')}`;};
  if(window.ResizeObserver){PG.ro=new ResizeObserver(()=>pgAsk());PG.ro.observe(B);}
}
function pgZoom(k,at){const a=PG.i0,b=PG.i1,m=at==null?b:at,l=(m-a)*k,r=(b-m)*k;[PG.i0,PG.i1]=pgClamp(m-l,m+r,PG.S.t.length);PG.rg='';}
const pgDate=(t,sh)=>new Date(t*864e5+432e5).toLocaleDateString(LOC,sh?{day:'numeric',month:'short',year:'numeric'}:PG.iv==='m'?{month:'long',year:'numeric'}:{weekday:PG.iv==='d'?'short':undefined,day:'numeric',month:'long',year:'numeric'});
function pgAsk(){if(!PG.raf)PG.raf=requestAnimationFrame(()=>{PG.raf=0;if(PG.S)pgDraw();});}
function pgCalc(k){const d=TAI[k],p=PG.on[k],S=PG.S;if(d.w)return d.f(S,p,PG.i0,PG.i1);const id=k+'|'+p.join();let r=PG.ca.get(id);if(!r){r=d.f(S,p,0,S.t.length-1);PG.ca.set(id,r);}return r;}
function pgTicks(lo,hi,k){const s=Math.pow(10,Math.floor(Math.log10((hi-lo)/k))),f=[1,2,2.5,5,10].find(x=>(hi-lo)/(s*x)<=k)||10,m=f*s,o=[];for(let v=Math.ceil(lo/m)*m;v<=hi+m*1e-6;v+=m)o.push(Math.abs(v)<m*1e-6?0:v);return o;}
function pgDraw(){
  const B=$('#pgBox');if(!B||!PG.S)return;const S=PG.S,{i0,i1}=PG,cs=getComputedStyle(document.documentElement),V=k=>cs.getPropertyValue(k).trim();
  const T={txt:V('--text'),t2:V('--text-2'),t3:V('--text-3'),bd:V('--border'),bd2:V('--border-2'),bg:V('--surface'),g:V('--good'),r:V('--critical'),ac:V('--accent-2'),on:V('--on-accent')};
  const act=Object.keys(TAI).filter(k=>own(PG.on,k)&&pgOk(k,S)),over=act.filter(k=>TAI[k].o),sub=act.filter(k=>!TAI[k].o);
  const W=B.clientWidth,A=B.clientHeight,ph=innerWidth<=700,L=4,RA=ph?52:66,AX=20,n=sub.length,mp=Math.max(ph?200:230,Math.round(A*(n?.4:1))-AX),hp=n?Math.max(ph?74:80,Math.min(150,Math.floor((A-AX-mp)/n))):0,HP=Math.max(mp,A-AX-n*hp),H=HP+n*hp+AX;
  const O=over.map(k=>[k,pgCalc(k)]),g=$('#pgC1').getContext('2d'),FS=ph?12:11,FF=getComputedStyle(document.body).fontFamily,font=(w='')=>`${w?w+' ':''}${FS}px ${FF}`;g.font=font();
  const lvT=s=>ph?s.t:`${s.t} · ${pgNum(s.y)}`,GL=Math.ceil(Math.max(0,...O.flatMap(x=>x[1]).filter(s=>s.k==='l').map(s=>g.measureText(lvT(s)).width+10))),R=RA+GL; // les niveaux ont leur marge, à droite du cours
  const PW=W-L-R,NB=i1-i0+1,bw=PW/NB,X=i=>L+(i-i0+.5)*bw,dpr=Math.min(3,window.devicePixelRatio||1);
  for(const id of ['#pgC1','#pgC2']){const c=$(id);c.width=Math.round(W*dpr);c.height=Math.round(H*dpr);c.style.width=W+'px';c.style.height=H+'px';}
  g.setTransform(dpr,0,0,dpr,0,0);g.clearRect(0,0,W,H);g.font=font();g.textBaseline='middle';
  const panes=[],leg=[];
  const line=(v,Y,c,dash,lw)=>{g.strokeStyle=c;g.lineWidth=lw||1.4;g.setLineDash(dash?[4,3]:[]);g.lineJoin='round';g.beginPath();let on=false;for(let i=i0;i<=i1;i++){const y=v[i];if(nul(y)){on=false;continue;}if(on)g.lineTo(X(i),Y(y));else{g.moveTo(X(i),Y(y));on=true;}}g.stroke();g.setLineDash([]);};
  const lab=(y,s,c,bg)=>{if(bg){g.fillStyle=bg;g.fillRect(L+PW+GL+1,y-8,RA-2,16);}g.fillStyle=c;g.fillText(s,L+PW+GL+5,y+.5);};
  const hline=(y,c,dash)=>{g.strokeStyle=c;g.lineWidth=1;g.setLineDash(dash?[3,3]:[]);g.beginPath();g.moveTo(L,Math.round(y)+.5);g.lineTo(L+PW,Math.round(y)+.5);g.stroke();g.setLineDash([]);};
  const clip=(y,h,f)=>{g.save();g.beginPath();g.rect(L,y,PW,h);g.clip();f();g.restore();};
  const span=sers=>{let lo=Infinity,hi=-Infinity;const s=v=>{if(!nul(v)){if(v<lo)lo=v;if(v>hi)hi=v;}};sers.forEach(x=>{if(x.k==='l'||x.k==='vp')return;(x.k==='f'?[x.a,x.b]:[x.v]).forEach(a=>{for(let i=i0;i<=i1;i++)s(a[i]);});if(x.k==='h')s(0);});return [lo,hi];};
  const marks=(s,Y,wd)=>{const y0=Y(0),bb=Math.max(1,bw-1);for(let i=i0;i<=i1;i++){const v=s.v[i];if(nul(v))continue;const y=Y(v);g.globalAlpha=s.up?.5:.65;g.fillStyle=(s.up?S.c[i]>=S.o[i]:v>=0)?T.g:T.r;g.fillRect(X(i)-bb/2,Math.min(y,y0),bb,Math.max(1,Math.abs(y-y0)));}g.globalAlpha=1;};
  const zone=(s,Y)=>{ // zone entre deux courbes ; seconde couleur là où a passe sous b
    g.globalAlpha=.12;const ok=i=>!nul(s.a[i])&&!nul(s.b[i]),col=i=>s.c2&&s.a[i]<s.b[i]?s.c2:s.c;let i=i0;
    while(i<=i1){if(!ok(i)){i++;continue;}let j=i;while(j<i1&&ok(j+1)&&col(j+1)===col(i))j++;const z=j<i1&&ok(j+1)?j+1:j;g.fillStyle=col(i);g.beginPath();for(let k=i;k<=z;k++)g.lineTo(X(k),Y(s.a[k]));for(let k=z;k>=i;k--)g.lineTo(X(k),Y(s.b[k]));g.fill();i=j+1;}g.globalAlpha=1;};
  // légendes du cours : une bande leur est réservée au-dessus des courbes ; les retours à la ligne sont fixés ici, pour ne pas bouger au survol
  leg.push(i=>{const o=S.o[i],c=S.c[i],ch=i?c/S.c[i-1]-1:null,col=c>=o?T.g:T.r,q=PG.ty==='k'?[[`O ${pgNum(o)}`,col],[`H ${pgNum(S.h[i])}`,col],[`${LANG==='en'?'L':'B'} ${pgNum(S.l[i])}`,col],[`C ${pgNum(c)}`,col]]:[[pgNum(c),T.txt]];return [[pgDate(S.t[i],ph&&PG.iv!=='m'),T.txt,1],...q,...(ch===null?[]:[[plain(pct(ch,2,true)),ch>=0?T.g:T.r]])];});
  O.forEach(([k,L2])=>{const d=TAI[k],q=PG.on[k]||[],nm=`${tr(d.n).replace(/ \([^)]*\)$/,'')}${q.length?' '+q.map(x=>fr(x,Number.isInteger(x)?0:2)).join(LANG==='en'?', ':' ; '):''}`,vs=L2.filter(s=>s.v);leg.push(i=>vs.length?[[nm,T.t2],...(vs.some(s=>s.v.some(x=>!nul(x)))?vs.filter(s=>!nul(s.v[i])).map(s=>[`${s.t?s.t+' ':''}${pgNum(s.v[i])}`,s.c]):[[tr('historique insuffisant'),T.t3]])]:[[nm,T.t2]]);});
  const brk=new Set();let TP=22;{g.font=font();let x=8;const q=S.t.length-1;leg.forEach((f,j)=>{const w=f(Math.min(i1,q)).reduce((s,p)=>s+g.measureText(p[0]).width*1.04+8,8);if(j&&x+w>W-10){brk.add(j);x=8;}x+=w;});TP=Math.min(Math.round(HP*.45),22+16*brk.size);}
  // repères de temps, communs à toutes les zones
  {let last=null,lx=-1e9;const span2=S.t[i1]-S.t[i0],unit=span2>1500?'y':span2>75?'m':'w';g.fillStyle=T.t3;
   for(let i=i0;i<=i1;i++){const d=new Date(S.t[i]*864e5+432e5),k=unit==='y'?d.getUTCFullYear():unit==='m'?pgMo(S.t[i]):Math.floor((S.t[i]+3)/7);if(k===last)continue;const f=last===null;last=k;const s=unit==='y'?String(d.getUTCFullYear()):unit==='m'?MOIS[d.getUTCMonth()]+(d.getUTCMonth()===0?' '+d.getUTCFullYear():''):d.toLocaleDateString(LOC,{day:'numeric',month:'short'}),x=X(i)-bw/2,tw=g.measureText(s).width;
     if(f||x<lx||x+tw>L+PW)continue;lx=x+tw+12;g.strokeStyle=T.bd;g.lineWidth=1;g.beginPath();g.moveTo(Math.round(x)+.5,0);g.lineTo(Math.round(x)+.5,H-AX);g.stroke();g.fillText(s,x+3,H-AX/2);}}
  // cours et tracés superposés
  {const pr={v:S.c};let [lo,hi]=span([pr,...(PG.ty==='k'?[{v:S.h},{v:S.l}]:[]),...O.filter(([k])=>k!=='hl52').flatMap(x=>x[1])]);
   const lg=PG.log&&lo>0,F=lg?Math.log:x=>x,a=F(lo),b=F(hi),pad=(b-a)*.05||Math.abs(b)*.01||1,lo2=a-pad,hi2=b+pad,Y=v=>TP+(HP-8-TP)*(1-(F(v)-lo2)/(hi2-lo2)),lov=lg?Math.exp(lo2):lo2,hiv=lg?Math.exp(hi2):hi2;
   pgTicks(lov,hiv,Math.max(3,Math.round((HP-TP)/62))).forEach(v=>{if(lg&&v<=0)return;const y=Y(v);if(y<TP-2||y>HP-4)return;hline(y,T.bd);lab(y,pgNum(v),T.t3);});
   const lvls=[];
   clip(TP-6,HP-TP+6,()=>{
     O.forEach(([k,L2])=>L2.forEach(s=>{if(s.k==='f')zone(s,Y);
       if(s.k==='vp'){const r=s.r,mw=PW*.22;g.globalAlpha=.22;g.fillStyle=s.c;r.b.forEach((v,j)=>{const y1=Y(r.lo+j*r.st),y2=Y(r.lo+(j+1)*r.st);g.fillRect(L,y2+.5,v/r.mx*mw,Math.max(1,y1-y2-1));});g.globalAlpha=1;}}));
     if(PG.ty==='k'){const w=Math.max(1,Math.min(14,bw*.7));for(const up of [1,0]){g.strokeStyle=g.fillStyle=up?T.g:T.r;g.lineWidth=1;g.beginPath();for(let i=i0;i<=i1;i++)if((S.c[i]>=S.o[i])==up){const x=Math.round(X(i))+.5;g.moveTo(x,Y(S.h[i]));g.lineTo(x,Y(S.l[i]));}g.stroke();
         for(let i=i0;i<=i1;i++)if((S.c[i]>=S.o[i])==up){const y1=Y(S.o[i]),y2=Y(S.c[i]);g.fillRect(X(i)-w/2,Math.min(y1,y2),w,Math.max(1,Math.abs(y1-y2)));}}}
     else line(S.c,Y,T.ac,0,2);
     O.forEach(([k,L2])=>L2.forEach(s=>{if(s.k==='l'){const y=Y(s.y);if(y<TP-6||y>HP)return;hline(y,s.c,1);lvls.push({y,t:lvT(s),c:s.c});}
       else if(s.k==='d'){g.fillStyle=s.c;for(let i=i0;i<=i1;i++)if(!nul(s.v[i])){g.beginPath();g.arc(X(i),Y(s.v[i]),Math.max(1.2,Math.min(2.4,bw*.22)),0,7);g.fill();}}
       else if(!s.k)line(s.v,Y,s.c,s.dash);}));});
   {lvls.sort((a,b)=>a.y-b.y);const h=FS+2;let p=TP-h;lvls.forEach(q=>{q.z=Math.max(q.y,p+h);p=q.z;});p=HP-2+h/2;for(let i=lvls.length-1;i>=0;i--){lvls[i].z=Math.min(lvls[i].z,p-h);p=lvls[i].z;}lvls.forEach(q=>{g.fillStyle=q.c;g.fillText(q.t,L+PW+5,q.z+.5);});}
   const lp=S.c[S.c.length-1],y=Y(lp);if(y>TP-6&&y<HP){hline(y,T.ac,1);lab(y,pgNum(lp),T.on,T.ac);}
   panes.push({y:0,h:HP,inv:y=>{const z=lo2+(1-(y-TP)/(HP-8-TP))*(hi2-lo2);return pgNum(lg?Math.exp(z):z);}});}
  // une zone par indicateur sous le cours
  sub.forEach((k,j)=>{const d=TAI[k],y0=HP+j*hp,L2=pgCalc(k);let [lo,hi]=span(L2);const emp=lo===Infinity;if(emp){lo=0;hi=1;}(d.ref||[]).forEach(v=>{if(d.ref.length<2||(v>=lo-(hi-lo)*.5&&v<=hi+(hi-lo)*.5)){lo=Math.min(lo,v);hi=Math.max(hi,v);}});
    if(d.lim){if(d.lim[0]!==null)lo=d.lim[0];if(d.lim[1]!==null)hi=d.lim[1];}if(!(hi>lo)){hi=lo+(Math.abs(lo)*.01||1);}const pd=d.lim&&d.lim[0]!==null&&d.lim[1]!==null?0:(hi-lo)*.06;if(!(d.lim&&d.lim[0]!==null))lo-=pd;if(!(d.lim&&d.lim[1]!==null))hi+=pd;
    const top=y0+18,h=hp-23,Y=v=>top+h*(1-(v-lo)/(hi-lo));hline(y0,T.bd2);
    if(!emp){(d.ref||[]).forEach(v=>hline(Y(v),T.bd2,1));if((d.ref||[]).length===2){g.globalAlpha=.05;g.fillStyle=T.t3;g.fillRect(L,Y(d.ref[1]),PW,Y(d.ref[0])-Y(d.ref[1]));g.globalAlpha=1;}
      const tk=(d.ref||[]).length>1?d.ref:pgTicks(lo,hi,2);tk.forEach(v=>{const y=Y(v);if(y>y0+7&&y<y0+hp-4)lab(y,d.big?pgBig(v):fr(v,Math.abs(v)>=100||Number.isInteger(v)?0:Math.abs(v)>=1?1:Math.abs(v)>=.01?2:4),T.t3);});
      clip(y0,hp,()=>L2.forEach(s=>s.k==='h'?marks(s,Y):line(s.v,Y,s.c,s.dash)));}
    panes.push({y:y0,h:hp,inv:y=>{const v=lo+(1-(y-top)/h)*(hi-lo);return d.big?pgBig(v):pgNum(v);}});
    const q=PG.on[k],nm=`${tr(d.n)}${q.length?' '+q.map(x=>fr(x,Number.isInteger(x)?0:2)).join(LANG==='en'?', ':' ; '):''}`;
    leg.push(Object.assign(i=>[[nm,T.txt,1],...(emp?[[tr('historique insuffisant'),T.t3]]:L2.filter(s=>!nul(s.v[i])).map(s=>[`${s.t?s.t+' ':''}${pgVal(d,s.v[i])}`,s.c||T.t2]))],{y:y0}));});
  PG.R={L,GL,brk,TP,bw,PW,W,H,HP,AX,X,dpr,T,panes,leg,font,n:act.length,act};pgOver();
}
function pgOver(){ // légendes et curseur : seconde couche, redessinée au survol sans recalcul
  const R=PG.R,cv=$('#pgC2');if(!R||!cv||!PG.S)return;const g=cv.getContext('2d'),{T,L,PW,H,AX}=R,C=PG.cur,i=C?Math.max(PG.i0,Math.min(PG.i1,C.i)):PG.i1;g.setTransform(R.dpr,0,0,R.dpr,0,0);g.clearRect(0,0,R.W,H);g.textBaseline='middle';
  if(C){const x=Math.round(R.X(i))+.5;g.strokeStyle=T.t3;g.lineWidth=1;g.setLineDash([4,3]);g.beginPath();g.moveTo(x,0);g.lineTo(x,H-AX);if(C.y!=null&&C.y<H-AX){g.moveTo(L,Math.round(C.y)+.5);g.lineTo(L+PW,Math.round(C.y)+.5);}g.stroke();g.setLineDash([]);
    g.font=R.font('600');if(C.y!=null){const p=R.panes.find(p=>C.y>=p.y&&C.y<p.y+p.h);if(p){g.fillStyle=T.txt;g.fillRect(L+PW+R.GL+1,C.y-8,R.W-L-PW-R.GL-2,16);g.fillStyle=T.bg;g.fillText(p.inv(C.y),L+PW+R.GL+5,C.y+.5);}}
    const s=pgDate(PG.S.t[i]),w=g.measureText(s).width+12,bx=Math.max(L,Math.min(L+PW-w,x-w/2));g.fillStyle=T.txt;g.fillRect(bx,H-AX+1,w,AX-2);g.fillStyle=T.bg;g.fillText(s,bx+6,H-AX/2);}
  let x=8,y=12;const put=(t,c,b)=>{g.font=R.font(b?'600':'');const w=g.measureText(t).width;g.fillStyle=T.bg;g.fillRect(x-2,y-7.5,w+5,15);g.fillStyle=c;g.fillText(t,x,y);x+=w+8;return w;};
  R.leg.forEach((f,j)=>{const P=f(i);if(f.y!==undefined){x=8;y=f.y+10;P.forEach(p=>put(...p));return;}
    if(R.brk.has(j)){x=8;y+=16;}if(y>R.TP-6)return;P.forEach(p=>put(...p));x+=8;});
}
