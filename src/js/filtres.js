/* ============ filtres chiffrés, filtres et vues enregistrés ============ */
/*CRIT>*/
// Métriques proposées, par groupe ; « % » : valeur affichée en pourcentage. Même liste que METRICS dans filtres.py.
const FM=[["Valorisation","pe fpe peg ps pb ev_ebitda ev_fcf fcf_yield% pe_vs_avg% eve_vs_avg%"],
  ["Rentabilité","roic% roe% roa% gross_margin% op_margin% net_margin% fcf_margin% fcf_conv%"],
  ["Croissance","rev_growth% eps_growth% eps_fwd_growth% rev_cagr3% ni_cagr3% rule40%"],
  ["Solidité du bilan","net_debt_ebitda debt_eq interest_cov current_ratio piotroski altman_z"],
  ["Rendement actionnaire","div_yield% payout% buyback_yield% shareholder_yield% shares_cagr3%"],
  ["Taille et publications","mcap upside% n_analysts insb sk_new"],
  ["Analyse technique","trend_n rsi adx stoch mfi dist_sma50% dist_sma200% from_high% rs_6m% mom_12_1% bb_squeeze pct_b gc"],
  ["Performance et risque","chg_1d% perf_1w% perf_1m% perf_3m% perf_6m% perf_ytd% perf_1y% beta volatility% sharpe max_dd%"]].map(([t,s])=>[t,s.split(' ')]);
const FMU={};FM.forEach(([,L])=>L.forEach(m=>{const k=m.replace('%','');FMU[k]=m!==k?'%':/^(pe|fpe|ps|pb|ev_ebitda|ev_fcf|net_debt_ebitda|debt_eq|interest_cov)$/.test(k)?'×':'';}));
const TREND_N={"Baissière forte":1,"Baissière":2,"Neutre":3,"Haussière":4,"Haussière forte":5};
// Valeur dans l'unité affichée ; null si elle est n.d.
function FV(c,k){
  if(k==='mcap')return c.mcap>0?c.mcap*fxv()/1e9:null;
  if(k==='insb')return c.insb?c.insb[1]/1e6:null;
  if(k==='sk_new')return c.sk_new?1:null;
  if(k==='trend_n')return TREND_N[c.trend]||null;
  if(k==='gc')return c.sma_cross==='golden'&&!nul(c.sma_cross_days)?c.sma_cross_days:null;
  const v=COL[k]?COL[k].v(c):c[k];return typeof v==='number'&&isFinite(v)?FMU[k]==='%'?v*100:v:null;
}
const FG=(c,k)=>k[0]!=='_'?FV(c,k):k==='_ix'?ixOf(c):k==='_sec'?c.sector:k==='_cty'?c.country:k==='_pea'?peaOK(c):k==='_moat'?(c.moat?c.moat.w:c.moat_eval||''):k==='_ai'?(c.ai?c.ai.e:''):c.themes||[];
const critKnown=L=>critNorm(L).filter(x=>own(FMU,x[0]));
// Adresse : pe~0~25,roic~15~ ; mcapE : milliards d'euros
const critStr=(L,ccy)=>L.map(([k,a,b])=>`${k}${k==='mcap'&&ccy==='EUR'?'E':''}~${a===null?'':a}~${b===null?'':b}`).join(',');
function critParse(s,ccy,eur){
  return critKnown(String(s||'').split(',').map(x=>{const p=x.split('~');if(p.length!==3)return null;const n=v=>/^-?\d{1,12}(\.\d{1,9})?$/.test(v)?+v:null;let [k,a,b]=[p[0],n(p[1]),n(p[2])];
    if(k==='mcap'||k==='mcapE'){const from=k==='mcapE'?'EUR':'USD',f=from===ccy?1:ccy==='EUR'?1/eur:eur,r=v=>v===null||f===1?v:+(v*f).toPrecision(3);k='mcap';a=r(a);b=r(b);}
    return [k,a,b];}));
}
/*<CRIT*/
const FLAB={n_analysts:["Nombre d'analystes","Analystes"],trend_n:["Tendance des cours, de 1 (baisse forte) à 5 (hausse forte)","Tendance (1 à 5)"],gc:["Golden cross : ancienneté en jours","Golden cross (jours)"],
  sk_new:["Nouveaux résultats publiés","Nouveaux résultats publiés"],insb:["Achats de dirigeants sur 3 mois","Achats dirigeants 3 mois"],bb_squeeze:["Compression de Bollinger","Compression Bollinger"]};
