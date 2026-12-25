/* ============ portefeuille (lié au compte) ============ */
/*PF>*/
// Opération : {id, t:'B' (achat) | 'S' (vente), sid (identifiant de la société), q (quantité), p (prix unitaire, devise de cotation), d (AAAA-MM-JJ), f (frais, même devise)}
const PF_MAX=2000;
// Date AAAA-MM-JJ qui existe vraiment (ni mois 13, ni 31 février)
const pfDay=d=>{if(!/^(19|20)\d\d-\d\d-\d\d$/.test(d))return false;const x=new Date(d+'T12:00:00Z');return !isNaN(x)&&x.toISOString().slice(0,10)===d;};
function pfNorm(raw){
  let o=raw;if(typeof raw==='string'){try{o=JSON.parse(raw);}catch(e){o=null;}}
  const ops=[],ids=new Set();
  ((o&&Array.isArray(o.ops))?o.ops:[]).forEach(x=>{
    if(!x||typeof x!=='object')return;
    const t=x.t==='S'?'S':x.t==='B'?'B':null,q=+x.q,p=+x.p,f=x.f==null||x.f===''?0:+x.f,d=String(x.d||'');
    if(!t||typeof x.sid!=='string'||!x.sid||x.sid.length>40)return;
    if(!(q>0&&q<1e9&&p>0&&p<1e9&&f>=0&&f<1e9)||!pfDay(d))return;
    let id=typeof x.id==='string'&&x.id.length<=40?x.id:'';while(!id||ids.has(id))id=Math.random().toString(36).slice(2,10);ids.add(id);
    ops.push({id,t,sid:x.sid,q,p,f,d,...(+x.m>0&&+x.m<1e14?{m:Math.floor(+x.m)}:{}),...(x.a===1?{a:1}:{})});});
  ops.sort((a,b)=>a.d<b.d?-1:a.d>b.d?1:0);
  const u=o&&+o.u>0?+o.u:0,del={},dk=o&&o.del&&typeof o.del==='object'&&!Array.isArray(o.del)?Object.keys(o.del):[];
  dk.filter(k=>k.length<=40&&k!=='__proto__'&&+o.del[k]>0&&+o.del[k]<1e14).sort((a,b)=>o.del[b]-o.del[a]).slice(0,PF_MAX).forEach(k=>{del[k]=Math.floor(+o.del[k]);});
  return {v:1,u,u0:o&&o.u0!=null&&+o.u0>=0?+o.u0:u,ops:ops.slice(0,PF_MAX),del};
}
// Fusion de deux portefeuilles, opération par opération : m = date de modification, del = trace datée des suppressions ; le geste le plus
// récent gagne. Opération d'avant ces dates (sans m) : comme avant, c'est le portefeuille enregistré le plus tard (u0) qui fait foi.
function pfMerge(a,b){
  const del={},ops=new Map(),u0=Math.max(a.u0,b.u0);
  [a,b].forEach(x=>Object.entries(x.del).forEach(([k,v])=>{del[k]=Math.max(del[k]||0,v);}));
  const inA=new Set(a.ops.map(o=>o.id)),inB=new Set(b.ops.map(o=>o.id));
  [[a,b,inB],[b,a,inA]].forEach(([x,y,inY])=>x.ops.forEach(o=>{
    if(!o.m&&!inY.has(o.id)&&x.u0<y.u0)return;
    const e=ops.get(o.id);
    if(!e||(o.m||0)>(e.o.m||0)||((o.m||0)===(e.o.m||0)&&x.u0>e.u0))ops.set(o.id,{o,u0:x.u0});}));
  // même ordre sur tous les appareils : celui de la saisie (m), puis l'identifiant
  return pfNorm({u:Math.max(a.u,b.u),u0,del,ops:[...ops.values()].map(e=>e.o).filter(o=>!(del[o.id]>=(o.m||0))).sort((x,y)=>(x.m||0)-(y.m||0)||(x.id<y.id?-1:x.id>y.id?1:0))});
}
// Nouvelle liste d'opérations : date les ajouts et les modifications, garde la trace des suppressions
function pfApply(data,list,now){
  const old=new Map(data.ops.map(o=>[o.id,o])),n=pfNorm({...data,ops:list}),same=(x,y)=>['t','sid','q','p','f','d','a'].every(k=>x[k]===y[k]);
  let i=0;n.ops=n.ops.map(o=>{const e=old.get(o.id);old.delete(o.id);return e&&same(e,o)?e:{...o,m:Math.max(now+i++,((e&&e.m)||0)+1,(n.del[o.id]||0)+1)};});
  old.forEach((e,id)=>{n.del[id]=Math.max(now,(e.m||0)+1);});n.u=now;
  return n;
}
// Divisions d'actions [[date, rapport]] intervenues après la date d : nombre d'actions d'aujourd'hui pour une action de ce jour-là
function splitK(spl,d){return (spl||[]).reduce((k,[x,r])=>{if(!(x>d)||!(r>0))return k;const i=Math.round(1/r);return k*(i>1&&Math.abs(1/r-i)<1e-3?1/i:r);},1);}
// Opérations corrigées des divisions, pour les calculs seulement (la saisie n'est jamais modifiée) ; a = 1 : prix et quantité déjà corrigés
function pfAdj(ops,byid){return ops.map(o=>{const c=byid[o.sid],k=o.a?1:splitK(c&&c.spl,o.d);return k===1?o:{...o,q:o.q*k,p:o.p/k,k};});}
// Taux d'une devise à une date, vers la devise affichée dc : k = montant en dollars au taux dc d'aujourd'hui (celui de money()),
// unk = taux passé inconnu (le taux actuel sert alors). fx : dollars pour 1 unité aujourd'hui ; hist : {devise: série quotidienne}.
function pfRater(byid,fx,hist,dc){
  const at=(cur,d)=>cur==='USD'?1:hist&&hist[cur]?valAt(hist[cur],hist[cur].v,Math.round(Date.parse(d+'T12:00:00Z')/864e5)):null;
  return (sid,d)=>{const c=byid[sid],cur=c&&(c.px_ccy||c.currency),now=c?fxUsd(cur,fx):null;if(!now)return null;
    const p=cur==='GBp'||cur==='GBX',maj=p?'GBP':cur;if(maj===dc)return {k:now,unk:false};
    const r=at(maj,d),b=at(dc,d),t=dc==='USD'?1:fx[dc];return r&&b&&t?{k:r/(p?100:1)/b*t,unk:false}:{k:now,unk:true};};
}
// Positions au coût moyen pondéré : quantité, coût restant (frais d'achat inclus), plus-values réalisées (frais de vente déduits).
// Avec rate : les mêmes montants convertis au taux de chaque opération (cc, rc) et le nombre de taux inconnus (unk).
function pfPositions(ops,until,rate){
  const P={},done=new Set();
  const put=o=>{if(done.has(o))return;done.add(o);const x=P[o.sid]||(P[o.sid]={sid:o.sid,q:0,cost:0,real:0,first:o.d,n:0,over:false,cc:rate?0:null,rc:rate?0:null,unk:0});x.n++;
    const r=rate?rate(o.sid,o.d):null;if(rate&&!r)x.cc=x.rc=null;if(r&&r.unk)x.unk++;
    if(o.t==='B'){const m=o.q*o.p+o.f;x.q+=o.q;x.cost+=m;if(x.cc!=null)x.cc+=m*r.k;}
    else{let e=1e-9+x.q*1e-6;
      if(o.q>x.q+e)for(let j=ops.indexOf(o)+1;j<ops.length&&ops[j].d===o.d&&o.q>x.q+e;j++)if(ops[j].sid===o.sid&&ops[j].t==='B')put(ops[j]); // vente listée avant son achat du même jour
      const qs=Math.min(o.q,x.q);e=1e-9+x.q*1e-6;if(o.q>x.q+e)x.over=true;const avg=x.q>0?x.cost/x.q:0,w=x.q>0?qs/x.q:0;x.real+=qs*o.p-o.f-qs*avg;x.cost-=qs*avg;
      if(x.cc!=null){x.rc+=(qs*o.p-o.f)*r.k-x.cc*w;x.cc-=x.cc*w;}
      x.q-=qs;if(x.q<e){x.q=0;x.cost=0;if(x.cc!=null)x.cc=0;}}};
  ops.forEach(o=>{if(!until||o.d<=until)put(o);});
  return P;
}
// Conversion en dollars d'un montant dans la devise de cotation (pence britanniques : GBp = GBP / 100)
function fxUsd(ccy,fx){if(!ccy)return null;if(ccy==='GBp'||ccy==='GBX')return fx&&fx.GBP?fx.GBP/100:null;const r=fx&&fx[ccy];return r>0?r:null;}
// Lignes du portefeuille en dollars : valeur, coût, plus-value latente, variation du jour, poids
function pfRows(P,byid,fx){
  const rows=[];
  Object.values(P).forEach(x=>{const c=byid[x.sid];const k=c?fxUsd(c.px_ccy||c.currency,fx):null;
    if(x.q<=0&&!x.real)return;
    const L=k=>c?(typeof liveVal==='function'?liveVal(c,k):c[k]):null,ch=L('chg_1d'),px=L('last_px')>0?L('last_px'):null,val=x.q>0&&px&&k?x.q*px*k:x.q>0?null:0,cost=k?(x.cc!=null?x.cc:x.cost*k):null;
    const day=val&&ch!=null&&ch>-1?val*ch/(1+ch):null;
    rows.push({sid:x.sid,c:c||null,q:x.q,avg:x.q>0?x.cost/x.q:null,val,cost,pl:val!=null&&cost!=null&&x.q>0?val-cost:null,plp:val!=null&&cost>0&&x.q>0?val/cost-1:null,
      real:k?(x.rc!=null?x.rc:x.real*k):null,fxp:val!=null&&x.cc!=null&&x.q>0?x.cost*k-x.cc:null,unk:x.unk||0,day,first:x.first,open:x.q>0,over:x.over});});
  const tot=rows.reduce((s,r)=>s+(r.open&&r.val>0?r.val:0),0);
  rows.forEach(r=>r.w=r.open&&tot>0&&r.val>0?r.val/tot:null);
  return rows.sort((a,b)=>(b.val||0)-(a.val||0));
}
function pfTotals(rows){
  const o=rows.filter(r=>r.open),sum=(a,k)=>a.reduce((s,r)=>s+(r[k]||0),0);
  const val=sum(o,'val'),cost=sum(o.filter(r=>r.val!=null),'cost'),day=sum(o,'day'),real=sum(rows,'real');
  return {val,cost,fxp:sum(o,'fxp'),unk:rows.reduce((s,r)=>s+(r.unk||0),0),pl:val-cost,plp:cost>0?val/cost-1:null,real,day,dayp:val-day>0?day/(val-day):null,n:o.length,missing:o.filter(r=>r.val==null).length};
}
// Regroupement (secteur, pays…) : montant et part du total, du plus gros au plus petit
function pfGroup(rows,key){
  const m=new Map();rows.forEach(r=>{if(!r.open||!(r.val>0))return;const k=key(r)||'Non renseigné';
    (Array.isArray(k)?k:[[k,1]]).forEach(([n,w])=>m.set(n,(m.get(n)||0)+r.val*w));});
  const t=[...m.values()].reduce((s,v)=>s+v,0);
  return [...m.entries()].map(([k,v])=>({k,v,w:t>0?v/t:0})).sort((a,b)=>b.v-a.v);
}
// Moyenne pondérée par la valeur, et part de la valeur couverte par la donnée (une donnée absente n'est pas comptée comme 0)
function pfWavg(rows,f){
  let s=0,w=0,t=0;rows.forEach(r=>{if(!r.open||!(r.val>0))return;t+=r.val;const v=f(r);if(v==null||!isFinite(v))return;s+=v*r.val;w+=r.val;});
  return {v:w>0?s/w:null,cover:t>0?w/t:0};
}
// Moyenne harmonique (ratios cours / bénéfice) : valeur totale / somme des bénéfices correspondants
function pfHarm(rows,f){const m=pfWavg(rows,r=>{const v=f(r);return v>0?1/v:null;});return {v:m.v>0?1/m.v:null,cover:m.cover};}
// Performance à composition actuelle : 1 / Σ(poids / (1 + performance)) − 1 (valeur d'aujourd'hui / valeur des mêmes titres au début)
function pfPerf(rows,f){const m=pfWavg(rows,r=>{const v=f(r);return v!=null&&v>-1?1/(1+v):null;});return {v:m.v>0?1/m.v-1:null,cover:m.cover};}
// Concentration : poids des 5 premières lignes, nombre « effectif » de positions (1 / somme des poids au carré)
function pfConc(rows){const w=rows.filter(r=>r.w>0).map(r=>r.w).sort((a,b)=>b-a);const h=w.reduce((s,x)=>s+x*x,0);return {top5:w.slice(0,5).reduce((s,x)=>s+x,0),eff:h>0?1/h:null,n:w.length};}
// Valeur du portefeuille dans le temps (cours de clôture de l'historique des fiches, change du jour) et capital investi
function pfHist(ops,charts,byid,fx,rate){
  const dates=new Set(),S={};
  Object.entries(charts).forEach(([sid,ch])=>{if(!ch||!ch.c||!ch.dt||!ch.d0)return;const t0=Date.parse(ch.d0+'T00:00:00Z');
    const pts=ch.dt.map((o,i)=>[new Date(t0+o*864e5).toISOString().slice(0,10),ch.c[i]]).filter(p=>p[1]>0);S[sid]=pts;pts.forEach(p=>dates.add(p[0]));});
  const first=ops.length?ops[0].d:null;
  const D_=[...dates].filter(d=>!first||d>=first).sort();
  const out=[];
  D_.forEach(d=>{const P=pfPositions(ops,d,rate);let val=0,inv=0,ok=true;
    Object.values(P).forEach(x=>{if(x.q<=0)return;const c=byid[x.sid],R=rate?rate(x.sid,d):null,k=rate?R&&R.k:c?fxUsd(c.px_ccy||c.currency,fx):null,pts=S[x.sid];
      if(!k||!pts){ok=false;return;}let px=null;for(let i=pts.length-1;i>=0;i--)if(pts[i][0]<=d){px=pts[i][1];break;}
      if(px==null){const b=ops.filter(o=>o.sid===x.sid&&o.d<=d).pop();px=b?b.p:null;}
      if(px==null){ok=false;return;}val+=x.q*px*k;inv+=x.cc!=null?x.cc:x.cost*k;});
    out.push({d,val:ok?val:null,inv});});
  return out;
}
// Versements (−) et retraits (+) datés, en dollars au taux du jour de l'opération ; une vente ne dépasse jamais la quantité détenue
function pfFlows(ops,rate){
  const q={},out=[];
  ops.map((o,i)=>[o,i]).sort((a,b)=>a[0].d<b[0].d?-1:a[0].d>b[0].d?1:(a[0].t==='S')-(b[0].t==='S')||a[1]-b[1]).forEach(([o])=>{const h=q[o.sid]||0,r=rate(o.sid,o.d);
    if(o.t==='B'){q[o.sid]=h+o.q;out.push({d:o.d,sid:o.sid,m:r?-(o.q*o.p+o.f)*r.k:null});}
    else{const n=Math.min(o.q,h);q[o.sid]=h-n;if(n>0)out.push({d:o.d,sid:o.sid,m:r?(n*o.p-o.f)*r.k:null});}});
  return out;
}
// Dividendes bruts reçus : quantité détenue la veille du détachement × dividende par titre. data : {titre: {dvr: [[date, montant]], mo: série mensuelle}}.
// Dates exactes sur 2 ans (dvr) ; avant, le mois seul est connu : la plus petite quantité détenue au début ou à la fin du mois. miss : titres sans historique.
function pfDivs(ops,data,rate){
  const list=[],miss=[],nx=i=>`${Math.floor(i/12)}-${String(i%12+1).padStart(2,'0')}-01`;
  [...new Set(ops.map(o=>o.sid))].forEach(sid=>{const D=data[sid],L=ops.filter(o=>o.sid===sid);if(!D||(!D.mo&&!(D.dvr||[]).length)){miss.push(sid);return;}
    const held=d=>L.reduce((q,o)=>o.d<d?(o.t==='B'?q+o.q:Math.max(0,q-o.q)):q,0),add=(d,a,q)=>{const r=rate(sid,d);if(q>1e-9&&a>0&&r)list.push({d,sid,q,a,m:q*a*r.k});};
    const R=(D.dvr||[]).filter(x=>x[1]>0),from=R.length?R.reduce((m,x)=>x[0]<m?x[0]:m,R[0][0]).slice(0,7):'9999';
    R.forEach(([d,a])=>add(d,a,held(d)));
    if(D.mo){const a0=+D.mo.m0.slice(0,4)*12+ +D.mo.m0.slice(5,7)-1;(D.mo.d||[]).forEach(([k,a])=>{const i=a0+k,m=nx(i);if(m.slice(0,7)<from)add(m.slice(0,7)+'-15',a,Math.min(held(m),held(nx(i+1))));});}});
  return {list:list.sort((x,y)=>x.d<y.d?-1:1),miss};
}
// Mêmes montants placés aux mêmes dates dans un indice : at(d) = niveau de l'indice en dollars au jour d. val null : niveau inconnu, ou retraits
// supérieurs à ce que l'indice aurait donné (out)
function pfBench(flows,at,end){
  let u=0;for(const f of flows){const p=at(f.d);if(f.m==null||!(p>0))return {val:null,out:false};u-=f.m/p;if(u<-1e-9)return {val:null,out:true};}
  const p=at(end);return {val:p>0?u*p:null,out:false};
}
// Performance depuis le premier achat, hors dividendes puis dividendes compris : gain, part des sommes versées, rendement annualisé (à partir d'un an)
function pfSince(flows,divs,val,end){
  const T=d=>Date.parse(d+'T00:00:00Z');if(!flows.length||val==null||flows.some(f=>f.m==null))return null;
  const buy=-flows.reduce((s,f)=>s+Math.min(f.m,0),0),sell=flows.reduce((s,f)=>s+Math.max(f.m,0),0),dv=divs.reduce((s,x)=>s+x.m,0),long=T(end)-T(flows[0].d)>=31536e6;
  const irr=L=>long?xirr([...L.map(f=>[T(f.d),f.m]),[T(end),val]].sort((a,b)=>a[0]-b[0])):null,g=val+sell-buy;
  return {buy,sell,dv,val,gain:g,gainD:g+dv,pct:buy>0?g/buy:null,pctD:buy>0?(g+dv)/buy:null,irr:irr(flows),irrD:irr([...flows,...divs]),long};
}
// Import CSV : date ; type (achat/vente) ; titre (ticker, code ou ISIN) ; quantité ; prix ; frais — séparateur « ; » ou « , », virgule décimale acceptée
function pfCsvParse(txt,find){
  const lines=String(txt||'').replace(/^﻿/,'').split(/\r?\n/).filter(l=>l.trim());
  const sep=lines.length&&lines[0].split(';').length>=4?';':lines.length&&lines[0].split('\t').length>=4?'\t':',';
  const num=s=>{s=String(s||'').trim().replace(/\s| | /g,'');if(sep===','&&/^\d{1,3}(,\d{3})+(\.\d+)?$/.test(s))s=s.replace(/,/g,'');else if(/,/.test(s))s=s.replace(/\./g,'').replace(',','.');return s===''?NaN:+s;};
  const today=new Date(Date.now()-new Date().getTimezoneOffset()*6e4).toISOString().slice(0,10),date=s=>{const d=date0(s);return d&&pfDay(d)&&d<=today?d:null;};
  const cells=l=>{const o=[''];let q=false;for(let i=0;i<l.length;i++){const c=l[i];if(c==='"'){if(q&&l[i+1]==='"'){o[o.length-1]+='"';i++;}else q=!q;}else if(c===sep&&!q)o.push('');else o[o.length-1]+=c;}return o.map(x=>x.trim());}; // séparateur ignoré entre guillemets
  const date0=s=>{s=String(s||'').trim();let m=s.match(/^(\d{4})-(\d{2})-(\d{2})$/);if(m)return s;m=s.match(/^(\d{1,2})[/.](\d{1,2})[/.](\d{4})$/);return m?`${m[3]}-${m[2].padStart(2,'0')}-${m[1].padStart(2,'0')}`:null;};
  const ops=[],errs=[];
  lines.forEach((l,i)=>{const c=cells(l);
    if(i===0&&!date(c[0])&&!/^\d/.test(c[0]))return; // en-tête
    const d=date(c[0]),ty=(c[1]||'').toLowerCase(),t=/^(a|achat|b|buy|acheter)$/.test(ty)?'B':/^(v|vente|s|sell|vendre)$/.test(ty)?'S':null;
    const co=find(c[2]||''),q=num(c[3]),p=num(c[4]),f=c[5]==null||c[5]===''?0:num(c[5]);
    const why=!d?'date illisible ou impossible':!t?'type (achat ou vente) illisible':!co?`titre « ${c[2]||''} » introuvable`:!(q>0)?'quantité invalide':!(p>0)?'prix invalide':!(f>=0)?'frais invalides':'';
    if(why)errs.push(`Ligne ${i+1} : ${why}`);else ops.push({t,sid:co.id,q,p,f,d,...(/^(oui|yes|1)$/i.test(c[7]||'')?{a:1}:{})});});
  return {ops,errs};
}
/*<PF*/
const PFT=[['ov','Vue d\'ensemble'],['alloc','Répartition'],['perf','Performance'],['qual','Qualité & risque'],['div','Dividendes'],['look','Via vos ETF'],['ops','Opérations']];
const PF={data:pfNorm(null),hist:null,form:null,msg:'',err:''};
st.pft=pick(store.get('pft'),PFT.map(x=>x[0]),'ov');
const pfKey=()=>'screenx_pf_'+(ACCT.s&&ACCT.s.user?ACCT.s.user.id:'');
function pfLoadLocal(){PF.data=pfNorm(ACCT.s&&ACCT.s.user?store.get(pfKey()):null);PF.hist=null;PF.look=null;}
function pfPut(ops){PF.data=pfApply(PF.data,ops,Date.now());AL.ids=null;PF.hist=null;PF.look=null;
  if(ACCT.s&&ACCT.s.user){PF.data=pfMerge(PF.data,pfNorm(store.get(pfKey())));store.set(pfKey(),JSON.stringify(PF.data));}acctQueue();} // gestes d'un autre onglet repris
