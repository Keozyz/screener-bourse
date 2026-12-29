/* ============ activités & ventes (ventilation du chiffre d'affaires) ============ */
const BIZCOL=['#4a6fa5','#d09a3c','#2f8a78','#8e4a74','#6b7a3a','#9db8d9','#c4ad86'],BIZOTHER='#8f96a3';
const fyLbl=d=>'Ex. '+d.slice(0,4), qLbl=d=>new Date(d+'T12:00:00').toLocaleDateString(LOC,{month:'short',year:'2-digit'});
const dLong=d=>d?new Date(d+'T12:00:00').toLocaleDateString(LOC,{day:'numeric',month:'long',year:'numeric'}):'';
function bizFold(ax,max=7){
  // regroupe au-delà de 7 lignes dans « Autres » (couleurs fixes, jamais recyclées)
  const n=ax.names.length; if(n<=max+1) return {names:ax.names.map(x=>x[1]),keys:ax.names.map(x=>x[0]),data:ax.data,op:ax.op};
  const fold=row=>row.slice(0,max).concat([row.slice(max).reduce((s,v)=>s+(v||0),0)]);
  const data={},op={};for(const d in ax.data)data[d]=fold(ax.data[d]);
  return {names:ax.names.slice(0,max).map(x=>x[1]).concat(['Autres ('+(n-max)+')']),keys:ax.names.slice(0,max).map(x=>x[0]).concat(['_other']),data,op:null,folded:true};
}
const bizColor=(i,f)=>f.keys[i]==='_other'?BIZOTHER:BIZCOL[i%BIZCOL.length];
function stackChart(f,lbl){
  const P=Object.keys(f.data).sort(),W=520,H=230,top=26,bot=26,N=P.length,bw=Math.min(92,W/N*.55);
  const tot=P.map(d=>f.data[d].reduce((s,v)=>s+(v>0?v:0),0)),mx=Math.max(...tot)||1,y=v=>(H-top-bot)*v/mx;
  let g=`<line x1="0" x2="${W}" y1="${H-bot}" y2="${H-bot}" stroke="var(--border-2)"/>`;
  const tid=ttReg((i,j)=>segTip(lbl(P[i]),f.names.map((n,k)=>({n,c:bizColor(k,f),v:f.data[P[i]][k]})),j,tot[i],'du total',money));
  P.forEach((d,i)=>{const X=i*(W/N)+(W/N-bw)/2;let yy=H-bot;
    f.data[d].forEach((v,j)=>{if(!(v>0))return;const h=y(v);yy-=h;
      g+=`<rect x="${X}" y="${yy}" width="${bw}" height="${Math.max(h-2,1)}" rx="${j===0?0:2}" fill="${bizColor(j,f)}"${ttAttr(tid,i,j)}></rect>`;});
    g+=`<text x="${X+bw/2}" y="${yy-7}" font-size="12" font-weight="600" text-anchor="middle" fill="var(--text)">${plain(money(tot[i]))}</text><text x="${X+bw/2}" y="${H-7}" font-size="12" text-anchor="middle" fill="var(--text-3)">${esc(lbl(d))}</text>`;});
  return `<svg viewBox="0 0 ${W} ${H}" width="100%" role="img">${g}</svg>`;
}
function shareBar(f,d){
  const row=f.data[d],t=row.reduce((s,v)=>s+(v>0?v:0),0),tid=ttReg((i,j)=>segTip(d.length>4?dLong(d):d,f.names.map((n,k)=>({n,c:bizColor(k,f),v:row[k]})),j,t,'du total',money));
  return `<div class="sharebar">${row.map((v,j)=>v>0?`<i style="flex:${v};background:${bizColor(j,f)}"${ttAttr(tid,0,j)}></i>`:'').join('')}</div>`;
}
function qYoY(Q,key,member){
  const ax=Q&&Q[key]; if(!ax) return null;
  const P=Object.keys(ax.data).sort(),dl=P[P.length-1],dp=P.find(d=>Math.abs((new Date(dl)-new Date(d))/864e5-364)<25);
  if(!dp) return null; const j=ax.names.findIndex(x=>x[0]===member); if(j<0) return null;
  const a=ax.data[dl][j],b=ax.data[dp][j]; return a>0&&b>0?a/b-1:null;
}
function bizCard(c,key,title){
  const S=c.seg||{},A=S.A&&S.A[key]?S.A:null,Q=S.Q,src=A||(Q&&Q[key]?Q:null); if(!src) return '';
  const ax=src[key],f=bizFold(ax),P=Object.keys(f.data).sort(),dl=P[P.length-1],dp=P.length>1?P[P.length-2]:null;
  const isA=!!A,lbl=isA?fyLbl:qLbl,row=f.data[dl],t=row.reduce((s,v)=>s+(v>0?v:0),0);
  const opRow=ax.op&&ax.op[dl]&&!f.folded?ax.op[dl]:null;
  const hasQ=f.keys.some(k=>k!=='_other'&&qYoY(Q,key,k)!==null);
  const geo=key==='geo',NM=nm=>geo||nm===f.names[f.names.length-1]&&f.keys[f.keys.length-1]==='_other'?esc(nm):`<span class="notr" lang="en">${esc(nm)}</span>`;
  const rows=f.names.map((nm,j)=>{const v=row[j];if(!(v>0))return '';const pv=dp?f.data[dp][j]:null,gr=v>0&&pv>0?v/pv-1:null,qy=f.keys[j]==='_other'?null:qYoY(Q,key,f.keys[j]);
    const om=opRow&&!nul(opRow[j])?opRow[j]/v:null;
    return `<tr><td class="l"><span class="sw" style="background:${bizColor(j,f)}"></span>${NM(nm)}</td><td class="num">${money(v)}</td>
      <td><div class="shr"><i style="width:${fr(v/t*100,1)}%;background:${bizColor(j,f)}"></i></div><span class="num">${fr(v/t*100,1)}${PSP}%</span></td>
      <td class="num">${isA&&dp?pctS(gr):D}</td>${hasQ?`<td class="num">${pctS(qy)}</td>`:''}${opRow?`<td class="num">${nul(om)?D:pct(om,1)}</td>`:''}</tr>`}).join('');
  return `<div class="card full bizc"><h4>${title}<span class="r mut" style="font-weight:500;text-transform:none;letter-spacing:0">${isA?'exercice clos le '+dLong(S.A_date):'trimestre clos le '+dLong(S.Q_date)}${ax.additive?'':' · ventilation partielle'}</span></h4>
    <div class="bizg"><div class="zoomable" data-ztitle="${esc(title)}">${stackChart(f,lbl)}<div class="leg">${f.names.map((nm,j)=>`<span><i style="background:${bizColor(j,f)}"></i>${NM(nm)}</span>`).join('')}</div>${geo?'':` <span class="olang">${esc(tl('libellés tels que publiés par la société'))}</span>`}</div>
    <div style="min-width:0;overflow-x:auto">${shareBar(f,dl)}<table class="biztab"><thead><tr><th class="l">${key==='geo'?'Zone':key==='segments'?'Division':'Activité'}</th><th>CA ${isA?fyLbl(dl).toLowerCase():'trim.'}</th><th>Part</th><th>${isA?'Croiss. annuelle':''}</th>${hasQ?`<th title="Dernier trimestre comparé au même trimestre de l'an dernier">Dernier trim.</th>`:''}${opRow?'<th title="Résultat opérationnel de la division / son chiffre d\'affaires">Marge op.</th>':''}</tr></thead><tbody>${rows}</tbody></table></div></div>
    </div>`;
}
function bizKpis(c){
  const S=c.seg||{},A=S.A||{},Q=S.Q||{},tiles=[];
  const main=A.products||A.segments||Q.products||Q.segments;
  const tile=(l,v,sub)=>`<div class="kt" role="row"><div class="kl" role="rowheader">${l}</div><div role="cell" class="kv2">${v}</div><div class="ks" role="cell"><span>${sub||''}</span></div></div>`;
  if(main){const P=Object.keys(main.data).sort(),dl=P[P.length-1],row=main.data[dl],t=row.reduce((s,v)=>s+(v>0?v:0),0);
    tiles.push(tile('Activité n° 1',`<span class="notr" lang="en">${esc(main.names[0][1])}</span>`,`${fr(row[0]/t*100,0)}${PSP}% du chiffre d'affaires`));
    const top3=row.slice(0,3).reduce((s,v)=>s+(v||0),0)/t;
    tiles.push(tile('Concentration',`${fr(top3*100,0)}${PSP}%`,`part des 3 premières activités sur ${main.names.length}`));
    if(P.length>1){const dp=P[P.length-2];let best=null;row.forEach((v,j)=>{const pv=main.data[dp][j];if(v>0&&pv>0){const dv=v-pv;if(!best||dv>best.dv)best={j,dv,g:v/pv-1};}});
      if(best&&best.dv>0)tiles.push(tile('Moteur de croissance',`<span class="notr" lang="en">${esc(main.names[best.j][1])}</span>`,`+${plain(money(best.dv))} sur un an (${plain(pct(best.g,0,true))})`));}
  }
  const geo=A.geo||Q.geo;
  if(geo){const P=Object.keys(geo.data).sort(),row=geo.data[P[P.length-1]],t=row.reduce((s,v)=>s+(v>0?v:0),0),j=geo.names.findIndex(x=>/^(US|UnitedStatesMember)$/.test(x[0])||x[1]==='États-Unis');
    if(j>=0)tiles.push(tile('Hors États-Unis',`${fr((1-row[j]/t)*100,0)}${PSP}%`,'part du chiffre d\'affaires réalisée à l\'étranger'));
    const k=geo.names.findIndex(x=>/^Chine/.test(x[1]));if(k>=0)tiles.push(tile('Exposition à la Chine',`${fr(row[k]/t*100,0)}${PSP}%`,esc(geo.names[k][1])));}
  const sg=A.segments;
  if(sg&&sg.op){const d=Object.keys(sg.op).sort().pop(),r=sg.data[d],o=sg.op[d];let b=null;r.forEach((v,j)=>{if(v>0&&!nul(o[j])){const m=o[j]/v;if(!b||m>b.m)b={j,m};}});
    if(b)tiles.push(tile('Division la plus rentable',esc(sg.names[b.j][1]),`marge opérationnelle ${plain(pct(b.m,1))}`));}
  const qt=Q.total&&Object.keys(Q.total).sort();
  if(qt&&qt.length){const dl=qt[qt.length-1],dp=qt.find(d=>Math.abs((new Date(dl)-new Date(d))/864e5-364)<25);
    if(dp)tiles.push(tile('Dernier trimestre',plain(pct(Q.total[dl]/Q.total[dp]-1,1,true)),`chiffre d'affaires vs même trimestre ${dp.slice(0,4)} · ${plain(money(Q.total[dl]))}`));}
  return tiles.length?`<div class="ktiles kn" role="table">${KHN()}${tiles.join('')}</div>`:'';
}
function opsFmt(sr){return v=>{if(nul(v))return D;if(sr.pct)return v.toLocaleString(LOC,{maximumFractionDigits:2})+PSP+'%';
  if(sr.money)return Math.abs(v)>=1e5?money(v):`${(v*fxv()).toLocaleString(LOC,{maximumFractionDigits:2})} ${st.ccy==='EUR'?'€':'$'}`;
  const a=Math.abs(v);return a>=1e9?mUnit(fr(v/1e9,2),'Md','bn',''):a>=1e6?mUnit(fr(v/1e6,1),'M','m',''):a>=1e5?mUnit(fr(v/1e3,0),'k','k',''):v.toLocaleString(LOC,{maximumFractionDigits:2});};}
