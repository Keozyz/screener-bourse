const DATA = /*__DATA__*/null;
if(window.__FRAMED) throw new Error('ScreenX : affichage dans un cadre refusé'); // S3 : rien n'est affiché
const DATA_VERSION = /*__DATA_VERSION__*/4; // doit égaler build_check.DATA_VERSION (contrôle bloquant du build)
/*STORE>*/
// Stockage local sûr : navigation privée, cookies bloqués ou quota plein ne doivent jamais casser la page (repli en mémoire).
const store=(()=>{const mem=Object.create(null);let ok=false;
  try{const k='__screener_test';window.localStorage.setItem(k,'1');window.localStorage.removeItem(k);ok=true;}catch(e){}
  return {get(k){if(ok){try{return window.localStorage.getItem(k);}catch(e){}}return k in mem?mem[k]:null;},
    set(k,v){v=String(v);mem[k]=v;if(ok){try{window.localStorage.setItem(k,v);return true;}catch(e){}}return false;},
    remove(k){delete mem[k];if(ok){try{window.localStorage.removeItem(k);}catch(e){}}}};})();
const pick=(v,allowed,def)=>allowed.includes(v)?v:def; // valeur lue validée
/*FORGET>*/
// S2 : « Oublier cet appareil » : efface la clé d'accès mémorisée (toutes versions du sel) et celle de la session, puis recharge
function forgetDevice(){
  try{for(let i=localStorage.length-1;i>=0;i--){const k=localStorage.key(i);if(k&&/^screener_key/.test(k))localStorage.removeItem(k);}}catch(e){}
  try{sessionStorage.removeItem('screener_k');}catch(e){}
  try{delete window.__screener_k;}catch(e){window.__screener_k=undefined;}
  location.reload();
}
/*<FORGET*/
/*<STORE*/
/*I18N>*/
// Langues de l'interface (lot 1.2). Le français est la langue source : chaque clé de I18N.en est le texte français affiché,
// éventuellement avec des repères {0}, {1}… à la place des nombres et des dates (formatés dans la langue active).
// Tant que FEATURES.i18n est faux, le site reste en français (aperçu : localStorage feat_i18n = 1).
const FEATURES={i18n:true,tabbar:true,level:true,newsf:true,chart2:true,fxperf:true,peers:true,results:true,cal:true,dilution:true,divs:true,pr8k:false,divnet:true,pea:true,insiders:true,funds:true,etf:true,etfx:true,sim:true,notes:true,alerts:true,push:true};
const featOn=k=>FEATURES[k]||store.get('feat_'+k)==='1'; // drapeau, ou essai local d'une partie inachevée
/*LEVEL>*/
// Lot 2.4 : mode Débutant / Avancé. Nouveau visiteur : Débutant. Visiteur qui a déjà des réglages : Avancé (rien ne change pour lui).
const LEVEL_SEEN=['hv','idx','ccy','watchlist','weights','theme','sidecol','compare','csvfmt','pft','lang'];
function levelOf(get){const v=get('level');if(v==='beg'||v==='adv')return v;return LEVEL_SEEN.some(k=>get(k)!=null)?'adv':'beg';}
/*<LEVEL*/
const LEVEL=(()=>{if(!featOn('level'))return 'adv';const l=levelOf(k=>store.get(k));store.set('level',l);return l;})(), BEG=LEVEL==='beg';
const I18N={fr:{},en:/*__I18N_EN__*/{}};
const I18N_ON=FEATURES.i18n||(typeof store!=='undefined'&&store.get('feat_i18n')==='1');
const LANG=(()=>{if(!I18N_ON)return 'fr';const s=typeof store!=='undefined'?store.get('lang'):null;if(s==='fr'||s==='en')return s;
  return /^fr\b/i.test((typeof navigator!=='undefined'&&navigator.language)||'fr')?'fr':'en';})();
