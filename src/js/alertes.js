/* ============ lot 7 : notes et alertes ============ */
const noteOf=id=>{const e=WL.get(id);return e&&e.n&&e.nd?e:null;};
const noteDay=e=>{const d=new Date(e.nd);return isNaN(d)?'':d.toLocaleDateString(LOC,{day:'numeric',month:'short',year:'numeric'});};
const noteSince=(e,c)=>{const p=e.np>0&&c.last_px>0?c.last_px*splitK(c.spl,String(e.nd).slice(0,10))/e.np-1:null;return nul(p)?'':`<span class="nsince">${pctC(p)} <span class="mut">depuis</span></span>`;};
function noteCell(c){const e=noteOf(c.id);
  return e?`<button type="button" class="ncell" data-note="${esc(c.id)}" aria-label="Modifier la note : ${dv(esc(c.ticker))}"><span class="nt notr">${esc(e.n)}</span><span class="mut">${esc(noteDay(e))}</span> ${noteSince(e,c)}</button>`
    :`<button type="button" class="ncell add" data-note="${esc(c.id)}" aria-label="Écrire une note : ${dv(esc(c.ticker))}">+ Ma note</button>`;}
function noteCards(L){return L.length?`<div class="ncards">${L.map(c=>{const e=noteOf(c.id);return `<div class="card ncard"><div class="nh"><a data-open="${esc(c.id)}" class="wntk notr">${esc(c.ticker)}</a> <span class="mut notr">${esc(c.name)}</span><button type="button" class="chip" data-note="${esc(c.id)}" aria-label="Modifier la note : ${dv(esc(c.ticker))}">Modifier</button></div><p class="notr">${esc(e.n)}</p><div class="nf"><span class="mut">${esc(noteDay(e))}</span> ${noteSince(e,c)}</div></div>`;}).join('')}</div>`:'';}
const notedAll=()=>featOn('notes')?[...WL.keys()].filter(id=>noteOf(id)&&BYID[id]).sort((a,b)=>WL.get(a).nd<WL.get(b).nd?1:-1).map(id=>BYID[id]):[];
function noteFiche(){const el=$('#fnote'),c=window._dc;if(!el||!c)return;const e=featOn('notes')&&noteOf(c.id);
  el.innerHTML=e?`<div class="fnote"><p class="notr">${esc(e.n)}</p><span class="mut">${esc(noteDay(e))}</span> ${noteSince(e,c)}<button type="button" class="chip" data-note="${esc(c.id)}">Modifier la note</button></div>`
    :featOn('notes')&&WL.has(c.id)?`<div class="fnote"><button type="button" class="chip" data-note="${esc(c.id)}">Écrire une note</button></div>`:'';}
let NOTE_ID='',NOTE_OP=null;
function noteOpen(id){const c=BYID[id],e=WL.get(id);if(!c||!e)return;NOTE_ID=id;NOTE_OP=document.activeElement;
  const D_=$('#noteDlg'),has=!!(e.n&&e.nd);
  D_.innerHTML=`<div class="abox"><button type="button" class="zclose" data-note-x="1" aria-label="Fermer la note">✕</button><h3>Ma note : <span class="notr">${esc(c.ticker)}</span></h3>
    <form data-noteform="1"><label for="noteTx">Pourquoi je la suis</label><textarea id="noteTx" rows="6" maxlength="${NOTE_MAX}" class="notr"></textarea><div class="mut nleft" id="noteLeft" aria-live="polite"></div>
    <div class="arow"><button class="abtn">Enregistrer</button>${has?'<button type="button" class="abtn sec" data-note-del="1">Effacer la note</button>':''}</div></form></div>`;
  $('#noteTx').value=e.n||'';noteLeft();D_.classList.add('open');$('#noteTx').focus();}
function noteLeft(){const a=$('#noteTx'),l=$('#noteLeft');if(a&&l)l.textContent=`${a.value.length} / ${NOTE_MAX}`;}
function noteClose(){$('#noteDlg').classList.remove('open');const o=NOTE_OP&&NOTE_OP.isConnected?NOTE_OP:document.querySelector(`[data-note="${CSS.escape(NOTE_ID)}"]`);NOTE_OP=null;if(o)o.focus();}
function noteSave(txt){const e=WL.get(NOTE_ID),c=BYID[NOTE_ID];if(!e||!c)return noteClose();
  const n=[...String(txt).trim()].slice(0,NOTE_MAX).join('');
  if(n!==(e.n||'')){const {n:_a,nd:_b,np:_c,...k}=e;WL.set(NOTE_ID,{...k,n,nd:new Date().toISOString(),...(n&&c.last_px>0?{np:c.last_px}:{})});saveWL();tblDirty();wlBanner();if(st.watch)renderTable();noteFiche();if(st.tab==='wn')renderWN();}
  noteClose();}