const pfCcy=c=>c?(c.px_ccy==='GBp'?'GBp (pence)':c.px_ccy||c.currency||''):'';
function pfFind(s){s=String(s||'').trim();if(!s)return null;const tk=s.split(/\s+[—-]\s+/)[0].trim().toUpperCase();
  const is=c=>c.ticker.toUpperCase()===tk||c.id.toUpperCase()===tk||(c.isin||'').toUpperCase()===tk;
  return BYID[s]||ETFS.find(c=>c.id.toUpperCase()===tk)||ALL.find(is)||ETFS.find(is)||null;}
const pfLab=c=>(c.etf?c.id:c.ticker)+' — '+c.name; // code complet : un même ticker peut exister aux États-Unis et en Europe
function pfDonut(items,o){ // anneau de répartition, infobulle : montant et part du total
  const it=items.filter(x=>x.v>0);if(!it.length)return `<div class="mut">Aucune position.</div>`;
  const max=o.max||7,main=it.slice(0,max),rest=it.slice(max),parts=main.map((x,i)=>({n:x.n,v:x.v,c:BIZCOL[i%BIZCOL.length]}));
  if(rest.length)parts.push({n:`Autres (${rest.length})`,v:rest.reduce((s,x)=>s+x.v,0),c:BIZOTHER});
  const T=parts.reduce((s,x)=>s+x.v,0),R=70,r=46,cx=90,cy=90;let a=-Math.PI/2,g='';
  const tid=ttReg((i,j)=>segTip(o.title,parts,j,T,'du portefeuille',money));
  parts.forEach((p,j)=>{const da=p.v/T*Math.PI*2,a2=a+da,big=da>Math.PI?1:0,P=(rr,aa)=>`${(cx+rr*Math.cos(aa)).toFixed(2)},${(cy+rr*Math.sin(aa)).toFixed(2)}`;
    g+=parts.length===1?`<circle cx="${cx}" cy="${cy}" r="${(R+r)/2}" fill="none" stroke="${p.c}" stroke-width="${R-r}"${ttAttr(tid,0,j)}/>`
      :`<path d="M${P(R,a)} A${R},${R} 0 ${big} 1 ${P(R,a2)} L${P(r,a2)} A${r},${r} 0 ${big} 0 ${P(r,a)}Z" fill="${p.c}" stroke="var(--surface)" stroke-width="2"${ttAttr(tid,0,j)}/>`;a=a2;});
  const leg=parts.map((p,j)=>`<div class="pfl"${ttAttr(tid,0,j)}><i style="background:${p.c}"></i><span>${esc(p.n)}</span><b>${fr(p.v/T*100,1)}${PSP}%</b><em>${plain(money(p.v))}</em></div>`).join('');
  return `<div class="pfdon"><svg viewBox="0 0 180 180" width="180" height="180" role="img" aria-label="${esc(o.title)}">${g}<text x="90" y="86" text-anchor="middle" font-size="12" fill="var(--text-3)">${esc(o.center||'Total')}</text><text x="90" y="104" text-anchor="middle" font-size="15" font-weight="600" fill="var(--text)">${plain(money(T))}</text></svg><div class="pflegs">${leg}</div></div>`;
}
function pfBars(rows,o){ // barres horizontales signées (une par ligne)
  const r=rows.filter(x=>o.v(x)!=null);if(!r.length)return `<div class="mut">${o.empty||'Données indisponibles.'}</div>`;
  const mx=Math.max(...r.map(x=>Math.abs(o.v(x))))||1;
  return `<div class="pfbars">${r.map(x=>{const v=o.v(x);return `<div class="pfb">${x.sid?`<a data-open="${esc(x.sid)}">${esc(x.c?x.c.ticker:x.sid)}</a>`:`<span class="notr">${esc(x.t)}</span>`}<div class="pft"><i class="${v<0?'n':'p'}" style="width:${(Math.abs(v)/mx*100).toFixed(1)}%;${o.color?`background:${o.color}`:''}"></i></div><b class="${o.signed?(v<0?'neg':v>0?'pos':''):''}">${o.fmt(v)}</b>${o.sub?`<em>${o.sub(x)}</em>`:''}</div>`;}).join('')}</div>`;
}
const PFQ={'Valeur':'pf_val','Plus-value latente':'pf_pl','Plus-values réalisées':'pf_real','Dernière séance':'pf_day','Dividendes attendus / an':'pf_div','Par mois en moyenne':'pf_div',
  'Positions':'pf_n','Nombre effectif de positions':'pf_eff','Poids des 5 premières lignes':'pf_top5','Séance':'pf_wperf','1 semaine':'pf_wperf','1 mois':'pf_wperf','3 mois':'pf_wperf',
  'Depuis le 1er janvier':'pf_wperf','1 an':'pf_wperf','Rendement du portefeuille':'pf_yield','Rendement sur coût':'pf_yoc','Lignes qui versent un dividende':'pf_payers'};
