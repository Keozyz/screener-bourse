// ScreenX : envoi des notifications (fonction Supabase « alertes »). Ce fichier se colle tel quel dans le tableau de bord.
// Deux appels possibles :
//  - le workflow GitHub, après chaque mise à jour : les faits du jour, sans donnée personnelle, avec le mot de passe ALERT_SECRET ;
//  - une personne connectée : une alerte de test sur ses propres appareils.
// Secrets attendus : VAPID_PUBLIC_KEY, VAPID_PRIVATE_KEY, ALERT_SECRET. Les journaux ne contiennent que des nombres.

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

/*PUSH>*/
const PUSH_HOST=/^https:\/\/(fcm\.googleapis\.com|([a-z0-9-]+\.)*push\.apple\.com|([a-z0-9-]+\.)*push\.services\.mozilla\.com|([a-z0-9-]+\.)*notify\.windows\.com)\//;
const TX={
  fr:{res:'résultats publiés',exp:"résultats attendus aujourd'hui",est:' (date estimée)',div:d=>`détachement du dividende le ${d}`,ins:m=>`achat d'un dirigeant${m?', '+m:''}`,
    up:'cours passé au-dessus de la moyenne 200 jours',dn:'cours passé sous la moyenne 200 jours',in:(n,a)=>`${n} entrée${n>1?'s':''} (${a})`,out:(n,a)=>`${n} sortie${n>1?'s':''} (${a})`,ab:p=>`cours passé au-dessus de ${p}`,be:p=>`cours passé au-dessous de ${p}`,q:n=>`« ${n} »`,today:"aujourd'hui",on:d=>`le ${d}`,
    more:n=>`et ${n} autre${n>1?'s':''} alerte${n>1?'s':''}`,priv:n=>n>1?`${n} nouvelles alertes sur des titres que vous suivez`:'Nouvelle alerte sur un titre que vous suivez',test:'Alerte de test : les notifications fonctionnent sur cet appareil.',sep:' : '},
  en:{res:'results published',exp:'results expected today',est:' (estimated date)',div:d=>`ex-dividend date on ${d}`,ins:m=>`insider purchase${m?', '+m:''}`,
    up:'price moved above its 200-day average',dn:'price moved below its 200-day average',in:(n,a)=>`${n} in (${a})`,out:(n,a)=>`${n} out (${a})`,ab:p=>`price moved above ${p}`,be:p=>`price moved below ${p}`,q:n=>`“${n}”`,today:'today',on:d=>`on ${d}`,
    more:n=>`and ${n} more alert${n>1?'s':''}`,priv:n=>n>1?`${n} new alerts on securities you follow`:'New alert on a security you follow',test:'Test alert: notifications work on this device.',sep:': '}};