/*AL>*/
// Règles d'alerte, les mêmes sur la page et dans la fonction d'envoi (tests/test_lot7.py vérifie que les deux textes sont identiques).
// Un fait : [type, société, jour, valeur, vu à (secondes), code affiché]. Types : res résultats publiés, exp résultats attendus,
// mv variation du jour, ma moyenne 200 jours, ins achat d'un dirigeant, div détachement dans deux séances.
const AL_T=['res','exp','div','ins','ma','mv'],AL_PCT=[0,2,3,5,7,10],AL_CAP=5;
const AL_DEF={res:1,exp:1,div:1,ins:1,ma:1,mv:5};
function alRuleNorm(r){const o={};if(r&&typeof r==='object')for(const k of AL_T){const v=r[k];if(k==='mv'?AL_PCT.includes(v):(v===0||v===1))o[k]=v;}return o;}
function alNorm(raw){
  let r=raw;if(typeof raw==='string'){try{r=JSON.parse(raw);}catch(e){r=null;}}
  r=r&&typeof r==='object'&&!Array.isArray(r)?r:{};
  const h=x=>Number.isInteger(x)&&x>=0&&x<=23,ts=x=>typeof x==='number'&&x>0&&x<1e14?Math.floor(x):0,by={};
  if(r.by&&typeof r.by==='object')Object.keys(r.by).slice(0,1000).forEach(id=>{const o=alRuleNorm(r.by[id]);if(id.length<=40&&id!=='__proto__'&&Object.keys(o).length)by[id]=o;});
  return {v:1,u:ts(r.u),r:ts(r.r),q:Array.isArray(r.q)&&h(r.q[0])&&h(r.q[1])?[r.q[0],r.q[1]]:[22,8],tz:typeof r.tz==='string'&&/^[A-Za-z0-9_+\/-]{1,60}$/.test(r.tz)?r.tz:'Europe/Paris',
    priv:r.priv===1?1:0,wl:r.wl===0?0:1,pf:r.pf===0?0:1,def:{...AL_DEF,...alRuleNorm(r.def)},by};
}
const alRule=(cfg,id)=>({...cfg.def,...(Object.prototype.hasOwnProperty.call(cfg.by,id)?cfg.by[id]:{})});
const alKey=f=>f[0]+'|'+f[1]+'|'+f[2]+(f[6]?'|'+f[6]:'');
const alHit=(rule,f)=>f[0]==='mv'?rule.mv>0&&Math.abs(f[3])*100>=rule.mv-1e-9:rule[f[0]]===1;
// Titres suivis : Map(société -> premier jour où ses alertes comptent)
function alIds(cfg,watch,ops){
  const m=new Map();
  if(cfg.wl&&Array.isArray(watch))watch.forEach(e=>{if(e&&typeof e.id==='string')m.set(e.id,typeof e.d==='string'?e.d:'');});
  if(cfg.pf&&Array.isArray(ops)){const q=new Map();ops.forEach(o=>{if(o&&typeof o.sid==='string'&&+o.q>0)q.set(o.sid,(q.get(o.sid)||0)+(o.t==='S'?-o.q:+o.q));});q.forEach((v,id)=>{if(v>1e-9)m.set(id,'');});}
  return m;
}
// Alertes d'une personne, les plus utiles d'abord. since : rien de ce qui a été vu avant (secondes)
function alPick(cfg,ids,facts,since){
  const L=(Array.isArray(facts)?facts:[]).filter(f=>Array.isArray(f)&&ids.has(f[1])&&f[2]>=ids.get(f[1])&&(f[4]||0)>=(since||0)&&alHit(alRule(cfg,f[1]),f));
  return L.sort((a,b)=>AL_T.indexOf(a[0])-AL_T.indexOf(b[0])||Math.abs(b[3]||0)-Math.abs(a[3]||0)||(a[1]<b[1]?-1:1));
}
// Envois possibles aujourd'hui : un par alerte, un seul pour les entrées et sorties d'un même filtre ; au-delà du plafond, le dernier regroupe les autres
function alPlan(list,used){const r=Math.max(0,AL_CAP-used),by={},L=[];if(!r)return [];
  list.forEach(f=>{if(f[0]!=='in'&&f[0]!=='out')L.push([f]);else if(by[f[6]])by[f[6]].push(f);else L.push(by[f[6]]=[f]);});
  return L.length<=r?L:[...L.slice(0,r-1),L.slice(r-1).flat()];}