const LOC=LANG==='en'?'en-GB':'fr-FR';
if(LANG==='en'&&typeof DATA!=='undefined'&&DATA.indices&&DATA.indices.FR1B)DATA.indices.FR1B='France: over €1bn';
const I18N_MISS=new Set();
let I18N_KEEP=null;
// nombres (avec signe, séparateurs, %, unités monétaires) et dates en français ou en anglais : remplacés par {n} dans la clé
const I18N_MON='janv\\.?|févr\\.?|mars|avr\\.?|mai|juin|juil\\.?|août|sept\\.?|oct\\.?|nov\\.?|déc\\.?|janvier|février|avril|juillet|septembre|octobre|novembre|décembre|Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sept?|Oct|Nov|Dec|January|February|March|April|June|July|August|September|October|November|December';
const I18N_DAY='lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche|Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday';
const I18N_TOK=new RegExp(
  `\u2068[^\u2069]*\u2069|`+ // valeur de données isolée par dv() (ticker, nom de société)
  `(?:(?:${I18N_DAY}),?\\s)?\\d{1,2}(?:er)?\\s(?:${I18N_MON})(?![\\p{L}])(?:\\s\\d{4})?(?:(?:\\sà|\\sat|,)?\\s\\d{1,2}(?:\\sh\\s|:)\\d{2})?`+ // 16 déc. 2026 à 20 h 57
  `|(?:${I18N_MON})(?![\\p{L}])\\s\\d{2,4}`+                                                                    // déc. 2026
  `|\\d{4}-\\d{2}-\\d{2}`+
  `|\\d{1,2}(?:\\sh\\s|:)\\d{2}`+                                                                               // 20 h 57
  `|[+\\-−]?[$€£]?\\d(?:[\\d\\u202f\\u00a0 ]*\\d)?(?:[.,]\\d+)?(?:[\\u202f\\u00a0 ]?(?:%|×|x|pts?|Md|bn|tn|T|M|m|k)(?![\\p{L}]))?(?:[\\u202f\\u00a0 ]?[$€£p](?![\\p{L}]))?`,'gu');
// isole une valeur de données (ticker, nom) dans un libellé : invisible, et remplacée par {n} dans la clé de traduction
const dv=s=>'\u2068'+s+'\u2069';
function i18nKey(s){const v=[];return [s.replace(I18N_TOK,m=>{v.push(m);return '{'+(v.length-1)+'}';}),v];}
// nombre écrit à la française dans un texte fixe -> forme anglaise : « 0,10 % » -> 0.10%, « 100 000 $ » -> $100,000 (déjà anglais : inchangé)
const numEN=t=>{if(!/^[+\-−]?[$€£]?\d/.test(t))return t;
  const m=/^(\d{1,3}(?:[\u202f\u00a0 ]\d{3})+)([\u202f\u00a0 ]?[$€£])?$/.exec(t);if(m)return (m[2]?m[2].trim():'')+m[1].replace(/\s/g,',');
  return t.replace(/^([+\-−]?[$€£]?\d+),(\d{1,2})(?!\d)/,'$1.$2').replace(/(\d)[\u202f\u00a0 ]%$/,'$1%');};
const I18N_FR=/[àâçéèêëîïôûùüÿœ]|\b(?:le|la|les|des|du|une?|et|ou|sur|dans|pour|par|avec|sans|est|sont|aux?|ces?|cette|qui|que)\b/i;
// texte affiché -> traduction (espaces de bord conservés) ; texte inconnu : inchangé (et noté s'il a l'air français)
function tr(s){
  if(LANG==='fr'||s==null) return s; const m=/^(\s*)([\s\S]*?)(\s*)$/.exec(String(s)),core=m[2].replace(/\s+/g,' ');
  if(!core||!/\p{L}/u.test(core)) return s;
  let e=I18N.en[core]; if(e!=null) return m[1]+e+m[3];
  if(!I18N_KEEP){I18N_KEEP=new Set(Object.values(I18N.en)); // déjà traduit, ou donnée (nom, ticker, source) : inchangé
    if(typeof ALL!=='undefined')ALL.forEach(c=>{I18N_KEEP.add(c.name);I18N_KEEP.add(c.ticker);});
    if(typeof NEWS!=='undefined')NEWS.forEach(it=>it.s&&I18N_KEEP.add(it.s));}
  if(I18N_KEEP.has(core)) return s;
  const [k,v0]=i18nKey(core),v=v0.map(numEN); e=k!==core?I18N.en[k]:null;
  if(e!=null) return m[1]+e.replace(/\{(\d+)\}/g,(_,i)=>v[i]!=null?v[i]:'')+m[3];
  if(I18N_FR.test(k.replace(/\{\d+\}/g,' '))&&!I18N_KEEP.has(k)) I18N_MISS.add(k); return s;
}
// texte construit dans le code : tl('Séance du {d}',{d:…})
const tl=(s,o)=>{let r=s;if(LANG!=='fr'){const e=I18N.en[s];if(e!=null)r=e;else if(I18N_FR.test(s))I18N_MISS.add(s);}
  return o?r.replace(/\{(\w+)\}/g,(_,k)=>o[k]!=null?o[k]:''):r;};
