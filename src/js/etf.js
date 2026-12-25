/* ============ lot 6 : ETF, chevauchement, simulateur ============ */
const ET_CAT=['Actions','Style et dividendes','Secteurs','Thèmes','Obligations','Monétaire','Matières premières et crypto'];
const ET_REP={P:'Physique',S:'Synthétique'}, ET_DIS={C:'Capitalisant',D:'Distribuant',CD:'Capitalisant ou distribuant'};
const etAum=e=>nul(e.aumu)?D:money(e.aumu), etFee=v=>nul(v)?D:pct(v,Math.abs(v*1e4-Math.round(v*1e4))>.005?3:2);
const etPea=e=>e.pea==='oui'?'Oui':e.pea==='non'?'Non':D;
const etPt=v=>nul(v)?D:`${v>0?'+':''}${fr(v*100,2)} pt`;
const etName=e=>`<a data-open="${esc(e.id)}" class="wntk notr">${esc(e.ticker)}</a> <span class="mut notr">${esc(e.name)}</span>`;
const ETCOL=[ // clé, titre, valeur de tri, affichage, définition
  ['ticker','ETF',e=>e.ticker,null],['cat','Catégorie',e=>e.cat,e=>esc(e.cat)],['reg','Région',e=>e.reg,e=>e.reg?esc(e.reg):D],
  ['fee','Frais',e=>e.fee,e=>etFee(e.fee),'etf_fee'],['aumu','Encours',e=>e.aumu,etAum,'etf_aum'],['rep','Réplication',e=>ET_REP[e.rep],e=>ET_REP[e.rep]||D,'etf_rep'],
  ['dis','Dividendes',e=>ET_DIS[e.dis],e=>ET_DIS[e.dis]||D,'etf_dis'],['pea','PEA',e=>e.pea==='oui'?2:e.pea==='non'?1:null,etPea,'etf_pea'],
  ['chg_1d','Séance',e=>liveVal(e,'chg_1d'),e=>pctC(liveVal(e,'chg_1d'))],['perf_ytd','Depuis janv.',e=>e.perf_ytd,e=>pctC(e.perf_ytd)],['perf_1y','1 an',e=>e.perf_1y,e=>pctC(e.perf_1y)],
  ['perf_3y','3 ans / an',e=>e.perf_3y,e=>pctC(e.perf_3y),'etf_perf'],['perf_5y','5 ans / an',e=>e.perf_5y,e=>pctC(e.perf_5y),'etf_perf']];
const ETF_FK={ec:'etcat',er:'etreg',ez:'etz',ef:'etfee',ea:'etaum',ep:'etrep',ed:'etdis',eo:'etpea',eq:'etq',es:'ets'};
Object.values(ETF_FK).forEach(k=>{st[k]='';}); st.etd=-1;
const etfList=()=>{const f={cat:st.etcat,reg:st.etreg,z:st.etz,fee:+st.etfee,aum:+st.etaum,rep:st.etrep,dis:st.etdis,pea:st.etpea},q=fold(st.etq),C=ETCOL.find(x=>x[0]===st.ets)||ETCOL[4],g=C[2],d=C[0]===st.ets?st.etd:-1;
  return ETFS.filter(e=>etfPass(e,f)&&(!q||matchQ(e,q))).sort((a,b)=>{const x=g(a),y=g(b);if(nul(x)||nul(y))return nul(x)-nul(y);return d*(typeof x==='string'?x.localeCompare(y,LANG):x-y);});};