const pfTile=(l,v,sub,cls,gk)=>`<div class="kt" role="row"><div class="kl" role="rowheader">${l} ${qi(gk||PFQ[l]||'')}</div><div role="cell" class="kv2 ${cls||''}">${v}</div><div class="ks" role="cell"><span>${sub||''}</span></div></div>`;
const moneyS2=v=>nul(v)?D:`<span class="${v>0?'pos':v<0?'neg':''}">${v>0?'+':''}${plain(money(v))}</span>`;
function renderPF(){
  const T=$('#tab-pf');
  if(!ACCT.s||!ACCT.s.user){
    T.innerHTML=`<div class="hhead"><h1 class="sr">Mon portefeuille</h1></div><div class="card pfhero"><p>Créez votre portefeuille avec vos actions et vos ETF : valeur au dernier cours de clôture, plus-values, répartition par secteur, pays et devise, qualité moyenne, risque et dividendes attendus.</p>
      <p class="mut">Le portefeuille est lié à votre compte : il vous suit sur tous vos appareils et reste privé.</p><button class="abtn" data-acct-open="1">${acctOn()?'Se connecter ou créer un compte':'Comptes bientôt disponibles'}</button></div>`;return;}
  const adj=pfAdj(PF.data.ops,BYID);
  if(!EXT&&adj.some(o=>{const c=BYID[o.sid],m=c&&(c.px_ccy==='GBp'?'GBP':c.px_ccy||c.currency);return m&&m!==st.ccy;})){ // taux passés : fichier lu une fois
    T.innerHTML='<div class="hhead"><h1 class="sr">Mon portefeuille</h1></div><div class="card"><p class="mut">Chargement…</p></div>';extLoad().then(()=>{if(st.tab==='pf')renderPF();});return;}
  const rows=pfRows(pfPositions(adj,null,pfRate()),BYID,DATA.fx||{}),tot=pfTotals(rows),open=rows.filter(r=>r.open);
  const head=`<div class="pfhead"><div><h1 class="sr">Mon portefeuille</h1><div class="mut">${open.length} ${plur(open.length,'position')} · ${PF.data.ops.length} ${plur(PF.data.ops.length,'opération')} · cours du ${esc(dateFR(DATA.generated))}</div></div>
    ${ACCT.noPf?`<div class="dnote" style="flex-basis:100%"><div>Portefeuille enregistré sur cet appareil seulement : la base des comptes n'a pas encore la colonne « portfolio » (fichier supabase/portfolio.sql à lancer une fois).</div></div>`:''}
    <div class="pfbig"><div class="v">${plain(money(tot.val))}</div><div>${moneyS2(tot.pl)} ${nul(tot.plp)?'':`<span class="${tot.plp>=0?'pos':'neg'}">(${plain(pct(tot.plp,1,true))})</span>`} <span class="mut">latent</span></div></div></div>
    <div class="dtabs pftabs">${PFT.filter(([k])=>k!=='look'||(featOn('etfx')&&open.some(r=>r.c&&r.c.etf))).map(([k,t])=>`<button data-pft="${k}" class="${st.pft===k?'on':''}">${t}</button>`).join('')}</div>`;
  const empty=!PF.data.ops.length&&st.pft!=='ops';
  T.innerHTML=head+`<div id="pfbody">${empty?pfEmpty():PFV[st.pft](rows,tot)}</div>`;
  if(st.pft==='ov'&&PF.data.ops.length) pfHistLoad(rows);
  if(st.pft==='alloc') pfEtfDetail(rows);
  if(st.pft==='perf'&&PF.data.ops.length) pfSinceLoad(rows);
}
const pfRate=()=>pfRater(BYID,DATA.fx||{},{...((EXT&&EXT.fx_d)||{}),...(EXT&&EXT.fx?{EUR:EXT.fx}:{})},st.ccy);
const pfEmpty=()=>`<div class="card pfempty"><p><b>Votre portefeuille est vide.</b></p><p>Ajoutez vos achats (titre, quantité, prix, date) ou importez un fichier CSV : les analyses se construisent automatiquement.</p><button class="abtn" data-pft="ops">Ajouter une opération</button></div>`;
function pfHistLoad(rows){
  const el=$('#pfHist');if(!el)return;
  const ids=[...new Set(PF.data.ops.map(o=>o.sid))].filter(id=>BYID[id]);
  if(PF.hist&&PF.hc===st.ccy){el.innerHTML=pfHistHTML(PF.hist);return;}
  Promise.all(ids.map(id=>ensureDetail(BYID[id]).catch(()=>null))).then(()=>{
    const ch={};ids.forEach(id=>{ch[id]=BYID[id].chart;});PF.hist=pfHist(pfAdj(PF.data.ops,BYID),ch,BYID,DATA.fx||{},pfRate());PF.hc=st.ccy;
    const e2=$('#pfHist');if(e2&&st.tab==='pf'&&st.pft==='ov')e2.innerHTML=pfHistHTML(PF.hist);});
}
// Onglet Performance : depuis le premier achat, et comparaison à un indice
function pfSinceLoad(rows){
  const ids=[...new Set(PF.data.ops.map(o=>o.sid))].filter(id=>BYID[id]);
  Promise.all([extLoad(),...ids.map(id=>ensureDetail(BYID[id]).catch(()=>null))]).then(()=>{const el=$('#pfSince');if(el&&st.tab==='pf'&&st.pft==='perf')el.innerHTML=pfSinceHTML(rows);});
}
// Clôture du jour ; au-delà d'un an, clôture hebdomadaire la plus proche (une barre est datée du lundi et porte la clôture du vendredi : lundi et mardi, la précédente)
function pfIxAt(k,rate){const m=(DATA.markets||{})[k]||{},w=EXT&&EXT.idx_w&&EXT.idx_w[k];
  return d=>{const n=Math.round(Date.parse(d+'T12:00:00Z')/864e5),c=m.chart,v=(c&&c.c&&valAt(c,c.c,n))||(w&&valAt(w,w.c,n-2)),r=rate('#ix',d);return v&&r&&!r.unk?v*r.k:null;};}
function pfSinceHTML(rows){
  const ix=IXK.includes(store.get('pf_ix'))?store.get('pf_ix'):IXK[0],by={...BYID,'#ix':{px_ccy:IDX_CCY[ix]}},rate=pfRater(by,DATA.fx||{},{...((EXT&&EXT.fx_d)||{}),...(EXT&&EXT.fx?{EUR:EXT.fx}:{})},st.ccy);
  const ops=pfAdj(PF.data.ops,BYID),fl=pfFlows(ops,rate),dv=pfDivs(ops,BYID,rate),end=rows.reduce((d,r)=>r.open&&r.c&&r.c.last_date>d?r.c.last_date:d,PF.data.ops[PF.data.ops.length-1].d),open=rows.filter(r=>r.open);
  const val=open.some(r=>!r.c||!(r.c.last_px>0)||!fxUsd(r.c.px_ccy||r.c.currency,DATA.fx||{}))?null:open.reduce((s,r)=>s+r.q*r.c.last_px*fxUsd(r.c.px_ccy||r.c.currency,DATA.fx||{}),0); // à la clôture, comme l'indice
  const S=pfSince(fl,dv.list,val,end);if(!S)return `<div class="gtitle">Depuis le premier achat</div><div class="card mut">Cours indisponible pour au moins une ligne : performance non calculée.</div>`;
  const p=(v,d=1)=>nul(v)?'':plain(pct(v,d,true)),B=pfBench(fl,pfIxAt(ix,rate),end),X=B.val==null?null:pfSince(fl,[],B.val,end),n=benchName(ix),byT={};
  dv.list.forEach(x=>{const y=x.d.slice(0,4);byT[y]=(byT[y]||0)+x.m;});const ys=Object.keys(byT).sort();
  const row=(t,s,cls)=>`<tr><td class="l ${cls||''}">${t}</td><td class="num">${plain(money(s.val))}</td><td class="num">${moneyS2(s.gain)}</td><td class="num">${pctC(s.pct)}</td>${s.long?`<td class="num">${pctC(s.irr)}</td>`:''}</tr>`;
  return `<div class="gtitle">Depuis le premier achat</div><div class="ktiles kn" role="table">${KHN()}${pfTile('Gain hors dividendes',moneyS2(S.gain),p(S.pct),'','pf_since')}
      ${pfTile('Dividendes encaissés',plain(money(S.dv)),dv.miss.length?`${dv.miss.length} ${plur(dv.miss.length,'titre')} sans historique`:'avant impôt','','pf_dv')}
      ${pfTile('Gain dividendes compris',moneyS2(S.gainD),p(S.pctD),'','pf_since')}
      ${S.long&&!nul(S.irr)?pfTile('Annualisé hors dividendes',pctC(S.irr),'','','pf_irr'):''}${S.long&&!nul(S.irrD)?pfTile('Annualisé dividendes compris',pctC(S.irrD),'','','pf_irr'):''}</div>
    <div class="charts2" style="margin-top:12px"><div class="chartc nozoom"><div class="ct"><span>Mêmes versements dans un indice ${qi('pf_bench')}</span><select id="pfIx" aria-label="Indice de comparaison">${IXK.map(k=>`<option value="${k}" ${k===ix?'selected':''}>${esc(benchName(k))}</option>`).join('')}</select></div>
      ${X?`<div class="tscroll"><table class="biztab"><thead><tr><th class="l">Hors dividendes</th><th>Valeur</th><th>Gain</th><th>%</th>${S.long?'<th>Annualisé</th>':''}</tr></thead><tbody>${row('Mon portefeuille',S)}${row(esc(n),X,'notr')}<tr><td class="l"><b>Écart</b></td><td class="num"><b>${moneyS2(S.val-X.val)}</b></td><td></td><td></td>${S.long?'<td></td>':''}</tr></tbody></table></div>`
        :`<div class="mut">${B.out?'Comparaison impossible : les ventes dépassent ce que l\'indice aurait donné.':'Comparaison impossible : indice ou taux de change inconnu à la date d\'une opération.'}</div>`}</div>
    ${ys.length?`<div class="chartc nozoom"><div class="ct">Dividendes encaissés par an</div>${pfBars(ys.slice(-12).map(y=>({t:y,v:byT[y]})),{v:r=>r.v,fmt:v=>plain(money(v)),color:'#d09a3c'})}</div>`:''}</div>`;
}
function pfHistHTML(h){
  const pts=h.filter(p=>p.val!=null);if(pts.length<3)return `<div class="mut">Pas assez d'historique de cours pour tracer l'évolution (l'historique couvre la dernière année).</div>`;
  const mo=pts.map(p=>p.d.slice(0,7)),step=Math.max(1,Math.ceil(new Set(mo).size/6)); // une étiquette par début de mois, 6 au plus
  let k=0;const lab=pts.map((p,i)=>{if(i&&mo[i]===mo[i-1])return '';return (k++%step)?'':new Date(p.d+'T12:00:00').toLocaleDateString(LOC,{month:'short',year:'2-digit'});});
  return hlines({labels:pts.map(p=>dfr(p.d)),lab,nozero:1,title:'Valeur du portefeuille et capital investi',g:'pf_hist',fmt:v=>money(v),axis:moneyS,series:[{n:'Valeur',v:pts.map(p=>p.val),c:'var(--accent)'},{n:'Capital investi',v:pts.map(p=>p.inv),c:'#a7adb7'}],
    help:''});
}
const pfFx=rows=>rows.some(r=>r.open&&(r.unk||Math.abs(r.fxp||0)>1e-6)); // au moins une ligne dans une autre devise que celle affichée
const PFV={
  ov:(rows,tot)=>{const open=rows.filter(r=>r.open),dy=pfWavg(rows,r=>r.c&&r.c.div_yield),rc=pfWavg(rows,r=>r.c&&r.c.roic);
    return `<div class="ktiles kn" role="table">${KHN()}${pfTile('Valeur',plain(money(tot.val)),tot.missing?`${tot.missing} ligne(s) sans cours`:`${tot.n} ${plur(tot.n,'position')}`)}
      ${pfTile('Plus-value latente',moneyS2(tot.pl),nul(tot.plp)?'':`${plain(pct(tot.plp,1,true))} sur un coût de ${plain(money(tot.cost))}`)}
      ${pfFx(rows)?pfTile('Dont effet de change',moneyS2(tot.fxp),`achats au taux de leur date, en ${st.ccy}`,'','pf_fx'):''}
      ${pfTile('Plus-values réalisées',moneyS2(tot.real),'ventes, frais déduits')}
      ${pfTile('Dernière séance',moneyS2(tot.day),nul(tot.dayp)?'':plain(pct(tot.dayp,2,true)))}
      ${pfTile('Dividendes attendus / an',nul(dy.v)?D:plain(money(dy.v*tot.val)),nul(dy.v)?'':`<span>rendement</span> ${plain(pct(dy.v,2))}`)}
      ${pfTile('ROIC moyen',nul(rc.v)?D:plain(pct(rc.v,1)),rc.cover<.999&&rc.v!=null?`${fr(rc.cover*100,0)}${PSP}% de la valeur couverte`:'pondéré par la valeur','','roic')}</div>
      <div class="charts2" style="margin-top:12px"><div class="chartc nozoom"><div class="ct">Répartition par position</div>${pfDonut(open.map(r=>({n:r.c?r.c.ticker+' · '+r.c.name:r.sid,v:r.val})),{title:'Positions',center:'Valeur'})}</div>
      <div id="pfHist"><div class="chartc"><div class="ct">Valeur du portefeuille</div><div class="mut">Chargement de l'historique des cours…</div></div></div></div>
      <div class="gtitle">Positions</div><div class="card pftab"><table class="biztab"><thead><tr><th class="l">Titre</th><th>Quantité</th><th>Prix de revient ${qi('pf_avg')}</th><th>Cours</th><th>Valeur</th><th>+/- value ${qi('pf_pl')}</th><th>%</th>${pfFx(rows)?`<th>Change ${qi('pf_fx')}</th>`:''}<th>Poids ${qi('pf_w')}</th><th>Séance</th></tr></thead><tbody>${
        open.map(r=>{const c=r.c;return `<tr><td class="l"><a data-open="${esc(r.sid)}" class="wntk">${esc(c?c.ticker:r.sid)}</a> <span class="mut">${esc(c?c.name:'titre sorti des indices')}</span></td><td class="num">${fr(r.q,r.q%1?3:0)}</td><td class="num">${c?pxFmt(r.avg,c):fr(r.avg,2)}</td><td class="num">${c?pxFmt(liveVal(c,'last_px'),c):D}</td><td class="num">${nul(r.val)?D:plain(money(r.val))}</td><td class="num">${moneyS2(r.pl)}</td><td class="num">${pctC(r.plp)}</td>${pfFx(rows)?`<td class="num">${r.unk?`<span title="Taux passé inconnu : taux actuel utilisé">${D}</span>`:moneyS2(r.fxp)}</td>`:''}<td class="num">${nul(r.w)?D:plain(pct(r.w,1))}</td><td class="num">${c?pctC(liveVal(c,'chg_1d')):D}</td></tr>`;}).join('')}</tbody></table></div>
      ${tot.unk?`<div class="dnote pfunk"><div>Taux de change passé inconnu pour ${tot.unk} ${plur(tot.unk,'opération')} : le taux actuel est utilisé, leur effet de change n'est pas mesuré.</div></div>`:''}
      ${rows.some(r=>r.over)?`<div class="dnote"><div>Une vente porte sur plus de titres que détenus à sa date : la quantité vendue en trop est ignorée. Vérifiez l'onglet Opérations.</div></div>`:''}`;},
  alloc:(rows)=>{const cc=pfConc(rows),cap=r=>{const m=r.c&&r.c.mcap;return r.c&&r.c.etf?'ETF':!m?null:m>=2e11?'Méga (> 200 Md$)':m>=1e10?'Grandes (10-200 Md$)':m>=2e9?'Moyennes (2-10 Md$)':'Petites (< 2 Md$)';};
    const ch=(t,key)=>`<div class="chartc nozoom"><div class="ct">${t}</div>${pfDonut(pfGroup(rows,key).map(g=>({n:g.k,v:g.v})),{title:t})}</div>`;
    return `<div class="ktiles kn" role="table">${KHN()}${pfTile('Positions',String(cc.n),'lignes ouvertes')}${pfTile('Nombre effectif de positions',nul(cc.eff)?D:fr(cc.eff,1),'1 / somme des poids au carré : plus il est proche du nombre de lignes, plus le portefeuille est équilibré')}
      ${pfTile('Poids des 5 premières lignes',plain(pct(cc.top5,1)),cc.top5>.6?'portefeuille concentré':'')}</div>
      <div class="charts2" style="margin-top:12px">${ch('Secteurs',r=>r.c&&(r.c.etf?pfSplitEtf(r.c.sec,null):r.c.sector))}${ch('Pays',r=>r.c&&(r.c.etf?pfSplitEtf(r.c.hs&&r.c.hs.ctry,null):r.c.country))}${ch('Devises de cotation',r=>r.c&&(r.c.px_ccy==='GBp'?'GBP':r.c.px_ccy||r.c.currency))}
      ${ch('Indice',r=>r.c&&(r.c.etf?'ETF':DATA.indices[r.c.index]))}${ch('Taille des sociétés',cap)}${ch('Avantage concurrentiel (MOAT)',r=>r.c&&r.c.etf?'ETF':r.c&&r.c.moat&&r.c.moat.w?'MOAT '+r.c.moat.w.toLowerCase():'Non évalué ou aucun')}</div>
      `;},
  perf:(rows,tot)=>{const open=rows.filter(r=>r.open),H=[['Séance','chg_1d'],['1 semaine','perf_1w'],['1 mois','perf_1m'],['3 mois','perf_3m'],['Depuis le 1er janvier','perf_ytd'],['1 an','perf_1y']];
    const wp=H.map(([l,k])=>[l,pfPerf(rows,r=>r.c&&(k==='chg_1d'?liveVal(r.c,k):r.c[k]))]);
    return `<div id="pfSince"><div class="mut">Chargement…</div></div><div class="gtitle">Composition actuelle</div><div class="ktiles kn" role="table">${KHN()}${wp.map(([l,x])=>pfTile(l,nul(x.v)?D:`<span class="${x.v>=0?'pos':'neg'}">${plain(pct(x.v,1,true))}</span>`,x.cover<.999&&x.v!=null?`${fr(x.cover*100,0)}${PSP}% de la valeur couverte`:'composition actuelle')).join('')}</div>
      <div class="help" style="margin-top:4px">Performances à composition actuelle, hors dividendes.</div>
      <div class="charts2" style="margin-top:12px"><div class="chartc nozoom"><div class="ct">Plus-value latente par position</div>${pfBars(open,{v:r=>r.pl,fmt:v=>plain(money(v)),signed:1,sub:r=>nul(r.plp)?'':plain(pct(r.plp,1,true))})}</div>
      <div class="chartc nozoom"><div class="ct">Contribution à la plus-value totale</div>${pfBars(open,{v:r=>r.pl!=null&&tot.pl?r.pl/Math.abs(tot.pl):null,fmt:v=>plain(pct(v,1,true)),signed:1,empty:'Pas de plus-value à répartir.'})}</div>
      <div class="chartc nozoom"><div class="ct">Performance depuis l'achat (prix de revient)</div>${pfBars(open,{v:r=>r.plp,fmt:v=>plain(pct(v,1,true)),signed:1})}</div>
      <div class="chartc nozoom"><div class="ct">Plus-values réalisées par titre</div>${pfBars(rows.filter(r=>r.real),{v:r=>r.real,fmt:v=>plain(money(v)),signed:1,empty:'Aucune vente pour le moment.'})}</div></div>`;},
  qual:(rows)=>{const W=f=>f==='pe'||f==='fpe'?pfHarm(rows,r=>r.c&&r.c[f]):pfWavg(rows,r=>r.c&&(f==='net_debt_ebitda'&&r.c.net_debt_ebitda===-1?r.c._nde:r.c[f]));
    const F=[['PER','pe',v=>n(v,1)],['PER prévisionnel','fpe',v=>n(v,1)],['Rendement du free cash-flow','fcf_yield',v=>plain(pct(v,1))],['ROIC','roic',v=>plain(pct(v,1))],['Marge opérationnelle','op_margin',v=>plain(pct(v,1))],['Croissance du CA (1 an)','rev_growth',v=>plain(pct(v,1,true))],['Dette nette / EBITDA','net_debt_ebitda',v=>n(v,1)+'×'],['Bêta','beta',v=>n(v,2)],['Volatilité moyenne des lignes','volatility',v=>plain(pct(v,0))],['Baisse maximale moyenne des lignes','max_dd',v=>plain(pct(v,1))]];
    const cov=x=>x.cover<.999?`${fr(x.cover*100,0)}${PSP}% de la valeur couverte`:'pondéré par la valeur';
    const sg=pfGroup(rows,r=>r.c&&r.c.trend);
    return `<div class="gtitle">Indicateurs pondérés</div><div class="ktiles kn" role="table">${KHN()}${F.map(([l,k,f])=>{const x=W(k);return pfTile(l,nul(x.v)?D:f(x.v),cov(x),'',{pe:'pf_harm',fpe:'pf_harm',volatility:'pf_lvol',max_dd:'pf_ldd'}[k]||k);}).join('')}</div>
      <div class="charts2" style="margin-top:12px"><div class="chartc nozoom"><div class="ct">Tendance des cours ${qi('trend')}</div>${pfDonut(sg.map(g=>({n:g.k,v:g.v})),{title:'Tendance'})}</div></div>
      `;},
  look:rows=>pfLookTab(rows),
  div:(rows,tot)=>{const open=rows.filter(r=>r.open),inc=r=>r.val>0&&r.c&&r.c.div_yield!=null?r.val*r.c.div_yield:null,I=open.reduce((s,r)=>s+(inc(r)||0),0);
    const yoc=tot.cost>0?I/tot.cost:null,payers=open.filter(r=>inc(r)>0).length;
    return `<div class="ktiles kn" role="table">${KHN()}${pfTile('Dividendes attendus / an',plain(money(I)),'au rendement actuel de chaque titre')}${pfTile('Par mois en moyenne',plain(money(I/12)),'')}
      ${pfTile('Rendement du portefeuille',tot.val>0?plain(pct(I/tot.val,2)):D,'dividendes / valeur')}${pfTile('Rendement sur coût',nul(yoc)?D:plain(pct(yoc,2)),'dividendes / prix payé')}
      ${pfTile('Lignes qui versent un dividende',`${payers} / ${open.length}`,'')}</div>
      <div class="charts2" style="margin-top:12px"><div class="chartc nozoom"><div class="ct">Dividendes attendus par ligne</div>${pfBars(open.filter(r=>inc(r)>0).sort((a,b)=>inc(b)-inc(a)),{v:inc,fmt:v=>plain(money(v)),color:'#d09a3c',sub:r=>plain(pct(r.c.div_yield,2))})}</div>
      <div class="chartc nozoom"><div class="ct">D'où viennent les dividendes</div>${pfDonut(open.filter(r=>inc(r)>0).map(r=>({n:r.c.ticker+' · '+r.c.name,v:inc(r)})),{title:'Dividendes',center:'Par an'})}</div></div>
      <div class="help">Estimation avant impôts. Les dividendes futurs ne sont pas garantis.</div>`;},
  ops:()=>pfOpsHTML()
};
function pfOpsHTML(){
  const f=PF.form||{t:'B',sid:'',q:'',p:'',f:'',d:TODAY},c=f.sid?BYID[f.sid]:null;
  const ops=[...PF.data.ops].reverse();
  return `${PF.err?`<div class="aerr">${esc(PF.err)}</div>`:''}${PF.msg?`<div class="aok">${esc(PF.msg)}</div>`:''}
  <div class="card pfform"><h4>${f.id?'Modifier l\'opération':'Nouvelle opération'}</h4><form data-pfform="1">
    <div class="pfseg"><label><input type="radio" name="t" value="B" ${f.t!=='S'?'checked':''}> Achat</label><label><input type="radio" name="t" value="S" ${f.t==='S'?'checked':''}> Vente</label></div>
    <label class="pff w2">Titre<input list="pfList" name="sid" required placeholder="Ticker, nom ou ISIN" value="${c?esc(pfLab(c)):''}" autocomplete="off"></label>
    <label class="pff">Quantité<input name="q" inputmode="decimal" required value="${esc(String(f.q))}"></label>
    <label class="pff">Prix unitaire <span class="mut" id="pfCcy">${c?esc(pfCcy(c)):''}</span><input name="p" inputmode="decimal" required value="${esc(String(f.p))}"></label>
    <label class="pff">Frais<input name="f" inputmode="decimal" value="${esc(String(f.f||''))}" placeholder="0"></label>
    <label class="pff">Date<input type="date" name="d" required max="${TODAY}" value="${esc(f.d)}"></label>
    <div class="pfbtns"><button class="abtn">${f.id?'Enregistrer':'Ajouter'}</button>${f.id?'<button type="button" class="abtn sec" data-pfcancel="1">Annuler</button>':''}</div></form>
    <datalist id="pfList">${SALL.map(x=>`<option value="${esc(pfLab(x))}">`).join('')}</datalist>
    <div class="help">Le prix et les frais sont dans la devise de cotation du titre (les actions de Londres sont cotées en pence : GBp). Le prix est prérempli avec le dernier cours.</div></div>
  <div class="gtitle hgt"><span>Historique des opérations (${ops.length})</span><span class="pfio"><button class="abtn sec" data-pfexport="1">Exporter (CSV)</button><label class="abtn sec">Importer (CSV)<input type="file" accept=".csv,.txt,text/csv" data-pfimport="1" hidden></label></span></div>
  ${ops.length?`<div class="card pftab"><table class="biztab"><thead><tr><th class="l">Date</th><th class="l">Opération</th><th class="l">Titre</th><th>Quantité</th><th>Prix</th><th>Frais</th><th>Montant</th><th></th></tr></thead><tbody>${ops.map(o=>{const c=BYID[o.sid];
    return `<tr><td class="l">${esc(dLong(o.d))}</td><td class="l"><span class="pfop ${o.t}">${o.t==='B'?'Achat':'Vente'}</span></td><td class="l">${c?`<a data-open="${esc(o.sid)}" class="wntk">${esc(c.ticker)}</a> <span class="mut">${esc(c.name)}</span>`:esc(o.sid)}</td><td class="num">${fr(o.q,o.q%1?3:0)}</td><td class="num">${c?pxFmt(o.p,c):fr(o.p,2)}</td><td class="num">${o.f?(c?pxFmt(o.f,c):fr(o.f,2)):D}</td><td class="num">${c?pxFmt(o.q*o.p+(o.t==='B'?o.f:-o.f),c):D}</td><td class="pfact"><button data-pfedit="${esc(o.id)}" title="Modifier" aria-label="Modifier l'opération">✎</button><button data-pfdel="${esc(o.id)}" title="Supprimer" aria-label="Supprimer l'opération">✕</button></td></tr>${pfSplitRow(o,c)}`;}).join('')}</tbody></table></div>`:'<p class="mut">Aucune opération pour le moment.</p>'}
  <div class="help">Format CSV : <code>date;type;titre;quantité;prix;frais</code> — par exemple <code>15/03/2025;achat;MC.PA;10;612,40;4,90</code>. Le titre peut être le ticker, le code de la fiche ou l'ISIN ; le type « achat » ou « vente ».</div>`;
}
// Division intervenue depuis l'opération : signalée sous la ligne ; certains courtiers donnent déjà les prix et les quantités corrigés
function pfSplitRow(o,c){
  const k=splitK(c&&c.spl,o.d);if(k===1)return '';
  const L=c.spl.filter(x=>x[0]>o.d).map(([d,r])=>`<span>${r<1?`Regroupement ${fr(1/r,0)} pour 1`:`Division ${fr(r,r%1?2:0)} pour 1`}</span> <span class="notr">· ${dLong(d)}</span>`).join(' ');
  const q=o.q*k,p=o.p/k;
  return `<tr class="pfspl"><td></td><td class="l" colspan="7">${L} ${o.a?'':`<span>compté comme</span> <span class="notr">${fr(q,Math.abs(q-Math.round(q))>1e-6?3:0)} × ${plain(pxFmt(p,c))}</span>`} <label><input type="checkbox" data-pfadj="${esc(o.id)}" ${o.a?'checked':''}> <span>déjà corrigé dans la saisie</span></label></td></tr>`;
}
function pfSubmit(form){
  const fd=new FormData(form),co=pfFind(fd.get('sid')),num=s=>+String(s||'').replace(/\s/g,'').replace(',','.');
  const o={t:fd.get('t')==='S'?'S':'B',sid:co?co.id:'',q:num(fd.get('q')),p:num(fd.get('p')),f:fd.get('f')?num(fd.get('f')):0,d:String(fd.get('d')||'')};
  PF.err=!co?'Titre introuvable : choisissez-le dans la liste.':!(o.q>0)?'Quantité invalide.':!(o.p>0)?'Prix invalide.':!(o.f>=0)?'Frais invalides.':!/^\d{4}-\d{2}-\d{2}$/.test(o.d)?'Date invalide.':o.d>TODAY?'La date ne peut pas être dans le futur.':'';
  if(PF.form&&PF.form.a&&PF.form.sid===o.sid)o.a=1;
  if(!PF.err&&o.t==='S'){const k=o.a?1:splitK(co.spl,o.d),held=((pfPositions(pfAdj(PF.data.ops.filter(x=>!PF.form||x.id!==PF.form.id),BYID),o.d)[o.sid]||{}).q||0)/k;if(o.q>held*(1+1e-6)+1e-9)PF.err=`Vente impossible : ${fr(held,held%1?3:0)} titre(s) ${co.ticker} détenu(s) le ${dLong(o.d)}.`;}
  if(PF.err){PF.msg='';PF.form={...(PF.form||{}),...o,sid:co?co.id:''};return renderPF();}
  const editing=PF.form&&PF.form.id;
  const ops=editing?[...PF.data.ops.filter(x=>x.id!==editing),{...o,id:editing}]:[...PF.data.ops,o];
  pfPut(ops);PF.form=null;PF.msg=`${o.t==='B'?'Achat':'Vente'} de ${fr(o.q,o.q%1?3:0)} ${co.ticker} ${editing?'modifié':'ajouté'}${o.t==='S'?'e':''}.`;renderPF();
}
function pfAddFor(id){ // depuis une fiche : opération préremplie
  const c=BYID[id];closeDetail();PF.form={t:'B',sid:id,q:'',p:c&&c.last_px?String(c.last_px):'',f:'',d:TODAY};PF.msg='';PF.err='';st.pft='ops';store.set('pft','ops');st.nav='pf';switchTab('pf');
}
function pfExport(){
  const sep=';',f=v=>String(v).replace('.',',');
  const txt='﻿date;type;titre;quantité;prix;frais;nom;déjà corrigé des divisions\n'+PF.data.ops.map(o=>{const c=BYID[o.sid];return [o.d,o.t==='B'?'achat':'vente',c?c.id:o.sid,f(o.q),f(o.p),f(o.f||0),'"'+(c?c.name:'').replace(/[";]/g,"'")+'"',o.a?'oui':''].join(sep);}).join('\n');
  const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([txt],{type:'text/csv;charset=utf-8'}));a.download=`screenx_portefeuille_${TODAY}.csv`;a.click();
}
function pfImport(file){
  const r=new FileReader();r.onload=()=>{const {ops,errs}=pfCsvParse(r.result,pfFind);
    if(!ops.length){PF.err=errs.length?errs.slice(0,5).join(' · '):'Aucune opération lisible dans ce fichier.';PF.msg='';return renderPF();}
    // opérations déjà enregistrées (même fichier importé deux fois) : pas ajoutées une seconde fois
    const key=o=>[o.d,o.t,o.sid,o.q,o.p,o.f].join('|'),have=new Map();PF.data.ops.forEach(o=>have.set(key(o),(have.get(key(o))||0)+1));
    const add=ops.filter(o=>{const n=have.get(key(o))||0;if(n)have.set(key(o),n-1);return !n;}),dup=ops.length-add.length;
    if(PF.data.ops.length+add.length>PF_MAX){PF.err=`Import annulé : ${PF_MAX} opérations au plus dans un portefeuille.`;PF.msg='';return renderPF();}
    if(add.length)pfPut([...PF.data.ops,...add]);
    PF.msg=`${add.length} ${plur(add.length,'opération')} importée${add.length>1?'s':''}.`+(dup?` ${dup} déjà enregistrée${dup>1?'s':''}, non ajoutée${dup>1?'s':''}.`:'');PF.err=errs.length?`${errs.length} ligne(s) ignorée(s) : ${errs.slice(0,4).join(' · ')}`:'';renderPF();};
  r.readAsText(file);
}