const fmLab=k=>FLAB[k]?FLAB[k][0]:(G[k]||{}).n||COL[k].t, fmShort=k=>FLAB[k]?FLAB[k][1]:COL[k].t;
const fmUnit=k=>k==='mcap'?mUnit('','Md','bn',st.ccy==='EUR'?'€':'$').trim():k==='insb'?mUnit('','M','m','$').trim():FMU[k]==='%'?'%':FMU[k];
const fmNum=(k,v)=>{const a=Math.abs(v);return fr(v,Number.isInteger(+v.toFixed(6))?0:a>=100?0:a>=10?1:2);};
const fmVal=(k,v)=>k==='mcap'?money(v*1e9/fxv()).replace(/<[^>]+>/g,''):`${fmNum(k,v)}${FMU[k]==='%'?PSP+'%':FMU[k]}`;
const critTxt=([k,a,b])=>k==='sk_new'?'':a!==null&&b!==null?`${fmNum(k,a)} – ${fmNum(k,b)}${fmUnit(k)?NBSP+fmUnit(k):''}`:`${a!==null?'≥':'≤'} ${fmNum(k,a!==null?a:b)}${fmUnit(k)?NBSP+fmUnit(k):''}`;
let CMED={k:'',m:{}};
function critMed(k){const key=[st.idx,st.watch?1:0,st.ccy,TBLV,fxActive()].join('|');if(CMED.k!==key)CMED={k:key,m:{}};
  if(!CMED.m[k]){const v=U().map(c=>FV(c,k));CMED.m[k]=[median(v),v.filter(nul).length];}return CMED.m[k];}
const CR={ed:false,ask:'',v:0,sig:'',t:0,f:0}; // f : redessiner même si un champ a le focus (autre sélection, ligne ajoutée ou retirée)
const presetNow=()=>PRESETS.find(p=>p.k===st.preset);
const critNow=()=>st.preset&&presetNow()?presetNow().q.c:st.crit;
// Description complète de ce qui est affiché (sélection comprise), telle qu'elle est enregistrée
function specNow(){
  const p=presetNow(),q=p?p.q:{},c=critNow().map(x=>[...x]);
  if(st.cap){const v=+st.cap/1e9,i=c.findIndex(x=>x[0]==='mcap');if(i<0)c.push(['mcap',v>0?v:null,v<0?-v:null]);
    else if(v>0)c[i][1]=Math.max(c[i][1]===null?v:c[i][1],v);else c[i][2]=Math.min(c[i][2]===null?-v:c[i][2],-v);}
  return fltNorm({ix:st.idx,sec:st.sector,cty:st.country,pea:st.pea,moat:st.moat||q.moat,ai:st.ai,th:st.theme||q.th,c,y:st.ccy});
}
const specHas=q=>!!(q.c.length||q.sec||q.cty||q.pea||q.moat||q.ai||q.th);
// Une sélection toute faite que l'on modifie devient un filtre ordinaire, avec les mêmes critères
function critDetach(){
  const p=presetNow();if(!p)return;st.crit=p.q.c.map(x=>[...x]);
  if(p.q.moat&&!st.moat){st.moat=p.q.moat;$('#fMoat').value=st.moat;}if(p.q.th&&!st.theme){st.theme=p.q.th;$('#fTheme').value=st.theme;}
  st.preset='';st.nav='list:all';document.querySelectorAll('#presets .chip').forEach(x=>x.classList.remove('on'));markSide();CR.v++;critTitle();
}
const critTitle=()=>{$('#ptitle').textContent=(st.watch?'':DATA.indices[st.idx]+' · ')+listTitle();};
function specApply(q){ // q : fltNorm
  goList('all');const set=(id,k,v)=>{if(v&&[...$(id).options].some(o=>o.value===v)){st[k]=v;$(id).value=v;}};
  set('#fSector','sector',q.sec);set('#fCountry','country',q.cty);if(q.pea)set('#fPea','pea','1');set('#fMoat','moat',q.moat);set('#fAI','ai',q.ai);if(q.th&&own(TBYID,q.th)){st.theme=q.th;$('#fTheme').value=q.th;}
  const from=q.y||'USD',f=from===st.ccy?1:fxv()/(from==='EUR'?1/((DATA.fx||{}).EUR||1.08):1),r=v=>v===null?v:+(v*f).toPrecision(3);
  st.crit=critKnown(q.c.map(x=>x[0]==='mcap'&&f!==1?['mcap',r(x[1]),r(x[2])]:x));CR.v++;CR.f=1;
}
const svAll=k=>Object.entries(SV.data.i).filter(([,x])=>x.k===k&&!x.x).sort((a,b)=>a[1].n&&b[1].n?a[1].n.localeCompare(b[1].n,LOC):0);
const svGet=(id,k)=>{const x=own(SV.data.i,id)?SV.data.i[id]:null;return x&&x.k===k&&!x.x?x:null;};
const fltCount=q=>ALL.filter(c=>fltOk(q,k=>k==='mcap'&&(q.y||'USD')!==st.ccy?(c.mcap>0?c.mcap/1e9/(q.y==='EUR'?(DATA.fx||{}).EUR||1.08:1):null):FG(c,k))).length;
function goFlt(id){const x=svGet(id,'f');if(!x){goList('all');return;}
  if(x.q.ix&&x.q.ix!==st.idx&&IXK.includes(x.q.ix)){st.idx=x.q.ix;store.set('idx',st.idx);refreshAll();}
  specApply(x.q);st.flt=id;st.nav='flt:'+id;critTitle();markSide();renderTable();}