function etfTable(L,sort){
  const cur=sort?(ETCOL.some(c=>c[0]===st.ets)?st.ets:'aumu'):'';
  return `<div class="card tscroll" tabindex="0" role="region" aria-label="Liste des ETF"><table class="biztab etab"><thead><tr>${ETCOL.map(([k,t,,,g],i)=>{const on=cur===k;
    return `<th class="${i<3?'l':''}"${on?` aria-sort="${st.etd>0?'ascending':'descending'}"`:''}>${sort?`<button type="button" class="thb" data-ets="${k}">${t}${on?(st.etd>0?' ▲':' ▼'):''}</button>`:t}${g?' '+qi(g):''}</th>`;}).join('')}</tr></thead><tbody>${
    L.map(e=>`<tr><td class="l">${wlBtn(e)}${etName(e)}</td>${ETCOL.slice(1).map(([k,,,h],i)=>`<td class="${i<2?'l mut':'num'}">${k==='dis'&&e.dis==='CD'?'Cap. ou dist.':(x=>isND(x)?'':x)(h(e))}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
}
function etfCSV(L,label){
  const cols=[['Code',e=>e.id],['ISIN',e=>e.isin||null],['Nom',e=>e.name],['Catégorie',e=>e.cat],['Région',e=>e.reg||null],['Indice suivi',e=>e.idx||null],['Frais courants (%)',e=>nul(e.fee)?null:+(e.fee*100).toFixed(4)],
    ['Encours (USD)',e=>e.aumu||null],['Réplication',e=>ET_REP[e.rep]||null],['Dividendes',e=>ET_DIS[e.dis]||null],['PEA',e=>e.pea||null],['Domicile',e=>e.dom||null],['Devise',e=>e.px_ccy],['Cours',e=>e.last_px],
    ...[['1 an','perf_1y'],['3 ans par an','perf_3y'],['5 ans par an','perf_5y']].map(([t,k])=>[`Performance ${t} (%)`,e=>nul(e[k])?null:e[k]*100])];
  const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([csvText(L,cols,pick(store.get('csvfmt'),['fr','intl'],'fr'))],{type:'text/csv;charset=utf-8'}));a.download=`screenx_${label}_${DATA.generated.slice(0,10)}.csv`;a.click();
}
const etNav=k=>`<div class="chips etnav">${[['etf','Liste'],...(featOn('etfx')?[['etfx','Chevauchement']]:[]),...(featOn('sim')?[['sim',"Et si j'avais investi"]]:[])].map(([t,l])=>`<button type="button" class="chip ${k===t?'on':''}" data-nav-go="${t}"${k===t?' aria-current="page"':''}>${l}</button>`).join('')}</div>`;
function renderEtf(){
  const T=$('#tab-etf'),opt=(v,t,c)=>`<option value="${esc(v)}" ${String(c)===String(v)?'selected':''}>${esc(t)}</option>`,uq=k=>[...new Set(ETFS.map(e=>e[k]).filter(Boolean))].sort((a,b)=>a.localeCompare(b,LANG));
  const sel=(k,lab,all,L)=>`<select data-etfk="${k}" aria-label="${lab}">${opt('',all,st[k])}${L.map(([v,t])=>opt(v,t,st[k])).join('')}</select>`;
  T.innerHTML=`<div class="hhead"><h1>ETF</h1><span class="mut" id="etN"></span>${etNav('etf')}</div>
    <div class="ntool${st.etopen?' open':''}"><input type="search" id="etQ" placeholder="Nom, code, ISIN ou indice" aria-label="Chercher un ETF" value="${esc(st.etq)}" autocomplete="off">
    <button type="button" id="etF" class="${st.etopen?'on':''}" aria-expanded="${!!st.etopen}"></button>
    ${sel('etz','Place de cotation','Toutes les places',[['EU','Europe (UCITS)'],['US','États-Unis']])}${sel('etcat','Catégorie','Toutes les catégories',ET_CAT.map(x=>[x,x]))}${sel('etreg','Région','Toutes les régions',uq('reg').map(x=>[x,x]))}
    ${sel('etfee','Frais courants','Tous les frais',[['0.1','Frais ≤ 0,10 %'],['0.2','Frais ≤ 0,20 %'],['0.4','Frais ≤ 0,40 %']])}${sel('etaum','Encours','Tous les encours',[['1','Encours ≥ 1 Md$'],['10','Encours ≥ 10 Md$'],['100','Encours ≥ 100 Md$']])}
    ${sel('etrep','Réplication','Toutes les réplications',Object.entries(ET_REP))}${sel('etdis','Dividendes','Capitalisant ou distribuant',[['C','Capitalisant'],['D','Distribuant']])}${sel('etpea','PEA','PEA ou non',[['1','Éligible au PEA']])}
    <button type="button" class="chip" data-etcsv="1">Exporter (CSV)</button></div><div id="etT"></div>`;
  const nF=()=>{const n=[...T.querySelectorAll('[data-etfk]')].filter(s=>s.value).length;$('#etF').innerHTML=`<span>Filtres</span>${n?` <b class="notr">${n}</b>`:''}`;};nF();
  $('#etF').onclick=()=>{st.etopen=!st.etopen;const b=$('#etF');b.classList.toggle('on',st.etopen);b.setAttribute('aria-expanded',st.etopen);b.parentElement.classList.toggle('open',st.etopen);};
  const draw=()=>{const L=etfList();$('#etN').textContent=`${L.length} sur ${ETFS.length}`;$('#etT').innerHTML=L.length?etfTable(L,true):'<div class="mut">Aucun ETF ne correspond.</div>';};
  draw();T._draw=draw;
  $('#etQ').oninput=e=>{st.etq=e.target.value;draw();writeHash();};
  T.querySelectorAll('[data-etfk]').forEach(s=>s.onchange=()=>{st[s.dataset.etfk]=s.value;nF();draw();writeHash();});
}
/* --- fiche ETF --- */
const ETABS=[['gen',"Vue d'ensemble"],['hold','Composition']];
function etHead(c){
  return `<div class="mut dmeta" style="font-size:12px">${[c.z==='US'?'ETF coté aux États-Unis':c.etc?'ETC coté en Europe (hors UCITS)':'ETF UCITS coté en Europe',c.cat,c.reg].filter(Boolean).map(x=>`<span>${esc(x)}</span>`).join(' · ')}${c.isin?` · <span class="notr">${esc(c.isin)}</span>`:''}</div>
    <div class="dact">${wlBtn(c,true)}${cmpBtn(c,true)}<button type="button" class="cmpbtn" data-pfadd="${esc(c.id)}">Ajouter au portefeuille</button>${c.full&&featOn('etfx')?`<button type="button" class="cmpbtn" data-ovadd="${esc(c.id)}">Chevauchement</button>`:''}${simBtn(c)}</div>`;
}
const simBtn=c=>featOn('sim')&&featOn('etf')?`<button type="button" class="cmpbtn" data-sim="${esc(c.id)}">Et si j'avais investi</button>`:'';
const etRows=(t,L)=>`<div class="card"><h4>${t}</h4><table class="biztab"><tbody>${L.filter(r=>r[1]!=null&&r[1]!==''&&!isND(String(r[1]))).map(([l,v,g])=>`<tr><td class="l" style="font-weight:400">${l}${g?' '+qi(g):''}</td><td>${v}</td></tr>`).join('')}</tbody></table></div>`;
function etGen(c){
  const cur=c.px_ccy==='GBp'?'GBP (pence)':c.px_ccy||'',dt=s=>s?` <small class="mut">${dfrY(s)}</small>`:'',p=k=>nul(c[k])?null:pctC(c[k]);
  const aum=nul(c.aumu)?null:money(c.aumu)+dt(c.aum_d),yl=c.div_yield>0?pct(c.div_yield,2):null,src=c.src?`<span class="wrap"><span>${esc(c.src)}</span>${dt(c.src_d)}</span>`:null;
  const idx=c.idx?`<span class="notr">${esc(c.idx)}</span>`:null,td=nul(c.td5)?null:etPt(c.td5),vol=nul(c.volatility)?null:pct(c.volatility,0);
  const K=[['Indice suivi',idx],['Frais courants',etFee(c.fee),'etf_fee'],['Encours du fonds',aum,'etf_aum'],['Réplication',ET_REP[c.rep],'etf_rep'],['Dividendes',ET_DIS[c.dis],'etf_dis'],['Rendement du dividende',yl],
    ['Éligible au PEA',etPea(c),'etf_pea'],['Domicile',esc(c.dom||'')],['Devise de cotation',esc(cur)],['Source des caractéristiques',src]];
  const P=[['Dernière séance',p('chg_1d')],['1 mois',p('perf_1m')],['Depuis le 1er janvier',p('perf_ytd')],['1 an',p('perf_1y')],['3 ans, par an',p('perf_3y'),'etf_perf'],['5 ans, par an',p('perf_5y'),'etf_perf'],['10 ans, par an',p('perf_10y'),'etf_perf'],
    ["Écart avec l'indice sur 5 ans, par an",td,'etf_td'],['Volatilité sur 1 an',vol,'volatility'],['Baisse maximale sur 1 an',p('max_dd'),'max_dd']];
  return `<div class="dgrid">${chartCard(c)}${etRows('Caractéristiques',K)}${etRows(`Performances <span class="mut" style="text-transform:none;letter-spacing:0;font-weight:500">· dividendes réinvestis, en ${esc(cur)}</span>`,P)}</div>`;
}
const etShare=(t,L,f)=>{if(!L||!L.length)return '';const mx=Math.max(...L.map(x=>x[1]));return `<div class="card"><h4>${t}</h4><table class="biztab shtab"><tbody>${L.map(([k,v])=>`<tr><td class="l" style="font-weight:400"><span class="notr">${esc(f?f(k):k)}</span></td><td><span class="shr"><i style="width:${Math.max(1,v/mx*100).toFixed(0)}%;background:var(--bar)"></i></span>${fr(v,1)}${NBSP}%</td></tr>`).join('')}</tbody></table></div>`;};
const etTop=(L,n)=>{const r=L.slice(0,n),x=L.slice(n).reduce((s,y)=>s+y[1],0);return x>=.05?r.concat([[LANG==='en'?'Other':'Autres',+x.toFixed(2)]]):r;};
const coNm=c=>c.name.replace(/ \(Class [A-C]\)$/,'');
const etCo=(n,id)=>id&&BYID[id]?`<a data-open="${esc(id)}" class="wntk notr">${esc(BYID[id].ticker)}</a> <span class="mut notr">${esc(coNm(BYID[id]))}</span>`:`<span class="notr" style="font-weight:400">${esc(n)}</span>`;
const BD_EN={"Trésor américain":"US Treasury","Agences publiques américaines":"US government agencies","Créances hypothécaires":"Mortgage-backed securities","Titres adossés à des actifs":"Asset-backed securities","Collectivités américaines":"US municipalities","États hors États-Unis":"Non-US governments","Entreprises":"Corporates","Autres obligations":"Other bonds"};
function etHold(c){
  const h=c.hs,tw=c.twin&&BYID[c.twin],syn=c.rep==='S',L=h&&h.r.length?h.r:null,co=k=>k==='Autres'&&LANG==='en'?'Other':countryName(k,LANG);
  const note=tw&&h?`<div class="dnote"><div><b>Estimation d'après <span class="notr">${esc(tw.ticker)}</span></b>, ETF américain qui suit le même indice, au ${dfrY(h.per)}.${syn?" Fonds à réplication synthétique : ces titres sont ceux de l'indice, pas ceux que le fonds détient.":''}</div></div>`
    :h?`<div class="mut f13note">Composition déclarée à la SEC au ${dfrY(h.per)}.</div>`
    :c.etc||c.cat==='Matières premières et crypto'?''
    :syn?`<div class="mut f13note">Composition non disponible : fonds à réplication synthétique.</div>`
    :c.top?'<div class="mut f13note">Composition complète non disponible pour ce fonds : seules les principales positions sont connues.</div>':'<div class="mut f13note">Composition non disponible pour ce fonds.</div>';
  const pos=L?`<div class="card"><h4>Principales positions<span class="r mut">${h.n} sociétés${h.cov<.97?` · ${fr(h.cov*100,0)} % de l'actif`:''}</span></h4><table class="biztab"><thead><tr><th class="l">Société</th><th>Poids</th></tr></thead><tbody>${L.map(([n,id,w])=>`<tr><td class="l">${etCo(n,id)}</td><td class="num">${fr(w,2)}${NBSP}%</td></tr>`).join('')}</tbody></table></div>`
    :c.top?`<div class="card"><h4>Principales positions</h4><table class="biztab"><thead><tr><th class="l">Société</th><th>Poids</th></tr></thead><tbody>${c.top.map(([n,id,w])=>`<tr><td class="l">${etCo(n,id)}</td><td class="num">${fr(w,2)}${NBSP}%</td></tr>`).join('')}</tbody></table></div>`:'';
  const sh=etShare('Secteurs',c.sec,k=>sectorName(k,LANG))+(h?etShare('Nature des titres',h.bd,k=>LANG==='en'?BD_EN[k]||k:k)+etShare("Pays d'immatriculation",etTop(h.ctry||[],10),co)+etShare('Devises',etTop(h.ccy||[],8)):'');
  const none=!pos&&!sh&&!note;
  return none?`<div class="mut">Ce produit ne détient pas d'actions.</div>`:`${note}<div class="charts2">${pos?`<div>${pos}</div>`:''}${sh?`<div class="stk">${sh}</div>`:''}</div>`;
}
const ET={gen:etGen,hold:etHold};
/* --- compositions complètes, lues à la demande --- */
const EHOLD={},etSrc=e=>!e||!e.full?null:e.own?e.id:e.twin;
function holdLoad(id){const k=etSrc(BYID[id]);if(!k)return Promise.resolve(null);
  return EHOLD[k]||(EHOLD[k]=(DATA.split?window.__fetchJSON('data/etf/'+encodeURIComponent(fileId(k))+'.json',DATA.generated):Promise.resolve((DATA.ehold||{})[k])).catch(e=>{delete EHOLD[k];throw e;}));}
/* --- champ de recherche qui ajoute un titre --- */
const pickHTML=(id,ph)=>`<div class="cmpadd"><input type="search" id="${id}" placeholder="${ph}" aria-label="${ph}" autocomplete="off"><div class="cmpres" id="${id}R" hidden></div></div>`;
function pickWire(id,pool,go){
  const q=$('#'+id),r=$('#'+id+'R');if(!q)return;
  q.oninput=()=>{const s=fold(q.value);if(!s){r.hidden=true;return;}
    const L=pool().map(c=>[rankQ(c,s),c]).filter(x=>x[0]<9).sort((a,b)=>a[0]-b[0]||szOf(b[1])-szOf(a[1])).slice(0,8);
    r.innerHTML=L.map(([,c])=>`<button type="button" data-pk="${esc(c.id)}"><b class="notr">${esc(c.ticker)}</b><span class="mut notr">${esc(c.name)}${c.etf?' · '+esc(c.id):''}</span></button>`).join('')||'<div class="mut" style="padding:8px 11px">Aucun résultat</div>';r.hidden=false;
    r.querySelectorAll('[data-pk]').forEach(b=>b.onclick=()=>go(b.dataset.pk));};
  q.onkeydown=e=>{if(e.key==='Enter'){const b=r.querySelector('[data-pk]');if(b){e.preventDefault();b.click();}}else if(e.key==='Escape'&&!r.hidden){e.stopPropagation();r.hidden=true;}};
}
/* --- chevauchement --- */
const OV_MAX=5,OVW={};
const ovOK=id=>{const e=own(BYID,id)&&BYID[id];return !!(e&&e.etf&&e.full);};
st.ov=(()=>{try{const a=JSON.parse(store.get('ov')||'[]');return Array.isArray(a)?a.filter(ovOK).slice(0,OV_MAX):[];}catch(e){return [];}})();
function ovSet(L){st.ov=L.filter(ovOK).slice(0,OV_MAX);store.set('ov',JSON.stringify(st.ov));if(st.tab==='etfx')renderOv();writeHash();}
function ovAdd(id){if(!st.ov.includes(id)){if(st.ov.length>=OV_MAX){cmpTray('5 ETF au maximum.');return;}ovSet([...st.ov,id]);}if($('#drawer').classList.contains('open'))closeDetail();navTo('etfx');}
function renderOv(){
  const T=$('#tab-etfx'),E=st.ov.map(id=>BYID[id]);
  T.innerHTML=`<div class="hhead"><h1>Chevauchement d'ETF</h1>${etNav('etfx')}</div>
    ${E.length<OV_MAX?pickHTML('ovQ','Ajouter un ETF (2 à 5)'):''}
    ${E.length?`<div class="ovsel">${E.map(e=>`<span class="tchip"><b class="notr">${esc(e.ticker)}</b> <span class="mut notr">${esc(e.name)}</span>${E.length>1?`<label>Part <input type="number" min="0" max="100" step="5" data-ovw="${esc(e.id)}" value="${OVW[e.id]??''}" placeholder="${fr(100/E.length,0)}" aria-label="Part de ${dv(esc(e.ticker))} en %"> %</label>`:''}<button type="button" data-ovdel="${esc(e.id)}" aria-label="Retirer ${dv(esc(e.ticker))}">×</button></span>`).join('')}</div>`:''}
    <div id="ovB">${E.length<2?'<div class="mut">Choisissez au moins deux ETF dont la composition complète est connue.</div>':'<div class="mut">Chargement…</div>'}</div>`;
  pickWire('ovQ',()=>ETFS.filter(e=>e.full&&!st.ov.includes(e.id)),ovAdd);
  if(E.length<2)return;
  const key=st.ov.join();
  Promise.all(st.ov.map(holdLoad)).then(H=>{if(st.tab!=='etfx'||st.ov.join()!==key)return;const draw=()=>{$('#ovB').innerHTML=ovBody(E,H);};draw();
    T.querySelectorAll('[data-ovw]').forEach(i=>i.oninput=()=>{const v=parseFloat(i.value);if(v>=0)OVW[i.dataset.ovw]=v;else delete OVW[i.dataset.ovw];draw();});},
    ()=>{if($('#ovB'))$('#ovB').innerHTML='<div class="mut">Données indisponibles pour le moment.</div>';});
}
function ovBody(E,H){
  const M=H.map(h=>ovMap(h.r)),N=E.length,P=E.map(e=>OVW[e.id]??100/N),X=ovExpo(H.map(h=>h.r),P),all=X.filter(x=>x.nb===N).length,est=E.filter(e=>e.twin);
  const hd=E.map(e=>`<th class="notr">${esc(e.ticker)}</th>`).join('');
  const mat=`<div class="card"><h4>Taux de chevauchement ${qi('ov_rate')}</h4><div class="tscroll" tabindex="0" role="region" aria-label="Taux de chevauchement"><table class="biztab ovm"><thead><tr><th class="l">ETF</th>${hd}</tr></thead><tbody>${E.map((e,i)=>`<tr><td class="l notr">${esc(e.ticker)}</td>${E.map((f,j)=>{if(i===j)return '<td class="mut">—</td>';const o=ovRate(M[i],M[j]);return `<td class="num" style="background:color-mix(in srgb,var(--accent) ${Math.round(o.rate*.35)}%,transparent)"><b>${fr(o.rate,1)}${NBSP}%</b><br><small class="mut">${o.n} en commun</small></td>`;}).join('')}</tr>`).join('')}</tbody></table></div></div>`;
  const tb=`<div class="card full"><h4>Exposition totale par société<span class="r mut">${fr(all,0)} sociétés communes à tous</span></h4><div class="tscroll" tabindex="0" role="region" aria-label="Exposition totale par société"><table class="biztab"><thead><tr><th class="l">Société</th><th>Exposition totale ${qi('ov_expo')}</th>${hd}</tr></thead><tbody>${X.slice(0,50).map(x=>`<tr><td class="l">${etCo(x.n,x.id)}</td><td class="num"><b>${fr(x.tot,2)}${NBSP}%</b></td>${x.w.map(w=>`<td class="num">${w>0?fr(w,2)+NBSP+'%':'—'}</td>`).join('')}</tr>`).join('')}</tbody></table></div></div>`;
  const per=`<div class="card"><h4>Compositions utilisées</h4><table class="biztab"><tbody>${E.map((e,i)=>`<tr><td class="l notr">${esc(e.ticker)}</td><td>${e.twin?`<span>estimation d'après</span> <span class="notr">${esc(e.twin)}</span>, `:''}${dfrY(H[i].per)}</td></tr>`).join('')}</tbody></table></div>`;
  return `<div class="dgrid">${mat}${per}${tb}</div>`;
}
/* --- simulateur --- */
const SIM_CCY=['EUR','USD','GBP','CHF'];
const SIMF=Object.assign({init:1000,monthly:100,y:'',m:'01',reinv:true,pct:'',fix:'',ccy:''},(()=>{try{const o=JSON.parse(store.get('sim')||'{}');return o&&typeof o==='object'&&!Array.isArray(o)?{init:+o.init>=0?+o.init:1000,monthly:+o.monthly>=0?+o.monthly:100,reinv:o.reinv!==false,pct:+o.pct>0?+o.pct:'',fix:+o.fix>0?+o.fix:'',ccy:SIM_CCY.includes(o.ccy)?o.ccy:''}:{};}catch(e){return {};}})());
st.simid='';
const simAmt=(v,c)=>Number(v).toLocaleString(LOC,{style:'currency',currency:c,currencyDisplay:'narrowSymbol',maximumFractionDigits:Math.abs(v)<100?2:0});
function openSim(id){if(!own(BYID,id))return;st.simid=id;SIMF.y='';if($('#drawer').classList.contains('open'))closeDetail();navTo('sim');}
function renderSim(){
  const T=$('#tab-sim'),c=BYID[st.simid],warn='<div class="dnote simw"><div><b>Performances passées, ne préjugent pas des performances futures.</b></div></div>';
  const head=`<div class="hhead"><h1>Et si j'avais investi</h1>${etNav('sim')}</div>${warn}${pickHTML('simQ',c?'Changer de titre':'Choisir une action ou un ETF')}`;
  const wire=()=>pickWire('simQ',()=>SALL.filter(x=>x.last_px>0),id=>{st.simid=id;SIMF.y='';renderSim();writeHash();});
  if(!c){T.innerHTML=head;wire();return;}
  if((DATA.split&&!c._full)||!EXT){T.innerHTML=head+'<div class="mut">Chargement…</div>';wire();
    Promise.all([ensureDetail(c),extLoad()]).then(()=>{if(st.tab==='sim'&&st.simid===c.id)renderSim();},()=>{T.innerHTML=head+'<div class="mut">Données indisponibles pour le moment.</div>';wire();});return;}
  const mo=c.mo;if(!mo){T.innerHTML=head+`<div class="gtitle"><span class="notr">${esc(c.ticker)} · ${esc(c.name)}</span></div><div class="mut">Historique mensuel indisponible pour ce titre.</div>`;wire();return;}
  const cur=c.px_ccy||c.currency,fx=EXT.fx_m||{},okc=SIM_CCY.filter(k=>simRate(fx,cur,k,mIdx(mo.m0)+mo.c.length-1)!=null),nat=cur==='GBp'?'GBP':cur;
  const L=okc.length?okc:[nat];if(!L.includes(SIMF.ccy))SIMF.ccy=L.includes(st.ccy)?st.ccy:L[0];
  const rate=i=>simRate(fx,cur,SIMF.ccy,i),f0=simFirst(mo,rate),e=mIdx(mo.m0)+mo.c.length-1;
  if(f0==null||f0>=e){T.innerHTML=head+'<div class="mut">Historique mensuel indisponible pour ce titre.</div>';wire();return;}
  let s=SIMF.y?mIdx(SIMF.y+'-'+SIMF.m):Math.max(f0,e-120);s=Math.min(Math.max(s,f0),e-1);SIMF.y=mKey(s).slice(0,4);SIMF.m=mKey(s).slice(5);
  const years=[];for(let y=Math.floor(f0/12);y<=Math.floor((e-1)/12);y++)years.push(y);
  const mn=k=>new Date(Date.UTC(2020,k,15)).toLocaleDateString(LOC,{month:'long',timeZone:'UTC'}),num=(n,l,v,x)=>`<label class="pff">${l}<input data-sf="${n}" inputmode="decimal" value="${esc(String(v).replace('.',LANG==='en'?'.':','))}" placeholder="${x||'0'}"></label>`;
  T.innerHTML=head+`<div class="gtitle"><a data-open="${esc(c.id)}" class="wntk notr">${esc(c.ticker)}</a> <span class="notr">${esc(c.name)}</span></div>
    <div class="card pfform simf"><form onsubmit="return false">${num('init','Montant initial',SIMF.init)}${num('monthly','Versement mensuel',SIMF.monthly)}
      <label class="pff">Mois de départ<select data-sf="m">${[...Array(12).keys()].map(k=>`<option value="${String(k+1).padStart(2,'0')}" ${+SIMF.m===k+1?'selected':''}>${esc(mn(k))}</option>`).join('')}</select></label>
      <label class="pff">Année<select data-sf="y">${years.map(y=>`<option ${+SIMF.y===y?'selected':''}>${y}</option>`).join('')}</select></label>
      <label class="pff">Frais par ordre (%)<input data-sf="pct" inputmode="decimal" value="${esc(String(SIMF.pct))}" placeholder="0"></label>${num('fix','Frais fixes par ordre',SIMF.fix)}
      <label class="pff">Votre devise<select data-sf="ccy">${L.map(k=>`<option ${SIMF.ccy===k?'selected':''}>${k}</option>`).join('')}</select></label>
      <label class="pff">Dividendes<select data-sf="reinv"><option value="1" ${SIMF.reinv?'selected':''}>Réinvestis</option><option value="" ${SIMF.reinv?'':'selected'}>Non réinvestis</option></select></label></form></div><div id="simR" aria-live="polite"></div>`;
  wire();
  const run=()=>{const o={start:SIMF.y+'-'+SIMF.m,init:+SIMF.init||0,monthly:+SIMF.monthly||0,reinv:SIMF.reinv,feePct:+SIMF.pct||0,feeFix:+SIMF.fix||0,rate};$('#simR').innerHTML=simHTML(simRun(mo,o),SIMF.ccy,c);};
  T.querySelectorAll('[data-sf]').forEach(i=>i.oninput=()=>{const k=i.dataset.sf,v=i.value;
    if(k==='reinv')SIMF.reinv=!!v;else if(['m','y','ccy'].includes(k))SIMF[k]=v;else{const x=parseFloat(v.replace(/[\s ]/g,'').replace(',','.'));SIMF[k]=x>=0&&isFinite(x)?Math.min(x,k==='pct'?100:1e9):'';}
    store.set('sim',JSON.stringify({init:SIMF.init,monthly:SIMF.monthly,reinv:SIMF.reinv,pct:SIMF.pct,fix:SIMF.fix,ccy:SIMF.ccy}));run();writeHash();});
  run();
}
function simHTML(r,cur,c){
  if(!r)return '<div class="mut">Indiquez un montant initial ou un versement mensuel, et un mois de départ antérieur au dernier cours.</div>';
  const a=v=>simAmt(v,cur),lb=r.pts.map(p=>new Date(mEnd(p.i)).toLocaleDateString(LOC,{month:'short',year:'numeric',timeZone:'UTC'})),ys=new Set(r.pts.map(p=>Math.floor(p.i/12))).size,step=Math.max(1,Math.ceil(ys/7));
  const lab=r.pts.map((p,k)=>p.i%12===0&&(Math.floor(p.i/12)%step===0)&&k<r.pts.length-2?String(Math.floor(p.i/12)):ys<3&&p.i%6===0?lb[k]:'');
  return `<div class="ktiles">${pfTile('Total investi',a(r.inv),r.fees>0?`dont ${a(r.fees)} de frais`:'')}${pfTile('Valeur finale',a(r.val),r.cash>0?`dont ${a(r.cash)} de dividendes encaissés`:'')}
    ${pfTile('Gain',`<span class="${r.gain>=0?'pos':'neg'}">${r.gain>0?'+':''}${a(r.gain)}</span>`,r.inv>0?plain(pct(r.gain/r.inv,1,true)):'')}${nul(r.irr)?'':pfTile('Rendement annualisé',pctC(r.irr),'taux de rendement interne','','sim_irr')}</div>
    <div style="margin-top:12px">${hlines({w:innerWidth>900?1040:520,labels:lb,lab,title:'Valeur dans le temps',fmt:a,axis:v=>Number(v).toLocaleString(LOC,{style:'currency',currency:cur,currencyDisplay:'narrowSymbol',notation:'compact',maximumFractionDigits:1}),series:[{n:'Valeur',v:r.pts.map(p=>p.val),c:'var(--accent)'},{n:'Total investi',v:r.pts.map(p=>p.inv),c:'#a7adb7'}]})}</div>
    <div class="mut f13note">Achats à la clôture de fin de mois, fractions de titre comprises, dividendes bruts, avant impôts.</div>`;
}
/* --- comparateur : lignes communes aux ETF, et aux ETF et sociétés --- */
const pf2=k=>c=>pctC(c[k]);
const CMP_ETF=[['Caractéristiques',[['cat','Catégorie',0,c=>esc(c.cat||'')],['reg','Région',0,c=>esc(c.reg||'')],['idx','Indice suivi',0,c=>c.idx?`<span class="notr">${esc(c.idx)}</span>`:D],['fee','Frais courants',-1,c=>etFee(c.fee)],['aumu','Encours du fonds',0,etAum],['rep','Réplication',0,c=>ET_REP[c.rep]||D],['dis','Dividendes',0,c=>ET_DIS[c.dis]||D],['pea','Éligible au PEA',0,etPea],['dom','Domicile',0,c=>esc(c.dom||'')]]]];
const CMP_MIX=[['Performance',[['perf_1m',0,1],['perf_6m',0,1],['perf_ytd',0,1],['perf_1y',0,1]]],['Risque et dividende',[['volatility',0,-1],['max_dd',0,1],['div_yield',0,1]]]];
const CMP_LONG=['Performance annualisée',[['perf_3y','3 ans, par an',1,pf2('perf_3y')],['perf_5y','5 ans, par an',1,pf2('perf_5y')],['perf_10y','10 ans, par an',1,pf2('perf_10y')]]];
const cmpRows=cs=>!cs.some(c=>c.etf)?CMPROWS:cs.every(c=>c.etf)?[...CMP_ETF,CMP_MIX[0],CMP_LONG,CMP_MIX[1]]:CMP_MIX;
/* --- ma liste --- */
const wlEtfs=()=>ETFS.filter(e=>WL.has(e.id));
function wlEtfDraw(){const el=$('#wlEtf');if(!el)return;const L=st.watch?wlEtfs():[];el.innerHTML=L.length?`<div class="gtitle hgt"><span>ETF</span><span><button type="button" class="chip" data-etcsv="wl">Exporter (CSV)</button></span></div>${etfTable(L)}${noteCards(L.filter(c=>noteOf(c.id)))}`:'';}
/* --- transparence du portefeuille --- */
function pfLookTab(rows){
  const E=rows.filter(r=>r.open&&r.val>0&&r.c&&r.c.etf);
  if(!E.length)return '<div class="mut">Aucun ETF dans le portefeuille.</div>';
  if(!PF.look){PF.look={};Promise.all(E.map(r=>holdLoad(r.sid).then(h=>{if(h)PF.look[r.sid]=h.r;},()=>{}))).then(()=>{PF.look._ok=1;if(st.tab==='pf'&&st.pft==='look')renderPF();});}
  if(!PF.look._ok)return '<div class="mut">Chargement…</div>';
  const R=pfLook(rows,PF.look,DATA.ealias),V=R.rows.filter(x=>x.via>0),t3=[...V].sort((a,b)=>b.via-a.via).slice(0,3),est=E.filter(r=>r.c.twin&&PF.look[r.sid]);
  const nm=x=>(x.id&&BYID[x.id]?coNm(BYID[x.id]):x.n).replace(/,? (Inc|Corp|Ltd|Co|plc)\.?$/i,''),de=s=>/^[aeiouyàâéèêëîïôöûü]/i.test(s)?"d'":'de ';
  return `${t3.length?`<div class="looks">${t3.map(x=>`<div class="lookp">${LANG==='en'?`Through your ETFs, you hold <b>${plain(pct(x.wv,1))}</b> of your portfolio in <b>${esc(nm(x))}</b>.`:`Via vos ETF, vous détenez <b>${plain(pct(x.wv,1))}</b> ${de(nm(x))}<b>${esc(nm(x))}</b>.`}</div>`).join('')}</div>`:''}
    <div class="ktiles">${pfTile('Part des ETF',plain(pct(R.T>0?R.etf/R.T:0,1)),'de la valeur du portefeuille')}${pfTile('ETF analysés',`${E.length-R.miss.length} / ${E.length}`,'composition complète connue')}${pfTile('Sociétés détenues',fr(R.rows.length,0),'en direct et via vos ETF')}</div>
    ${R.miss.length?`<div class="mut f13note">Composition complète non disponible : <span class="notr">${R.miss.map(id=>esc(BYID[id].ticker)).join(', ')}</span>.</div>`:''}${est.length?`<div class="mut f13note">Estimation d'après un ETF qui suit le même indice : <span class="notr">${est.map(r=>esc(r.c.ticker)+' ('+esc(r.c.twin)+')').join(', ')}</span>.</div>`:''}
    ${R.rows.length?`<div class="card tscroll" tabindex="0" role="region" aria-label="Exposition totale par société" style="margin-top:10px"><table class="biztab"><thead><tr><th class="l">Société</th><th>Exposition totale</th><th>En direct</th><th>Via vos ETF</th><th>Montant</th><th class="l">ETF</th></tr></thead><tbody>${R.rows.slice(0,50).map(x=>`<tr><td class="l">${etCo(x.n,x.id)}</td><td class="num"><b>${plain(pct(x.w,2))}</b></td><td class="num">${x.dir>0?plain(pct(x.dir/R.T,2)):'—'}</td><td class="num">${x.via>0?plain(pct(x.wv,2)):'—'}</td><td class="num">${plain(money(x.tot))}</td><td class="l mut notr" style="font-weight:400">${x.by.map(b=>esc(BYID[b[0]].ticker)).join(', ')}</td></tr>`).join('')}</tbody></table></div>`:''}`;
}
// Secteur, pays : un ETF est réparti selon son contenu quand il est connu (fiche chargée), sinon « ETF »
const pfSplitEtf=(L,f)=>{const s=(L||[]).reduce((t,x)=>t+x[1],0);return s>50?L.map(([k,v])=>[f?f(k):k,v/(s<99.5?100:s)]).concat(s<99.5?[['ETF (non réparti)',1-s/100]]:[]):'ETF (non réparti)';};
function pfEtfDetail(rows){const L=rows.filter(r=>r.open&&r.c&&r.c.etf&&!r.c._full);if(!L.length||!DATA.split)return;
  Promise.all(L.map(r=>ensureDetail(r.c).catch(()=>{r.c._full=true;}))).then(()=>{if(st.tab==='pf'&&st.pft==='alloc')renderPF();});}
document.addEventListener('click',e=>{const t=e.target.closest&&e.target.closest('[data-ets],[data-etcsv],[data-ovadd],[data-ovdel],[data-sim]');if(!t)return;const d=t.dataset;
  if(d.ets){const C=ETCOL.find(x=>x[0]===d.ets),cur=ETCOL.some(x=>x[0]===st.ets)?st.ets:'aumu';st.etd=cur===d.ets?-st.etd:['ticker','cat','reg','rep','dis','fee'].includes(d.ets)?1:-1;st.ets=C[0];$('#tab-etf')._draw();writeHash();const b=$(`[data-ets="${C[0]}"]`);if(b)b.focus();}
  else if(d.etcsv)etfCSV(d.etcsv==='wl'?wlEtfs():etfList(),d.etcsv==='wl'?'ma_liste_etf':'etf');
  else if(d.ovadd)ovAdd(d.ovadd);else if(d.ovdel)ovSet(st.ov.filter(x=>x!==d.ovdel));else if(d.sim)openSim(d.sim);});

function wBanner(){
  $('#wBanner').innerHTML = false ? `<div class="wbanner" role="status"><span><b>Pondérations personnalisées</b> : ${weightsLine()}. Notes et rangs recalculés dans votre navigateur ; la variation par rapport à la note précédente reste calculée avec les pondérations par défaut.</span><button type="button" data-wreset="1">Réinitialiser</button></div>` : '';
}
function renderWeights(){
  $('#wSliders').innerHTML = WKEYS.map(k=>`<label class="wrow${WCUR[k]?'':' off'}"><span title="${esc(PNAME[k])}">${esc(PSHORT[k]==='Timing'?'Timing tech.':PNAME[k].replace('Solidité du bilan','Bilan').replace('Rendement actionnaire','Rendement'))}</span><input type="range" min="0" max="${WMAX}" step="1" value="${WCUR[k]}" data-w="${k}" aria-label="Poids ${esc(PNAME[k])}"><b>${wPct(k)} %</b></label>`).join('');
  wMeta();
}
function wMeta(){
  const s=WKEYS.reduce((t,k)=>t+WCUR[k],0);
  $('#wSum').innerHTML = (s!==100?`Total saisi ${s} : les poids sont ramenés à 100 %. `:'')+'Par défaut, le timing technique est à 0 % : la note reste purement fondamentale.'+(wCustom()?' <b>Réglage personnalisé.</b>':'');
  $('#wReset').disabled = !wCustom();
}
function setWeights(w, save){
  WCUR = w; tblDirty(); if(save!==false){try{wCustom()?store.set('weights',JSON.stringify(WCUR)):store.remove('weights');}catch(e){}}
  applyWeights(); computeMedians(); computeGroupMedians(); refreshAll(); renderMethod();
  if(st.tab==='home')renderHome(); if(window._dc&&$('#drawer').classList.contains('open'))openDetail(window._dc.id,st.dtab);
}
function refreshAll(){
  tblDirty(); wBanner();
  document.querySelectorAll('#optCcy button').forEach(b=>b.classList.toggle('on',b.dataset.v===st.ccy));
  fillSelects(); buildSide(); renderTable(); if(st.tab==='list')$('#ptitle').textContent=(st.watch?'':DATA.indices[st.idx]+' · ')+listTitle();
  if(st.tab==='pf'&&ACCT.s)acctShow({pf:1});
  if(st.tab==='map')renderMap(); if(st.tab==='themes')renderThemes(); if(st.tab==='sectors')renderSectors();
}
