/* ============ méthodologie ============ */
function qualityHTML(){
  const Q=DATA.quality; if(!Q) return '';
  const pc=v=>v==null?D:`<span style="color:${v<50?'var(--crit-ink)':v<80?'var(--warn-ink)':'inherit'}">${v.toFixed(v===100?0:1)} %</span>`;
  const li=(o,f)=>{const e=Object.entries(o||{});return e.length?`<ul style="margin:4px 0 0;padding-left:16px">${e.map(([k,v])=>`<li><b>${esc(f(k))}</b> : ${v.n} <span class="mut">${esc((v.ex||[]).slice(0,5).join(', '))}${v.n>5?'…':''}</span></li>`).join('')}</ul>`:'<div class="mut">aucune</div>';};
  const lab=k=>{const r=(Q.fill||[]).find(x=>x.k===k);return r?r.label:(G[k]&&G[k].n)||k;};
  const fr=Object.entries(Q.freshness||{}).map(([k,v])=>`<div>${esc(DATA.indices[k]||k)} : séance du <b>${dfr(v.last_date)}</b> (attendue : ${dfr(v.expected)})${v.alert?' <span class="tag cyc">retard</span>':''} · ${v.n_late} titre(s) en retard · ${v.n_missing} sans cours</div>`).join('');
  return `<div class="tcat">Qualité des données (génération du ${esc(String(Q.generated||'').replace(' ',' à '))})</div>
  <div class="dgrid" style="margin-bottom:4px">
    <div class="card"><h4>Taux de remplissage</h4><div style="overflow-x:auto"><table style="font-size:12px"><thead><tr><th class="l" style="text-align:left">Champ</th>${IXK.map(k=>`<th>${esc(IDXLAB[k])}</th>`).join('')}</tr></thead><tbody>
      ${(Q.fill||[]).filter(r=>!/^(score|rank|s_|signal|tech_raw)/.test(r.k||'')&&!/^Note\b/.test(r.label||'')).map(r=>`<tr><td style="text-align:left">${esc(r.label)}</td>${IXK.map(k=>`<td style="text-align:right">${pc(r[k])}</td>`).join('')}</tr>`).join('')}
    </tbody></table></div></div>
    <div class="card"><h4>Contrôles du run</h4><div class="summary" style="margin:0">
      <b>Fraîcheur des cours</b>${fr||'<div class="mut">n.d.</div>'}<br>
      <b>Valeurs aberrantes mises à n.d.</b> (fonds propres négatifs, ratios absurdes, multiples négatifs, dates de résultats passées)${li(Q.fixed,lab)}<br>
      <b>Incohérences restantes</b> (doivent être à zéro)${li(Q.violations,lab)}<br>
      <b>Sociétés sans données fraîches</b> (profil Yahoo indisponible) : ${Q.failed&&Q.failed.length?`<span class="notr">${esc(Q.failed.join(', '))}</span>`:'aucune'}<br>
      <b>Sociétés sans historique de cours</b> (introductions et scissions récentes…) : ${Q.no_price&&Q.no_price.length?`<span class="notr">${esc(Q.no_price.join(', '))}</span>`:'aucune'}<br>
      <b>Titres sans la dernière séance attendue</b> : ${Q.n_stale?`${Q.n_stale} (${esc(Q.stale.slice(0,12).join(', '))})`:'aucun'}
    </div></div></div>`;
}
function sourcesHTML(){ // sources.py : dernier succès de chaque source, délai toléré
  const L=DATA.sources||[],R=DATA.refused;if(!L.length&&!R)return '';
  const late=L.filter(s=>s.late).length;
  return `<div class="tcat">Suivi des sources</div>${R?`<div class="fresh-banner" role="status">Collecte complète du ${esc(dateFR(R.at))} refusée, données précédentes conservées.</div>`:''}
  <div class="card tscroll" tabindex="0" role="region" aria-label="Suivi des sources"><table class="biztab srct"><thead><tr><th class="l">Source</th><th>Dernier succès</th><th>Obtenus</th><th>Délai toléré</th><th>État</th></tr></thead><tbody>${
    L.map(s=>`<tr><td class="l">${s.f?`<span class="mut">Flux RSS :</span> <span class="notr">${esc(s.l)}</span>`:esc(s.l)}</td><td>${s.ok?dfrY(s.ok.slice(0,10)):'<span class="mut">pas encore relevé</span>'}</td><td class="num">${nul(s.n)?'':`${fr(s.n,0)} ${esc(s.u)}`}</td><td>${s.max} ${plur(s.max,'jour')}</td><td>${s.late?'<span class="tag cyc">retard</span>':s.ok?'à jour':''}</td></tr>`).join('')}</tbody></table></div>`;
}
function renderMethod(){
  const w=DATA.weights;
  const groups=[["Valorisation",["pe","fpe","peg","ps","pb","ev_ebitda","ev_sales","ev_fcf","fcf_yield","earn_yield","upside"]],
    ["Croissance",["rev_growth","rev_cagr3","eps_growth","ni_cagr3","eps_fwd_growth","rule40"]],
    ["Rentabilité & qualité",["roic","roe","roa","gross_margin","op_margin","ebitda_margin","net_margin","fcf_margin","fcf_conv","op_margin_trend","rd_intensity","capex_intensity","sbc_pct","accruals"]],
    ["Bilan & risque de crédit",["net_debt_ebitda","debt_eq","interest_cov","current_ratio","quick_ratio","piotroski","altman_z","goodwill_assets"]],
    ["Rendement actionnaire",["div_yield",...(featOn('divnet')?["div_net","div_fr"]:[]),"payout","buyback_yield","shareholder_yield","shares_cagr3"]],
    ["Analyse technique — tendance",["trend","dist_sma20","dist_sma50","dist_sma200","sma_cross","adx","ichimoku","breakout55","range_pos","dist_res3m","dist_sup3m"]],
    ["Analyse technique — momentum & oscillateurs",["rsi","macd","stoch","willr","mfi"]],
    ["Analyse technique — volatilité & volumes",["pct_b","bb_squeeze","atr_pct","vol_regime","obv_trend","vol_ratio"]],
    ["Performance & risque",["mom_12_1","rs_6m","from_high","beta","corr","volatility","sharpe","sortino","max_dd"]],
    ["Portefeuille",["pf_val","pf_pl","pf_real","pf_avg","pf_eff","pf_top5","pf_wperf","pf_yield","pf_yoc"]],
    ...(featOn('insiders')||featOn('funds')?[["Dirigeants et grands fonds",["ins_buy","insb","insb_n","insb_d","nf"]]]:[]),
    ...(featOn('etf')?[["ETF et simulateur",["etf_fee","etf_aum","etf_rep","etf_dis","etf_pea","etf_perf","etf_td","ov_rate","ov_expo","sim_irr"]]]:[])];
  let h=`<div class="dgrid" style="margin-bottom:4px">
    <div class="card"><h4>Comment lire les indicateurs</h4><div class="summary" style="margin:0">
      Le site n'attribue <b>aucune note ni recommandation</b> : il affiche les métriques telles qu'elles se calculent à partir des comptes publiés et des cours. Chaque métrique a un bouton <b>« ? »</b> qui explique ce qu'elle mesure, comment elle se calcule et comment la lire.<br><br>
      <b>« Mieux que X % du secteur »</b> : position de la société parmi les sociétés du même secteur dans son univers (S&amp;P 500, STOXX 600 ou France), dans le sens favorable de la métrique (un PER plus bas, une marge plus haute…). « méd. » donne la médiane du secteur.<br><br>
      <b>Valeurs écartées</b> (affichées « n.d. ») : P/B, ROE et dette/fonds propres quand les fonds propres sont négatifs ou nuls ; P/B &gt; 100, |ROE| &gt; 200 % et dette/fonds propres &gt; 50 (fonds propres quasi nuls) ; PER &gt; 500, PER prévisionnel &gt; 500 ou &lt; 2, VE/EBITDA &gt; 300, PEG &gt; 20 ou croissance attendue &lt; 1 %, |ROIC| &gt; 200 %, croissance du BPA &gt; 1 000 % (bénéfice ou capital presque nul) ; dette nette/EBITDA des sociétés financières ; marges hors de −100 % à +100 % ; tout multiple négatif (PER, VE/EBITDA, VE/CA…).<br><br>
      <b>Cycliques</b> (énergie, matières premières, chimie de base, mémoire et stockage, automobile, transport maritime, aérien, construction…) : le PER est calculé sur un bénéfice normalisé (marge nette moyenne des derniers exercices × CA actuel). Le drapeau « Cyclique — bénéfices possiblement au pic » signale une marge actuelle supérieure à 1,5 fois sa moyenne.<br><br>
      <b>Valorisation vs historique</b> : PER et VE/EBITDA actuels comparés à leur moyenne aux clôtures des derniers exercices publiés (4 au plus chez Yahoo, 3 au minimum).<br><br>
      <b>MOAT, structure de marché, exposition à l'IA</b> : appréciations qualitatives rédigées, en quatre états pour le MOAT (large, étroit, pas de MOAT, non évalué). La base d'analyse ne couvre qu'une partie des sociétés.</div></div>
    <div class="card"><h4>Sources, devises &amp; limites</h4><div class="summary" style="margin:0">
      <b>Composition :</b> S&amp;P 500 (Wikipedia), STOXX Europe 600 (liste arrêtée au 19 décembre 2026, relue à la main), France (liste officielle de l'administration fiscale).<br>
      <b>Données :</b> Yahoo Finance via yfinance, derrière le module <code>data_provider</code> qui permet de brancher une autre source (profils, KPI, consensus, états financiers annuels, cours corrigés des divisions d'actions, pas des dividendes).<br>
      <b>Devises :</b> montants convertis en USD au taux du jour (bouton €/$ pour l'affichage) ; ratios recalculés pour neutraliser les écarts entre devise de cotation et devise des comptes (ex. cotation en pence, comptes en dollars).<br>
      <b>Thèmes qualitatifs :</b> MOAT, structures de marché, exposition à l'IA et mégatendances sont des appréciations analytiques rédigées (fichier <code>knowledge.py</code>, modifiable), pas des données de marché.<br>
      <b>Limites :</b> données gratuites parfois incomplètes ou en retard ; outil d'aide à l'analyse, pas un conseil en investissement.</div></div></div>`;
  h+=qualityHTML()+sourcesHTML();
  h+=`<div class="tcat">Les 5 sources de MOAT</div><div class="glo">${Object.values(MOATSRC).map(([a,b])=>`<div class="card"><h4>${a}</h4><p>${b}</p></div>`).join('')}</div>`;
  h+=`<div class="tcat">Exposition à l'IA</div><div class="glo">${[["Gagnant","Profite directement de la vague IA : ventes de puces, cloud, énergie des data centers, logiciels qui monétisent l'IA."],["Résilient","Activité ancrée dans le monde physique, réglementée ou fondée sur la marque : l'IA ne remplace pas le produit."],["Débattu","L'IA peut à la fois soutenir et fragiliser le modèle ; le marché n'a pas tranché."],["Menacé","Modèle potentiellement remplacé ou déflaté par l'IA (services facturés au temps passé, centres d'appels, publicité, intérim, édition)."],["Modéré","Évaluation automatique par défaut : l'IA modifie les processus internes sans porter ni menacer le modèle."]].map(([a,b])=>`<div class="card"><h4>${a}</h4><p>${b}</p></div>`).join('')}</div>`;
  for(const [t,keys] of groups){
    h+=`<div class="tcat">${t}</div><div class="glo">${keys.filter(k=>G[k]).map(k=>{const g=G[k];return `<div class="card"><h4>${g.n}</h4><p>${g.d}</p>${g.f?`<span class="f">${g.f}</span>`:''}${g.r?`<p><b>Lecture :</b> ${g.r}</p>`:''}</div>`}).join('')}</div>`;
  }
  h+=`<div class="tcat">KPI sectoriels (recalculés à chaque bilan trimestriel ; sur les comptes annuels pour les sociétés à publication semestrielle)</div><div class="glo">${Object.values(SKG).map(g=>`<div class="card"><h4>${esc(g.name)}</h4>${g.kpis.map(id=>{const k=SKD[id]||{};return `<p><b>${esc(k.n)}</b> : ${esc(k.d)} <span class="f">${esc(k.f)}</span><br><span class="mut">${esc(k.r)}</span></p>`}).join('')}</div>`).join('')}</div>`;
  h+=`<div class="tcat">Sources et calculs</div><div class="glo"><div class="card"><h4>Cours et comptes</h4><p>Comptes trimestriels : 4 derniers trimestres publiés, recalculés à chaque nouveau bilan. Sociétés semestrielles : dernier exercice complet. « Pairs » : médiane des sociétés du même modèle dans l'indice.</p></div><div class="card"><h4>Résultats et réaction du cours</h4><p>J est la première séance qui réagit : le jour même si l'annonce précède l'ouverture, la séance suivante si elle suit la clôture. Variations cumulées depuis la dernière clôture avant l'annonce. Sans heure certaine, la réaction n'est pas calculée.</p></div><div class="card"><h4>Sources des dates</h4><p>États-Unis : dépôts à la SEC. Europe : pages officielles des sociétés. Prochaines dates : Yahoo Finance. Le consensus et la surprise ne sont pas affichés : aucune source gratuite autorisée ne les fournit.</p></div><div class="card"><h4>Dividendes</h4><p>Années civiles complètes, corrigées des divisions d'actions. Aucune croissance n'est calculée à travers une année sans dividende. Le prochain montant peut être différent du dernier versement.</p></div><div class="card"><h4>Rachats et dilution</h4><p>« Rachète ses actions » : baisse de plus de 1 % par an ; « Dilue » : hausse de plus de 1 % par an.</p></div><div class="card"><h4>Dirigeants et grands fonds</h4><p>Formulaires 4 et déclarations 13F déposés à la SEC, pour les sociétés du S&amp;P 500. Deux trimestres sont comparés après correction des divisions d'actions ; une variation de moins de 1 % est dite stable.</p></div><div class="card"><h4>Devises</h4><p>Montants convertis au cours du jour : l'évolution reflète l'activité, pas le change. Seules les performances en dollars et en euros peuvent être converties.</p></div><div class="card"><h4>Actualités</h4><p>Titres, extraits et liens repris des flux RSS publics des éditeurs. Type d'article et sociétés citées : reconnus automatiquement.</p></div><div class="card"><h4>France : plus de 1 Md€</h4><p>Sociétés dont le siège est en France et dont la capitalisation dépasse un milliard d'euros, selon la liste publiée chaque année en décembre par l'administration fiscale (BOFiP). Une société passée sous le seuil en cours d'année y reste jusqu'à la liste suivante.</p></div>${featOn('pea')?`<div class="card"><h4>PEA : actions</h4><p>Badge indicatif : siège légal dans l'Union européenne, en Islande, en Norvège ou au Liechtenstein, d'après les registres officiels. Les foncières exonérées d'impôt sont exclues. Sans badge, la société n'est pas éligible, ou son siège ou son statut fiscal reste à confirmer. Seul votre courtier peut confirmer.</p></div>`:''}<div class="card"><h4>Dividende net</h4><p>Estimation pour un résident fiscal français, sur un compte-titres : retenue du pays de la société, puis prélèvement forfaitaire français. Taux relevés à la main dans les documents officiels. Un taux introuvable n'est pas affiché. Votre situation peut être différente.</p></div><div class="card"><h4>Concurrents directs</h4><p>Les cinq sociétés du screener de taille la plus proche dans la même industrie. S'il y en a moins de trois, le choix est élargi au secteur et la fiche l'indique. Ce choix est automatique : il ne tient pas compte des produits.</p></div><div class="card"><h4>ETF</h4><p>Frais, encours et réplication : documents des émetteurs, relevés à la main avec leur date. Compositions des fonds américains : dépôts à la SEC, publiés deux à cinq mois après leur date. Certains fonds européens sont estimés d'après un fonds américain qui suit le même indice ; la fiche l'indique.</p></div><div class="card"><h4>Simulateur « Et si j'avais investi »</h4><p>Calcul mensuel, aux cours de clôture de fin de mois, avec les dividendes bruts, vos frais et les taux de change de chaque mois. Impôts, inflation et frais de garde ne sont pas comptés. Seuls les titres encore cotés sont proposés, ce qui embellit le passé.</p></div><div class="card"><h4>Notes et alertes</h4><p>Les alertes sont calculées après chaque mise à jour du site, pas en direct. Résultats publiés et achats de dirigeants : dépôts à la SEC, pour le S&amp;P 500. Variation du jour et moyenne 200 jours : cours de clôture. Un achat de dirigeant est signalé à partir de 10 000 dollars par jour et par société.</p></div><div class="card"><h4>Vos données</h4><p>Sans compte, tout reste sur cet appareil. Avec un compte, votre liste, vos notes, votre portefeuille et vos réglages sont enregistrés chez Supabase, et seul votre compte peut les lire depuis le site. Une notification est chiffrée jusqu'à votre appareil. « Supprimer mon compte » efface tout ce que Supabase a gardé.</p></div></div>`;
  $('#method').innerHTML=h;
}

