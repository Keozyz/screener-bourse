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
const alKey=f=>f[0]+'|'+f[1]+'|'+f[2];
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
// Envois possibles aujourd'hui : un par alerte ; s'il en reste plus que le plafond, le dernier regroupe les autres
function alPlan(list,used){const r=Math.max(0,AL_CAP-used);if(!r||!list.length)return [];return list.length<=r?list.map(f=>[f]):[...list.slice(0,r-1).map(f=>[f]),list.slice(r-1)];}
const alQuiet=(q,h)=>q[0]===q[1]?false:q[0]<q[1]?h>=q[0]&&h<q[1]:h>=q[0]||h<q[1];
/*<AL*/

/*PUSH>*/
const PUSH_HOST=/^https:\/\/(fcm\.googleapis\.com|([a-z0-9-]+\.)*push\.apple\.com|([a-z0-9-]+\.)*push\.services\.mozilla\.com|([a-z0-9-]+\.)*notify\.windows\.com)\//;
const TX={
  fr:{res:'résultats publiés',exp:"résultats attendus aujourd'hui",est:' (date estimée)',div:d=>`détachement du dividende le ${d}`,ins:m=>`achat d'un dirigeant${m?', '+m:''}`,
    up:'cours passé au-dessus de la moyenne 200 jours',dn:'cours passé sous la moyenne 200 jours',today:"aujourd'hui",on:d=>`le ${d}`,
    more:n=>`et ${n} autre${n>1?'s':''} alerte${n>1?'s':''}`,priv:n=>n>1?`${n} nouvelles alertes sur des titres que vous suivez`:'Nouvelle alerte sur un titre que vous suivez',test:'Alerte de test : les notifications fonctionnent sur cet appareil.',sep:' : '},
  en:{res:'results published',exp:'results expected today',est:' (estimated date)',div:d=>`ex-dividend date on ${d}`,ins:m=>`insider purchase${m?', '+m:''}`,
    up:'price moved above its 200-day average',dn:'price moved below its 200-day average',today:'today',on:d=>`on ${d}`,
    more:n=>`and ${n} more alert${n>1?'s':''}`,priv:n=>n>1?`${n} new alerts on securities you follow`:'New alert on a security you follow',test:'Test alert: notifications work on this device.',sep:': '}};
const MON={fr:['janv.','févr.','mars','avr.','mai','juin','juil.','août','sept.','oct.','nov.','déc.'],en:['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sept','Oct','Nov','Dec']};
const day=(s,l)=>{const m=/^\d{4}-(\d\d)-(\d\d)$/.exec(s||'');return m?`${+m[2]} ${MON[l][+m[1]-1]}`:'';};
const num=(x,n,l)=>{const s=x.toFixed(n);return l==='fr'?s.replace('.',','):s;};
const usd=(v,l)=>!(v>0)?'':v>=1e9?(l==='fr'?num(v/1e9,1,l)+' Md$':'$'+num(v/1e9,1,l)+'bn'):v>=1e6?(l==='fr'?num(v/1e6,1,l)+' M$':'$'+num(v/1e6,1,l)+'M'):(l==='fr'?Math.round(v/1e3)+' k$':'$'+Math.round(v/1e3)+'k');
function factText(f,lang,today){ // des faits seulement
  const l=lang==='en'?'en':'fr',T=TX[l],k=f[0],v=f[3];
  const b=k==='res'?T.res:k==='exp'?T.exp+(v?T.est:''):k==='div'?T.div(day(v,l)):k==='ins'?T.ins(usd(Array.isArray(v)?v[1]:0,l)):k==='ma'?(v>0?T.up:T.dn)
    :`${v<0?'−':'+'}${num(Math.abs(v)*100,1,l)}${l==='fr'?' %':'%'} ${f[2]===today?T.today:T.on(day(f[2],l))}`;
  return (f[5]||f[1])+T.sep+b;
}
function message(group,cfg,lang,today){
  const T=TX[lang==='en'?'en':'fr'],n=group.length;
  if(cfg.priv)return {t:'ScreenX',b:T.priv(n),k:alKey(group[0]),id:''};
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
async function runBatch(io,facts,after,now){ // une vingtaine de personnes par appel (limite de calcul de Supabase)
  const subs=await io.subs(after),by=new Map();
  subs.rows.forEach(s=>{if(!by.has(s.user_id))by.set(s.user_id,[]);by.get(s.user_id).push(s);});
  const out={users:0,sent:0,next:subs.next};if(!by.size)return out;
  const ids=[...by.keys()],P=await io.profiles(ids),S=await io.sent(ids);
  for(const p of P){try{ // une personne en échec ne bloque pas les autres
    const mine=by.get(p.user_id);if(!mine)continue;out.users++;
    const cfg=alNorm(p.alerts),loc=localTime(new Date(now),cfg.tz);if(alQuiet(cfg.q,loc.h))continue;
    const since=Math.max(Math.min(...mine.map(s=>Math.floor(Date.parse(s.created_at)/1000)||0)),Math.floor(cfg.r/1000));
    const seen=new Set(S.keys.filter(k=>k.user_id===p.user_id).map(k=>k.key)),used=S.count[p.user_id]||0;
    const L=alPick(cfg,alIds(cfg,p.watchlist,p.portfolio&&p.portfolio.ops),facts,since).filter(f=>!seen.has(alKey(f)));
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
  // colonne lang absente (supabase/lang.sql jamais lancé) : messages en français
  profiles:ids=>{const q=c=>db(`profiles?select=user_id,watchlist,portfolio,alerts${c}&user_id=${inList(ids)}`);return q(',lang').catch(()=>q(''));},
  async sent(ids){const u=inList(ids),[k,c]=await Promise.all([db(`push_keys?select=user_id,key&user_id=${u}&order=at.desc&limit=5000`),db(`push_sent?select=user_id,n&user_id=${u}&day=eq.${parisDay(Date.now())}`)]),count={};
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
    const raw=await req.text();if(raw.length>2e6)return out({error:'taille'},413);
    const body=JSON.parse(raw||'{}'),secret=req.headers.get('x-alert-secret');
    if(secret!==null){
      if(!await same(secret,env('ALERT_SECRET')))return out({error:'refus'},401);
      const after=/^[0-9a-f-]{36}$/.test(body.after||'')?body.after:'';
      if(!after){const old=new Date(Date.now()-30*864e5).toISOString();await db('push_keys?at=lt.'+old,{method:'DELETE'});await db('push_sent?at=lt.'+old,{method:'DELETE'});}
      return out(await runBatch(IO,body.facts,after,Date.now()));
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