const fltMod=()=>{const x=st.flt&&svGet(st.flt,'f');return !!x&&canon({...specNow(),y:0})!==canon({...x.q,y:0});};
/* ---- stockage : dans le compte si la personne est connectée, sinon sur l'appareil ---- */
const SV={data:{v:1,i:{}}};
const svKey=()=>'screenx_sv_'+(ACCT.s&&ACCT.s.user?ACCT.s.user.id:'');
function svLoad(){SV.data=svNorm(store.get(svKey()));svShow();}
function svHand(){const a=svNorm(store.get('screenx_sv_'));if(svKey()!=='screenx_sv_'&&Object.keys(a.i).length){store.set(svKey(),JSON.stringify(svMerge(svNorm(store.get(svKey())),a)));store.remove('screenx_sv_');}} // créés avant la connexion
function svPut(id,x){id=id||[...crypto.getRandomValues(new Uint8Array(10))].map(v=>(v%36).toString(36)).join('');
  const D=svMerge(SV.data,svNorm(store.get(svKey()))),o=D.i[id];D.i[id]={...x,u:Math.max(Date.now(),(o?o.u:0)+1)};SV.data=svNorm(D);
  store.set(svKey(),JSON.stringify(SV.data));acctQueue();svShow();return svGet(id,x.k)?id:'';}
const svDel=id=>{const x=SV.data.i[id];if(x)svPut(id,{k:x.k,x:1});};
function svShow(){ // vues ajoutées au menu, filtres au menu de gauche
  Object.keys(VIEWS).filter(k=>k.startsWith('u_')).forEach(k=>delete VIEWS[k]);
  svAll('v').forEach(([id,x])=>{const c=x.c.filter(k=>k!=='ticker'&&own(COL,k));if(c.length)VIEWS['u_'+id]=[x.n,['ticker',...c]];});
  const mine=Object.entries(VIEWS).filter(([k])=>k.startsWith('u_')),op=([k,[t]])=>`<option value="${k}"${k.startsWith('u_')?' class="notr"':''}>${esc(t)}</option>`;
  $('#view').innerHTML=(mine.length?`<optgroup label="Mes vues">${mine.map(op).join('')}</optgroup>`:'')+Object.entries(VIEWS).filter(([k])=>!k.startsWith('u_')).map(op).join('');
  if(!own(VIEWS,st.view))st.view='essential';$('#view').value=st.view;
  if(st.flt&&!svGet(st.flt,'f')){st.flt='';st.nav='list:all';}
  if(!$('#snav').innerHTML)return; // démarrage : le reste sera dessiné par init()
  chipsDraw();buildSide();markSide();CR.v++;if(st.tab==='list'){critTitle();renderTable();}
}
const svHere=()=>!(ACCT.s&&ACCT.s.user)?'Enregistré sur cet appareil seulement : connectez-vous pour le retrouver ailleurs.':ACCT.noSv?'Enregistré sur cet appareil seulement pour le moment.':'';
/* ---- panneau des critères ---- */
const critRow=([k,a,b],i)=>{const u=fmUnit(k),v=x=>x===null?'':esc(fr(x,Math.min(6,(String(x).split('.')[1]||'').length)).replace(/[\s\u202f\u00a0]/g,'')),l=dv(tr(fmLab(k))),only=k==='sk_new',m=critMed(k);
  return `<div class="crow" data-ci="${i}"><select data-ck="1" aria-label="Critère">${critOpts(k)}</select>${only?'<span class="cb"></span>':`<span class="cb"><input data-cb="1" inputmode="decimal" autocomplete="off" placeholder="min" value="${v(a)}" aria-label="Minimum : ${esc(l)}"><span class="mut">à</span><input data-cb="2" inputmode="decimal" autocomplete="off" placeholder="max" value="${v(b)}" aria-label="Maximum : ${esc(l)}"><span class="mut cu notr">${u}</span></span>`}
    <span class="mut cm">${only||m[0]===null?'':`<span>médiane</span> <b class="notr">${fmVal(k,m[0])}</b>`}${only?'':` <span class="cnd">${m[1]} n.d.</span>`}</span><button type="button" class="chip" data-cx="1" aria-label="Retirer le critère : ${esc(l)}">✕</button></div>`;};
