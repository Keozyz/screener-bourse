/* ============ comptes (Supabase) et « Quoi de neuf » ============ */
// {url,key} injecté au chiffrement du site si les secrets GitHub SUPABASE_URL et SUPABASE_ANON_KEY existent ; sinon null (comptes inactifs)
const SUPA=/*__SUPA__*/null;
/*ACCT>*/
// Retour des liens envoyés par e-mail (confirmation, mot de passe oublié) : #access_token=…&refresh_token=…&type=…
function authHash(h){
  const p={};String(h||'').replace(/^#/,'').split('&').forEach(kv=>{const i=kv.indexOf('=');if(i>0){try{p[kv.slice(0,i)]=decodeURIComponent(kv.slice(i+1).replace(/\+/g,' '));}catch(e){}}});
  if(p.error||p.error_code) return {error:p.error_code==='otp_expired'?'Ce lien a expiré ou a déjà servi : demandez-en un nouveau.':'Lien invalide : demandez-en un nouveau.'};
  if(p.access_token&&p.refresh_token) return {access_token:p.access_token,refresh_token:p.refresh_token,expires_at:+p.expires_at||Math.floor(Date.now()/1000)+(+p.expires_in||3600),type:p.type||''};
  return null;
}
// Messages d'erreur du service de comptes, en français
function sbErr(j,status){
  const m=String((j&&(j.msg||j.error_description||j.message||j.error_code||j.error))||'');
  const T=[[/invalid login credentials|invalid_credentials/i,'E-mail ou mot de passe incorrect.'],[/email not confirmed/i,'Adresse e-mail pas encore confirmée : ouvrez le lien reçu par e-mail.'],
    [/already (been )?registered|user_already_exists|email_exists/i,'Impossible de créer un compte avec cette adresse. Si vous en avez déjà un, connectez-vous ou utilisez « Mot de passe oublié ».'],[/password should be at least|weak_password|weak|pwned|leaked/i,'Mot de passe refusé : trop faible ou déjà apparu dans une fuite de données. Choisissez-en un autre.'],
    [/^plafond$/,"Plafond de 5 notifications atteint pour aujourd'hui."],[/^abonnement$|push_subs/,'Notifications indisponibles pour le moment.'],[/appareils abonnés/,'10 appareils au plus par compte : désactivez-en un.'],[/captcha/i,'La vérification anti-robot a échoué : recommencez-la.'],[/reauthenticat|current password|current_password/i,'Mot de passe actuel incorrect.'],
    [/rate limit|too many|over_email_send_rate_limit/i,'Trop de tentatives : réessayez dans quelques minutes.'],[/invalid.*email|unable to validate email|email_address_invalid/i,'Adresse e-mail invalide.'],
    [/signups? not allowed|signup_disabled/i,'Les inscriptions sont fermées pour le moment.'],[/same_password|different from the old/i,'Le nouveau mot de passe doit être différent de l\'ancien.'],[/jwt expired|invalid jwt|session_not_found/i,'Session expirée : reconnectez-vous.']];
  for(const [re,fr] of T) if(re.test(m)) return fr;
  return status===0?'Service de comptes injoignable : vérifiez votre connexion.':'Erreur du service de comptes'+(m?' : '+m:' ('+status+')')+'.';
}
// Trace des gestes de « Ma liste » : {société: [dernier ajout, dernier retrait]} en millisecondes. Le geste le plus récent gagne.
// Gardée dans visits (et non dans watchlist, dont la taille et les notes sont contrôlées par la base).
function wlLogNorm(x){
  const o={},ok=v=>typeof v==='number'&&v>0&&v<1e14?Math.floor(v):0;
  if(x&&typeof x==='object'&&!Array.isArray(x))Object.keys(x).forEach(id=>{const v=x[id];if(id.length<=40&&id!=='__proto__'&&Array.isArray(v)&&(ok(v[0])||ok(v[1])))o[id]=[ok(v[0]),ok(v[1])];});
  return o;
}
function wlLogMerge(a,b){
  a=wlLogNorm(a);b=wlLogNorm(b);const o={};
  new Set([...Object.keys(a),...Object.keys(b)]).forEach(id=>{const x=a[id]||[0,0],y=b[id]||[0,0];o[id]=[Math.max(x[0],y[0]),Math.max(x[1],y[1])];});
  const k=Object.keys(o);if(k.length<=1500)return o;
  return Object.fromEntries(k.sort((x,y)=>Math.max(...o[y])-Math.max(...o[x])).slice(0,1500).map(id=>[id,o[id]]));
}
// Fusion de deux listes : union, moins les titres retirés depuis leur dernier ajout. Date d'ajout la plus ancienne (et son cours),
// ou la plus récente quand le titre a été remis après un retrait. Une note écrite avant le retrait ne revient pas.
function wlMerge(a,b,log){
  log=log||{};
  const m=new Map(),L=[...(a||[]),...(b||[])].filter(e=>e&&typeof e.id==='string'),back=id=>!!(log[id]&&log[id][1]);
  L.forEach(e=>{const g=log[e.id];if(g&&g[1]>g[0])return;const o=m.get(e.id);
    if(!o) m.set(e.id,{id:e.id,d:e.d||null,px:e.px||null});
    else if(e.d&&(!o.d||(back(e.id)?e.d>o.d:e.d<o.d))) m.set(e.id,{id:e.id,d:e.d,px:e.px||(back(e.id)?null:o.px)||null});});
  const nt=new Map(); // note la plus récente des deux côtés
  L.forEach(e=>{if(e.nd&&(!nt.has(e.id)||e.nd>nt.get(e.id).nd))nt.set(e.id,{n:e.n,nd:e.nd,...(e.np?{np:e.np}:{})});});
  nt.forEach((v,id)=>{if(back(id)){const x=new Date(log[id][1]).toISOString();if(v.nd<x)nt.set(id,{n:'',nd:x});}});
  return [...m.values()].slice(0,500).map(e=>nt.has(e.id)?{...e,...nt.get(e.id)}:e);
}
// Égalité de deux valeurs JSON, quel que soit l'ordre des clés (la base les réordonne)
const canon=v=>JSON.stringify(v,(k,x)=>x&&typeof x==='object'&&!Array.isArray(x)?Object.fromEntries(Object.keys(x).sort().map(y=>[y,x[y]])):x);
// Photo des actions suivies : cours, note arrondie, tendance
function wnSnap(list){const o={};list.forEach(c=>{o[c.id]={px:typeof c.last_px==='number'&&c.last_px>0?c.last_px:null,s:typeof c.score==='number'?Math.round(c.score):null,g:c.signal||null};});return o;}
// Mémoire des visites : « cur » = photo des données vues en dernier, « base » = photo des données précédentes (point de comparaison)
function wnRoll(mem,gen,list){
  mem=mem&&typeof mem==='object'?mem:{};
  const cur=mem.cur&&typeof mem.cur==='object'?mem.cur:null;
  if(cur&&cur.gen===gen){const add=list.filter(c=>!(c.id in (cur.items||{})));return {base:mem.base||null,cur:{gen,items:{...(cur.items||{}),...wnSnap(add)}}};}
  return {base:cur||mem.base||null,cur:{gen,items:wnSnap(list)}};
}
// Mémoire la plus récente entre cet appareil et le compte
const wnPick=(a,b)=>{const g=m=>m&&m.cur&&m.cur.gen||'';return g(b)>g(a)?b:a;};
// Ce qui mérite d'être signalé pour une action suivie (b : photo de la visite précédente)
function wnEvents(c,b,today){
  const ev=[],p=typeof c.last_px==='number'&&c.last_px>0?c.last_px:null;
  const since=b&&b.px>0&&p?p/b.px-1:null;
  if(!nul(c.chg_1d)&&Math.abs(c.chg_1d)>=.03) ev.push({k:'move',w:Math.abs(c.chg_1d)*10,v:c.chg_1d,t:'jour'});
  else if(!nul(c.perf_1w)&&Math.abs(c.perf_1w)>=.07) ev.push({k:'move',w:Math.abs(c.perf_1w)*5,v:c.perf_1w,t:'semaine'});
  if(c.next_earnings&&today){const dd=Math.round((Date.parse(c.next_earnings+'T12:00:00Z')-Date.parse(today+'T12:00:00Z'))/864e5);
    if(dd>=0&&dd<=14) ev.push({k:'earn',w:dd<=3?2.5:1,d:c.next_earnings,in:dd});}
  return {since,ev};
}
/*<ACCT*/
/* ---- sécurité des comptes ----
   Les mots de passe ne passent que par Supabase (stockés hachés côté serveur, jamais lisibles par le site).
   Ici : refus des mots de passe faibles, freinage des essais répétés sur cet appareil, vérification anti-robot
   (Cloudflare Turnstile) quand elle est configurée. Le freinage côté serveur reste celui de Supabase. */
const PW_COMMON=/^(password|passw0rd|motdepasse|azerty|qwerty|azertyuiop|qwertyuiop|abc123|admin|welcome|bienvenue|soleil|doudou|chouchou|loulou|marseille|parisien|screenx|bourse|trading|iloveyou|jetaime|football|dragon|monkey|letmein|sunshine|princess|starwars|superman|batman|liverpool|chelsea|arsenal|barcelona|juventus)/i;
function pwCheck(pw,email){
  pw=String(pw||'');const low=pw.toLowerCase(),user=String(email||'').split('@')[0].toLowerCase();
  const cls=[/[a-z]/,/[A-Z]/,/[0-9]/,/[^A-Za-z0-9]/].filter(r=>r.test(pw)).length;
  if(pw.length<10) return 'Mot de passe trop court : 10 caractères minimum.';
  if(pw.length>128) return 'Mot de passe trop long : 128 caractères maximum.';
  if(/^(.)\1+$/.test(pw)||/^(0123|1234|2345|3456|4567|5678|6789|abcd|qwer|azer)/i.test(low)&&new Set(low).size<7) return 'Mot de passe trop prévisible (suite ou caractère répété).';
  const base=low.replace(/[^a-z]/g,'');
  if(PW_COMMON.test(base)&&base.replace(PW_COMMON,'').length<4) return 'Mot de passe trop courant (un mot connu suivi de chiffres ou de symboles) : choisissez-en un autre.';
  if(user.length>=4&&low.includes(user)) return 'Le mot de passe ne doit pas contenir votre adresse e-mail.';
  if(pw.length<16&&cls<3) return 'Mélangez au moins trois types de caractères (minuscules, majuscules, chiffres, symboles) ou choisissez une phrase de 16 caractères ou plus.';
  return '';
}
function pwScore(pw){ // 0 faible · 1 correct · 2 solide · 3 très solide
  pw=String(pw||'');if(!pw||pwCheck(pw,''))return 0;
  const cls=[/[a-z]/,/[A-Z]/,/[0-9]/,/[^A-Za-z0-9]/].filter(r=>r.test(pw)).length,u=new Set(pw).size;
  return pw.length>=20&&u>=10?3:pw.length>=14&&cls>=3&&u>=8?2:1;
}
const LOCK_K='screenx_lock';
function lockGet(){try{const o=JSON.parse(store.get(LOCK_K)||'null');return o&&typeof o==='object'?o:{n:0,until:0};}catch(e){return {n:0,until:0};}}
function lockWait(){const w=Math.ceil((lockGet().until-Date.now())/1000);return w>0?w:0;}
function lockFail(){ // 5 essais libres, puis 30 s, 1 min, 2 min… jusqu'à 15 min d'attente
  const o=lockGet();o.n=(o.n||0)+1;if(o.n>=5)o.until=Date.now()+Math.min(900,30*2**(o.n-5))*1000;store.set(LOCK_K,JSON.stringify(o));
}
function lockReset(){store.remove(LOCK_K);}
const fmtWait=s=>s>=60?Math.ceil(s/60)+' min':s+' s';
const CAP={tok:'',id:null,loading:null};
const capOn=()=>!!(SUPA&&SUPA.captcha);
function capMount(){ // vérification anti-robot (Cloudflare Turnstile) dans le formulaire affiché
  const el=$('#aCap');if(!el||!capOn())return;CAP.tok='';
  if(!CAP.loading)CAP.loading=new Promise((ok,ko)=>{const sc=document.createElement('script');
    sc.src='https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit';sc.async=true;sc.onload=ok;sc.onerror=()=>{CAP.loading=null;ko(new Error('vérification anti-robot injoignable'));};document.head.appendChild(sc);});
  CAP.loading.then(()=>{if(!document.body.contains(el))return;
    CAP.id=window.turnstile.render(el,{sitekey:SUPA.captcha,language:'fr',theme:document.documentElement.dataset.theme==='dark'?'dark':'light',
      callback:t=>{CAP.tok=t;},'expired-callback':()=>{CAP.tok='';},'error-callback':()=>{CAP.tok='';}});}).catch(e=>{ACCT.err='Vérification anti-robot indisponible : '+e.message;});
}
function capBody(o){ // jeton anti-robot joint aux demandes d'inscription, de connexion et de lien
  if(!capOn())return o;
  if(!CAP.tok) throw new Error('Cochez la vérification anti-robot avant de continuer.');
  const t=CAP.tok;CAP.tok='';try{window.turnstile&&CAP.id!=null&&window.turnstile.reset(CAP.id);}catch(e){}
  return {...o,gotrue_meta_security:{captcha_token:t}};
}
const ACCT={s:null,mode:'in',msg:'',err:'',busy:false,recovery:false,sync:'',pushT:0};
const SBK='screenx_session',WNK='screenx_visits';
// Page affichée dans un cadre d'un autre site : les comptes sont coupés (pas de saisie de mot de passe piégeable)
const FRAMED=(()=>{try{return window.top!==window.self;}catch(e){return true;}})();
const acctOn=()=>!FRAMED&&!!(SUPA&&SUPA.url&&SUPA.key);
function acctLoad(){try{const s=JSON.parse(store.get(SBK)||'null');if(s&&s.access_token&&s.refresh_token)ACCT.s=s;}catch(e){}}
function acctSave(s){ACCT.s=s;if(s)store.set(SBK,JSON.stringify(s));else store.remove(SBK);}
function acctSet(j,user){acctSave({access_token:j.access_token,refresh_token:j.refresh_token,expires_at:j.expires_at||Math.floor(Date.now()/1000)+(j.expires_in||3600),
  user:j.user?{id:j.user.id,email:j.user.email}:(user||(ACCT.s&&ACCT.s.user)||null)});}
const acctRedirect=()=>location.origin+location.pathname;
// La session enregistrée n'est plus celle de cet onglet (déconnexion ou autre compte dans un autre onglet) : l'onglet la suit
const acctStored=()=>{try{const o=JSON.parse(store.get(SBK)||'null');return o&&o.user&&o.user.id||'';}catch(e){return '';}};
const acctMoved=()=>acctStored()!==(ACCT.s&&ACCT.s.user&&ACCT.s.user.id||'');
function acctFollow(){clearTimeout(ACCT.pushT);clearTimeout(ACCT.retryT);ACCT.s=null;setTimeout(()=>location.reload(),0);}
addEventListener('storage',e=>{if((e.key===SBK||e.key===null)&&acctOn()&&!ACCT.ask&&acctMoved())acctFollow();});
// auth : vrai (session de cet appareil), faux (aucune), ou un jeton précis (lien reçu par e-mail, pas encore accepté)
async function sbFetch(path,opt={},auth=true,again=false){
  if(!acctOn()) throw new Error('Les comptes ne sont pas encore activés.');
  const h={apikey:SUPA.key,'Content-Type':'application/json',...(opt.headers||{})};
  if(auth===true){await sbFresh();if(!ACCT.s) throw new Error('Session expirée : reconnectez-vous.');h.Authorization='Bearer '+ACCT.s.access_token;}
  else if(auth) h.Authorization='Bearer '+auth;
  const fail=(j,s)=>Object.assign(new Error(sbErr(j,s)),{status:s,why:j?[j.error_code,j.code,j.error,j.msg,j.message,j.error_description].filter(Boolean).join(' '):''});
  let r,t;try{r=await fetch(SUPA.url+path,{...opt,headers:h,...(AbortSignal.timeout?{signal:AbortSignal.timeout(20000)}:{})});t=await r.text();}catch(e){throw fail(null,0);}
  let j=null;try{j=t?JSON.parse(t):null;}catch(e){}
  if(!r.ok){
    if(auth===true&&r.status===401&&!again){await sbFresh(h.Authorization.slice(7));return sbFetch(path,opt,true,true);} // jeton refusé : un seul renouvellement, puis un seul nouvel essai
    throw fail(j,r.status);}
  return j;
}
// Refus réel du jeton de renouvellement (à distinguer d'une panne, d'une limite de débit ou d'une page d'erreur)
const sbDead=e=>[400,401,403].includes(e.status)&&/refresh.?token|session|invalid_grant|jwt|validation_failed|user.{0,8}(not.?found|banned)/i.test(e.why||'');
let _sbRf=null;
// Renouvelle le jeton une minute avant son expiration, ou tout de suite si « bad » (jeton que le service vient de refuser)
async function sbFresh(bad){
  const ok=()=>!ACCT.s||(bad?ACCT.s.access_token!==bad:ACCT.s.expires_at-60>Date.now()/1000);
  const adopt=()=>{ // jeton déjà renouvelé par un autre onglet
    try{const o=JSON.parse(store.get(SBK)||'null'),s=ACCT.s;
      if(o&&s&&o.refresh_token&&o.refresh_token!==s.refresh_token&&o.user&&s.user&&o.user.id===s.user.id&&o.expires_at>s.expires_at){ACCT.s=o;return true;}}catch(e){}return false;};
  if(ok()) return;
  if(!_sbRf) _sbRf=(async()=>{
    const go=async()=>{if(ACCT.s&&acctMoved()){acctFollow();return;}adopt();if(ok())return;const s=ACCT.s;
      try{const j=await sbFetch('/auth/v1/token?grant_type=refresh_token',{method:'POST',body:JSON.stringify({refresh_token:s.refresh_token})},false);if(ACCT.s===s)acctSet(j);}
      catch(e){if(ACCT.s!==s||adopt())return;
        if(sbDead(e)){if(ACCT.dirty&&s.user)store.set('wl_unsaved',s.user.id);acctSave(null);acctUI();return;}
        if(bad||s.expires_at<=Date.now()/1000+5) throw e;}}; // panne : la session est gardée ; le jeton actuel sert encore s'il est valable
    return navigator.locks?navigator.locks.request('screenx_refresh',go):go();})().finally(()=>{_sbRf=null;});
  await _sbRf;
}
function wnMem(){try{const m=JSON.parse(store.get(WNK)||'null');return m&&typeof m==='object'?m:{};}catch(e){return {};}}
function wnMemSet(m){try{store.set(WNK,JSON.stringify(m));}catch(e){}}
const wlLogGet=()=>{try{const x=JSON.parse(store.get('wl_log')||'null');return {u:x&&typeof x.u==='string'?x.u:'',m:wlLogNorm(x&&x.m)};}catch(e){return {u:'',m:{}};}};
const wlLogSet=x=>store.set('wl_log',JSON.stringify(x));
function wlLogAdd(ids,add){const L=wlLogGet(),now=Date.now();ids.forEach(id=>{const v=L.m[id]||[0,0];v[add?0:1]=Math.max(now,v[0]+1,v[1]+1);L.m[id]=v;});wlLogSet({u:L.u,m:wlLogMerge(L.m,{})});}
// Connexion à un autre compte que celui suivi par cet appareil : ses anciens retraits n'effacent rien dans ce compte, et la liste affichée est reprise
function wlOwn(uid,login){const L=wlLogGet();if(L.u===uid)return;
  if(login){const now=Date.now();L.m={};WL.forEach((e,id)=>{L.m[id]=[now,0];});}
  wlLogSet({u:uid,m:L.u&&!login?{}:L.m});}
// Lecture du compte ; une colonne facultative pas encore créée est ignorée (supabase/portfolio.sql, lang.sql, alertes.sql)
const ACOL=[['portfolio','noPf'],['lang','noLang'],['alerts','noAl'],['saved','noSv']];
async function acctRead(uid){
  for(;;){
    const c=['watchlist','visits','updated_at',...ACOL.filter(x=>!ACCT[x[1]]).map(x=>x[0])].join(',');
    try{const rows=await sbFetch(`/rest/v1/profiles?select=${c}&user_id=eq.${encodeURIComponent(uid)}`);return rows&&rows[0]||null;}
    catch(e){const x=ACOL.find(y=>!ACCT[y[1]]&&new RegExp('\\b'+y[0]+'\\b').test(e.message));if(!x)throw e;ACCT[x[1]]=true;}
  }
}
// Fusionne le compte lu avec cet appareil ; rend le contenu à écrire et ce qui a changé ici. Aucune attente : rien ne peut s'intercaler.
function acctMerge(r){
  const v=r&&r.visits&&typeof r.visits==='object'?r.visits:{},{wl:rlog,...rv}=v,L=wlLogGet(),log=wlLogMerge(L.m,rlog);
  const w0=canon([...WL.values()]),remote=r&&Array.isArray(r.watchlist)?wlParse(JSON.stringify(r.watchlist)):[];
  const merged=wlMerge(wlMerge([...WL.values()],wlParse(store.get('watchlist')),log),remote,log);
  WL.clear();merged.forEach(e=>WL.set(e.id,e));wlLogSet({u:L.u,m:log});saveWL(true);
  wnMemSet(wnPick(wnMem(),rv));
  const ch={wl:canon(merged)!==w0},body={watchlist:merged,visits:{...wnMem(),wl:log}};
  if(!ACCT.noPf){const p0=canon(PF.data);PF.data=pfMerge(pfMerge(PF.data,pfNorm(store.get(pfKey()))),pfNorm(r&&r.portfolio||null));
    ch.pf=canon(PF.data)!==p0;store.set(pfKey(),JSON.stringify(PF.data));body.portfolio=PF.data;}
  if(!ACCT.noSv){const s0=canon(SV.data);SV.data=svMerge(svMerge(SV.data,svNorm(store.get(svKey()))),svNorm(r&&r.saved));ch.sv=canon(SV.data)!==s0;store.set(svKey(),JSON.stringify(SV.data));body.saved=SV.data;}
  if(featOn('alerts')&&!ACCT.noAl){const ra=alNorm(r&&r.alerts);if(ra.u>alCfg().u){AL.cfg=ra;store.set('alerts',JSON.stringify(ra));ch.al=true;}body.alerts=alCfg();}
  if(I18N_ON&&!ACCT.noLang){ // langue du compte, sauf si elle vient d'être choisie ici (« lang_new » jusqu'à l'enregistrement)
    const rl=r&&(r.lang==='fr'||r.lang==='en')?r.lang:null,mine=store.get('lang_new')||null;body.lang=mine||rl||LANG;
    if(rl&&!mine&&rl!==store.get('lang')){store.set('lang',rl);}ch.lang=body.lang!==LANG;}
  return {body,ch};
}
// Lire, fusionner, puis écrire seulement si le compte n'a pas bougé depuis la lecture ; sinon recommencer.
async function acctOnce(){
  if(acctMoved()){acctFollow();return {};}
  const uid=ACCT.s.user.id,here=()=>!!(ACCT.s&&ACCT.s.user&&ACCT.s.user.id===uid),all={};
  wlOwn(uid);
  for(let i=0;;i++){
    if(i===8) throw Object.assign(new Error('Un autre appareil modifie le compte : nouvel essai dans une minute.'),{status:409});
    if(i) await new Promise(k=>setTimeout(k,60*i+Math.random()*250));
    const r=await acctRead(uid);if(!here())return all;
    const {body,ch}=acctMerge(r);Object.keys(ch).forEach(k=>{all[k]=all[k]||ch[k];});
    if(r&&Object.keys(body).every(k=>canon(body[k])===canon(r[k]===undefined?null:r[k]))){langDone(body.lang);return all;}
    const at=new Date(Math.max(Date.now(),(r&&Date.parse(r.updated_at)||0)+1)).toISOString(),ret={Prefer:'return=representation'};
    const w=r?await sbFetch(`/rest/v1/profiles?select=updated_at&user_id=eq.${encodeURIComponent(uid)}&updated_at=eq.${encodeURIComponent(r.updated_at)}`,{method:'PATCH',headers:ret,body:JSON.stringify({...body,updated_at:at})})
      :await sbFetch('/rest/v1/profiles?select=updated_at',{method:'POST',headers:{Prefer:'resolution=ignore-duplicates,return=representation'},body:JSON.stringify({user_id:uid,...body,updated_at:at})});
    if(w&&w.length){langDone(body.lang);return all;}
    if(!here())return all;
  }
}
const langDone=l=>{if(l&&store.get('lang_new')===l)store.remove('lang_new');};
// Une seule synchronisation à la fois ; une demande arrivée entre-temps en relance une à la fin.
let _sy=null,_syMore=false;
function acctSync(boot){
  if(!ACCT.s||!ACCT.s.user||!acctOn()) return Promise.resolve();
  if(_sy){_syMore=true;return _sy;}
  clearTimeout(ACCT.pushT);clearTimeout(ACCT.retryT);ACCT.dirty=true;ACCT.sync='…';acctUI();
  _sy=(async()=>{
    const ch={};
    do{_syMore=false;Object.entries(await acctOnce()).forEach(([k,v])=>{ch[k]=ch[k]||v;});}while(_syMore&&ACCT.s);
    if(!ACCT.s)return;
    ACCT.dirty=false;ACCT.syncAt=Date.now();ACCT.sync=new Date().toLocaleTimeString(LOC,{hour:'2-digit',minute:'2-digit'});if(ACCT.syncErr){ACCT.syncErr=false;ACCT.err='';}acctUI();
    if(boot&&ch.lang){location.reload();return;}
    acctShow(ch,boot);
  })().catch(e=>{ACCT.sync='';ACCT.err=e.message;ACCT.syncErr=true;acctUI();
    if(ACCT.s&&(!e.status||e.status>=409)) ACCT.retryT=setTimeout(()=>acctSync().catch(()=>{}),60000);throw e;}).finally(()=>{_sy=null;});
  return _sy;
}
// Affiche ce qui a changé, sans effacer une saisie en cours
function acctShow(ch,force){
  const busy=[...document.querySelectorAll('#tab-pf input')].some(i=>i.type!=='radio'&&i.type!=='file'&&i.value!==i.defaultValue);
  AL.ids=null;
  if(ch.wl||force)syncWL();
  if(ch.pf||force){PF.hist=null;PF.look=null;}
  if(ch.sv||force)svShow();
  if(st.tab==='al'&&(ch.wl||ch.pf||ch.al||ch.sv||force))renderAl();
  if(st.tab==='wn'&&(ch.wl||force))renderWN();
  if(st.tab==='pf'&&(ch.pf||force)&&!busy)renderPF();
}
function acctQueue(){ // enregistrement différé dans le compte après une modification
  if(!ACCT.s||!acctOn()) return;
  ACCT.dirty=true;clearTimeout(ACCT.pushT);ACCT.pushT=setTimeout(()=>acctSync().catch(()=>{}),900);
}
// Liste laissée sur l'appareil par un autre compte : reprise seulement sur accord. Réglages d'alertes et visites ne passent jamais d'un compte à l'autre.
function wlHand(uid){
  const L=wlLogGet(),old=L.u;
  if(old&&old!==uid){
    if(store.get('wl_unsaved')===old)store.set('screenx_wl_'+old,JSON.stringify({w:[...WL.values()],m:L.m})); // pas encore enregistrée dans son compte : gardée pour lui
    if(WL.size&&!confirm("La liste et les notes de cet appareil viennent d'un autre compte. Les ajouter à celui-ci ?")){WL.clear();store.set('watchlist','[]');}
    wnMemSet({});store.remove('alerts');AL.cfg=null;AL.ids=null;
  }
  wlOwn(uid,true);store.remove('wl_unsaved');
  try{const k=JSON.parse(store.get('screenx_wl_'+uid)||'null');if(k){const M=wlLogGet(),log=wlLogMerge(M.m,k.m),w=wlMerge([...WL.values()],wlParse(JSON.stringify(k.w)),log);
    WL.clear();w.forEach(e=>WL.set(e.id,e));wlLogSet({u:uid,m:log});saveWL(true);store.remove('screenx_wl_'+uid);}}catch(e){}
}
async function acctIn(){wlHand(ACCT.s.user.id);svHand();pfLoadLocal();svLoad();pushGuard();await acctSync(true);} // après une connexion
addEventListener('online',()=>acctSync().catch(()=>{}));
document.addEventListener('visibilitychange',()=>{if(!document.hidden&&ACCT.s&&(ACCT.dirty||Date.now()-(ACCT.syncAt||0)>3e5))acctSync().catch(()=>{});});
// Lien reçu par e-mail : rien n'est enregistré ni envoyé avant l'accord de la personne
async function acctLink(){
  const a=ACCT.ask;if(!a)return;ACCT.err='';
  try{const u=await sbFetch('/auth/v1/user',{},a.h.access_token);if(ACCT.ask!==a)return;a.user={id:u.id,email:u.email};}
  catch(e){ACCT.err=e.status===401||e.status===403?'Ce lien a expiré ou a déjà servi : demandez-en un nouveau.':e.message;if(e.status===401||e.status===403)ACCT.ask=null;}
  acctOpen();
}
async function acctLinkOk(){
  const a=ACCT.ask;if(!a||!a.user)return;ACCT.ask=null;
  acctSave({access_token:a.h.access_token,refresh_token:a.h.refresh_token,expires_at:a.h.expires_at,user:a.user});
  if(a.h.type==='recovery')ACCT.recovery=true;else ACCT.msg=a.h.type==='signup'?'Adresse confirmée : vous êtes connecté.':'Vous êtes connecté.';
  acctUI();acctRender();await acctIn().catch(()=>{});
}
async function acctBoot(){
  acctLoad();pfLoadLocal();svLoad();
  const h=authHash(location.hash);
  if(h) history.replaceState(null,'',location.pathname+location.search); // avant la lecture de l'état de la vue dans l'adresse
  if(!acctOn()){acctUI();return;}
  acctUI();
  if(h&&h.error){ACCT.err=h.error;acctOpen();}
  else if(h){ACCT.ask={h};await acctLink();return;}
  if(ACCT.s&&ACCT.s.user){pushGuard();await acctSync(true).catch(()=>{});}
}
const acctEmail=()=>ACCT.s&&ACCT.s.user&&ACCT.s.user.email||'';
function acctUI(){
  const b=$('#acctBtn');if(b){const e=acctEmail();
    b.innerHTML=e?`<span class="av">${esc(e[0].toUpperCase())}</span><b>Mon compte</b>`:`<span>${ico('user',15)}</span><b>Se connecter</b>`;
    b.title=e?'Connecté : '+dv(e):'Se connecter ou créer un compte';b.setAttribute('aria-label',e?'Mon compte':'Se connecter ou créer un compte');}
  if($('#acctDlg').classList.contains('open')) acctRender();
}
function acctOpen(){ACCT_OPENER=document.activeElement;$('#acctDlg').classList.add('open');acctRender();const i=$('#acctDlg input')||$('#acctDlg button');if(i)i.focus();}
function acctClose(){$('#acctDlg').classList.remove('open');if(ACCT.ask){ACCT.ask=null;acctSync(true).catch(()=>{});}ACCT.msg='';ACCT.err='';if(ACCT.mode==='chpw')ACCT.mode='in';
  const o=ACCT_OPENER&&ACCT_OPENER.isConnected&&ACCT_OPENER!==document.body?ACCT_OPENER:$('#acctBtn');ACCT_OPENER=null;if(o&&o.focus)o.focus();}
let ACCT_OPENER=null;
function acctRender(){
  const D_=$('#acctDlg'),e=acctEmail(),note=(ACCT.err?`<div class="aerr">${esc(ACCT.err)}</div>`:'')+(ACCT.msg?`<div class="aok">${esc(ACCT.msg)}</div>`:'');
  const priv=`<p class="apriv">Votre adresse e-mail, votre liste et vos notes, votre portefeuille, vos filtres et vues, vos réglages d'alertes, la date de vos dernières visites et vos abonnements aux notifications sont enregistrés (service Supabase). Les mots de passe ne sont jamais visibles par le site.</p>`;
  const pw=(id,ac,ph,mt)=>`<input type="password" id="${id}" autocomplete="${ac}" minlength="${ac==='new-password'?10:1}" maxlength="128" required placeholder="${ph}"${mt?' data-meter="1"':''}>${mt?'<div class="pwm" aria-live="polite"><i></i><span></span></div>':''}`;
  const cap=capOn()?'<div id="aCap" class="acap"></div>':'';
  const wait=lockWait(),lockMsg=wait?`<div class="aerr">Trop d'essais sur cet appareil : réessayez dans ${fmtWait(wait)}.</div>`:'';
  let body;
  if(!acctOn()) body=`<h3>Comptes ScreenX</h3><p>Les comptes ne sont pas encore activés sur ce site. En attendant, votre liste est enregistrée sur cet appareil et la page « Quoi de neuf » fonctionne déjà.</p>
    <button class="abtn" data-acct="wn">Voir « Quoi de neuf »</button>`;
  else if(ACCT.ask) body=ACCT.ask.user?`<h3>${ACCT.ask.h.type==='recovery'?'Mot de passe oublié':'Connexion par lien'}</h3>${note}<p>Ce lien connecte cet appareil au compte <b class="notr">${esc(ACCT.ask.user.email)}</b>.</p>
    <p class="mut">Si vous continuez, la liste et les notes de cet appareil seront ajoutées à ce compte. Refusez si cette adresse n'est pas la vôtre.</p><div class="arow"><button class="abtn" data-acct="linkok">Continuer</button><button class="abtn sec" data-acct="linkno">Refuser</button></div>`
    :`<h3>Connexion par lien</h3>${note}<div class="arow"><button class="abtn" data-acct="linkre">Réessayer</button><button class="abtn sec" data-acct="linkno">Refuser</button></div>`;
  else if((ACCT.recovery||ACCT.mode==='chpw')&&e) body=`<h3>${ACCT.recovery?'Choisissez un nouveau mot de passe':'Changer mon mot de passe'}</h3>${note}<form data-aform="newpw"><label>Pour ${esc(e)}</label>${ACCT.recovery?'':pw('aPwOld','current-password','Mot de passe actuel')}${pw('aPw','new-password','Nouveau mot de passe (10 caractères minimum)',1)}${pw('aPw2','new-password','Confirmez le nouveau mot de passe')}${ACCT.recovery?'':cap}<button class="abtn"${ACCT.busy?' disabled':''}>Enregistrer</button></form>${ACCT.recovery?'':'<a class="alink" data-amode="in">← Retour</a>'}`;
  else if(e) body=`<h3>Mon compte</h3>${note}<p>Connecté avec <b class="notr">${esc(e)}</b>.<br><span class="mut">Liste : ${WL.size} action${WL.size>1?'s':''} suivie${WL.size>1?'s':''}${ACCT.sync&&ACCT.sync!=='…'?` · synchronisée à ${esc(ACCT.sync)}`:ACCT.sync==='…'?' · synchronisation…':''}</span></p>
    <div class="arow"><button class="abtn" data-acct="pf">Mon portefeuille</button><button class="abtn sec" data-acct="wn">Quoi de neuf</button><button class="abtn sec" data-acct="out">Se déconnecter</button></div>
    <a class="alink" data-amode="chpw">Changer mon mot de passe</a> · <a class="alink" data-acct="outall">Se déconnecter de tous les appareils</a> · <a class="alink" data-acct="data">Télécharger mes données</a>
    <details class="adel"><summary>Supprimer mon compte</summary><p>Le compte, l'adresse e-mail, la liste, les notes, le portefeuille, les filtres, les alertes et les abonnements aux notifications enregistrés en ligne sont effacés définitivement.</p><label class="awipe"><input type="checkbox" id="aWipe"> Effacer aussi la liste, les notes et les alertes de cet appareil</label><button class="abtn danger" data-acct="del">Supprimer définitivement</button></details>${priv}`;
  else if(ACCT.mode==='forgot') body=`<h3>Mot de passe oublié</h3>${note}<form data-aform="forgot"><input type="email" id="aEm" autocomplete="email" required maxlength="254" placeholder="Adresse e-mail">${cap}<button class="abtn">Recevoir un lien</button></form><a class="alink" data-amode="in">← Retour à la connexion</a>`;
  else body=`<div class="atabs"><button data-amode="in" class="${ACCT.mode==='in'?'on':''}">Se connecter</button><button data-amode="up" class="${ACCT.mode==='up'?'on':''}">Créer un compte</button></div>${note}
    ${ACCT.mode==='in'?lockMsg:''}<form data-aform="${ACCT.mode}"><input type="email" id="aEm" autocomplete="email" required maxlength="254" placeholder="Adresse e-mail">${pw('aPw',ACCT.mode==='up'?'new-password':'current-password',ACCT.mode==='up'?'Mot de passe (10 caractères minimum)':'Mot de passe',ACCT.mode==='up')}
    ${ACCT.mode==='up'?'<p class="mut" style="font-size:11.5px;margin:0">Astuce : une phrase de plusieurs mots est plus sûre et plus facile à retenir qu\'un mot compliqué.</p>':''}${cap}
    <button class="abtn"${ACCT.busy||(ACCT.mode==='in'&&wait)?' disabled':''}>${ACCT.mode==='up'?'Créer mon compte':'Se connecter'}</button></form>
    ${ACCT.mode==='in'?'<a class="alink" data-amode="forgot">Mot de passe oublié ?</a>':''}
    <p class="mut" style="font-size:12px;margin:10px 0 0">Avec un compte, votre liste et votre page « Quoi de neuf » vous suivent sur tous vos appareils. Votre liste actuelle (${WL.size} action${WL.size>1?'s':''}) sera reprise.</p><a class="alink" data-acct="data">Télécharger les données de cet appareil</a>${priv}`;
  D_.innerHTML=`<div class="abox"><button class="zclose" data-acct="close" aria-label="Fermer la fenêtre du compte">✕</button>${body}</div>`;
  capMount();
  D_.querySelectorAll('[data-meter]').forEach(i=>i.oninput=()=>{const sc=pwScore(i.value),m=i.nextElementSibling;if(!m)return;
    m.dataset.s=i.value?sc:'';m.querySelector('span').textContent=!i.value?'':sc===0?(pwCheck(i.value,($('#aEm')||{}).value||acctEmail())||'Trop faible'):['','Correct','Solide','Très solide'][sc];});
  if(lockWait()){clearTimeout(ACCT.lockT);ACCT.lockT=setTimeout(()=>{if($('#acctDlg').classList.contains('open'))acctRender();},Math.min(lockWait(),60)*1000);}
}
async function acctSubmit(kind,f){
  const em=String((f.querySelector('#aEm')||{}).value||'').trim(),pw=(f.querySelector('#aPw')||{}).value;
  if(ACCT.busy) return;
  ACCT.busy=true;ACCT.err='';ACCT.msg='';
  try{
    if(kind==='in'){
      const w=lockWait();if(w) throw new Error(`Trop d'essais sur cet appareil : réessayez dans ${fmtWait(w)}.`);
      let j;try{j=await sbFetch('/auth/v1/token?grant_type=password',{method:'POST',body:JSON.stringify(capBody({email:em,password:pw}))},false);}
      catch(x){if(/incorrect/.test(x.message)){lockFail();await new Promise(r=>setTimeout(r,800));}throw x;}
      lockReset();acctSet(j);ACCT.msg='Vous êtes connecté.';acctRender();await acctIn();}
    else if(kind==='up'){const bad=pwCheck(pw,em);if(bad) throw new Error(bad);
      const j=await sbFetch('/auth/v1/signup?redirect_to='+encodeURIComponent(acctRedirect()),{method:'POST',body:JSON.stringify(capBody({email:em,password:pw}))},false);
      if(j&&j.access_token){acctSet(j);ACCT.msg='Compte créé : vous êtes connecté.';await acctIn();}
      else{ACCT.mode='in';ACCT.msg=`Compte créé. Ouvrez le lien envoyé à ${dv(em)} pour confirmer votre adresse, puis connectez-vous.`;}}
    else if(kind==='forgot'){const last=+store.get('screenx_recover')||0;
      if(Date.now()-last<60000) throw new Error('Un lien vient déjà d\'être demandé : patientez une minute avant d\'en redemander un.');
      await sbFetch('/auth/v1/recover?redirect_to='+encodeURIComponent(acctRedirect()),{method:'POST',body:JSON.stringify(capBody({email:em}))},false);store.set('screenx_recover',Date.now());
      ACCT.mode='in';ACCT.msg=`Si un compte existe pour ${dv(em)}, un lien pour choisir un nouveau mot de passe vient d'être envoyé.`;}
    else if(kind==='newpw'){const pw2=(f.querySelector('#aPw2')||{}).value;
      if(pw2!==undefined&&pw!==pw2) throw new Error('Les deux mots de passe ne sont pas identiques.');
      const bad=pwCheck(pw,acctEmail());if(bad) throw new Error(bad);
      const old=f.querySelector('#aPwOld');
      if(old){ // changement depuis « Mon compte » : le mot de passe actuel est vérifié d'abord (une session volée ne suffit pas)
        const w=lockWait();if(w) throw new Error(`Trop d'essais sur cet appareil : réessayez dans ${fmtWait(w)}.`);
        if(old.value===pw) throw new Error('Le nouveau mot de passe doit être différent de l\'ancien.');
        let j;try{j=await sbFetch('/auth/v1/token?grant_type=password',{method:'POST',body:JSON.stringify(capBody({email:acctEmail(),password:old.value}))},false);}
        catch(x){if(/incorrect/.test(x.message)){lockFail();throw new Error('Mot de passe actuel incorrect.');}throw x;}
        lockReset();acctSet(j);}
      await sbFetch('/auth/v1/user',{method:'PUT',body:JSON.stringify({password:pw})});
      try{await sbFetch('/auth/v1/logout?scope=others',{method:'POST'});}catch(e){} // les autres appareils devront se reconnecter
      ACCT.recovery=false;ACCT.mode='in';ACCT.msg='Mot de passe modifié. Les autres appareils ont été déconnectés.';}
  }catch(x){ACCT.err=x.message;}
  ACCT.busy=false;acctUI();acctRender();
}
/*DATAX>*/
// Export complet (JSON) : ce que contient cet appareil et, connecté, la ligne du compte telle qu'elle est enregistrée. Ni mot de passe, ni jeton de session,
// ni clé d'accès, ni données d'un autre compte passé par ce navigateur.
const DATAX=['lang','theme','level','ccy','idx','weights','csvfmt','pg','compare','sim','fxp','hv','ov','pft','pf_ix','sidecol','al_seen'];
function dataDevice(){const g={};DATAX.forEach(k=>{const v=store.get(k);if(v!==null&&v!==undefined)g[k]=v;});
  return {liste:[...WL.values()],portefeuille:PF.data,filtres_vues_seuils:SV.data,alertes:alCfg(),visites:wnMem(),reglages:g};}
async function dataAll(){
  const o={site:'ScreenX',format:1,date:new Date().toISOString(),appareil:dataDevice()};if(!ACCT.s)return o;
  if(ACCT.dirty)await acctSync();
  const id=ACCT.s.user.id,u=await sbFetch('/auth/v1/user'),p=await sbFetch(`/rest/v1/profiles?select=*&user_id=eq.${encodeURIComponent(id)}`);
  let n=[];try{n=await sbFetch('/rest/v1/push_subs?select=endpoint,created_at&user_id=eq.'+encodeURIComponent(id))||[];}catch(e){if(e.status!==404)throw e;} // notifications jamais installées : aucune table
  if(!ACCT.s||ACCT.s.user.id!==id||!u||u.id!==id) throw new Error('Session expirée : reconnectez-vous.');
  o.compte={id,email:u.email,cree_le:u.created_at||null,confirme_le:u.email_confirmed_at||null,derniere_connexion:u.last_sign_in_at||null,profil:p&&p[0]||null,abonnements_notifications:n};
  return o;
}
async function dataExport(){const o=await dataAll();
  const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(o,null,1)],{type:'application/json'}));a.download=`screenx_mes_donnees_${o.date.slice(0,10)}.json`;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),60000);}