const alQuiet=(q,h)=>q[0]===q[1]?false:q[0]<q[1]?h>=q[0]&&h<q[1]:h>=q[0]||h<q[1];
// Filtres chiffrés, vues et seuils de cours enregistrés (colonne « saved » du compte) : {clé: élément}. Pour une même clé, le plus
// récent gagne ; une suppression laisse une trace datée. Un filtre f = {n, q, a}, une vue v = {n, c}, un seuil t = {id, o, p, d, a} ;
// a : alerte active depuis (ms), 0 sinon. Un critère : [métrique, minimum, maximum], bornes comprises ; une valeur n.d. ne passe pas.
function critNorm(L){const o=[],seen={},v=y=>typeof y==='number'&&isFinite(y)&&Math.abs(y)<1e12?y:null;
  (Array.isArray(L)?L:[]).forEach(x=>{if(!Array.isArray(x)||typeof x[0]!=='string'||!/^[a-z][a-z0-9_]{1,30}$/.test(x[0])||seen[x[0]])return;
    const a=v(x[1]),b=v(x[2]);if(a===null&&b===null)return;seen[x[0]]=1;o.push([x[0],a,b]);});return o.slice(0,12);}
function critOk(L,g){for(const x of L){const v=g(x[0]);if(typeof v!=='number'||v!==v||(x[1]!==null&&v<x[1]-1e-9)||(x[2]!==null&&v>x[2]+1e-9))return false;}return true;}
function fltNorm(q){q=q&&typeof q==='object'?q:{};const o={},s=(k,n)=>{if(typeof q[k]==='string'&&q[k]&&q[k].length<=n)o[k]=q[k];};
  s('ix',12);s('sec',40);s('cty',40);s('moat',10);s('ai',20);s('th',40);if(q.pea)o.pea=1;o.c=critNorm(q.c);if(q.y==='EUR'&&o.c.some(x=>x[0]==='mcap'))o.y='EUR';return o;}
// g : valeur d'une métrique, ou _ix, _sec, _cty, _pea, _moat, _ai, _th
function fltOk(q,g){
  if(q.ix&&!g('_ix').includes(q.ix)||q.sec&&g('_sec')!==q.sec||q.cty&&g('_cty')!==q.cty||q.pea&&!g('_pea')||q.ai&&g('_ai')!==q.ai||q.th&&!g('_th').includes(q.th))return false;
  if(q.moat){const m=g('_moat'),e=m==='Large'||m==='Étroit';if(q.moat==='any'?!e:q.moat==='none'?m!=='Aucun':q.moat==='ne'?m!=='':m!==q.moat)return false;}
  return critOk(q.c,g);}
function svNorm(raw){
  let r=raw;if(typeof raw==='string'){try{r=JSON.parse(raw);}catch(e){r=null;}}
  const src=r&&typeof r==='object'&&r.i&&typeof r.i==='object'?r.i:{},ts=x=>typeof x==='number'&&x>0&&x<1e14?Math.floor(x):0,L=[],D=[];
  Object.keys(src).slice(0,1000).forEach(id=>{const x=src[id];if(!/^[a-z0-9]{6,20}$/.test(id)||!x||typeof x!=='object')return;const u=ts(x.u),k=x.k;
    const n=typeof x.n==='string'?[...x.n.replace(/[\u0000-\u001f\u007f-\u009f\u200b-\u200f\u2028-\u202e\u2066-\u2069]/g,' ').replace(/\s+/g,' ').trim()].slice(0,40).join(''):'';
    if(x.x===1){if('fvt'.includes(k)&&k)D.push([id,{k,u,x:1}]);}
    else if(k==='f'&&n)L.push([id,{k,u,n,q:fltNorm(x.q),a:ts(x.a)}]);
    else if(k==='v'&&n&&Array.isArray(x.c)){const c=[...new Set(x.c.filter(y=>typeof y==='string'&&/^[a-z][a-z0-9_]{1,30}$/.test(y)))].slice(0,40);if(c.length)L.push([id,{k,u,n,c}]);}
    else if(k==='t'&&typeof x.id==='string'&&x.id&&x.id.length<=40&&(x.o==='>'||x.o==='<')&&typeof x.p==='number'&&x.p>0&&x.p<1e9&&/^\d{4}-\d\d-\d\d$/.test(x.d))L.push([id,{k,u,id:x.id,o:x.o,p:x.p,d:x.d,a:ts(x.a)}]);});
  const by=(a,b)=>b[1].u-a[1].u||(a[0]<b[0]?-1:1);
  return {v:1,i:Object.fromEntries([...L.sort(by).slice(0,120),...D.sort(by).slice(0,200)].sort((a,b)=>a[0]<b[0]?-1:1))};}