const critOpts=cur=>FM.map(([t,L])=>`<optgroup label="${t}">${L.map(m=>m.replace('%','')).filter(k=>k===cur||!critNow().some(x=>x[0]===k)).filter(k=>k!=='insb'||featOn('insiders')).map(k=>`<option value="${k}" ${k===cur?'selected':''}>${fmLab(k)}</option>`).join('')}</optgroup>`).join('');
function critDraw(){
  const L=CR.ed?(CR.rows||critNow()):critNow(),B=$('#crit');$('#critBtn').setAttribute('aria-expanded',String(CR.ed));$('#critBtn').classList.toggle('on',CR.ed);
  if(!CR.ed&&!L.length&&!st.flt&&!st.preset){B.innerHTML='';return;}
  B.innerHTML=CR.ed?`<div class="card">${L.map(critRow).join('')}<div class="cfoot"><select data-cadd="1" aria-label="Ajouter un critère"><option value="">Ajouter un critère…</option>${critOpts('')}</select><b id="critN" role="status"></b><span class="mut">Une valeur n.d. ne passe pas le filtre.</span><span class="cact" id="critAct"></span></div></div>`
    :`<div class="cline">${L.map(x=>`<span class="chip on"><span>${fmShort(x[0])}</span> <span class="notr">${critTxt(x)}</span></span>`).join('')}<button type="button" class="chip" data-ced="1">Modifier</button><span class="cact" id="critAct"></span></div>`;
  critAct();
}
function critAct(){
  const A=$('#critAct');if(!A)return;const x=st.flt&&svGet(st.flt,'f'),mod=fltMod(),b=(k,t)=>`<button type="button" class="chip" data-cact="${k}">${t}</button>`;
  if(CR.ask){if(!A.querySelector('form'))A.innerHTML=`<form data-cform="1"><input name="n" maxlength="40" required aria-label="Nom du filtre" placeholder="Nom du filtre" value="${CR.ask==='ren'&&x?esc(x.n):''}"><button class="chip on">Enregistrer</button>${b('no','Annuler')}</form>`;return;}
  A.innerHTML=(x&&mod?b('upd','Mettre à jour le filtre'):'')+(specHas(specNow())&&(!x||mod)?b('new',x?'Enregistrer sous…':'Enregistrer ce filtre…'):'')+(x?b('ren','Renommer')+b('del','Supprimer'):'')+(critNow().length||x?b('link','Copier le lien')+b('clr','Effacer'):'')+(CR.msg?`<span class="mut" role="status">${CR.msg}</span>`:'');
}
function critSync(rows){ // appelée à chaque affichage de la liste ; ne touche jamais aux champs en cours de saisie
  const sig=[CR.v,CR.ed,CR.ask,st.preset,st.flt,st.idx,st.watch?1:0,st.ccy,TBLV,CR.ed?'':critStr(critNow())].join('|');
  if(sig!==CR.sig&&(CR.f||!(CR.ed&&$('#crit').contains(document.activeElement)&&document.activeElement.matches('input[data-cb]')))){CR.sig=sig;CR.f=0;critDraw();}else critAct();
  const n=$('#critN');if(n)n.textContent=`${rows.length} ${plur(rows.length,'société')}`;const k=critNow().length;$('#critBtn').innerHTML=`Critères${k?`<b>${k}</b>`:''}`;
}
const critNum=s=>{s=String(s).replace(/[\s\u202f\u00a0%×]/g,'').replace(',','.');return s===''?null:/^[-−]?\d*\.?\d+$|^[-−]?\d+\.$/.test(s)?+s.replace('−','-'):NaN;};
function critRead(){ // champs -> critères ; une ligne sans borne reste affichée mais ne filtre rien
  critDetach();let bad=false;
  CR.rows=[...document.querySelectorAll('#crit .crow')].map(r=>{const k=r.querySelector('[data-ck]').value;if(k==='sk_new')return [k,1,null];
    const v=[1,2].map(j=>{const i=r.querySelector(`[data-cb="${j}"]`);if(!i)return null;const x=critNum(i.value);i.classList.toggle('bad',x!==x);if(x!==x){bad=true;return null;}return x;});return [k,...v];});
  st.crit=critKnown(CR.rows);CR.msg='';return !bad;
}
function critSet(rows,focus){CR.f=1;CR.rows=rows;st.crit=critKnown(rows);CR.v++;CR.msg='';critTitle();renderTable();const f=focus&&$(focus);if(f)f.focus();}
function critClick(e){
  const t=e.target,B=t.closest('#critBtn');
  if(B||t.closest('[data-ced]')){CR.ed=B?!CR.ed:true;CR.rows=critNow().map(x=>[...x]);CR.v++;CR.msg='';renderTable();if(CR.ed){const f=$('#crit input[data-cb]')||$('#crit [data-cadd]');if(f)f.focus();}else $('#critBtn').focus();return true;}
  const x=t.closest('[data-cx]');if(x){critDetach();const i=+x.closest('.crow').dataset.ci,R=(CR.rows||critNow()).filter((_,j)=>j!==i);critSet(R,'#crit [data-cadd]');return true;}
  const a=t.closest('[data-cact]');if(!a)return false;const k=a.dataset.cact,f=st.flt&&svGet(st.flt,'f');CR.msg='';
  if(k==='new'||k==='ren'){CR.ask=k;critAct();$('#critAct input').focus();return true;}
  if(k==='no'){CR.ask='';critAct();const b=$('#critAct button');if(b)b.focus();return true;}
  if(k==='upd'&&f){CR.msg=svHere()||'Filtre mis à jour.';svPut(st.flt,{...f,q:specNow()});}
  if(k==='del'&&f&&confirm(`Supprimer le filtre ${dv(f.n)} ?`)){const id=st.flt;st.flt='';st.nav='list:all';svDel(id);}
  if(k==='link')copyLink();
  if(k==='clr'){CR.rows=[];CR.ed=false;goList('all');}
  return true;
}
function critSubmit(form){
  const n=form.n.value.trim(),f=st.flt&&svGet(st.flt,'f');if(!n)return;const ren=CR.ask==='ren'&&f;CR.ask='';
  CR.msg=svHere()||'Filtre enregistré.';const id=svPut(ren?st.flt:'',ren?{...f,n}:{k:'f',n,q:specNow(),a:0});
  if(id){if(st.preset)critDetach();st.flt=id;st.nav='flt:'+id;}CR.v++;critTitle();renderTable();buildSide();markSide();const b=$('#critAct button');if(b)b.focus();
}
/* ---- colonnes au choix ---- */
const CD={id:'',n:'',c:[]};
const colLab=k=>k.startsWith('k_')?SKD[k.slice(2)].n:(G[COL[k].g]||{}).n||COL[k].t;
const COL_OUT=['ticker','tnote','wl_d','wl_perf','wl_note'];
function colOpts(){const done=new Set([...COL_OUT,...CD.c]),g=(t,L)=>{L=L.filter(k=>!done.has(k)&&own(COL,k));L.forEach(k=>done.add(k));return L.length?`<optgroup label="${t}">${L.map(k=>`<option value="${k}">${esc(colLab(k))}</option>`).join('')}</optgroup>`:'';};
  return Object.entries(VIEWS).filter(([k,v])=>v[1]&&!k.startsWith('u_')).map(([,v])=>g(esc(v[0]),v[1])).join('')+g('Autres',Object.keys(COL).filter(k=>!k.startsWith('k_')))+g('KPI sectoriels',Object.keys(COL).filter(k=>k.startsWith('k_')));}