const MON={fr:['janv.','févr.','mars','avr.','mai','juin','juil.','août','sept.','oct.','nov.','déc.'],en:['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sept','Oct','Nov','Dec']};
const day=(s,l)=>{const m=/^\d{4}-(\d\d)-(\d\d)$/.exec(s||'');return m?`${+m[2]} ${MON[l][+m[1]-1]}`:'';};
const num=(x,n,l)=>{const s=x.toFixed(n);return l==='fr'?s.replace('.',','):s;};
const usd=(v,l)=>!(v>0)?'':v>=1e9?(l==='fr'?num(v/1e9,1,l)+' Md$':'$'+num(v/1e9,1,l)+'bn'):v>=1e6?(l==='fr'?num(v/1e6,1,l)+' M$':'$'+num(v/1e6,1,l)+'M'):(l==='fr'?Math.round(v/1e3)+' k$':'$'+Math.round(v/1e3)+'k');
function factText(f,lang,today){ // des faits seulement
  const l=lang==='en'?'en':'fr',T=TX[l],k=f[0],v=f[3];
  if(k==='th')return (f[5]||f[1])+T.sep+(v[0]>0?T.ab:T.be)(num(v[1],2,l).replace(/[.,]00$/,'')+(v[2]?' '+v[2]:''));
  const b=k==='res'?T.res:k==='exp'?T.exp+(v?T.est:''):k==='div'?T.div(day(v,l)):k==='ins'?T.ins(usd(Array.isArray(v)?v[1]:0,l)):k==='ma'?(v>0?T.up:T.dn)
    :`${v<0?'−':'+'}${num(Math.abs(v)*100,1,l)}${l==='fr'?' %':'%'} ${f[2]===today?T.today:T.on(day(f[2],l))}`;
  return (f[5]||f[1])+T.sep+b;
}
function message(group,cfg,lang,today){
  const T=TX[lang==='en'?'en':'fr'],n=group.length;
  if(cfg.priv)return {t:'ScreenX',b:T.priv(n),k:alKey(group[0]),id:''};
  const F=group[0][0]==='in'||group[0][0]==='out'?group.filter(f=>f[6]===group[0][6]):[]; // entrées et sorties d'un filtre : une seule phrase
  if(F.length){const p=k=>{const L=F.filter(f=>f[0]===k);return L.length?T[k](L.length,L.slice(0,4).map(f=>f[5]||f[1]).join(', ')+(L.length>4?'…':'')):'';},m=n-F.length;
    return {t:'ScreenX',b:T.q(group[0][3])+T.sep+[p('in'),p('out')].filter(Boolean).join(', ')+(m?' '+T.more(m):''),k:alKey(group[0]),id:F.length===1&&!m?F[0][1]:''};}
  return {t:'ScreenX',b:factText(group[0],lang,today)+(n>1?' '+T.more(n-1):''),k:alKey(group[0]),id:n>1?'':group[0][1]};
}
function localTime(now,tz){ // {h, d} dans le fuseau de la personne
  const f=z=>{const p={};new Intl.DateTimeFormat('en-GB',{timeZone:z,hourCycle:'h23',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit'}).formatToParts(now).forEach(x=>{p[x.type]=x.value;});return {h:+p.hour%24,d:`${p.year}-${p.month}-${p.day}`};};
  try{return f(tz);}catch(e){return f('Europe/Paris');}
}
const b64u=b=>{let s='';new Uint8Array(b).forEach(x=>{s+=String.fromCharCode(x);});return btoa(s).replace(/\+/g,'-').replace(/\//g,'_').replace(/=+$/,'');};
const unb64=s=>Uint8Array.from(atob(String(s).replace(/-/g,'+').replace(/_/g,'/').replace(/=+$/,'')),c=>c.charCodeAt(0));
const cat=(...a)=>{const r=new Uint8Array(a.reduce((n,x)=>n+x.length,0));let i=0;a.forEach(x=>{r.set(x,i);i+=x.length;});return r;};
const utf=s=>new TextEncoder().encode(s);
async function hmac(key,data){const k=await crypto.subtle.importKey('raw',key,{name:'HMAC',hash:'SHA-256'},false,['sign']);return new Uint8Array(await crypto.subtle.sign('HMAC',k,data));}
// Chiffrement du message pour un seul navigateur (RFC 8291, aes128gcm) : le service de notification ne peut pas le lire
async function encrypt(text,p256dh,auth,kp,salt){
  const ua=unb64(p256dh),au=unb64(auth),EC={name:'ECDH',namedCurve:'P-256'};
  kp=kp||await crypto.subtle.generateKey(EC,true,['deriveBits']);salt=salt||crypto.getRandomValues(new Uint8Array(16));
  const pub=new Uint8Array(await crypto.subtle.exportKey('raw',kp.publicKey));
  const shared=new Uint8Array(await crypto.subtle.deriveBits({name:'ECDH',public:await crypto.subtle.importKey('raw',ua,EC,false,[])},kp.privateKey,256));
  const one=new Uint8Array([1]),ikm=await hmac(await hmac(au,shared),cat(utf('WebPush: info\0'),ua,pub,one)),prk=await hmac(salt,ikm);
  const cek=(await hmac(prk,cat(utf('Content-Encoding: aes128gcm\0'),one))).slice(0,16),nonce=(await hmac(prk,cat(utf('Content-Encoding: nonce\0'),one))).slice(0,12);
  const k=await crypto.subtle.importKey('raw',cek,'AES-GCM',false,['encrypt']);
  const ct=new Uint8Array(await crypto.subtle.encrypt({name:'AES-GCM',iv:nonce},k,cat(utf(text),new Uint8Array([2]))));
  return cat(salt,new Uint8Array([0,0,16,0,pub.length]),pub,ct);
}
// Preuve d'identité de l'expéditeur (VAPID, RFC 8292), valable 12 heures pour un seul service
async function vapid(endpoint,pub,priv,now){
  const p=unb64(pub),key=await crypto.subtle.importKey('jwk',{kty:'EC',crv:'P-256',x:b64u(p.slice(1,33)),y:b64u(p.slice(33,65)),d:priv.trim(),ext:true},{name:'ECDSA',namedCurve:'P-256'},false,['sign']);
  const body=b64u(utf(JSON.stringify({typ:'JWT',alg:'ES256'})))+'.'+b64u(utf(JSON.stringify({aud:new URL(endpoint).origin,exp:Math.floor(now/1000)+43200,sub:'https://keozyz.github.io/screener-bourse/'})));
  return `vapid t=${body}.${b64u(await crypto.subtle.sign({name:'ECDSA',hash:'SHA-256'},key,utf(body)))}, k=${pub}`;
}
/*<PUSH*/

/*SEND>*/
// io : accès à la base et au réseau, remplacés par des simulacres dans les tests
async function sendTo(io,subs,msg){ // même message sur tous les appareils d'une personne
  let ok=0;
  await Promise.all(subs.map(async s=>{if(!PUSH_HOST.test(s.endpoint))return;
    try{const c=await io.push(s,JSON.stringify(msg));if(c>=200&&c<300)ok++;else if(c===404||c===410)await io.drop(s.id);}catch(e){}}));
  return ok;
}
async function runBatch(io,facts,after,now,table){ // une vingtaine de personnes par appel (limite de calcul de Supabase)
  const subs=await io.subs(after),by=new Map();
  subs.rows.forEach(s=>{if(!by.has(s.user_id))by.set(s.user_id,[]);by.get(s.user_id).push(s);});
  const out={users:0,sent:0,next:subs.next};if(!by.size)return out;
  const ids=[...by.keys()],P=await io.profiles(ids),S=await io.sent(ids);
  for(const p of P){try{ // une personne en échec ne bloque pas les autres
    const mine=by.get(p.user_id);if(!mine)continue;out.users++;
    const cfg=alNorm(p.alerts),loc=localTime(new Date(now),cfg.tz);if(alQuiet(cfg.q,loc.h))continue;
    const since=Math.max(Math.min(...mine.map(s=>Math.floor(Date.parse(s.created_at)/1000)||0)),Math.floor(cfg.r/1000));
    const seen=new Set(S.keys.filter(k=>k.user_id===p.user_id).map(k=>k.key)),used=S.count[p.user_id]||0;
    const L=[...alOwn(p.saved,table,since),...alPick(cfg,alIds(cfg,p.watchlist,p.portfolio&&p.portfolio.ops),facts,since)].filter(f=>!seen.has(alKey(f)));
    for(const g of alPlan(L,used)){
      if(!(await io.claim(p.user_id,g.map(alKey))))continue; // plafond ou doublon : refusé par la base
      if(await sendTo(io,mine,message(g,cfg,p.lang,loc.d)))out.sent++;}
    }catch(e){out.errors=(out.errors||0)+1;}
  }
  return out;
}
/*<SEND*/

const ORIGIN='https://keozyz.github.io',env=k=>(Deno.env.get(k)||'').trim();
const service=()=>{const k=env('SUPABASE_SERVICE_ROLE_KEY');if(k)return k;try{const j=JSON.parse(env('SUPABASE_SECRET_KEYS'));return j.default||Object.values(j)[0]||'';}catch(e){return '';}};
async function db(path,opt={}){
  const k=service(),r=await fetch(env('SUPABASE_URL')+'/rest/v1/'+path,{...opt,headers:{apikey:k,...(k.startsWith('sb_')?{}:{Authorization:'Bearer '+k}),'Content-Type':'application/json',...(opt.headers||{})}});
  if(!r.ok)throw new Error('base '+r.status);const t=await r.text();return t?JSON.parse(t):null;
}
const parisDay=now=>localTime(new Date(now),'Europe/Paris').d;
const inList=ids=>'in.('+ids.map(encodeURIComponent).join(',')+')';
const IO={
  async subs(after){const N=20,A=after?`&user_id=gt.${encodeURIComponent(after)}`:'',L=await db(`push_subs?select=id,user_id,endpoint,p256dh,auth,created_at&order=user_id.asc&limit=${N*10}${A}`);
    const ids=[...new Set(L.map(s=>s.user_id))].slice(0,N),last=ids[ids.length-1]; // 10 appareils au plus par personne : les 20 premières sont complètes
    return {rows:L.filter(s=>ids.includes(s.user_id)),next:L.some(s=>s.user_id!==last&&!ids.includes(s.user_id))||L.length===N*10?last:null};},
  // colonnes lang ou saved absentes (lang.sql, filtres.sql jamais lancés) : messages en français, pas d'alerte sur seuil ou filtre
  profiles:ids=>{const q=c=>db(`profiles?select=user_id,watchlist,portfolio,alerts${c}&user_id=${inList(ids)}`);return q(',lang,saved').catch(()=>q(',lang')).catch(()=>q(''));},
  async sent(ids){const u=inList(ids),[k,c]=await Promise.all([db(`push_keys?select=user_id,key&user_id=${u}&at=gt.${new Date(Date.now()-5*864e5).toISOString()}&order=at.desc&limit=5000`),db(`push_sent?select=user_id,n&user_id=${u}&day=eq.${parisDay(Date.now())}`)]),count={};
    c.forEach(x=>{count[x.user_id]=Math.max(count[x.user_id]||0,x.n);});return {keys:k,count};},
  claim:(u,keys)=>db('rpc/push_claim',{method:'POST',body:JSON.stringify({p_user:u,p_keys:keys})}),
  drop:id=>db('push_subs?id=eq.'+encodeURIComponent(id),{method:'DELETE'}),
  async push(s,text){const r=await fetch(s.endpoint,{method:'POST',redirect:'manual',signal:AbortSignal.timeout(8000),body:await encrypt(text,s.p256dh,s.auth),
    headers:{Authorization:await vapid(s.endpoint,env('VAPID_PUBLIC_KEY'),env('VAPID_PRIVATE_KEY'),Date.now()),'Content-Encoding':'aes128gcm','Content-Type':'application/octet-stream',TTL:'86400',Urgency:'normal'}});
    await r.body?.cancel();return r.status;},
};
async function same(a,b){ // comparaison à durée constante
  if(!a||!b||b.length<20)return false;const h=async s=>new Uint8Array(await crypto.subtle.digest('SHA-256',utf(s))),[x,y]=[await h(a),await h(b)];let d=0;x.forEach((v,i)=>{d|=v^y[i];});return d===0;
}
Deno.serve(async req=>{
  const cors={'Access-Control-Allow-Origin':ORIGIN,'Access-Control-Allow-Headers':'authorization, apikey, content-type','Access-Control-Allow-Methods':'POST',Vary:'Origin'};
  const out=(o,status=200)=>new Response(JSON.stringify(o),{status,headers:{...cors,'Content-Type':'application/json'}});
  if(req.method==='OPTIONS')return new Response(null,{status:204,headers:cors});
  if(req.method!=='POST')return out({error:'methode'},405);
  try{
    const raw=await req.text();if(raw.length>4e6)return out({error:'taille'},413);
    const body=JSON.parse(raw||'{}'),secret=req.headers.get('x-alert-secret');
    if(secret!==null){
      if(!await same(secret,env('ALERT_SECRET')))return out({error:'refus'},401);
      const after=/^[0-9a-f-]{36}$/.test(body.after||'')?body.after:'';
      if(!after){const old=new Date(Date.now()-30*864e5).toISOString();await db('push_keys?at=lt.'+old,{method:'DELETE'});await db('push_sent?at=lt.'+old,{method:'DELETE'});}
      return out(await runBatch(IO,body.facts,after,Date.now(),body.table));
    }
    const who=await fetch(env('SUPABASE_URL')+'/auth/v1/user',{headers:{apikey:service(),Authorization:req.headers.get('authorization')||''}});
    if(!who.ok)return out({error:'connexion'},401);
    const id=(await who.json()).id;if(!/^[0-9a-f-]{36}$/.test(id||''))return out({error:'connexion'},401);
    const subs=await db(`push_subs?select=id,user_id,endpoint,p256dh,auth&user_id=eq.${id}`);if(!subs.length)return out({error:'abonnement'},404);
    const p=(await IO.profiles([id]))[0]||{}; // lu avant la réservation : une erreur de base ne compte pas dans les 5 du jour
    const n=await IO.claim(id,['test|'+Date.now()]);if(!n)return out({error:'plafond'},429);
    const ok=await sendTo(IO,subs,{t:'ScreenX',b:TX[p.lang==='en'?'en':'fr'].test,k:'test',id:''});
    return out({sent:ok,n});
  }catch(e){console.error('alertes : '+String(e&&e.message||'').slice(0,60));return out({error:'interne'},500);}
});