function svMerge(a,b){const i={...a.i};for(const k of Object.keys(b.i)){const x=i[k],y=b.i[k];if(!x||y.u>x.u||(y.u===x.u&&JSON.stringify(y)>JSON.stringify(x)))i[k]=y;}return svNorm({i});}
// Alertes tirées de ces éléments. T : table des deux dernières séances (filtres.py). Faits th (seuil), in et out (filtre), avec en 7e la clé de l'élément.
function alOwn(sv,T,since){
  const out=[];if(!T||!T.r||!Array.isArray(T.k))return out;
  const P=T.k.indexOf('px'),at={};T.k.forEach((k,i)=>{at[k]=i;});
  const spl=(L,a,b)=>(L||[]).reduce((k,s)=>s[0]>a&&s[0]<=b&&s[1]>0?k*s[1]:k,1); // divisions intervenues après a, jusqu'à b
  const get=(r,q,old)=>k=>{const m=r[7];if(k[0]==='_')return m[{_ix:0,_sec:1,_cty:2,_pea:3,_moat:4,_ai:5,_th:6}[k]];const i=at[k];if(i===undefined)return null;
    const v=old&&Object.prototype.hasOwnProperty.call(r[4],i)?r[4][i]:r[3][i];return k==='mcap'&&q.y==='EUR'&&v!==null?(T.eur>0?v/T.eur:null):v;};
  const I=svNorm(sv).i;
  for(const key of Object.keys(I)){const x=I[key];if(!x.a||x.x)continue;const from=Math.max(since||0,Math.floor(x.a/1000));
    if(x.k==='t'){const r=Object.prototype.hasOwnProperty.call(T.r,x.id)?T.r[x.id]:null;if(!r||!r[1]||r[2]<from)continue;
      const now=r[3][P],was=(Object.prototype.hasOwnProperty.call(r[4],P)?r[4][P]:now)/spl(r[6],r[1],r[0]),p=x.p/spl(r[6],x.d,r[0]);
      if(now>0&&was>0&&(x.o==='>'?was<p&&now>=p:was>p&&now<=p))out.push(['th',x.id,r[0],[x.o==='>'?1:-1,p,r[8]],r[2],r[5],key]);}
    else if(x.k==='f')for(const id of Object.keys(T.r)){const r=T.r[id];if(!r[7]||!r[1]||r[2]<from)continue;
      const is=fltOk(x.q,get(r,x.q));if(is!==fltOk(x.q,get(r,x.q,true)))out.push([is?'in':'out',id,r[0],x.n,r[2],r[5],key]);}}
  const o=['th','in','out'];return out.sort((a,b)=>o.indexOf(a[0])-o.indexOf(b[0])||(a[6]<b[6]?-1:a[6]>b[6]?1:a[1]<b[1]?-1:1));}
/*<AL*/

const AL={cfg:null,f:null,p:null,ids:null,push:null,msg:'',err:'',busy:false,edit:''};
function alCfg(){return AL.cfg||(AL.cfg=alNorm(store.get('alerts')));}
function alSave(ch,rules){const now=Date.now();AL.cfg=alNorm({...alCfg(),...ch,u:now,tz:(()=>{try{return Intl.DateTimeFormat().resolvedOptions().timeZone;}catch(e){return '';}})(),...(rules?{r:now}:{})});
  AL.ids=null;store.set('alerts',JSON.stringify(AL.cfg));acctQueue();buildSide();markSide();}
const alWho=()=>AL.ids||(AL.ids=alIds(alCfg(),[...WL.values()],PF.data&&PF.data.ops));
const alUses=()=>Object.values(SV.data.i).some(x=>x.a&&!x.x);
function alTable(){if(!DATA.split)AL.t=DATA.ftable||null;return !DATA.split||AL.t||!alUses()?Promise.resolve():AL.tp||(AL.tp=window.__fetchJSON('data/table.json',DATA.generated).then(d=>{AL.t=d&&d.r?d:null;},()=>{AL.tp=null;}));}
const alLoad=()=>Promise.all([alLoad0(),alTable()]);
function alLoad0(){if(AL.f)return Promise.resolve(AL.f);if(!DATA.split){AL.f=(DATA.alerts||{}).f||[];return Promise.resolve(AL.f);}
  return AL.p||(AL.p=window.__fetchJSON('data/alerts.json',DATA.generated).then(d=>AL.f=(d&&d.f)||[],e=>{AL.p=null;throw e;}));}