function colOpen(){const u=st.view.startsWith('u_');CD.id=u?st.view.slice(2):'';CD.n=u?VIEWS[st.view][0]:'';CD.c=viewCols0().filter(k=>!COL_OUT.includes(k));colDraw();$('#colDlg').classList.add('open');$('#colDlg input').focus();}
function colClose(){$('#colDlg').classList.remove('open');$('#colBtn').focus();}
function colDraw(focus){
  const nm=$('#colDlg input');if(nm)CD.n=nm.value;
  $('#colDlg').innerHTML=`<div class="abox"><button type="button" class="zclose" data-colx="1" aria-label="Fermer">✕</button><h3>Colonnes</h3><form data-colform="1"><input name="n" maxlength="40" required placeholder="Nom de la vue" aria-label="Nom de la vue" value="${esc(CD.n)}">
    <ol class="clist">${CD.c.map((k,i)=>{const l=esc(dv(tr(colLab(k))));return `<li><span>${esc(colLab(k))}</span><button type="button" class="chip" data-colm="-1" data-i="${i}" ${i?'':'disabled'} aria-label="Monter : ${l}">↑</button><button type="button" class="chip" data-colm="1" data-i="${i}" ${i<CD.c.length-1?'':'disabled'} aria-label="Descendre : ${l}">↓</button><button type="button" class="chip" data-colr="1" data-i="${i}" aria-label="Retirer : ${l}">✕</button></li>`;}).join('')}</ol>
    <select data-coladd="1" aria-label="Ajouter une colonne"><option value="">Ajouter une colonne…</option>${colOpts()}</select>
    <div class="arow"><button class="abtn" ${CD.c.length?'':'disabled'}>Enregistrer</button>${CD.id?'<button type="button" class="abtn sec" data-coldel="1">Supprimer la vue</button>':''}</div></form>${svHere()?`<p class="mut">${svHere()}</p>`:''}</div>`;
  const f=focus&&$(focus);if(f)f.focus();
}
function colClick(e){
  const t=e.target;if(t.closest('#colBtn')){colOpen();return true;}if(!t.closest('#colDlg'))return false;
  if(t.id==='colDlg'||t.closest('[data-colx]')){colClose();return true;}
  const m=t.closest('[data-colm]');if(m){const i=+m.dataset.i,d=+m.dataset.colm,j=i+d;[CD.c[i],CD.c[j]]=[CD.c[j],CD.c[i]];colDraw(`#colDlg [data-colm="${j===0?1:j===CD.c.length-1?-1:d}"][data-i="${j}"]`);return true;}
  const r=t.closest('[data-colr]');if(r){CD.c.splice(+r.dataset.i,1);colDraw('#colDlg [data-coladd]');return true;}
  if(t.closest('[data-coldel]')){if(confirm(`Supprimer la vue ${dv(CD.n)} ?`)){st.view='essential';colClose();svDel(CD.id);}return true;}
  return false;
}
function colSave(form){const n=form.n.value.trim();if(!n||!CD.c.length)return;const id=svPut(CD.id,{k:'v',n,c:['ticker',...CD.c]});colClose();if(id){st.view='u_'+id;$('#view').value=st.view;if(!viewCols().includes(st.sort)){st.sort='mcap';st.dir=-1;}renderTable();}}
function chipsDraw(){const mine=svAll('f').filter(([,x])=>!x.q.ix||x.q.ix===st.idx);
  $('#presets').innerHTML=mine.map(([id,x])=>`<button class="chip mine ${st.flt===id?'on':''}" data-f="${id}"><span class="notr">${esc(x.n)}</span><b>${fltCount(x.q)}</b></button>`).join('')+presetsOf(st.idx).map(p=>`<button class="chip ${st.preset===p.k?'on':''}" data-k="${p.k}">${p.t}<b>${U().filter(p.f).length}</b></button>`).join('');}