function opsSection(c){
  const O=c.ops;if(!O||!O.length) return '';
  const cards=O.slice(0,12).map(sr=>{const P=Object.keys(sr.data).sort(),v=P.map(d=>sr.data[d]),f=opsFmt(sr),dl=P[P.length-1],
      dp=P.find(d=>Math.abs((new Date(dl)-new Date(d))/864e5-365)<25),yo=dp&&sr.data[dp]>0&&!sr.pct?sr.data[dl]/sr.data[dp]-1:null;
    const h=hcols({labels:P.map(qLbl),vals:v,fmt:f,title:orig(esc(sr.label),'en',1),tth:orig(esc(sr.label),'en',1),nocagr:true,color:'var(--bar-2)'});
    return yo===null?h:h.replace('</span></div><svg',`</span><span class="mut">${plain(pct(yo,1,true))} sur un an</span></div><svg`);}).join('');
  return `<div class="gtitle">Indicateurs d'activité</div>
    <div class="charts2">${cards}</div>
    `;
}
function bizTab(c){
  if(!c.seg) return `<div class="card"><h4>Activités &amp; ventes</h4><p class="mut" style="margin:0">${c.index==='SP500'?
    "Cette société ne publie pas de ventilation exploitable de son chiffre d'affaires dans ses rapports à la SEC (cas fréquent des banques, assureurs et sociétés mono-activité).":
    "Ventilation non disponible pour cette société : son rapport annuel au format européen (ESEF) n'est pas référencé, ou ses tableaux sectoriels n'ont pas pu être lus de façon fiable (la somme des lignes doit retomber exactement sur le chiffre d'affaires publié). Les sociétés suisses et britanniques, hors du dispositif ESEF, sont rarement couvertes."}</p>
    <p class="mut" style="margin:8px 0 0">Voir l'onglet <a class="lnk" data-dtab="hist">Historique &amp; croissance</a> pour l'évolution du chiffre d'affaires total, et <a class="lnk" data-dtab="sk">KPI sectoriels</a>.</p></div>${opsSection(c)}`;
  const S=c.seg;
  const srcTxt=S.src==='esef'?`d'après le rapport financier annuel ${S.A_date.slice(0,4)} (format européen ESEF)${S.cur&&S.cur!=='USD'?`, publié en ${S.cur}`:''}`:`d'après ${S.A_date?'le rapport annuel 10-K':''}${S.A_date&&S.Q_date?' et ':''}${S.Q_date?'le dernier rapport trimestriel 10-Q':''} déposés à la SEC`;
  return `<div class="gtitle">Activités &amp; ventes <span class="mut" style="text-transform:none;letter-spacing:0;font-weight:500">· ${srcTxt}</span></div>
    ${bizKpis(c)}
    ${opsSection(c)}
    <div class="dgrid" style="margin-top:12px">
    ${bizCard(c,'products','Chiffre d\'affaires par produit et service')}
    ${bizCard(c,'segments','Chiffre d\'affaires par division')}
    ${bizCard(c,'geo','Chiffre d\'affaires par zone géographique')}
    </div>`;
}