/* ============ export ============ */
/*CSV>*/
// U2 : CSV lisible par Excel. fr : « ; » et virgule décimale ; intl : « , » et point. Aucune cellule ne doit devenir une date
// ou une formule : texte toujours entre guillemets, préfixe ' devant = + - @ tabulation (injection de formule).
function csvCell(v,fmt){
  if(v===null||v===undefined||(typeof v==='number'&&!Number.isFinite(v))) return '';
  if(typeof v==='boolean') return v?'oui':'non';
  if(typeof v==='number'){ const t=String(Math.round(v*1e6)/1e6); return fmt==='fr'?t.replace('.',','):t; }
  let t=String(v); if(/^[=+\-@\t\r]/.test(t)) t="'"+t;
  return '"'+t.replace(/"/g,'""')+'"';
}
function csvText(rows,cols,fmt){ // cols : [entête, (c)=>valeur]
  const sep=fmt==='fr'?';':',';
  return '\ufeff'+cols.map(([h])=>csvCell(h,fmt)).join(sep)+'\r\n'+rows.map(c=>cols.map(([,f])=>csvCell(f(c),fmt)).join(sep)).join('\r\n')+'\r\n';
}
/*<CSV*/
const CSV_COLS=()=>{const cur=st.ccy==='EUR'?'M€':'M$',P=v=>nul(v)?null:v*100,M=v=>nul(v)?null:v*fxv()/1e6,k=(key,h,f)=>[h,c=>f?f(c[key]):c[key]];
  return [k('id','Symbole'),k('ticker','Ticker'),k('name','Société'),['Indice',c=>ixNames(c)],k('country','Pays'),k('sector','Secteur'),k('industry','Industrie'),
  k('trend','Tendance (moyennes mobiles)'),
  k('mcap',`Capitalisation (${cur})`,M),k('pe','PER (x)'),k('fpe','PER prévisionnel (x)'),k('peg','PEG'),k('ps','Prix / ventes (x)'),k('ev_ebitda','VE / EBITDA (x)'),k('ev_fcf','VE / FCF (x)'),
  k('fcf_yield','Rendement FCF (%)',P),k('rev_growth','Croissance CA 1 an (%)',P),k('rev_cagr3','Croissance CA 3 ans par an (%)',P),k('eps_growth','Croissance BPA (%)',P),
  k('roic','ROIC (%)',P),k('roe','ROE (%)',P),k('gross_margin','Marge brute (%)',P),k('op_margin','Marge opérationnelle (%)',P),k('net_margin','Marge nette (%)',P),k('fcf_margin','Marge FCF (%)',P),
  ['Dette nette / EBITDA (x)',c=>c.net_cash>0&&c.net_debt_ebitda===-1?c._nde??null:c.net_debt_ebitda],k('interest_cov','Couverture des intérêts (x)'),k('piotroski','Piotroski (0-9)'),k('altman_z','Altman Z'),
  k('div_yield','Rendement du dividende (%)',P),...(featOn('divnet')?[k('div_net','Après retenue étrangère (%)',P),k('div_fr','Après impôt français (%)',P)]:[]),k('payout','Taux de distribution (%)',P),k('shareholder_yield','Rendement actionnaire (%)',P),k('shares_cagr3','Évolution du nombre d\'actions par an (%)',P),
  k('beta','Bêta'),k('volatility','Volatilité (%)',P),k('upside','Potentiel analystes (%)',P),k('rsi','RSI 14'),k('dist_sma200','Écart à la MM200 (%)',P),
  k('perf_1m','Performance 1 mois (%)',P),k('perf_ytd','Performance depuis le 1er janvier (%)',P),k('perf_1y','Performance 1 an (%)',P),
  ['MOAT',c=>c.moat?c.moat.w:''],['Structure de marché',c=>c.mstruct?c.mstruct.t:''],['Exposition IA',c=>c.ai?c.ai.e:''],['Thèmes',c=>(c.themes||[]).map(t=>own(TBYID,t)?TBYID[t].name:t).join(' | ')]];};
function exportCSV(list,label,more){
  const fmt=pick(store.get('csvfmt'),['fr','intl'],'fr');
  const txt=csvText(list||window._rows||U(),CSV_COLS().concat(more||[]),fmt);
  const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([txt],{type:'text/csv;charset=utf-8'}));a.download=`screenx_${label||'liste'}_${DATA.generated.slice(0,10)}.csv`;a.click();
}