const I18N_ATTR=['title','aria-label','placeholder','alt','data-ztitle'];
const I18N_SKIP='script,style,code,.notr,[translate="no"]';
function i18nDom(root){
  if(LANG==='fr'||!root) return;
  if(root.nodeType===3){const p=root.parentElement;if(p&&!p.closest(I18N_SKIP)){const v=tr(root.nodeValue);if(v!==root.nodeValue)root.nodeValue=v;}return;}
  if(root.nodeType!==1||root.closest(I18N_SKIP)) return;
  const w=document.createTreeWalker(root,NodeFilter.SHOW_TEXT|NodeFilter.SHOW_ELEMENT,{acceptNode:n=>n.nodeType===1&&n.matches(I18N_SKIP)?NodeFilter.FILTER_REJECT:NodeFilter.FILTER_ACCEPT});
  const els=[root];let n;while((n=w.nextNode())){if(n.nodeType===3){const v=tr(n.nodeValue);if(v!==n.nodeValue)n.nodeValue=v;}else els.push(n);}
  for(const el of els)for(const a of I18N_ATTR){const o=el.getAttribute(a);if(o){const v=tr(o);if(v!==o)el.setAttribute(a,v);}}
}
let I18N_OBS=null;
function i18nStart(){ // page entière puis tout ce qui s'y ajoute
  if(LANG==='fr') return; document.documentElement.lang='en'; document.title=tr(document.title);
  i18nDom(document.body);
  I18N_OBS=new MutationObserver(ms=>{for(const m of ms){
    if(m.type==='childList')m.addedNodes.forEach(i18nDom);
    else if(m.type==='characterData')i18nDom(m.target);
    else if(m.type==='attributes'){const o=m.target.getAttribute(m.attributeName);if(o&&!m.target.closest(I18N_SKIP)){const v=tr(o);if(v!==o)m.target.setAttribute(m.attributeName,v);}}}});
  I18N_OBS.observe(document.body,{childList:true,subtree:true,characterData:true,attributes:true,attributeFilter:I18N_ATTR});
}
function setLang(l){if(l!=='fr'&&l!=='en')return;store.set('lang',l);if(typeof ACCT!=='undefined'&&ACCT.s)store.set('lang_new',l);location.reload();} // « lang_new » : à envoyer au compte au rechargement
// texte de données dans sa langue d'origine (description Yahoo en anglais, notes MOAT en français, actualités) : jamais
// traduit automatiquement ; un petit libellé le signale quand il n'est pas dans la langue choisie.
const OL={en:'texte original en anglais',fr:'texte original en français'};
const orig=(html,l,short)=>`<span class="notr" lang="${l}">${html}</span>${l!==LANG?(short?` <span class="olang" title="${esc(tl(OL[l]))}">${l.toUpperCase()}</span>`:` <span class="olang">${esc(tl(OL[l]))}</span>`):''}`;
/*<I18N*/
if(LANG!=='fr')['confirm','prompt'].forEach(f=>{const o=window[f].bind(window);window[f]=(m,...a)=>o(tr(m),...a);}); // fenêtres du navigateur, hors de la page
const ALL = DATA.companies;
// Lot 6 : les ETF ont leur propre liste ; ils s'ouvrent comme une fiche (BYID) mais restent hors des listes, notes et secteurs des sociétés (ALL)
const ETFS = featOn('etf')?(DATA.etfs||[]):[], SALL = ETFS.length?ALL.concat(ETFS):ALL;
ETFS.forEach(e=>{const k=(DATA.fx||{})[e.aum_c];e.aumu=e.aum>0&&k>0?e.aum*k:null;e.sector=null;});
const szOf = c => c.mcap||c.aumu||0;
// Dette nette / EBITDA : trésorerie nette d'après net_cash (-1 : affichée « Tréso. nette »), sans objet pour la finance
function ndFix(L){L.forEach(c=>{if(c.etf)return;if(c.sector==='Finance')c.net_debt_ebitda=null;else if(c.net_cash>0){if(c.net_debt_ebitda!==-1)c._nde=c.net_debt_ebitda;c.net_debt_ebitda=-1;}});}
ndFix(ALL);
// Deux catégories d'actions d'une même société (la source donne à chacune la capitalisation totale) : comptée une fois, partagée entre celles présentes
const DUAL={GOOG:'GOOGL',FOX:'FOXA',NWS:'NWSA'};
function capW(L){const n={};L.forEach(c=>{if(c.mcap>0){const k=DUAL[c.id]||c.id;n[k]=(n[k]||0)+1;}});return c=>c.mcap>0?c.mcap/(n[DUAL[c.id]||c.id]||1):0;}
const BYID = Object.assign(Object.create(null), Object.fromEntries(ALL.map(c=>[c.id,c]))); // sans prototype : « __proto__ », « constructor »… venus d'une URL ne trouvent rien
ETFS.forEach(e=>{if(!BYID[e.id])BYID[e.id]=e;});
/* Mode site : le détail d'une fiche (graphique, actualités, description…) est chargé à son ouverture */
const fileId = id => String(id).replace(/[^A-Za-z0-9._-]/g,'_');
const DETAIL_P = {};
function ensureDetail(c){
  if(!DATA.split||c._full) return Promise.resolve(c);
  return DETAIL_P[c.id]||(DETAIL_P[c.id]=window.__fetchJSON('data/charts/'+encodeURIComponent(fileId(c.id))+'.json',DATA.generated)
    .then(d=>{Object.assign(c,d);c._full=true;return c;}));
}
const THEMES = DATA.themes||[];
// textes venus des données : le signe % ne passe jamais seul à la ligne
const pctGlue=(L,ks)=>L.forEach(t=>ks.forEach(k=>{if(typeof t[k]==='string')t[k]=t[k].replace(/(\d) %/g,'$1\u202f%');}));
pctGlue(THEMES,['desc','rule']);
const TBYID = Object.assign(Object.create(null), Object.fromEntries(THEMES.map(t=>[t.id,t])));
const $ = s => document.querySelector(s);
const PILL = ["valuation","growth","profitability","health","dividend","technical"];
const PNAME = {valuation:"Valorisation",growth:"Croissance",profitability:"Rentabilité",health:"Solidité du bilan",dividend:"Rendement actionnaire",technical:"Timing technique"};
const PSHORT = {valuation:"Valo",growth:"Croiss.",profitability:"Renta",health:"Bilan",dividend:"Rdt",technical:"Timing"};
const FPILL = PILL.filter(p=>p!=='technical'); // piliers de la note fondamentale
/*REWEIGHT>*/
/* Pondérations personnalisées : même calcul que scoring.score(), à partir des notes de piliers (0-100) :
   total = Σ (note du pilier, 50 si n.d.) × poids ; note = rang centile du total dans l'indice (arrondi
   au pair le plus proche, comme pandas) ; rang = rang décroissant sur le total brut (ex aequo : rang min). */