/* ============ historique long (10 ans) & dépenses ============ */
const HC={cogs:'#a7adb7',rd:'#4a6fa5',sm:'#8e4a74',ga:'#c4ad86',sga:'#8e4a74',oth:'#cdd1d8',op:'#2f8a78',capex:'#9db8d9',acq:'#6b7a3a',div:'#d09a3c',buyback:'#2f8a78',
  gm:'#6b7a3a',om:'#4a6fa5',nm:'#d09a3c',fm:'#2f8a78',roe:'#4a6fa5',roic:'#d09a3c',eq:'#4a6fa5',debt:'#8e4a74',cash:'#2f8a78',sbc:'#6b7a3a'};
const epsF=v=>nul(v)?D:`${fr(v*fxv(),2)} ${st.ccy==='EUR'?'€':'$'}`, shF=v=>nul(v)?D:v>=1e9?mUnit(fr(v/1e9,2),'Md','bn',''):mUnit(fr(v/1e6,0),'M','m','');
const hv=(X,k)=>X[k]||X.y.map(()=>null);
const moneyS=v=>{if(nul(v))return D;v*=fxv();const a=Math.abs(v),u=st.ccy==='EUR'?'€':'$',z=x=>x===0?0:x;return a>=1e12?mUnit(fr(v/1e12,1),'T','tn',u):a>=1e9?mUnit(fr(z(Math.round(v/1e9)),0),'Md','bn',u):a>=1e6?mUnit(fr(z(Math.round(v/1e6)),0),'M','m',u):mUnit(fr(z(Math.round(v)),0),'','',u);};
const hsafe=(a,b)=>!nul(a)&&!nul(b)&&b!==0?a/b:null;
function hDerive(H){
  const A=JSON.parse(JSON.stringify(H.A)),n=A.y.length,g=k=>hv(A,k);
  const sga=g('sga').map((v,i)=>!nul(g('sm')[i])&&!nul(g('ga')[i])?null:v);
  A._sm=g('sm').map((v,i)=>!nul(v)&&!nul(g('ga')[i])?v:null); A._ga=g('ga').map((v,i)=>!nul(v)&&!nul(g('sm')[i])?v:null);
  A._sga=sga.map((v,i)=>!nul(v)?v:(nul(A._sm[i])&&!nul(g('sm')[i])?g('sm')[i]:nul(A._sm[i])&&!nul(g('ga')[i])?g('ga')[i]:null));
  A.gm=g('gp').map((v,i)=>hsafe(v,g('rev')[i])); A.om=g('op').map((v,i)=>hsafe(v,g('rev')[i]));
  A.nm=g('ni').map((v,i)=>hsafe(v,g('rev')[i])); A.fm=g('fcf').map((v,i)=>hsafe(v,g('rev')[i]));
  A.roe=g('ni').map((v,i)=>{const e=g('eq')[i],e0=i?g('eq')[i-1]:null,m=!nul(e0)&&!nul(e)?(e+e0)/2:e;return !nul(m)&&m>0?hsafe(v,m):null;});
  A.roic=g('op').map((v,i)=>{if(nul(v))return null;const t=g('tax')[i],ni=g('ni')[i];let tr=!nul(t)&&!nul(ni)&&ni+t>0?t/(ni+t):.21;tr=Math.min(Math.max(tr,0),.35);
    const ic=(g('eq')[i]??null)===null?null:g('eq')[i]+(g('debt')[i]||0)-(g('cash')[i]||0);return !nul(ic)&&ic>0?v*(1-tr)/ic:null;});
  A.ret=g('div').map((v,i)=>nul(v)&&nul(g('buyback')[i])?null:(v||0)+(g('buyback')[i]||0));
  return A;
}
/*HVIEW>*/
// Étiquettes d'axe : années abrégées au-delà de 8 points, une étiquette sur « pas » au-delà de 12 (la dernière toujours)
const hYL=(ys,N)=>{const st=N>12?Math.ceil(N/10):1;return ys.map((y,i)=>(N-1-i)%st?'':N>8&&/^\d{4}$/.test(String(y))?"'"+String(y).slice(2):String(y));};
const HSPANS=[5,10,20];
// Vue de l'historique : exercices (A) ou trimestres (Q) sur les « span » dernières années
function hView(A,Q,per,span,qlab){
  const nq=Q&&Q.end?Q.end.length:0;
  if(per==='Q'&&nq>=4){
    const k=Math.max(0,nq-span*4),V={q:true,y:Q.end.slice(k).map(qlab),end:Q.end.slice(k)};
    const sl=x=>(Q[x]||Q.end.map(()=>null)).slice(k);
    ['rev','gp','op','ni','eps','ocf','capex','fcf','div','buyback','rd','sga'].forEach(x=>V[x]=sl(x));
    const r=(a,b)=>!nul(a)&&!nul(b)&&b>0?a/b:null;
    V.gm=V.gp.map((v,i)=>r(v,V.rev[i]));V.om=V.op.map((v,i)=>r(v,V.rev[i]));V.nm=V.ni.map((v,i)=>r(v,V.rev[i]));V.fm=V.fcf.map((v,i)=>r(v,V.rev[i]));
    V.ret=V.div.map((v,i)=>nul(v)&&nul(V.buyback[i])?null:(v||0)+(V.buyback[i]||0));
    V.avail=nq; return V;
  }
  const n=A.y.length,k=Math.max(0,n-span),V={q:false};
  Object.keys(A).forEach(x=>{V[x]=Array.isArray(A[x])&&A[x].length===n?A[x].slice(k):A[x];});
  V.avail=n; return V;
}
// Croissance sur un an d'un trimestre (même trimestre l'année précédente)
function qYoYv(v,i){const a=v[i],b=i>=4?v[i-4]:null;return !nul(a)&&!nul(b)&&a>0&&b>0?a/b-1:null;}
/*<HVIEW*/
function hcols(o){
  const v=o.vals||[],N=v.length;
  if(!N||v.every(nul)) return o.opt&&!o.ctl?'':`${hOpen(o)}<div class="ct">${o.title}</div>${o.ctl||''}<div class="mut">Données indisponibles.</div></div>`;
  const W=520,H=190,top=22,bot=24,sl=W/N,bw=Math.min(54,sl*.62);
  const nums=v.filter(x=>!nul(x)),mx=Math.max(...nums,0),mn=Math.min(...nums,0),rng=(mx-mn)||1,y=x=>top+(mx-x)/rng*(H-top-bot);
  const L=hYL(o.labels,N);let g=`<line x1="0" x2="${W}" y1="${y(0)}" y2="${y(0)}" stroke="var(--border-2)"/>`;
  const tid=ttReg(i=>{const x=v[i],p=i?v[i-1]:null,ch=!nul(x)&&!nul(p)&&p>0&&x>0?x/p-1:null;return `<div class="h">${o.tth||esc(plain(o.title))} · ${esc(String(o.labels[i]))}</div><b>${plain(o.fmt(x))}</b>${nul(ch)?'':`<div class="r">${plain(pct(ch,1,true))} par rapport à ${esc(String(o.labels[i-1]))}</div>`}`;});
  const fi0=v.findIndex(x=>!nul(x)),im=v.indexOf(Math.max(...nums)),show=new Set([fi0,N-1]);
  if(im-fi0>1&&N-1-im>1) show.add(im);
  v.forEach((x,i)=>{const X=i*sl+(sl-bw)/2;g+=`<text x="${X+bw/2}" y="${H-6}" font-size="12" text-anchor="middle" fill="var(--text-3)">${esc(L[i])}</text>`;if(nul(x))return;
    const y0=y(Math.max(x,0)),h=Math.max(1.5,Math.abs(y(x)-y(0)));
    g+=`<rect x="${X}" y="${x>=0?y0:y(0)}" width="${bw}" height="${h}" rx="3" fill="${x<0?'var(--critical)':o.color||(i===N-1?'var(--bar)':'var(--bar-2)')}"${ttAttr(tid,i)}></rect>`;
    if(show.has(i)) g+=`<text x="${Math.min(Math.max(X+bw/2,30),W-30)}" y="${x>=0?y0-6:y(x)+14}" font-size="12" font-weight="600" text-anchor="middle" fill="var(--text)">${plain(o.fmt(x))}</text>`;});
  if(o.from>0&&o.from<N) g+=`<line x1="${o.from*sl}" x2="${o.from*sl}" y1="${top-8}" y2="${H-bot}" stroke="var(--text-3)" stroke-dasharray="3 3"><title>Rupture de périmètre : exercices non comparables de part et d'autre</title></line>`;
  const r=o.nocagr?null:gcagr(v,o.labels,o.from||0),cg=r?r.g:null;
  return `${hOpen(o)}<div class="ct"><span>${o.title} ${o.g?qi(o.g):''}</span>${nul(cg)?'':`<span class="mut" title="Croissance annuelle moyenne de ${r.from} à ${r.to}">${plain(pct(cg,1,true))} par an${o.from>0?` depuis ${r.from}`:''}</span>`}</div>${o.ctl||''}<svg viewBox="0 0 ${W} ${H}" width="100%" role="img">${g}</svg>${o.help?`<div class="help">${o.help}</div>`:''}</div>`;
}
function hlines(o){
  const S=o.series.filter(s=>s.v&&s.v.some(x=>!nul(x))),N=o.labels.length;
  if(!S.length) return o.opt&&!o.ctl?'':`${hOpen(o)}<div class="ct">${o.title}</div>${o.ctl||''}<div class="mut">Données indisponibles.</div></div>`;
  const W=o.w||520,H=o.w>520?260:200,top=14,bot=24,lp=58,rp=10,nums=S.flatMap(s=>s.v.filter(x=>!nul(x)));
  let mx=Math.max(...nums,0),mn=Math.min(...nums,0);if(o.clip){mx=Math.min(mx,o.clip);mn=Math.max(mn,-o.clip);}
  if(o.nozero){const a=Math.min(...nums),b=Math.max(...nums),pad=(b-a)*.08||Math.abs(b)*.05||1;mn=a-pad;mx=b+pad;} // échelle resserrée (valeurs loin de 0)
  const rng=(mx-mn)||1;
  const x=i=>lp+(N===1?0:i*(W-lp-rp)/(N-1)),y=v=>top+(mx-Math.max(Math.min(v,mx),mn))/rng*(H-top-bot),L=o.lab||hYL(o.labels,N);
  const tid=ttReg((i,j)=>`<div class="h">${esc(plain(o.title))} · ${esc(String(o.labels[i]))}</div><div class="tt">${S.map((s,k)=>nul(s.v[i])?'':`<div class="tr${k===j?' on':''}"><i style="background:${s.c}"></i><span>${esc(s.n)}</span><b>${plain(o.fmt(s.v[i]))}</b><em></em></div>`).join('')}</div>`);
  let g='';[mn,(mn+mx)/2,mx].forEach(t=>{g+=`<line x1="${lp}" x2="${W-rp}" y1="${y(t)}" y2="${y(t)}" stroke="var(--border)" ${t===mn||t===mx?'':'stroke-dasharray="2 3"'}/><text x="${lp-6}" y="${y(t)+4}" font-size="11" text-anchor="end" fill="var(--text-3)">${plain((o.axis||o.fmt)(t,0))}</text>`;});
  if(mn<0&&mx>0) g+=`<line x1="${lp}" x2="${W-rp}" y1="${y(0)}" y2="${y(0)}" stroke="var(--border-2)"/>`;
  if(o.band) g+=`<rect x="${lp}" width="${W-lp-rp}" y="${y(o.band.hi)}" height="${Math.max(1,y(o.band.lo)-y(o.band.hi))}" fill="var(--accent)" opacity=".13"/><line x1="${lp}" x2="${W-rp}" y1="${y(o.band.avg)}" y2="${y(o.band.avg)}" stroke="var(--text-2)" stroke-width="1.5" stroke-dasharray="6 4"/>`;
  L.forEach((l,i)=>{g+=`<text x="${x(i)}" y="${H-6}" font-size="12" text-anchor="middle" fill="var(--text-3)">${esc(l)}</text>`;});
  S.forEach(s=>{let d='',pen=false;s.v.forEach((v,i)=>{if(nul(v)){pen=false;return;}d+=`${pen?'L':'M'}${x(i).toFixed(1)},${y(v).toFixed(1)}`;pen=true;});
    g+=`<path d="${d}" fill="none" stroke="${s.c}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>`;
    s.v.forEach((v,i)=>{if(nul(v))return;g+=`<circle cx="${x(i)}" cy="${y(v)}" r="${N>60?0:N>24?1.6:3.2}" fill="${s.c}" stroke="var(--surface)" stroke-width="1.5"/><circle cx="${x(i)}" cy="${y(v)}" r="9" fill="transparent"${ttAttr(tid,i,S.indexOf(s))}></circle>`;});});
  const last=S.map(s=>{const i=s.v.map((v,j)=>nul(v)?-1:j).reduce((a,b)=>Math.max(a,b),-1);return i<0?'':`<span><i style="background:${s.c}"></i>${esc(s.n)} <b>${plain(o.fmt(s.v[i]))}</b></span>`;}).join('');
  return `${hOpen(o)}<div class="ct"><span>${o.title} ${o.g?qi(o.g):''}</span></div>${o.ctl||''}<div class="leg" style="margin:2px 0 4px">${last}${o.band?`<span><i class="lgd"></i><span>Moyenne</span> <b>${plain(o.fmt(o.band.avg))}</b></span><span><i class="lgb"></i><span>Zone habituelle</span> <b>${plain(o.fmt(o.band.lo))} – ${plain(o.fmt(o.band.hi))}</b></span>`:''}</div><svg viewBox="0 0 ${W} ${H}" width="100%" role="img"${o.aria?` aria-label="${esc(o.aria)}"`:''}>${g}</svg>${o.help?`<div class="help">${o.help}</div>`:''}</div>`;
}
function hstack(o){
  const P=o.parts.filter(p=>p.v&&p.v.some(x=>!nul(x)&&x>0)),N=o.labels.length;
  if(!P.length) return o.opt&&!o.ctl?'':`${hOpen(o)}<div class="ct">${o.title}</div>${o.ctl||''}<div class="mut">Données indisponibles.</div></div>`;
  const W=520,H=210,top=22,bot=24,sl=W/N,bw=Math.min(54,sl*.62),L=hYL(o.labels,N);
  const tot=o.labels.map((_,i)=>P.reduce((s,p)=>s+(p.v[i]>0?p.v[i]:0),0)),lv=o.line?o.line.v:[],mx=Math.max(...tot,...lv.filter(x=>!nul(x)),0)||1,y=v=>(H-top-bot)*v/mx;
  const tid=ttReg((i,j)=>segTip(o.labels[i],P.map(p=>({n:p.n,c:p.c,v:p.v[i]})),j,o.pctOf?o.pctOf[i]:tot[i],o.pctOf?'du chiffre d\'affaires':'du total',o.fmt));
  let g=`<line x1="0" x2="${W}" y1="${H-bot}" y2="${H-bot}" stroke="var(--border-2)"/>`;
  o.labels.forEach((lb,i)=>{const X=i*sl+(sl-bw)/2;let yy=H-bot;
    P.forEach((p,j)=>{const v=p.v[i];if(!(v>0))return;const h=y(v);yy-=h;g+=`<rect x="${X}" y="${yy}" width="${bw}" height="${Math.max(h-1.5,.8)}" rx="2" fill="${p.c}"${ttAttr(tid,i,j)}></rect>`;});
    g+=`<text x="${X+bw/2}" y="${H-6}" font-size="12" text-anchor="middle" fill="var(--text-3)">${esc(L[i])}</text>`;
    if((i===N-1||i===0)&&tot[i]>0) g+=`<text x="${Math.min(Math.max(X+bw/2,30),W-30)}" y="${yy-6}" font-size="12" font-weight="600" text-anchor="middle" fill="var(--text)">${plain(o.fmt(tot[i]))}</text>`;});
  if(o.line){let d='',pen=false;lv.forEach((v,i)=>{if(nul(v)){pen=false;return;}const X=i*sl+sl/2,Y=H-bot-y(Math.max(v,0));d+=`${pen?'L':'M'}${X},${Y}`;pen=true;});
    g+=`<path d="${d}" fill="none" stroke="var(--text)" stroke-width="2" stroke-dasharray="5 3"/>`;
    lv.forEach((v,i)=>{if(nul(v))return;const X=i*sl+sl/2,Y=H-bot-y(Math.max(v,0));g+=`<circle cx="${X}" cy="${Y}" r="3.2" fill="var(--text)" stroke="var(--surface)" stroke-width="1.5"><title>${esc(o.line.n)} · ${esc(String(o.labels[i]))} : ${plain(o.fmt(v))}</title></circle>`;});}
  const leg=P.map(p=>`<span><i style="background:${p.c}"></i>${esc(p.n)}</span>`).join('')+(o.line?`<span><i style="background:none;border-top:2px dashed var(--text);height:0;border-radius:0;vertical-align:3px"></i>${esc(o.line.n)}</span>`:'');
  return `${hOpen(o)}<div class="ct"><span>${o.title} ${o.g?qi(o.g):''}</span></div>${o.ctl||''}<div class="leg" style="margin:2px 0 4px">${leg}</div><svg viewBox="0 0 ${W} ${H}" width="100%" role="img">${g}</svg>${o.help?`<div class="help">${o.help}</div>`:''}</div>`;
}
function htable(labels,rows){
  return `<div class="card full" style="overflow-x:auto"><table class="biztab htab"><thead><tr><th class="l">En ${st.ccy==='EUR'?'euros':'dollars'}</th>${labels.map(l=>`<th>${esc(String(l))}</th>`).join('')}</tr></thead><tbody>${
    rows.filter(r=>r[1]&&r[1].some(x=>!nul(x))).map(([n,v,f,sep])=>`<tr${sep?' class="sep"':''}><td class="l">${n}</td>${v.map(x=>`<td class="num">${nul(x)?D:plain(f(x))}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
}
function hSrc(H){
  const A=H.A,n=A.y.length;
  const s=H.src==='sec'?'rapports annuels 10-K et trimestriels 10-Q déposés à la SEC':H.src==='yf+esef'?`Yahoo Finance (exercices récents) et premiers rapports annuels au format européen ESEF (${A.y[0]}-2021)`:'Yahoo Finance (états financiers publiés)';
  return `${n} ${plur(n,'exercice')}, ${A.y[0]} à ${A.y[n-1]} · ${s}${H.cur&&H.cur!=='USD'?`, publiés en ${H.cur}`:''}`;
}
const hNo=c=>`<div class="card"><h4>Historique</h4><p class="mut" style="margin:0">Historique des comptes indisponible pour ce titre.</p></div>`;
function hTile(l,v,sub){return `<div class="kt" role="row"><div class="kl" role="rowheader">${l}</div><div role="cell" class="kv2">${v}</div><div class="ks" role="cell"><span>${sub||''}</span></div></div>`;}
const cagr=(v,ys,s)=>gcagr(v,ys,s);
const hmean=v=>{const a=v.filter(x=>!nul(x));return a.length?a.reduce((s,x)=>s+x,0)/a.length:null;};
const hsum=v=>{const a=v.filter(x=>!nul(x));return a.length?a.reduce((s,x)=>s+x,0):null;};
function histNotes(c){ // D2 / D3 / D4 : avertissements de comparabilité
  const H=c.hist||{},fl=H.flags||{},out=[],ys=(H.A||{}).y||[],br=(fl.breaks||[]).filter(b=>ys.includes(b));
  if(br.length){const b=br[br.length-1];out.push(`<b>Rupture de périmètre${br.length>1?'s':''} en ${br.join(', ')}</b> (scission, cession ou fusion : les comptes ont été retraités ensuite). Les exercices antérieurs à ${b} ne sont pas comparables ; les croissances moyennes sont calculées depuis ${b} (trait pointillé sur les graphiques).`);}
  (fl.gaps||[]).forEach(([a,b])=>out.push(`<b>${b-a-1>1?`Exercices ${a+1} à ${b-1} manquants`:`Exercice ${a+1} manquant`}</b> : aucune croissance moyenne n'est calculée à travers ce trou.`));
  if(c.rev_neg||(fl.rev_neg||[]).length) out.push(`<b>Chiffre d'affaires négatif publié${(fl.rev_neg||[]).length?` en ${fl.rev_neg.join(', ')}`:''}</b> : chez les assureurs et les holdings, les produits incluent les variations de valeur des placements, qui peuvent être négatives. Ce montant n'est pas affiché et la croissance du chiffre d'affaires n'est pas calculée.`);
  return out.length?`<div class="dnote">${out.map(x=>`<div>${x}</div>`).join('')}</div>`:'';
}
const evNote=c=>c.sector==='Finance'?`<div class="dnote"><div>Valeur d'entreprise et multiples VE non calculés pour les financières : la dette et la trésorerie font partie de leur activité (dépôts, prêts), la VE n'a pas de sens. La valorisation se lit au PER et au cours / actif net.</div></div>`:'';
function growthKpis(c){ // indicateurs actuels (ex-onglet « Croissance & rentabilité »)
  const sub=t=>`<span class="mut" style="text-transform:none;letter-spacing:0;font-weight:500">${t}</span>`;
  return `<div><div class="gtitle">Croissance</div>
    <div class="ktiles" role="table">${KH()}${ktile(c,'rev_growth','Croissance du CA (1 an)',pctS)}${ktile(c,'rev_cagr3','CA : croissance annuelle 3 ans',pctS)}${ktile(c,'eps_growth','Croissance du BPA',pctS)}${ktile(c,'ni_cagr3','Bénéfice : croissance 3 ans',pctS)}${ktile(c,'eps_fwd_growth','Croissance BPA attendue',pctS)}${ktile(c,'rule40','Règle des 40',pctS)}</div>
    </div><div><div class="gtitle">Rentabilité</div>
    <div class="ktiles" role="table">${KH()}${ktile(c,'roic','ROIC',v=>pct(v))}${ktile(c,'roe','ROE',v=>pct(v))}${ktile(c,'roa','ROA',v=>pct(v))}${ktile(c,'gross_margin','Marge brute',v=>pct(v))}${ktile(c,'op_margin','Marge opérationnelle',v=>pct(v))}${ktile(c,'net_margin','Marge nette',v=>pct(v))}${ktile(c,'fcf_margin','Marge FCF',v=>pct(v))}${ktile(c,'fcf_conv','Conversion FCF / bénéfice',v=>pct(v,0))}${ktile(c,'rd_intensity','Intensité R&D',v=>pct(v))}</div></div>`;
}
const hOpen=o=>`<div class="chartc"${o.hk?` data-hk="${o.hk}"`:''}>`;
/*HCTL>*/
// Réglages propres à chaque graphique : période (années / trimestres) et horizon (5, 10, 20 ans), mémorisés par graphique
// (fonctions déclarées : hvLoad sert dès l'initialisation de « st », avant cette ligne)
function hchKeys(){return ['rev','ni','eps','fcf','mrg','roe','bil','sh','ret','tab'];}
function hAOnly(k){return ['roe','bil','sh'].includes(k);}
function hvLoad(raw){let o={};try{o=JSON.parse(raw||'{}')||{};}catch(e){}const r={};
  hchKeys().forEach(k=>{const x=o[k];if(x&&typeof x==='object')r[k]={p:pick(x.p,['A','Q'],'A'),s:+pick(String(x.s),['5','10','20'],'10')};});return r;}
function hvGet(hv,k){const x=hv[k]||{};return {p:hAOnly(k)?'A':(x.p||'A'),s:x.s||10};}
function hCtl(k,cfg,nq){
  const b=(a,v,l,on,dis,tt)=>`<button data-${a}="${v}" class="${on?'on':''}"${dis?` disabled title="${tt}"`:''}>${l}</button>`,ao=hAOnly(k);
  return `<div class="hctl"><div class="hseg" role="group" aria-label="Période">${b('hper','A','Années',cfg.p==='A')}${b('hper','Q','Trimestres',cfg.p==='Q',ao||nq<4,ao?'Donnée annuelle uniquement':'Comptes trimestriels non disponibles pour ce titre')}</div>`+
    `<div class="hseg" role="group" aria-label="Horizon">${HSPANS.map(y=>b('hspan',y,y+' ans',cfg.s===y)).join('')}</div></div>`;
}
/*<HCTL*/
function hAvailTxt(V,span,H){ // ce qui manque par rapport à l'horizon demandé (texte court sous le graphique)
  if(V.q){if(V.avail/4>=span)return '';return `${V.avail} trimestres disponibles (depuis ${esc(V.y[0])}).`;}
  if(V.avail>=span) return '';
  return `${V.avail} ${plur(V.avail,'exercice')} disponible${V.avail>1?'s':''} (depuis ${esc(String(V.y[0]))}) : ${H.src==='sec'?'les dépôts SEC lisibles automatiquement ne remontent pas plus loin.':'les comptes européens lisibles gratuitement commencent avec les rapports ESEF (2019-2020).'}`;
}
function histPart(k,c){ // un graphique (ou le tableau) de l'onglet, avec ses propres réglages
  const H=c.hist,A=hDerive(H),nq=(H.Q&&H.Q.end||[]).length,cfg=hvGet(st.hv,k);
  const V=hView(A,H.Q,cfg.p,cfg.s,qLbl),ys=V.y,g=x=>V[x]||ys.map(()=>null),Q=V.q,s0=Q?0:histStart(ys,H.flags);
  const hp=t=>t||'',o={labels:ys,from:s0,nocagr:Q,hk:k,ctl:hCtl(k,cfg,nq)};
  switch(k){
    case 'rev': return hcols({...o,g:'h_rev',vals:g('rev'),fmt:money,title:"Chiffre d'affaires"+(Q?' trimestriel':''),help:hp()});
    case 'ni': return hcols({...o,g:'h_ni',vals:g('ni'),fmt:money,title:'Bénéfice net (part du groupe)'+(Q?' trimestriel':''),help:hp()});
    case 'eps': return hcols({...o,g:'h_eps',vals:g('eps'),fmt:epsF,title:'Bénéfice par action dilué',help:hp(H.src==='sec'?(Q?'Trimestres antérieurs à la dernière division d\'actions non affichés (non retraités dans les dépôts SEC).':''):'')});
    case 'fcf': return hcols({...o,g:'h_fcf',vals:g('fcf'),fmt:money,title:'Free cash-flow',help:hp()});
    case 'mrg': return hlines({...o,g:'h_mrg',title:'Marges',fmt:(v,d=1)=>pct(v,d),clip:1.5,series:[{n:'Brute',v:V.gm,c:HC.gm},{n:'Opérationnelle',v:V.om,c:HC.om},{n:'Nette',v:V.nm,c:HC.nm},{n:'FCF',v:V.fm,c:HC.fm}],help:hp()});
    case 'roe': return hlines({...o,g:'h_roe',title:'Rentabilité du capital',fmt:(v,d=1)=>pct(v,d),clip:2,series:[{n:'ROE',v:V.roe,c:HC.roe},{n:'ROIC',v:V.roic,c:HC.roic}],help:hp()});
    case 'bil': return hlines({...o,g:'h_bil',title:'Bilan',fmt:(v)=>money(v),axis:moneyS,series:[{n:'Fonds propres',v:g('eq'),c:HC.eq},{n:'Dette financière',v:g('debt'),c:HC.debt},{n:'Trésorerie',v:g('cash'),c:HC.cash}],help:hp()});
    case 'sh': return hcols({...o,g:'h_sh',vals:g('sh'),fmt:shF,title:"Nombre d'actions (dilué, moyen)",nocagr:true,color:'var(--bar-2)',help:hp()});
    case 'ret': return hstack({...o,g:'h_ret',title:'Rendu aux actionnaires',fmt:money,parts:[{n:'Dividendes',v:g('div'),c:HC.div},{n:'Rachats d\'actions',v:g('buyback'),c:HC.buyback}],line:{n:'Free cash-flow',v:g('fcf')},help:hp()});
    case 'tab': {
      const unit=Q?'trimestre':'exercice';
      const growthRow=g('rev').map((v,i)=>Q?qYoYv(g('rev'),i):i&&!nul(v)&&g('rev')[i-1]>0&&v>0&&ys[i]-ys[i-1]===1&&!((H.flags||{}).breaks||[]).includes(ys[i])?v/g('rev')[i-1]-1:null);
      const rows=[["Chiffre d'affaires",g('rev'),money],[Q?'Croissance sur un an':'Croissance',growthRow,v=>pct(v,1,true)],['Marge brute',V.gm,v=>pct(v,1)],
        ['Résultat opérationnel',g('op'),money,1],['Marge opérationnelle',V.om,v=>pct(v,1)],['Bénéfice net',g('ni'),money,1],['Marge nette',V.nm,v=>pct(v,1)],['BPA dilué',g('eps'),epsF],
        ['Flux de trésorerie opérationnel',g('ocf'),money,1],['Capex',g('capex'),money],['Free cash-flow',g('fcf'),money],['Dividendes versés',g('div'),money],['Rachats d\'actions',g('buyback'),money]];
      if(!Q) rows.push(['Total actif',g('assets'),money,1],['Fonds propres',g('eq'),money],['Dette financière',g('debt'),money],['Trésorerie',g('cash'),money],['Goodwill',g('gw'),money],
        ['ROE',V.roe,v=>pct(v,1),1],['ROIC',V.roic,v=>pct(v,1)],["Nombre d'actions",g('sh'),shF]);
      return `<div data-hk="tab"><div class="gtitle hgt"><span>Tableau détaillé</span>${o.ctl}</div>${htable(ys,rows)}
        </div>`;}
  }
  return '';
}
function histTab(c){
  const H=c.hist; if(!H||!H.A||!H.A.y) return `<div class="kcols">${growthKpis(c)}</div>`+hNo(c);
  const A=hDerive(H),V=hView(A,H.Q,'A',10,qLbl),ys=V.y,g=k=>V[k]||ys.map(()=>null),s0=histStart(ys,H.flags),t=[];
  const r=cagr(g('rev'),ys,s0),e=cagr(g('eps'),ys,s0),sh=g('sh'),si=sh.findIndex((x,i)=>i>=s0&&!nul(x));
  if(r) t.push(hTile("Chiffre d'affaires",plain(pct(r.g,1,true))+' / an',`croissance moyenne ${r.from}-${r.to}`));
  if(e) t.push(hTile('Bénéfice par action',plain(pct(e.g,1,true))+' / an',`croissance moyenne ${e.from}-${e.to}`));
  const om=hmean(V.om);if(!nul(om)) t.push(hTile('Marge opérationnelle',plain(pct(om,1)),`moyenne sur ${V.om.filter(x=>!nul(x)).length} ${plur(V.om.filter(x=>!nul(x)).length,'an')} · dernière ${plain(pct(V.om[ys.length-1],1))}`));
  const roe=hmean(V.roe);if(!nul(roe)) t.push(hTile('ROE moyen',plain(pct(roe,1)),`rentabilité des fonds propres, ${ys[0]}-${ys[ys.length-1]}`));
  const fs=hsum(g('fcf'));if(!nul(fs)) t.push(hTile('Free cash-flow cumulé',plain(money(fs)),`sur ${g('fcf').filter(x=>!nul(x)).length} ${plur(g('fcf').filter(x=>!nul(x)).length,'exercice')}`));
  if(si>=0&&!nul(sh[sh.length-1])&&si<sh.length-1) t.push(hTile("Nombre d'actions",plain(pct(sh[sh.length-1]/sh[si]-1,1,true)),`de ${ys[si]} à ${ys[ys.length-1]} (${sh[sh.length-1]<sh[si]?'rachats nets':'dilution'})`));
  const rt=hsum(V.ret);if(!nul(rt)&&rt>0) t.push(hTile('Rendu aux actionnaires',plain(money(rt)),'dividendes + rachats d\'actions cumulés'));
  return `${histNotes(c)}<div class="kcols k3">${growthKpis(c)}
    <div><div class="gtitle">Historique des comptes</div>
    <div class="ktiles kn" role="table">${KHN()}${t.join('')}</div><div class="help"><span>Source</span> <span>· ${hSrc(H)}</span></div></div></div>

    <div class="charts2" style="margin-top:12px">${hchKeys().filter(k=>k!=='tab').map(k=>histPart(k,c)).join('')}</div>
    ${histPart('tab',c)}`;
}
function expTab(c){
  const H=c.hist;if(!H||!H.A||!H.A.y) return hNo(c);
  const A=hDerive(H),ys=A.y,g=k=>hv(A,k),rev=g('rev'),Q=H.Q||{};
  const useSplit=A._sm.some(x=>!nul(x));
  const opx=useSplit?[{n:'Marketing & ventes',v:A._sm,c:HC.sm},{n:'Frais généraux & administratifs',v:A._ga,c:HC.ga}]:[{n:'Frais commerciaux, généraux & administratifs',v:A._sga,c:HC.sga}];
  const oth=rev.map((r,i)=>{if(nul(r)||nul(g('op')[i]))return null;const known=[g('cogs')[i],g('rd')[i],...opx.map(p=>p.v[i])].reduce((s,v)=>s+(v||0),0);const o=r-known-Math.max(g('op')[i],0);return o>r*.005?o:null;});
  const hasCost=!g('cogs').every(nul)||!g('rd').every(nul)||!A._sga.every(nul)||useSplit;
  const pr=(v)=>v.map((x,i)=>hsafe(x,rev[i]));
  const rd=g('rd'),t=[],li=ys.length-1;
  const tl=(k,l,sub)=>{const v=g(k)[li];if(!nul(v)) t.push(hTile(l,plain(money(v)),sub));};
  if(!nul(rd[li])){const cg=cagr(rd,ys,histStart(ys,H.flags));t.push(hTile('R&D '+ys[li],plain(money(rd[li])),`${plain(pct(hsafe(rd[li],rev[li]),1))} du CA${cg?` · ${plain(pct(cg.g,1,true))} / an depuis ${cg.from}`:''}`));}
  const sgaL=useSplit?A._sm.map((v,i)=>nul(v)?null:v+(A._ga[i]||0)):A._sga;
  if(!nul(sgaL[li])) t.push(hTile('Frais commerciaux & généraux',plain(money(sgaL[li])),`${plain(pct(hsafe(sgaL[li],rev[li]),1))} du CA`));
  if(!nul(g('capex')[li])) t.push(hTile('Investissements (capex) '+ys[li],plain(money(g('capex')[li])),`${plain(pct(hsafe(g('capex')[li],rev[li]),1))} du CA${!nul(g('da')[li])?` · ${(g('capex')[li]/g('da')[li]).toFixed(1).replace('.',',')}× les amortissements`:''}`));
  if(!nul(g('sbc')[li])) t.push(hTile('Rémunération en actions',plain(money(g('sbc')[li])),`${plain(pct(hsafe(g('sbc')[li],rev[li]),1))} du CA`));
  const inv=hsum(rd.map((v,i)=>(v||0)+(g('capex')[i]||0)+(g('acq')[i]||0)));
  if(inv) t.push(hTile('Investi au total',plain(money(inv)),`R&D + capex + acquisitions, ${ys[0]}-${ys[li]}`));
  const qx=Q.end||[],qL=qx.map(qLbl);
  return `<div class="gtitle">Dépenses &amp; investissements <span class="mut" style="text-transform:none;letter-spacing:0;font-weight:500">· ${hSrc(H)}</span></div>${histNotes(c)}
    <div class="ktiles kn" role="table">${KHN()}${t.join('')}</div>
    <div class="charts2" style="margin-top:12px">
      ${hasCost?hstack({opt:1,labels:ys,title:"Où va le chiffre d'affaires",g:'h_cost',fmt:money,pctOf:rev,parts:[{n:'Coût des ventes',v:g('cogs'),c:HC.cogs},{n:'R&D',v:rd,c:HC.rd},...opx,{n:'Autres charges',v:oth,c:HC.oth},{n:'Résultat opérationnel',v:g('op').map(v=>v>0?v:null),c:HC.op}]}):''}
      ${hlines({opt:1,labels:ys,title:"Dépenses en % du chiffre d'affaires",g:'h_opxp',fmt:(v,d=1)=>pct(v,d),clip:2,series:[{n:'R&D',v:pr(rd),c:HC.rd},{n:useSplit?'Marketing & ventes':'Commerciaux & généraux',v:pr(useSplit?A._sm:A._sga),c:HC.sm},...(useSplit?[{n:'Généraux & admin.',v:pr(A._ga),c:HC.ga}]:[]),{n:'Capex',v:pr(g('capex')),c:HC.capex},{n:'Rém. en actions',v:pr(g('sbc')),c:HC.sbc}]})}
      ${hcols({opt:1,labels:ys,vals:rd,fmt:money,title:'Recherche & développement',g:'h_rd',color:HC.rd})}
      ${hstack({opt:1,labels:ys,title:"Investissements",g:'h_inv',fmt:money,parts:[{n:'R&D',v:rd,c:HC.rd},{n:'Capex',v:g('capex'),c:HC.capex},{n:'Acquisitions',v:g('acq'),c:HC.acq}]})}
      ${hstack({opt:1,labels:ys,title:'Utilisation de la trésorerie',g:'h_cash',fmt:money,parts:[{n:'Capex',v:g('capex'),c:HC.capex},{n:'Acquisitions',v:g('acq'),c:HC.acq},{n:'Dividendes',v:g('div'),c:HC.div},{n:'Rachats d\'actions',v:g('buyback'),c:HC.buyback}],line:{n:'Flux de trésorerie opérationnel',v:g('ocf')},help:"Ce que la société fait du cash généré par son activité (ligne pointillée)."})}
      ${hlines({opt:1,labels:ys,title:'Capex et amortissements',g:'h_capex',fmt:v=>money(v),axis:moneyS,series:[{n:'Capex',v:g('capex'),c:HC.capex},{n:'Amortissements',v:g('da'),c:HC.cogs}]})}
      ${qx.length>3&&(Q.rd||Q.sga||Q.sm)?hstack({labels:qL,title:'Dépenses d\'exploitation par trimestre',g:'h_opxq',fmt:money,parts:[{n:'R&D',v:Q.rd||[],c:HC.rd},...(Q.sm&&Q.ga?[{n:'Marketing & ventes',v:Q.sm,c:HC.sm},{n:'Généraux & admin.',v:Q.ga,c:HC.ga}]:[{n:'Commerciaux & généraux',v:Q.sga||Q.sm||[],c:HC.sga}])]}):''}
    </div>
    <div class="gtitle">Tableau des dépenses</div>
    ${htable(ys,[["Chiffre d'affaires",rev,money],['Coût des ventes',g('cogs'),money,1],['R&D',rd,money],['  en % du CA',pr(rd),v=>pct(v,1)],
      ...(useSplit?[['Marketing & ventes',A._sm,money],['Frais généraux & administratifs',A._ga,money]]:[['Frais commerciaux, généraux & admin.',A._sga,money]]),
      ['Rémunération en actions',g('sbc'),money],['Amortissements',g('da'),money],['Charges d\'intérêts',g('int'),money],['Impôt sur les sociétés',g('tax'),money],
      ['Capex',g('capex'),money,1],['  en % du CA',pr(g('capex')),v=>pct(v,1)],['Acquisitions',g('acq'),money],['Dividendes',g('div'),money],['Rachats d\'actions',g('buyback'),money]])}
    `;
}