const alMine=()=>AL.f?[...alOwn(SV.data,AL.t,0),...alPick(alCfg(),alWho(),AL.f,0)].filter(f=>BYID[f[1]]).sort((a,b)=>a[2]<b[2]?1:a[2]>b[2]?-1:0):[];
const alSeen=()=>+store.get('al_seen')||Date.now()-2*DAY;
const alCount=()=>{const s=alSeen()/1000;return alMine().filter(f=>f[4]>s).length;};
function alText(f){const v=f[3],k=f[0];
  if(k==='res')return 'Résultats publiés';
  if(k==='exp')return v?`Résultats attendus le ${dfr(f[2])} (date estimée)`:`Résultats attendus le ${dfr(f[2])}`;
  if(k==='div')return `Détachement du dividende le ${dfr(v)}`;
  if(k==='ins')return v[0]>1?`${v[0]} achats de dirigeants pour ${plain(money(v[1]))}`:`Achat d'un dirigeant pour ${plain(money(v[1]))}`;
  if(k==='th')return `<span>${v[0]>0?'Cours passé au-dessus de':'Cours passé au-dessous de'}</span> <b class="notr">${thPx(v[1],{px_ccy:v[2]})}</b>`;
  if(k==='in'||k==='out')return `<span>${k==='in'?'Entrée dans le filtre':'Sortie du filtre'}</span> <b class="notr">${esc(v)}</b>`;
  if(k==='ma')return v>0?'Cours passé au-dessus de la moyenne 200 jours':'Cours passé sous la moyenne 200 jours';
  return `<b class="${v>0?'pos':'neg'}">${plain(pct(v,1,true))}</b> <span>sur la séance</span>`;}
const AL_ROW=[['res','Résultats','Résult.'],['mv','Variation du jour','Séance'],['ma','Moyenne 200 jours','MM200'],['ins',"Achat d'un dirigeant",'Dirig.'],['div','Détachement à J-2','Divid.']];
const alCan=(c,k)=>!c||k==='mv'||k==='ma'||(!c.etf&&(k!=='ins'||c.index==='SP500'));
function alCells(rule,c){return AL_ROW.map(([k,t])=>{const lb=`${t} : ${c?dv(esc(c.ticker)):'tous les titres'}`;
  return `<td>${!alCan(c,k)?'<span class="mut">—</span>':k==='mv'?`<select data-alr="mv" data-alid="${c?esc(c.id):''}" aria-label="${lb}">${AL_PCT.map(p=>`<option value="${p}" ${rule.mv===p?'selected':''}>${p?'± '+plain(pct(p/100,0)):'Aucune'}</option>`).join('')}</select>`
    :`<label class="alck"><input type="checkbox" data-alr="${k}" data-alid="${c?esc(c.id):''}" ${rule[k]?'checked':''} aria-label="${lb}"></label>`}</td>`;}).join('');}
const IOS=()=>/iPhone|iPad|iPod/.test(navigator.userAgent)||(/Macintosh/.test(navigator.userAgent)&&navigator.maxTouchPoints>1);
const INSTALLED=()=>navigator.standalone===true||matchMedia('(display-mode: standalone)').matches;
function pushPanel(){
  const cfg=alCfg(),can='serviceWorker' in navigator&&'PushManager' in window&&'Notification' in window;let b;
  if(!SUPA||!SUPA.push||!acctOn())b='<p>Les notifications ne sont pas encore activées sur ce site. Le centre d\'alertes fonctionne sans elles.</p>';
  else if(IOS()&&!INSTALLED())b='<p>Sur iPhone et iPad, les notifications demandent iOS 16.4 ou plus et l\'appli installée :</p><ol><li>Ouvrez cette page dans Safari.</li><li>Touchez Partager, puis « Sur l\'écran d\'accueil ».</li><li>Ouvrez ScreenX depuis son icône, puis revenez sur cette page.</li></ol>';
  else if(!can)b='<p>Ce navigateur ne gère pas les notifications.</p>';
  else if(!acctEmail())b='<p>Les notifications demandent un compte.</p><button type="button" class="abtn" data-acct-open="1">Se connecter</button>';
  else if(Notification.permission==='denied')b='<p>Les notifications sont bloquées pour ce site : autorisez-les dans les réglages du navigateur ou du téléphone, puis rechargez la page.</p>';
  else if(AL.push)b=`<p>Actives sur cet appareil.</p><div class="arow"><button type="button" class="abtn" data-push="test"${AL.busy?' disabled':''}>Envoyer une alerte de test</button><button type="button" class="abtn sec" data-push="off"${AL.busy?' disabled':''}>Désactiver</button></div>`;
  else b=`<p>5 par jour au plus, jamais pendant les heures de silence.</p><button type="button" class="abtn" data-push="on"${AL.busy?' disabled':''}>Activer sur cet appareil</button>`;
  const hr=(i,l)=>`<label>${l}<select data-alq="${i}">${Array.from({length:24},(_,h)=>`<option value="${h}" ${cfg.q[i]===h?'selected':''}>${h} h</option>`).join('')}</select></label>`;
  return `<div class="card" id="alPush"><h4>Notifications sur cet appareil</h4>${AL.err?`<div class="aerr" role="alert">${esc(AL.err)}</div>`:''}${AL.msg?`<div class="aok" role="status">${esc(AL.msg)}</div>`:''}${b}
    ${SUPA&&SUPA.push&&acctEmail()?`<div class="alq">${hr(0,'Silence de')}${hr(1,'à')}<label class="alck"><input type="checkbox" data-alpriv="1" ${cfg.priv?'checked':''}> Masquer le nom des titres</label></div>`:''}</div>`;}