const WKEYS = ["valuation","growth","profitability","health","dividend","technical"];
const roundEven = x => Math.abs(x%1)===0.5 ? 2*Math.round(x/2) : Math.round(x);
function reweight(list, w){
  const sum = WKEYS.reduce((t,k)=>t+(w[k]>0?w[k]:0),0); if(!(sum>0)) return null;
  const W = WKEYS.filter(k=>w[k]>0).map(k=>[k,w[k]/sum]), by = {}, out = new Map();
  list.forEach(c=>(c.ix||[c.index]).forEach(k=>(by[k]=by[k]||[]).push(c)));
  for(const [ix,g] of Object.entries(by)){
    const n = g.length, t = g.map(c=>roundEven(W.reduce((s,[k,x])=>{const v=c.index!==ix&&c.s_ix&&c.s_ix[ix]?c.s_ix[ix][WKEYS.indexOf(k)]:c['s_'+k];return s+((v==null||Number.isNaN(v))?50:v)*x;},0)*1000)/1000); // U3 : classement sur score_raw (au millième), comme scoring.py
    const ord = t.map((v,i)=>i).sort((a,b)=>t[a]-t[b]), pr = new Array(n);
    for(let i=0;i<n;){let j=i;while(j+1<n&&t[ord[j+1]]===t[ord[i]])j++;for(let k=i;k<=j;k++)pr[ord[k]]=(i+j)/2+1;i=j+1;}
    g.forEach((c,i)=>{if(c.index!==ix)return;let rk=1,srk=1;for(let j=0;j<n;j++){if(t[j]>t[i]){rk++;if(g[j].sector===c.sector)srk++;}}
      out.set(c.id,{score_raw:t[i],score:roundEven(pr[i]/n*100),rank:rk,sector_rank:srk});});
  }
  return out;
}
/*<REWEIGHT*/
const W0 = Object.fromEntries(WKEYS.map(k=>[k,Math.round(((DATA.weights||{})[k]||0)*100)]));
const WMAX = 50;
const W_DEBOUNCE = 120; // ms après le dernier mouvement d'un curseur
let WCUR = (()=>{try{const s=JSON.parse(store.get('weights')||'null');
  if(s&&WKEYS.every(k=>Number.isFinite(s[k])&&s[k]>=0&&s[k]<=WMAX)&&WKEYS.some(k=>s[k]>0))return s;}catch(e){}return {...W0};})();