// Après la suppression du compte : ses traces techniques partent toujours ; la liste, les notes et les alertes seulement si la personne l'a coché
function dataWipe(uid,all){
  ['wl_unsaved','push_uid','screenx_recover','screenx_wl_'+uid,'screenx_pf_'+uid,'screenx_sv_'+uid].forEach(k=>store.remove(k));
  if(!all)return;
  ['watchlist','wl_log','alerts','al_seen','screenx_pf_','screenx_sv_',WNK].forEach(k=>store.remove(k));WL.clear();AL.cfg=null;AL.ids=null;
}
/*<DATAX*/
async function acctAction(a){ // a : action demandée
  if(a==='close'||a==='linkno') return acctClose();
  if(a==='linkok') return acctLinkOk();
  if(a==='linkre') return acctLink();
  if(a==='wn'){acctClose();st.nav='wn';return switchTab('wn');}
  if(a==='data'){ACCT.err='';ACCT.msg='';try{await dataExport();ACCT.msg='Vos données ont été téléchargées.';}catch(e){ACCT.err=e.message;}return acctRender();}
  if(a==='pf'){acctClose();st.nav='pf';return switchTab('pf');}
  if(a==='outall'){if(!confirm('Se déconnecter sur tous les appareils, y compris celui-ci ?'))return;try{await sbFetch('/auth/v1/logout?scope=global',{method:'POST'});}catch(e){}a='out';}
  if(a==='out'){const uid=pushUid();let kept=false;if(ACCT.dirty)try{await acctSync();}catch(e){kept=true;}clearTimeout(ACCT.pushT);clearTimeout(ACCT.retryT);await pushOff().catch(()=>{});AL.push=null;try{await sbFetch('/auth/v1/logout',{method:'POST'});}catch(e){}if(kept)store.set('wl_unsaved',uid);else{store.remove(pfKey());store.remove(svKey());store.remove('wl_unsaved');}acctSave(null);ACCT.dirty=false;ACCT.err='';pfLoadLocal();svLoad();if(st.tab==='pf')renderPF();ACCT.sync='';ACCT.msg='Vous êtes déconnecté. Votre liste reste sur cet appareil.';acctUI();return acctRender();}
  if(a==='del'){if(!confirm('Supprimer définitivement votre compte ScreenX ? Cette action ne peut pas être annulée.'))return;
    const uid=pushUid(),all=!!($('#aWipe')||{}).checked;
    try{await sbFetch('/rest/v1/rpc/delete_my_account',{method:'POST',body:'{}'});await pushOff().catch(()=>{});AL.push=null;clearTimeout(ACCT.pushT);store.remove(pfKey());store.remove(svKey());acctSave(null);ACCT.dirty=false;dataWipe(uid,all);pfLoadLocal();svLoad();if(all)refreshAll();if(st.tab==='pf')renderPF();ACCT.msg='Compte supprimé.';}catch(e){ACCT.err=e.message;}acctUI();acctRender();}
}
/* ---- page « Quoi de neuf » ---- */
function wnCount(){
  const list=wlShown();if(!list.length) return 0;
  const m=wnMem(),base=(m.cur&&m.cur.gen!==DATA.generated?m.cur:m.base)||{},today=(DATA.generated||'').slice(0,10);
  return list.reduce((n,c)=>n+wnEvents(c,(base.items||{})[c.id],today).ev.length,0);
}
function wnEvHTML(e){
  const c=e.c,tk=`<a data-open="${esc(c.id)}" class="wntk">${esc(c.ticker)}</a> <span class="mut">${esc(c.name)}</span>`;
  if(e.k==='move') return `<span class="wnic ${e.v>=0?'up':'dn'}">${e.v>=0?'▲':'▼'}</span><div>${tk}<br><b class="${e.v>=0?'pos':'neg'}">${plain(pct(e.v,1,true))}</b> sur la ${e.t==='jour'?'dernière séance':'semaine'}</div>`;
  return `<span class="wnic">${ico('cal',15)}</span><div>${tk}<br>Résultats ${e.in===0?"aujourd'hui":e.in===1?'demain':`dans ${e.in} jours`} (${dfr(e.d)})</div>`;
}
function renderWN(){
  const T=$('#tab-wn'),list=wlShown(),today=(DATA.generated||'').slice(0,10),e=acctEmail();
  const mem=wnRoll(wnMem(),DATA.generated,list);wnMemSet(mem);acctQueue();
  const base=(mem.base&&mem.base.items)||{},bgen=mem.base&&mem.base.gen;
  const who=e?`Connecté avec <b class="notr">${esc(e)}</b> : votre liste et vos visites sont synchronisées sur vos appareils.`
    :acctOn()?`Votre liste est enregistrée sur cet appareil. <a class="alink" data-acct-open="1">Se connecter</a> pour la retrouver partout.`
    :'Votre liste est enregistrée sur cet appareil.';
  const head=`<div class="wnhead"><div><h2>Quoi de neuf pour vous</h2><div class="mut">${who}</div></div><div class="mut wnd">Données du ${esc(dateFR(DATA.generated))}${bgen?` · comparées à votre visite précédente (données du ${esc(dateFR(bgen))})`:''}</div></div>`;
  if(!list.length){T.innerHTML=head+`<div class="card wnempty"><p><b>Vous ne suivez encore aucune action.</b></p><p>Ajoutez-en avec l'étoile ☆ dans les listes ou sur une fiche : vous verrez ici leurs variations de cours, les prochains résultats et les articles qui les concernent.</p><button class="abtn" data-nav-go="${esc(st.idx)}/list:all">Parcourir les actions</button></div>`;return;}
  const rows=list.map(c=>({c,...wnEvents(c,base[c.id],today)}));
  const evs=rows.flatMap(r=>r.ev.map(x=>({...x,c:r.c}))).sort((a,b)=>b.w-a.w);
  const mv=r=>Math.abs(nul(r.since)?(nul(r.c.chg_1d)?0:r.c.chg_1d):r.since);
  rows.sort((a,b)=>mv(b)-mv(a));
  const tb=`<div class="card wntab"><table class="biztab"><thead><tr><th class="l">Action</th><th>Cours</th><th>Séance</th><th>Semaine</th><th title="Depuis les données vues lors de votre visite précédente">Depuis votre visite</th><th>Tendance ${qi('trend')}</th><th>Résultats ${qi('next_earnings')}</th></tr></thead><tbody>${
    rows.map(({c,since})=>`<tr><td class="l"><a data-open="${esc(c.id)}" class="wntk">${esc(c.ticker)}</a> <span class="mut">${esc(c.name)}</span></td><td class="num">${pxFmt(liveVal(c,'last_px'),c)}</td><td class="num">${pctC(liveVal(c,'chg_1d'))}</td><td class="num">${pctC(c.perf_1w)}</td><td class="num">${bgen?pctC(since):'<span class="mut">première visite</span>'}</td><td>${trendTxt(c.trend)}</td><td class="num">${c.next_earnings?dfr(c.next_earnings):D}</td></tr>`).join('')}</tbody></table></div>`;
  const al=evs.length?`<div class="wnev">${evs.slice(0,12).map(x=>`<div class="wnevi">${wnEvHTML(x)}</div>`).join('')}</div>`:`<p class="mut">Rien de marquant : pas de forte variation, pas de résultats dans les 14 prochains jours.</p>`;
  T.innerHTML=head+`<div class="gtitle">À signaler</div>${al}${notedAll().length?`<div class="gtitle">Vos notes</div>${noteCards(notedAll())}`:''}<div class="gtitle">Vos actions</div>${tb}<div class="gtitle">Articles pour vous</div><div id="wnArts" class="nfeed"></div>`;
  wnArts(list);
  if(DATA.split){const need=list.filter(c=>!c._full).slice(0,40);if(need.length)Promise.all(need.map(c=>ensureDetail(c).catch(()=>null))).then(()=>{if(st.tab==='wn')wnArts(list);});}
}
function wnArts(list){
  const el=$('#wnArts');if(!el) return;
  const seen=new Set(),arts=[],key=it=>it.u||it.t;
  list.forEach(c=>companyNews(c).forEach(it=>{if(seen.has(key(it)))return;seen.add(key(it));arts.push(it);}));
  arts.sort((a,b)=>(b.ts||0)-(a.ts||0));
  const ids=new Set(list.map(c=>c.id)),secs=new Set(list.map(c=>c.sector));
  const near=NEWS.filter(it=>!seen.has(key(it))&&(it.k||[]).some(id=>BYID[id]&&!ids.has(id)&&secs.has(BYID[id].sector))).slice(0,8);
  el.innerHTML=(arts.length?arts.slice(0,30).map(it=>newsItem(it,{desc:true})).join(''):`<p class="mut">Pas d'article récent sur vos actions.</p>`)
    +(near.length?`<div class="gtitle" style="margin-top:14px">Dans les mêmes secteurs</div>${near.map(it=>newsItem(it,{desc:true})).join('')}`:'');
}