function renderAl(){
  const T=$('#tab-al'),cfg=alCfg(),L=alMine(),s=alSeen()/1000,who=[...alWho().keys()].map(id=>BYID[id]).filter(Boolean).sort((a,b)=>a.ticker<b.ticker?-1:1);
  const own_=who.filter(c=>own(cfg.by,c.id)||c.id===AL.edit),rest=who.filter(c=>!own_.includes(c));let day='';
  const list=!who.length&&!alUses()?`<div class="card wnempty"><p><b>Aucun titre suivi.</b></p><p>Ajoutez des titres à votre liste avec ☆, ou à votre portefeuille.</p><button type="button" class="abtn" data-nav-go="ALL/list:all">Parcourir les actions</button></div>`
    :!AL.f?`<div class="card"><p class="mut">${AL.err2?'Alertes indisponibles pour le moment.':'Chargement…'}</p></div>`
    :!L.length?'<div class="card"><p class="mut">Aucune alerte sur les 14 derniers jours.</p></div>'
    :`<div class="card allist">${L.slice(0,200).map(f=>{const c=BYID[f[1]],h=f[2]!==day?`<h4>${esc(new Date(f[2]+'T12:00:00').toLocaleDateString(LOC,{weekday:'long',day:'numeric',month:'long'}))}</h4>`:'';day=f[2];
      return `${h}<div class="alrow${f[4]>s?' new':''}"><a data-open="${esc(c.id)}" class="wntk notr">${esc(c.ticker)}</a><span class="mut notr aln">${esc(c.name)}</span><span class="alt">${alText(f)}</span>${f[4]>s?'<span class="alnew">Nouveau</span>':''}</div>`;}).join('')}</div>`;
  const th=`<thead><tr><th class="l">Titre</th>${AL_ROW.map(x=>`<th><span class="lg">${x[1]}</span><span class="sm" aria-hidden="true">${x[2]}</span></th>`).join('')}<th></th></tr></thead>`;
  const fo=T.contains(document.activeElement)&&document.activeElement.closest('[data-thform]')?document.activeElement.name:'',fm=T.querySelector('[data-thform]');
  if(fo){TH.t=fm.t.value;TH.o=fm.o.value;TH.p=fm.p.value;} // la page se recharge pendant une saisie : rien n'est perdu
  T.innerHTML=`<div class="hhead"><h1 class="sr">Alertes</h1></div><div class="algrid"><div>${list}</div><div>${pushPanel()}${alSavedHTML()}
    <div class="card"><h4>Règles</h4><div class="alq"><label class="alck"><input type="checkbox" data-alsrc="wl" ${cfg.wl?'checked':''}> Ma liste</label><label class="alck"><input type="checkbox" data-alsrc="pf" ${cfg.pf?'checked':''}> Mon portefeuille</label></div>
    <div class="tscroll" tabindex="0" role="region" aria-label="Règles d'alerte"><table class="biztab altab">${th}<tbody><tr><td class="l"><b>Tous les titres</b></td>${alCells(cfg.def,null)}<td></td></tr>${
      own_.map(c=>`<tr><td class="l"><a data-open="${esc(c.id)}" class="wntk notr">${esc(c.ticker)}</a></td>${alCells(alRule(cfg,c.id),c)}<td><button type="button" class="chip" data-alreset="${esc(c.id)}" aria-label="Revenir aux règles communes : ${dv(esc(c.ticker))}">×</button></td></tr>`).join('')}</tbody></table></div>
    ${rest.length?`<select id="alAdd" class="aladd" aria-label="Régler un titre à part"><option value="">Régler un titre à part…</option>${rest.map(c=>`<option value="${esc(c.id)}" class="notr">${esc(c.ticker)} · ${esc(c.name)}</option>`).join('')}</select>`:''}
    <p class="mut alinfo">Publications de résultats et achats de dirigeants : S&amp;P 500. Ailleurs, la date de résultats est une estimation. Variations, moyennes, seuils et filtres : à la clôture.</p></div></div></div>`;
  if(fo)T.querySelector(`[data-thform] [name=${fo}]`).focus();
  if(AL.f&&alUses()&&!AL.t&&!AL.tt){AL.tt=1;alTable().then(()=>{if(AL.t&&st.tab==='al')renderAl();});}
  if(!AL.f){alLoad().then(()=>{AL.err2='';if(st.tab==='al')renderAl();},()=>{AL.err2='1';if(st.tab==='al'&&!AL.f){const p=T.querySelector('.card .mut');if(p)p.textContent='Alertes indisponibles pour le moment.';}});return;}
  store.set('al_seen',String(Date.now()));buildSide();markSide();
  if(AL.push===null)pushInit();
}
// Seuils de cours et filtres suivis : enregistrés avec les filtres (compte ou appareil), envoyés par notification si un compte est connecté
const TH={t:'',o:'>',p:'',err:''};
const thPx=(v,c)=>`${fr(v,Math.max(Number.isInteger(v)?0:2,Math.min(4,(String(+v.toPrecision(10)).split('.')[1]||'').length)))} ${plain(pxFmt(1,c)).split(/\s/).pop()}`; // un seuil s'affiche tel qu'il a été saisi
function alSavedHTML(){
  const L=svAll('t').filter(([,x])=>BYID[x.id]).sort((a,b)=>BYID[a[1].id].ticker<BYID[b[1].id].ticker?-1:1),F=svAll('f');
  return `<div class="card" id="alTh"><h4>Seuils de cours</h4>${L.length?`<table class="biztab altab"><tbody>${L.map(([id,x])=>{const c=BYID[x.id],k=splitK(c.spl,x.d),px=c.last_px;return `<tr><td class="l"><a data-open="${esc(c.id)}" class="wntk notr">${esc(c.ticker)}</a></td><td class="l"><span>${x.o==='>'?'au-dessus de':'au-dessous de'}</span> <b class="notr">${thPx(x.p/k,c)}</b></td><td class="mut"><span>cours</span> <span class="notr">${nul(px)?'—':plain(pxFmt(px,c))}</span></td><td><button type="button" class="chip" data-thdel="${id}" aria-label="Supprimer le seuil : ${esc(dv(c.ticker))}">✕</button></td></tr>`;}).join('')}</tbody></table>`:''}
    <form data-thform="1" class="thform"><input name="t" list="thList" required autocomplete="off" placeholder="Titre" aria-label="Titre" value="${esc(TH.t)}"><datalist id="thList">${[...ALL,...ETFS].map(c=>`<option value="${esc(pfLab(c))}"></option>`).join('')}</datalist>
    <select name="o" aria-label="Sens"><option value=">" ${TH.o==='>'?'selected':''}>Au-dessus de</option><option value="<" ${TH.o==='<'?'selected':''}>Au-dessous de</option></select><input name="p" required inputmode="decimal" autocomplete="off" placeholder="Prix" aria-label="Prix" value="${esc(TH.p)}"><button class="abtn">Ajouter</button></form>
    ${TH.err?`<div class="aerr" role="alert">${TH.err}</div>`:''}</div>
    ${F.length?`<div class="card" id="alFl"><h4>Entrées et sorties d'un filtre</h4>${F.map(([id,x])=>`<label class="alck alfl"><input type="checkbox" data-alflt="${id}" ${x.a?'checked':''}> <span class="notr">${esc(x.n)}</span></label>`).join('')}</div>`:''}`;
}
function thSubmit(f){const c=pfFind(f.t.value),p=critNum(f.p.value);TH.t=f.t.value;TH.o=f.o.value==='<'?'<':'>';TH.p=f.p.value;
  TH.err=!c?'Titre introuvable : choisissez-le dans la liste.':!(p>0)||p>=1e9?'Prix invalide.':svAll('t').length>=50?'50 seuils au plus.':svAll('t').some(([,x])=>x.id===c.id&&x.o===TH.o&&x.p===p)?'Ce seuil existe déjà.':'';
  if(!TH.err){svPut('',{k:'t',id:c.id,o:TH.o,p,d:TODAY,a:Date.now()});TH.t=TH.p='';}document.activeElement.blur();renderAl();const i=$('#alTh input[name=t]');if(i)i.focus();}