const wCustom = () => WKEYS.some(k=>WCUR[k]!==W0[k]);
const baseScore = c => c._w0 ? c._w0.score : c.score; // note aux pondérations par défaut (comparaison avec la note précédente)
function applyWeights(){
  ALL.forEach(c=>{if(!c._w0)c._w0={score:c.score,rank:c.rank,sector_rank:c.sector_rank,score_raw:c.score_raw};});
  const r = wCustom() ? reweight(ALL,WCUR) : null;
  ALL.forEach(c=>Object.assign(c, r&&r.get(c.id) || c._w0));
}
const wPct = k => { const s=WKEYS.reduce((t,x)=>t+WCUR[x],0); return s>0?Math.round(WCUR[k]/s*100):0; };
const weightsLine = () => WKEYS.filter(k=>WCUR[k]>0).map(k=>`${PNAME[k]} <b>${wPct(k)}${PSP}%</b>`).join(' · ');
const TODAY = (()=>{const d=new Date();return d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0');})();
const nextEarn = c => c.next_earnings&&c.next_earnings>=TODAY?c.next_earnings:null; // jamais une date passée
const cycTag = c => c.cyclical&&c.cyc_peak?`<span class="tag cyc" title="Secteur cyclique : marge nette actuelle ${c.margin_avg!=null&&c.net_margin!=null?fr(c.net_margin*100,0)+NBSP+'% contre '+(c.margin_avg*100).toFixed(0)+' % en moyenne sur 4 ans':'nettement au-dessus de sa moyenne'}. La valorisation est notée sur un bénéfice normalisé.">Cyclique — bénéfices possiblement au pic</span>`:(c.cyclical?`<span class="tag nev" title="Secteur cyclique : la valorisation est notée sur un bénéfice normalisé (marge nette moyenne sur plusieurs exercices × CA actuel).">Cyclique</span>`:'');
const IDXSHORT = {SP500:"US",STOXX600:"EU",FR1B:"FR"}, IDXLAB = {SP500:"S&P 500",STOXX600:"STOXX 600",FR1B:"France"}, IXK = ['SP500','STOXX600','FR1B'].filter(k=>(DATA.indices||{})[k]);
/*IX>*/
// Lot 4.3 : une société peut appartenir à plusieurs univers (ix) ; index reste son univers principal
const ixOf = c => c.ix||[c.index], inIx = (c,k) => c.ix?c.ix.includes(k):c.index===k;
const uniOf = (c,sel) => inIx(c,sel)?sel:c.index; // univers des percentiles : celui affiché, sinon le principal
/*<IX*/
const uni = c => uniOf(c,st.idx), ixNames = c => ixOf(c).map(k=>DATA.indices[k]||k).join(' · '), benchName = k => (DATA.bench||{})[k]||DATA.indices[k]||k;
const MOATSRC = {NET:["Effets de réseau","Le service gagne en valeur à chaque nouvel utilisateur : un nouvel entrant part de zéro."],SWI:["Coûts de changement","Changer de fournisseur coûte cher, est risqué ou long : les clients restent et acceptent des hausses de prix."],INT:["Actifs intangibles","Marques, brevets, licences ou autorisations impossibles à copier."],COST:["Avantage de coût","Produit moins cher que tous ses concurrents (échelle, procédé, emplacement)."],SCALE:["Taille efficiente","Marché trop petit pour plus d'un ou deux acteurs rentables : personne n'a intérêt à entrer."]};