/* ============ navigation ============ */
const TABS=['al','etf','etfx','sim','funds','cal','divs','home','news','list','themes','map','sectors','method','compare','wn','pf'];
const TTITLE={al:'Alertes',etf:'ETF',etfx:"Chevauchement d'ETF",sim:"Et si j'avais investi",funds:'Grands fonds',cal:'Calendrier des résultats',divs:'Dividendes à venir',pf:'Mon portefeuille',wn:'Quoi de neuf',compare:'Comparateur',home:'Accueil',news:'Actualités',themes:'Thèmes',map:'Carte du marché',sectors:'Secteurs',method:'Méthodologie & glossaire'};
const OWNT=['al','etf','etfx','sim','funds','cal','divs','home','news','wn','pf']; // pages qui écrivent leur titre : la barre du haut ne le répète pas
function switchTab(t,keepNav){
  st.tab=t; if(!keepNav) st.nav=t==='list'?(st.preset?'preset:'+st.preset:st.theme?'theme:'+st.theme:'list:all'):t;
  TABS.forEach(k=>$('#tab-'+k).hidden=k!==t);
  if(t!=='list'){st.watch=false;if(document.activeElement!==$('#gq'))$('#gq').value='';}
  const ixt=GLOBAL_NAV.includes(t)||st.watch?'':ixT();
  $('#ptitle').textContent=ixt+(t==='list'?listTitle():TTITLE[t]||'');
  $('#ptitle').classList.toggle('dup',OWNT.includes(t));
  markSide();
  document.body.classList.remove('sideopen'); window.scrollTo(0,0);
  if(t==='home') renderHome(); if(t==='news') renderNews(); if(t==='wn') renderWN(); if(t==='pf') renderPF(); if(t==='cal') renderCal(); if(t==='divs') renderDivs(); if(t==='funds') renderFunds(); if(t==='etf') renderEtf(); if(t==='etfx') renderOv(); if(t==='sim') renderSim(); if(t==='al') renderAl();
  if(t==='map') renderMap(); if(t==='themes') renderThemes(); if(t==='sectors') renderSectors(); if(t==='compare') renderCompare();
  cmpTray(); writeHash();
}
function fillSelects(){
  const sel=(id,vals,first)=>{const cur=$(id).value;$(id).innerHTML=`<option value="">${first}</option>`+vals.map(v=>`<option>${esc(v)}</option>`).join('');$(id).value=vals.includes(cur)?cur:'';};
  sel('#fSector',[...new Set(U().map(c=>c.sector))].filter(Boolean).sort(),'Secteur');
  sel('#fCountry',[...new Set(U().map(c=>c.country))].filter(Boolean).sort(),'Pays');
  st.sector=$('#fSector').value; st.country=$('#fCountry').value; $('#fPea').hidden=!featOn('pea'); if(!featOn('pea'))st.pea='';
  $('#fTheme').innerHTML='<option value="">Thème</option>'+THEMES.map(t=>`<option value="${t.id}">${esc(t.cat)} · ${esc(t.name)} (${U().filter(c=>c.id in t.members).length})</option>`).join('');
  $('#fTheme').value=st.theme;
  document.querySelectorAll('.fidx').forEach(s=>{s.innerHTML=`<option value="ALL">${s.id==='fIdx'?'Marché':'Tous les marchés'}</option>${IXK.map(k=>`<option value="${k}">${esc(DATA.indices[k])}</option>`).join('')}`;s.value=st.idx;});
  chipsDraw();
}