function thFor(id){const c=BYID[id];closeDetail();TH.t=pfLab(c);TH.p='';TH.err='';st.nav='al';switchTab('al');const i=$('#alTh input[name=p]');if(i){i.scrollIntoView({block:'center'});i.focus();}}
function alClick(e){const d=e.target.closest('[data-thdel]');if(d){svDel(d.dataset.thdel);renderAl();$('#alTh input[name=t]').focus({preventScroll:true});return true;}
  const a=e.target.closest('[data-thadd]');if(a){thFor(a.dataset.thadd);return true;}return false;}
function alChange(e){const x=e.target,id=x.dataset.alid;
  if(x.dataset.alflt){const k=x.dataset.alflt,f=svGet(k,'f');if(f)svPut(k,{...f,a:x.checked?Date.now():0});renderAl();const n=$(`[data-alflt="${k}"]`);if(n)n.focus();return true;}
  if(x.id==='alAdd'){AL.edit=x.value;renderAl();return true;}
  if(x.dataset.alr){const k=x.dataset.alr,v=k==='mv'?+x.value:x.checked?1:0,cfg=alCfg(),ch=k==='res'?{res:v,exp:v}:{[k]:v};
    if(id)alSave({by:{...cfg.by,[id]:{...alRule(cfg,id),...(own(cfg.by,id)?cfg.by[id]:{}),...ch}}},true);else alSave({def:{...cfg.def,...ch}},true);
    renderAl();const f=$(`[data-alr="${k}"][data-alid="${CSS.escape(id)}"]`);if(f)f.focus();return true;}
  if(x.dataset.alsrc){alSave({[x.dataset.alsrc]:x.checked?1:0},true);const k=x.dataset.alsrc;renderAl();const f=$(`[data-alsrc="${k}"]`);if(f)f.focus();return true;}
  if(x.dataset.alq){const q=[...alCfg().q];q[+x.dataset.alq]=+x.value;alSave({q});return true;}
  if(x.dataset.alpriv){alSave({priv:x.checked?1:0});return true;}
  return false;}
/* ---- notifications : demandées seulement après un clic ---- */
const pushUid=()=>ACCT.s&&ACCT.s.user&&ACCT.s.user.id||'';
async function pushSub(){if(!('serviceWorker' in navigator)||!('PushManager' in window))return null;const g=await navigator.serviceWorker.getRegistration();return g?g.pushManager.getSubscription():null;}
// Appareil partagé : l'abonnement d'un autre compte est annulé dès qu'une autre personne se connecte
async function pushGuard(){const u=store.get('push_uid');if(!u||!pushUid()||u===pushUid())return;try{const s=await pushSub();if(s)await s.unsubscribe();store.remove('push_uid');AL.push=null;}catch(e){}}
async function pushInit(){AL.push=false;
  try{const s=await pushSub();if(s&&pushUid()&&store.get('push_uid')===pushUid()){await pushSend(s);AL.push=true;}}catch(e){}
  if(st.tab==='al'&&AL.push){const p=$('#alPush');if(p)p.outerHTML=pushPanel();}}
function pushSend(s){const j=s.toJSON();return sbFetch('/rest/v1/push_subs?on_conflict=user_id,endpoint',{method:'POST',headers:{Prefer:'resolution=ignore-duplicates,return=minimal'},body:JSON.stringify({user_id:pushUid(),endpoint:s.endpoint,p256dh:j.keys.p256dh,auth:j.keys.auth})});}
async function pushOn(){
  if(await Notification.requestPermission()!=='granted')throw new Error('Autorisation refusée : aucune notification ne sera envoyée.');
  await navigator.serviceWorker.register('sw.js');const g=await navigator.serviceWorker.ready;
  const k=Uint8Array.from(atob(SUPA.push.replace(/-/g,'+').replace(/_/g,'/')),c=>c.charCodeAt(0));
  let s=await g.pushManager.getSubscription();if(s&&store.get('push_uid')!==pushUid()){await s.unsubscribe();s=null;}
  if(!s)s=await g.pushManager.subscribe({userVisibleOnly:true,applicationServerKey:k});
  try{await pushSend(s);}catch(e){await s.unsubscribe().catch(()=>{});throw e;}
  store.set('push_uid',pushUid());if(!alCfg().u)alSave({});
}
async function pushOff(){const s=await pushSub().catch(()=>null);if(s){if(pushUid())await sbFetch('/rest/v1/push_subs?endpoint=eq.'+encodeURIComponent(s.endpoint),{method:'DELETE'}).catch(()=>{});await s.unsubscribe().catch(()=>{});}store.remove('push_uid');AL.push=false;}
async function pushDo(a){if(AL.busy)return;AL.busy=true;AL.msg=AL.err='';const dr=()=>{const p=$('#alPush');if(p){p.outerHTML=pushPanel();const b=$('#alPush [data-push]');if(b&&!b.disabled)b.focus();}};
  const ask=a==='on'?pushOn():null; // la demande d'autorisation suit immédiatement le clic (exigé par iOS)
  dr();
  try{if(a==='on'){await ask;AL.push=true;AL.msg='Notifications activées sur cet appareil.';}
    else if(a==='off'){await pushOff();AL.msg='Notifications désactivées sur cet appareil.';}
    else{const r=await sbFetch('/functions/v1/alertes',{method:'POST',body:'{"test":true}'});if(r&&r.sent===0)throw new Error('Aucun appareil joint : désactivez puis réactivez les notifications.');AL.msg='Alerte de test envoyée.';}}
  catch(e){AL.err=e.message;}
  AL.busy=false;dr();}
if('serviceWorker' in navigator)navigator.serviceWorker.addEventListener('message',e=>{if(e.data&&e.data.screenx==='open'&&typeof e.data.hash==='string')applyState(decodeState(e.data.hash));});

