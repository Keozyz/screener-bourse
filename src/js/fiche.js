/* ============ fiche société : onglets ============ */
const DTABS=[['gen','Cours & technique'],['biz','Activités & ventes'],['hist','Historique & croissance'],['res','Résultats'],['exp','Dépenses'],['valo','Valorisation'],['health','Bilan & dividende'],['sk','KPI sectoriels'],['own','Dirigeants & fonds'],['profile','Profil & MOAT'],['news','Actualités']];
const DT={
  biz:c=>bizTab(c),
  hist:c=>histTab(c),
  res:c=>resTab(c),
  own:c=>ownTab(c),
  exp:c=>expTab(c),
  gen:c=>`<div class="dgrid">${BEG?keyCard(c):''}${techTable(c)}${chartCard(c)}${(pc=>`<div class="gen2${pc?'':' solo'}">${pc}<div class="card"><h4>Dernières actualités<span class="r"><a class="lnk" data-dtab="news">Tout voir ›</a></span></h4><div class="nlist">${companyNews(c).slice(0,8).map(it=>newsItem(it,{cat:false,tk:false})).join('')||'<div class="mut">Aucune actualité récente.</div>'}</div></div></div>`)(featOn('peers')?peerCard(c):'')}</div>`,
  valo:c=>`<div class="gtitle">Valorisation</div>${evNote(c)}
    <div class="kcols"><div class="ktiles" role="table">${KH()}${ktile(c,'pe','PER',xx)}${ktile(c,'fpe','PER prévisionnel',xx)}${ktile(c,'peg','PEG',v=>n(v,2))}${ktile(c,'ev_ebitda','VE / EBITDA',xx)}${ktile(c,'ev_fcf','VE / FCF',xx)}${ktile(c,'ps','Prix / ventes',xx)}${ktile(c,'pb','Prix / actif net',xx)}${ktile(c,'fcf_yield','Rendement FCF',v=>pct(v))}${ktile(c,'earn_yield','Rendement bénéficiaire',v=>pct(v))}</div>
    <div class="chartc"><div class="ct"><span>Multiples : <span class="notr">${esc(c.ticker)}</span> et médiane du secteur</span></div>${(()=>{const md=SECMED[uni(c)+'|'+c.sector]||{};return hbarsCmp([['PER','pe'],['PER prév.','fpe'],['VE / EBITDA','ev_ebitda'],['VE / FCF','ev_fcf'],['Prix / ventes','ps'],['Prix / actif net','pb']].map(([l,k])=>[l,c[k],md[k],xx]),{a:c.ticker,b:'Médiane '+c.sector})})()}</div></div>
    <div class="mas"><div class="stk"><div class="chartc"><div class="ct">Objectif de cours des analystes</div>${analystBox(c)}</div>${valHistCard(c)}</div>
    ${vcCard(c)}</div>`,
  health:c=>{const pfin=['Finance','Immobilier'].includes(c.sector),pio=c.piotroski_detail||{};return `<div class="kcols"><div><div class="gtitle">Solidité du bilan</div>
    <div class="ktiles" role="table">${KH()}${ktile(c,'net_debt_ebitda','Dette nette / EBITDA',v=>nul(v)?D:v<0?'Tréso. nette':xx(v))}${ktile(c,'debt_eq','Dette / fonds propres',v=>xx(v,2))}${ktile(c,'interest_cov','Couverture des intérêts',xx)}${ktile(c,'current_ratio','Ratio de liquidité',v=>n(v,2))}${ktile(c,'cash','Trésorerie',money,{nop:true,nomed:true})}${ktile(c,'debt','Dette financière',money,{nop:true,nomed:true})}${ktile(c,'goodwill_assets','Goodwill / actif',v=>pct(v))}${ktile(c,'accruals',"Ratio d'accruals",v=>pct(v))}</div>
    </div><div><div class="gtitle">Dividende &amp; rachats</div>
    <div class="ktiles" role="table">${KH()}${ktile(c,'div_yield','Rendement du dividende',v=>pct(v,2))}${netTiles(c)}${ktile(c,'payout','Taux de distribution',v=>pct(v,0))}${ktile(c,'buyback_yield','Rendement des rachats',pctS)}${ktile(c,'shareholder_yield','Rendement actionnaire total',v=>pct(v,2))}${ktile(c,'shares_cagr3',"Nombre d'actions (par an)",pctS)}${ktile(c,'sbc_pct','Rémunération en actions / CA',v=>pct(v))}</div></div></div>
    <div class="charts2 adv" style="margin-top:12px"><div class="chartc"><div class="ct"><span>Qualité financière : Piotroski ${qi('piotroski',c)}</span><b>${nul(c.piotroski)?'—':c.piotroski+'/9'}</b></div>
      ${nul(c.piotroski)?'<div class="mut">Données insuffisantes.</div>':gauge(c.piotroski,0,9,'var(--critical),var(--warn-ink) 50%,var(--good)','0 fragile|3|5|7|9 excellent'.split('|'))+`<div class="help"><b>Lecture :</b> ${G.piotroski.i(c.piotroski)}</div>`}
      <div class="checks" style="margin-top:8px">${Object.entries(pio).map(([k,v])=>`<div><span class="${v===true?'ok':v===false?'ko':'na'}">${v===true?'✓':v===false?'✗':'·'}</span>${esc(k)}</div>`).join('')}</div></div>
    <div class="chartc"><div class="ct"><span>Risque de faillite : Altman Z ${qi('altman_z',c)}</span><b>${nul(c.altman_z)?'—':fr(c.altman_z,2)}</b></div>
      ${nul(c.altman_z)?`<div class="mut">${pfin?'Non applicable aux banques, assurances et foncières (bilans de nature différente).':'Données insuffisantes.'}</div>`:gauge(Math.min(c.altman_z,6),0,6,'var(--critical) 0 30%,var(--warn-ink) 30% 50%,var(--good) 50%','0|1,8 détresse|3 grise|sûre|6+'.split('|'))+`<div class="help"><b>Lecture :</b> ${G.altman_z.i(c.altman_z)}</div>`}</div></div>
    <div class="charts2" style="margin-top:12px">${featOn('dilution')?dilCard(c):''}${featOn('divs')?divCard(c):''}</div>`;},
  sk:c=>{const g=SKG[c.sk_group];if(!g) return `<div class="mut">Comptes trimestriels et annuels indisponibles pour ce titre.</div>`;
    const md=GRPMED[uni(c)+'|'+c.sk_group]||{};
    const tiles=g.kpis.map(id=>{const v=c['k_'+id],p=c['k_'+id+'_p'],m=md['k_'+id];
      return `<div class="kt" role="row"><div class="kl" role="rowheader">${esc((SKD[id]||{}).n||id)} ${qi('k_'+id,c)}</div><div role="cell" class="kv2">${skFmt(id,v)} ${skDelta(id,v,p,c)}</div>
        <div class="ks" role="cell">${nul(p)?'':plain(skFmt(id,p))}</div><div class="ks" role="cell">${nul(m)?'':plain(skFmt(id,m))}</div></div>`}).join('');
    return `<div class="gtitle">KPI sectoriels · ${esc(g.name)} <span class="mut" style="text-transform:none;letter-spacing:0;font-weight:500">· ${isAnn(c)?'dernier exercice':'dernier bilan'} : ${isAnn(c)?c.sk_last_q.slice(0,4):qDate(c.sk_last_q)}${c.next_earnings?` · prochain : ${dfr(c.next_earnings)}`:''}</span>${annTag(c)}${c.sk_new?' <span class="tag aiG">Nouveau cette semaine</span>':''}</div>
      <div class="ktiles kq" role="table">${KHS()}${tiles}</div>
      ${isAnn(c)?'<div class="help"><b>Comptes annuels :</b> cette société ne publie pas de comptes trimestriels.</div>':''}`;},
  profile:c=>{const themesOf=THEMES.filter(t=>c.id in t.members),ms=c.moat?c.moat.src.map(s=>MOATSRC[s]||[s,'']):[];return `<div class="dgrid">
    <div class="card prof"><h4>Synthèse</h4><p class="mut notr dplace">${esc(sectorName(c.sector,LANG))} · ${esc(indName(c.industry,LANG))} · ${esc(placeName(c.hq,c.country,LANG))}</p><div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:8px">${moatTag(c)} ${structTag(c)} ${cycTag(c)} ${aiTag(c)}</div>
      ${kv(c,[["mcap","Capitalisation",money],["ev","Valeur d'entreprise",money],["revenue","Chiffre d'affaires",money],["net_income","Bénéfice net",money],["fcf","Free cash-flow",money],["employees","Employés",v=>nul(v)?D:Math.round(v).toLocaleString(LOC)],["next_earnings","Prochains résultats",v=>v?dfr(v):D]])}
      <p class="summary">${c.summary?orig(esc(c.summary)+(c.summary.length>=900?'…':''),'en'):''}</p>${c.website&&/^https?:/.test(c.website)?`<a href="${esc(c.website)}" target="_blank" rel="noopener" style="font-size:12px">${esc(c.website)}</a>`:''}</div>
    <div class="card"><h4>Avantage concurrentiel, structure de marché &amp; IA</h4><div class="moatbox">
      ${c.moat?`<div><span class="tag ${c.moat.w==='Large'?'moatL':'moatN'}">MOAT ${c.moat.w.toLowerCase()}</span> ${orig(esc(c.moat.why),'fr')}</div><div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:8px">${ms.map(([a,b])=>`<div class="src"><span class="tag moatN">${a}</span><span class="mut">${b}</span></div>`).join('')}</div>`:(c.moat_eval==='Aucun'?`<div><span class="tag">Pas de MOAT</span> ${esc(c.moat_none_why||'')}</div>`:`<div>${NEV} <span class="mut">MOAT non évalué : la base d'analyse ne couvre qu'une partie des sociétés ; cela ne prouve ni la présence ni l'absence d'avantage concurrentiel.</span></div>`)}
      ${c.mstruct?`<div><span class="tag">${c.mstruct.t}</span> ${orig(esc(c.mstruct.why),'fr')}</div>`:`<div>${NEV} <span class="mut">Structure de marché non évaluée.</span></div>`}
      ${c.ai?`<div>${aiTag(c)} ${orig(esc(c.ai.why),'fr')}${c.ai.auto?' <span class="mut">(évaluation automatique selon l\'activité)</span>':''}</div>`:''}
      ${themesOf.length?`<div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center"><span class="mut">Thèmes :</span>${themesOf.map(t=>`<a href="#" class="tag" data-theme="${t.id}">${esc(t.name)}</a>`).join('')}</div>`:''}
    </div></div></div>`;},
  news:c=>{const L=companyNews(c);return `<div class="gtitle">Actualités · <span class="notr">${esc(c.name)}</span> <span class="mut" style="text-transform:none;letter-spacing:0;font-weight:500">· ${L.length} ${plur(L.length,'article')}</span></div><div class="nfeed">${L.map(it=>newsItem(it,{desc:true,cat:false,tk:false})).join('')||'<div class="mut">Aucune actualité récente pour cette société.</div>'}</div>`;},
};
/* logos : téléchargés pendant la collecte (logos.py) et intégrés à la fiche ; sinon tuile aux initiales.
   Aucune requête vers un site tiers (U4). Seules des images data: en PNG/JPEG/GIF/WebP/ICO sont acceptées. */
const LOGO_OK=/^data:image\/(png|jpeg|gif|webp|x-icon);base64,[A-Za-z0-9+\/=]+$/;
function logoHTML(c,sz){
  const ini=(c.ticker||'?').replace(/\.[A-Z]+$/,'').replace(/[^A-Za-z0-9]/g,'').slice(0,sz<34?2:3)||'?';
  const fs=[11,13,16].filter(s=>s<=Math.max(11,sz*(ini.length>2?.27:.34))).pop(); // U4 : jamais sous 11 px
  const img=typeof c.logo==='string'&&LOGO_OK.test(c.logo)?`<img alt="" src="${c.logo}">`:'';
  return `<span class="logo" style="width:${sz}px;height:${sz}px" title="${esc(c.name)}"><i style="font-size:${fs}px">${esc(ini)}</i>${img}</span>`;
}
function openDetail(id,tab){
  const c=BYID[id]; if(!c) return;
  if(DATA.split&&!c._full){
    document.body.style.cursor='progress';
    ensureDetail(c).catch(e=>{console.warn('Fiche '+id+' : détail indisponible',e);c._full=true;})
      .finally(()=>{document.body.style.cursor='';openDetail(id,tab);});
    return;
  }
  hideTip(); pgClose(); $('#gres').style.display='none';
  const wasOpen=$('#drawer').classList.contains('open');
  if(!wasOpen){const a=document.activeElement;OPENER={el:a&&a!==document.body&&!a.closest('#drawer')?a:null,id};}
  const TB=c.etf?ETABS:DTABS;st.dtab=TB.some(([k])=>k===tab)?tab:'gen'; window._dc=c; $('#drawer')._rk='';
  $('#drawer').innerHTML=`
  <div class="dhead"><div class="dlg">${logoHTML(c,28)}</div>
    <div class="dmain"><div class="t" title="${esc(c.name)}">${esc(c.ticker)} <span>${esc(c.name)}</span></div>
    ${c.etf?etHead(c):`<div class="mut dmeta"><span>${esc(ixNames(c))}</span><span class="notr"> · ${esc(sectorName(c.sector,LANG))}</span><span class="notr dmore"> · ${esc(indName(c.industry,LANG))} · ${esc(placeName(c.hq,c.country,LANG))}</span>${c.stale?' · <span class="neg">données de la semaine précédente</span>':''}</div>
    <div class="dtags">${moatTag(c)||NEV.replace('non évalué','MOAT non évalué')} ${cycTag(c)} ${aiTag(c)} ${peaTag(c)} <span>Prochains résultats : ${nextEarn(c)?dfr(nextEarn(c)):'non communiquée'}</span></div>
    <div class="dact">${wlBtn(c,true)}${cmpBtn(c,true)}<button type="button" class="cmpbtn" data-pfadd="${esc(c.id)}" title="Ajouter au portefeuille">Portefeuille</button>${featOn('alerts')?`<button type="button" class="cmpbtn" data-thadd="${esc(c.id)}" title="Alerte de cours">Alerte</button>`:''}${simBtn(c)}</div>`}</div>
    <div class="dprice">${pxNow(c)}</div>
    <button class="close" onclick="closeDetail()" title="Fermer (Échap)" aria-label="Fermer la fiche">✕</button></div>
  <div class="dtabs" id="dtabs">${(c.etf?ETABS.filter(([k])=>!(k==='hold'&&c.etc)):DTABS.filter(([k])=>!(BEG&&k==='sk')&&!(k==='res'&&!featOn('results'))&&!(k==='own'&&!hasOwn(c)))).map(([k,t])=>`<button data-dtab="${k}" class="${st.dtab===k?'on':''}">${t}${k==='news'?` <span class="mut">${companyNews(c).length||''}</span>`:''}</button>`).join('')}</div>
  <div id="fnote"></div><div class="dbody" id="dbody"></div><div class="mut dlegm">Indicateurs fournis à titre d'information, sans recommandation d'investissement. <span>· cours en ${esc(c.px_ccy||c.currency||'')}, données de la collecte du ${esc(dateLong(DATA.generated))}</span></div>`;
  const dr=$('#drawer');dr.setAttribute('role','dialog');dr.setAttribute('aria-modal','true');dr.setAttribute('aria-label','Fiche '+dv(c.ticker+' — '+c.name));
  dr.classList.add('open');$('#ov').classList.add('open');document.body.classList.add('dopen');writeHash();
  noteFiche();renderDTab(c);
  if(!wasOpen){const b=dr.querySelector('.close');if(b)b.focus({preventScroll:true});}
}
/* Valeurs indisponibles : la ligne (ou tuile) disparaît plutôt que d'afficher « n.d. ».
   Dans un tableau à plusieurs colonnes, une ligne entièrement vide est retirée ; une case isolée reste vide. */
function dropND(root){
  const ND='.mut[title="non disponible"]';
  root.querySelectorAll('.kt').forEach(t=>{const v=t.querySelector('.kv2');if(v&&isND(v.innerHTML))t.remove();});
  root.querySelectorAll('.ktiles').forEach(t=>{if(!t.querySelector('.kt'))t.remove();});
  root.querySelectorAll('tbody tr').forEach(tr=>{const td=[...tr.children].slice(1);
    if(td.length&&td.every(x=>isND(x.innerHTML)))tr.remove();
    else tr.querySelectorAll(ND).forEach(e=>e.remove());});
  root.querySelectorAll(ND).forEach(e=>{const p=e.parentElement;if(p&&p.children.length<=2&&/:\s*$/.test((p.textContent||'').replace(/n\.d\./,'').trim()))p.remove();});
  root.querySelectorAll('table').forEach(t=>{if(t.tBodies.length&&!t.querySelector('tbody tr'))t.remove();});
  root.querySelectorAll('.ks span').forEach(e=>{if(!e.children.length&&/n\.d\./.test(e.textContent))e.textContent=e.textContent.split(' · ').filter(x=>!/n\.d\./.test(x)).join(' · ');});
}
function renderDTab(c){
  const dr=$('#drawer'),same=dr._rk===c.id+'|'+st.dtab,top=dr.scrollTop; // même fiche, même onglet : on garde la position
  dr._rk=c.id+'|'+st.dtab;TTR.length=0;
  $('#dbody').innerHTML=(c.etf?ET:DT)[st.dtab](c);
  dropND($('#dbody'));svgTxt(); // taille des textes des graphiques posée avant le premier affichage
  dr.querySelectorAll('#dtabs button').forEach(b=>b.classList.toggle('on',b.dataset.dtab===st.dtab));
  dr.style.setProperty('--dh',$('.dhead').offsetHeight+'px');
  if(window.ResizeObserver){if(dr._ro)dr._ro.disconnect();dr._ro=new ResizeObserver(()=>{const h=$('#drawer .dhead');if(h)dr.style.setProperty('--dh',h.offsetHeight+'px');});dr._ro.observe($('.dhead'));}
  dr.scrollTop=same?top:0;
  $('#dbody').querySelectorAll('[data-theme]').forEach(a=>a.onclick=e=>{e.preventDefault();closeDetail();goList('theme',a.dataset.theme);});
  if(st.dtab==='gen'){CH.live=false;wireChart(c);}
}


/*OWN>*/
// Lot 5 : transactions des dirigeants (formulaires 4) et positions des fonds suivis (13F), sources SEC
const FUNDS = (typeof DATA!=='undefined'&&DATA.funds)||[], FUNDK = Object.fromEntries(FUNDS.map(f=>[f.k,f]));
const insPh = (s,one,many) => s?(s[1]>0?`${s[0]} ${s[0]>1?many:one} pour ${plain(money(s[1]))} sur 12 mois`:`${s[0]} ${s[0]>1?many:one} sur 12 mois`):'';
const insRole = r => r.off&&r.t?`<span class="notr">${esc(r.t)}</span>`:r.off?'Responsable':r.dir?'Administrateur':'Plus de 10 % du capital';
const secDoc = (cik,a) => /^\d{10}-\d\d-\d{6}$/.test(a||'')&&+cik>0?`https://www.sec.gov/Archives/edgar/data/${+cik}/${a.replace(/-/g,'')}/${a}-index.htm`:'';
const FMV = {new:['Nouvelle position',''],up:['Renforcée',''],dn:['Allégée','mut'],out:['Vendue','mut'],eq:['Stable','mut']};
const fMove = r => { const m=FMV[r.m]; return m?`<span class="${m[1]}"><span>${m[0]}</span>${nul(r.d)||r.m==='eq'?'':` <span>${pct(r.d,0,true)}</span>`}</span>`:D; };
/*<OWN*/
const hasOwn = c => !!((featOn('insiders')&&(c.ins||c.index==='SP500'))||(featOn('funds')&&c.nf)||(featOn('insiders')&&amfOK(c)));
const amfOK = c => c.txc==='FR'||(c.index!=='SP500'&&c.country==='France');
function insTable(L,c){
  return `<div class="tscroll" tabindex="0" role="region" aria-label="Transactions des dirigeants"><table class="biztab instab"><thead><tr><th class="l">Date</th><th class="l">Nom</th><th class="l">Fonction</th><th class="l">Type</th><th>Titres</th><th>Prix moyen</th><th>Montant</th><th></th></tr></thead><tbody>${L.map(r=>{const u=secDoc(r.c,r.a);
    return `<tr><td class="l">${dfrY(r.d)}</td><td class="l"><span class="notr">${esc(r.o)}</span>${r.no>1?` <small class="mut">+ ${r.no-1}</small>`:''}</td><td class="l mut">${insRole(r)}</td><td class="l"><span class="notr${r.k==='P'?' b6':''}">${LANG==='en'?(r.k==='P'?'Purchase':'Sale'):(r.k==='P'?'Achat':'Vente')}</span>${r.pl?' <small class="mut">programmée</small>':''}</td><td class="num">${fr(r.n,0)}</td><td class="num">${nul(r.p)?D:pxFmt(r.p,c)}</td><td class="num">${money(r.m)}</td><td>${u?`<a class="lnk" href="${esc(safeUrl(u))}" target="_blank" rel="noopener" aria-label="Déclaration à la SEC">SEC</a>`:''}</td></tr>`;}).join('')}</tbody></table></div>`;
}
function insCard(c){
  const I=c.ins;
  if(c.index!=='SP500') return amfOK(c)?`<div class="card full"><h4>Transactions des dirigeants</h4><a class="lnk" href="https://bdif.amf-france.org/" target="_blank" rel="noopener">Chercher les déclarations dans la base de l'AMF ›</a></div>`:'';
  if(!I) return `<div class="card full"><h4>Transactions des dirigeants</h4><div class="mut">Aucun achat ni vente déclaré sur 12 mois.</div></div>`;
  const ph=[I.P&&`<b>${insPh(I.P,'achat de dirigeant','achats de dirigeants')}</b>`,I.S&&`<b>${insPh(I.S,'vente de dirigeant','ventes de dirigeants')}</b>${I.S[3]?`<span class="mut">dont ${I.S[3]} programmée${I.S[3]>1?'s':''}</span>`:''}`].filter(Boolean);
  const bg=[insPh(I.bP,'achat','achats'),insPh(I.bS,'vente','ventes')].filter(Boolean);
  return `<div class="card full"><h4>Transactions des dirigeants ${qi('ins_buy',c)}${I.rows&&I.n>I.rows.length?`<span class="r mut">${I.rows.length} affichées sur ${I.n}</span>`:''}</h4>${ph.length?`<div class="insum">${ph.join('')}</div>`:''}${I.rows?insTable(I.rows,c):''}</div>
    ${bg.length?`<div class="card full"><h4>Actionnaires détenant plus de 10 %</h4><div class="insum">${bg.map(x=>`<b>${x}</b>`).join('')}</div>${insTable(I.big||[],c)}</div>`:''}`;
}
function fundsCard(c){
  const L=c.f13||[]; if(!L.length) return '';
  const cnt=k=>L.filter(r=>r.m===k).length, S=['new','up','dn','out'].filter(cnt).map(k=>`<span><b>${cnt(k)}</b> <span class="mut">${cnt(k)>1?{new:'nouvelles',up:'renforcées',dn:'allégées',out:'vendues'}[k]:{new:'nouvelle',up:'renforcée',dn:'allégée',out:'vendue'}[k]}</span></span>`).join('');
  const per=(FUNDS.find(f=>!f.late)||{}).per, none="Aucun fonds suivi n'en détient";
  return `<div class="card full"><h4>Positions des fonds suivis ${qi('nf',c)}<span class="r mut">au ${dfrY(per)}</span></h4><div class="insum"><b>${c.nf?`${c.nf} fonds sur ${FUNDS.length} en ${c.nf>1?"détiennent":"détient"}`:none}</b>${S}</div>
    <div class="tscroll" tabindex="0" role="region" aria-label="Positions des fonds suivis"><table class="biztab"><thead><tr><th class="l">Fonds</th><th>Mouvement du trimestre</th><th>Titres</th><th>Valeur</th><th>Poids dans le fonds</th><th>Rang</th></tr></thead><tbody>${L.map(r=>`<tr><td class="l"><a class="lnk notr" href="#" data-fund="${esc(r.f)}">${esc((FUNDK[r.f]||{}).n||r.f)}</a></td><td>${fMove(r)}</td><td class="num">${r.q?fr(r.q,0):'—'}</td><td class="num">${r.q?money(r.v):'—'}</td><td class="num">${r.q?pct(r.w,1):'—'}</td><td class="num">${r.r||'—'}</td></tr>`).join('')}</tbody></table></div>
    <div class="mut f13note">Données publiées avec jusqu'à 45 jours de décalage après la fin du trimestre.</div></div>`;
}
const ownTab = c => `<div class="dgrid">${featOn('insiders')?insCard(c):''}${featOn('funds')?fundsCard(c):''}</div>`;
let FPG=null,FPG_P=null;
function fundsLoad(){if(FPG)return Promise.resolve(FPG);if(!DATA.split){FPG=DATA.fpages||{};return Promise.resolve(FPG);}
  return FPG_P||(FPG_P=window.__fetchJSON('data/funds.json',DATA.generated).then(d=>FPG=d||{},e=>{FPG_P=null;throw e;}));}
function openFund(k){closeDetail();st.fund=k;navTo('funds');}
function fundRows(L,out){return L.map(r=>`<tr><td class="l">${r.t&&own(BYID,r.t)?`<a data-open="${esc(r.t)}" class="wntk notr">${esc(BYID[r.t].ticker)}</a> <span class="mut notr">${esc(BYID[r.t].name)}</span>`:`<span class="notr">${r.s?esc(r.s)+' ':''}<span class="mut">${esc(r.n)}</span></span>`}</td><td>${fMove(r)}</td><td class="num">${out?'—':fr(r.q,0)}</td><td class="num">${money(out?r.v0:r.v)}</td><td class="num">${out?'—':pct(r.w,1)}</td></tr>`).join('');}
function fundTable(t,L,out){return L&&L.length?`<div class="card full"><h4>${t}</h4><div class="tscroll" tabindex="0" role="region" aria-label="${t}"><table class="biztab"><thead><tr><th class="l">Société</th><th>Mouvement du trimestre</th><th>Titres</th><th>${out?'Valeur au trimestre précédent':'Valeur'}</th><th>Poids</th></tr></thead><tbody>${fundRows(L,out)}</tbody></table></div></div>`:'';}
function renderFunds(){
  const T=$('#tab-funds'),f=FUNDK[st.fund],note='<div class="mut f13note">Données publiées avec jusqu\'à 45 jours de décalage après la fin du trimestre.</div>';
  if(!f){
    T.innerHTML=`<div class="hhead"><h1 class="sr">Grands fonds</h1><span class="mut">${FUNDS.length} fonds suivis</span></div>${note}<div class="card tscroll" tabindex="0" role="region" aria-label="Grands fonds"><table class="biztab"><thead><tr><th class="l">Fonds</th><th class="l">Style</th><th>Valeur déclarée</th><th>Positions</th><th class="l">Première position</th><th>Nouvelles</th><th>Vendues</th><th>Au</th></tr></thead><tbody>${[...FUNDS].sort((a,b)=>b.v-a.v).map(x=>`<tr><td class="l"><a class="lnk notr" href="#" data-fund="${esc(x.k)}">${esc(x.n)}</a></td><td class="l mut">${esc(x.s)}</td><td class="num">${money(x.v)}</td><td class="num">${x.np}</td><td class="l"><span class="notr">${esc(own(BYID,x.top)?BYID[x.top].ticker:x.top)}</span></td><td class="num">${(x.c||{}).new||0}</td><td class="num">${(x.c||{}).out||0}</td><td>${dfrY(x.per)}</td></tr>`).join('')}</tbody></table></div>`;
    return;
  }
  const head=`<div class="hhead"><h1 class="notr">${esc(f.n)}</h1><span class="mut">${esc(f.s)}</span><button type="button" class="chip" data-fund="">‹ Tous les fonds</button></div>`;
  if(!FPG){T.innerHTML=head+'<div class="mut">Chargement…</div>';
    fundsLoad().then(()=>{if(st.tab==='funds')renderFunds();},()=>{T.innerHTML=head+'<div class="mut">Données indisponibles pour le moment.</div>';});return;}
  const p=FPG[f.k]||{pos:[]},u=secDoc(p.cik,p.acc);
  T.innerHTML=head+`<div class="insum"><span><span class="mut">Valeur déclarée</span> <b>${money(f.v)}</b></span><span><span class="mut">Positions</span> <b>${f.np}</b></span><span><span class="mut">Poids des 10 premières</span> <b>${pct(p.top10,0)}</b></span><span><span class="mut">Au</span> <b>${dfrY(f.per)}</b></span>${u?`<a class="lnk" href="${esc(safeUrl(u))}" target="_blank" rel="noopener">Déclaration à la SEC ›</a>`:''}</div>${note}
    <div class="dgrid">${fundTable('Principales positions',p.pos)}${fundTable('Nouvelles positions',p.new)}${fundTable('Positions renforcées',p.up)}${fundTable('Positions allégées',p.dn)}${fundTable('Positions vendues',p.out,true)}</div>`;
  dropND(T);
}
document.addEventListener('click',e=>{const a=e.target.closest&&e.target.closest('[data-fund]');if(!a)return;e.preventDefault();
  if(a.dataset.fund&&a.closest('#drawer'))openFund(a.dataset.fund);else{st.fund=a.dataset.fund;renderFunds();window.scrollTo(0,0);writeHash();}});

/* ============ lot 3 : concurrents, résultats, calendriers, dilution, dividendes ============ */
/*PEERS>*/
// Classification commune aux deux indices (industrie Yahoo) ; repli sur l'industrie de l'indice si elle manque.
const peerInd=c=>c.ind||c.industry||'';
const coRoot=x=>String(x.name||'').toLowerCase().replace(/\(.*?\)|\bclass [a-c]\b|[^a-z0-9]+/g,' ').trim(); // deux catégories d'actions d'une même société
function peersOf(c,all,nb=5){
  if(!(c.mcap>0)) return null;
  const d=x=>Math.abs(Math.log(x.mcap/c.mcap)),me=coRoot(c);
  const pool=all.filter(x=>x.id!==c.id&&x.mcap>0&&coRoot(x)!==me),near=L=>L.sort((a,b)=>d(a)-d(b));
  const uniq=L=>{const s=new Set();return L.filter(x=>{const k=coRoot(x);if(s.has(k))return false;s.add(k);return true;});};
  const ind=uniq(near(pool.filter(x=>peerInd(c)&&peerInd(x)===peerInd(c))));
  if(ind.length>=3) return {wide:false,n:ind.length,list:ind.slice(0,nb)};
  const sec=c.ind_sec?x=>x.ind_sec===c.ind_sec:x=>x.sector===c.sector,ids=new Set(ind.map(x=>x.id));
  return {wide:true,n:ind.length,list:ind.concat(uniq(near(pool.filter(x=>sec(x)&&!ids.has(x.id)))).slice(0,nb-ind.length))};
}
const medOf=L=>{const a=L.filter(v=>typeof v==='number'&&Number.isFinite(v)).sort((x,y)=>x-y),n=a.length;return !n?null:n%2?a[(n-1)/2]:(a[n/2-1]+a[n/2])/2;};
/*<PEERS*/
/*RES>*/
// Synthèse des réactions : k = 'r1' (J+1) ; moyenne et médiane brutes et anormales, sur les seules publications mesurées
function resStats(L,k='r1'){
  const g=i=>L.map(e=>e.r&&e.r[k]?e.r[k][i]:null).filter(v=>typeof v==='number');
  const avg=a=>a.length?a.reduce((s,v)=>s+v,0)/a.length:null,b=g(0),a=g(1);
  return {n:b.length,avg:avg(b),med:medOf(b),aavg:avg(a),amed:medOf(a),up:b.filter(v=>v>0).length,down:b.filter(v=>v<0).length};
}
/*<RES*/
/*CAL>*/
const dAdd=(d,n)=>new Date(Date.parse(d+'T12:00:00Z')+n*864e5).toISOString().slice(0,10);
const dMon=d=>dAdd(d,-((new Date(d+'T12:00:00Z').getUTCDay()+6)%7)); // lundi de la semaine
// Jours affichés : semaine de d, ou semaines entières couvrant le mois de d
function calDays(d,view){
  if(view!=='m'){const m=dMon(d);return Array.from({length:7},(_,i)=>dAdd(m,i));}
  const a=d.slice(0,8)+'01',o=[];let x=dMon(a);
  do{for(let i=0;i<7;i++)o.push(dAdd(x,i));x=dAdd(x,7);}while(x.slice(0,7)===a.slice(0,7));
  return o;
}
function calStep(d,view,n){
  if(view!=='m') return dAdd(d,7*n);
  const y=+d.slice(0,4),m=+d.slice(5,7)-1+n;return new Date(Date.UTC(y,m,1,12)).toISOString().slice(0,10);
}
function calMatch(c,f){return !(f.mine&&!f.mine.has(c.id))&&!(f.idx&&!(c.ix||[c.index]).includes(f.idx))&&!(f.sec&&c.sector!==f.sec);}
// {jour: [{c, s: séance, past, est}]} : prochaine date annoncée et dernière publication connue
function calItems(all,today){
  const o={},put=(d,x)=>{(o[d]=o[d]||[]).push(x);};
  for(const c of all){
    if(c.next_earnings&&c.next_earnings>=today)put(c.next_earnings,{c,s:c.ne_s||null,est:!!c.ne_est});
    if(c.rl&&c.rl[0]&&c.rl[0]!==c.next_earnings)put(c.rl[0],{c,s:c.rl[1]||null,past:true});
  }
  return o;
}
function divItems(all,today,days=30){
  const lim=dAdd(today,days);
  return all.filter(c=>c.ex_div&&c.ex_div>=today&&c.ex_div<=lim).sort((a,b)=>a.ex_div<b.ex_div?-1:a.ex_div>b.ex_div?1:(b.mcap||0)-(a.mcap||0));
}
/*<CAL*/
/*DIL>*/
// Nombre d'actions : 5 ans au plus, exercices consécutifs, jamais à travers une rupture de périmètre (brk) ni un saut invraisemblable
function dilution(ys,v,brk){
  const n=ys.length;let i=n-1;while(i>=0&&!(v[i]>0))i--;
  if(i<0)return null;
  let k=i;
  while(k>0&&i-k<5&&v[k-1]>0&&ys[k]-ys[k-1]===1&&!(brk&&ys[k-1]<brk)&&v[k]/v[k-1]>.67&&v[k]/v[k-1]<1.5)k--;
  const y=ys.slice(k,i+1),s=v.slice(k,i+1);
  if(s.length<3)return {y,s,rate:null,tag:null};
  const rate=Math.pow(s[s.length-1]/s[0],1/(y[y.length-1]-y[0]))-1;
  return {y,s,rate,tag:rate<-.01?'buy':rate>.01?'dil':'flat'};
}
/*<DIL*/
const SESS={av:'avant l\'ouverture',se:'pendant la séance',ap:'après la clôture',jm:'le jour même, heure non indiquée'};
function peerCard(c){
  const P=peersOf(c,ALL);if(!P||!P.list.length)return '';
  const C=[['Capitalisation','mcap',money],['Croiss. CA','rev_growth',v=>pct(v)],['Marge op.','op_margin',v=>pct(v)],['PER','pe',xx],['VE/EBITDA','ev_ebitda',xx],['Rdt div.','div_yield',v=>pct(v)],['Perf. 1 an','perf_1y',pctC]];
  const G6=[c,...P.list],val=(x,k)=>k==='perf_1y'?pv(x,k):x[k];
  const row=(x,me)=>`<tr class="${me?'me':''}"><td class="l">${me?`<span class="notr">${esc(x.ticker)}</span>`:`<a data-open="${esc(x.id)}" class="wntk notr">${esc(x.ticker)}</a>`} <span class="mut notr">${esc(x.name)}</span></td>${C.map(([,k,f])=>`<td class="num">${f(val(x,k))}</td>`).join('')}</tr>`;
  return `<div class="card full"><h4>Concurrents directs</h4><div class="tscroll"><table class="biztab peert"><thead><tr><th class="l">Société</th>${C.map(([t])=>`<th>${t}</th>`).join('')}</tr></thead><tbody>${row(c,true)}${P.list.map(x=>row(x)).join('')}
    <tr class="med"><td class="l">Médiane du groupe</td>${C.map(([,k,f])=>`<td class="num">${f(medOf(G6.map(x=>val(x,k))))}</td>`).join('')}</tr></tbody></table></div>
    <div class="help"><span>Industrie : </span><span class="notr">${esc(indName(peerInd(c),LANG))}</span>. ${P.wide?'<span>Moins de 3 concurrents dans cette industrie : la comparaison est élargie au secteur.</span> ':''}</div></div>`;
}
function resTab(c){
  const L=c.res||[],ix=benchName(c.index);
  if(!L.length) return `<div class="gtitle">Résultats trimestriels et réaction du cours</div><div class="mut">Aucune date de publication passée disponible pour cette société dans les sources gratuites et officielles utilisées par le site.</div>`;
  const S=resStats(L),cur=(c.hist||{}).cur||c.fin_currency||'USD',fx=(DATA.fx||{})[cur],M=v=>nul(v)||!fx?D:money(v*fx);
  const T=(k,v,sub)=>nul(v)?'':`<div class="kt" role="row"><div class="kl" role="rowheader">${k}</div><div role="cell" class="kv2">${pctC(v)}</div><div class="ks" role="cell"><span>${sub}</span></div></div>`;
  const R=(e,k)=>{const r=e.r&&e.r[k];return `<td class="num">${r?`${pctC(r[0])}${nul(r[1])?'':`<small>${plain(pct(r[1],1,true))}</small>`}`:D}</td>`;};
  const day=d=>new Date(d+'T12:00:00').toLocaleDateString(LOC,{day:'numeric',month:'short',year:'numeric'});
  const num=L.some(e=>!nul(e.rev)||!nul(e.eps));
  return `<div class="gtitle">Résultats trimestriels et réaction du cours</div>
    <div class="ktiles kn" role="table">${KHN()}${T('Réaction moyenne à J+1',S.avg,`${S.n} publications mesurées`)}${T('Réaction médiane à J+1',S.med,`${S.up} hausses, ${S.down} baisses`)}${T('Moyenne à J+1, indice déduit',S.aavg,'rendement anormal moyen')}${T('Médiane à J+1, indice déduit',S.amed,'rendement anormal médian')}</div>
    <div class="card full" style="margin-top:12px"><div class="tscroll" tabindex="0" role="region" aria-label="Publications de résultats"><table class="biztab rest"><thead><tr><th class="l">Publication</th>${num?'<th>CA</th><th>sur un an</th><th>BPA</th><th>sur un an</th>':''}<th>J-5 à J-1</th><th>J</th><th>J+1</th><th>J+2</th><th>J+5</th></tr></thead><tbody>${
      L.map(e=>{const u=safeUrl(e.url||'');return `<tr><td class="l">${u&&u!=='#'?`<a href="${esc(u)}" target="_blank" rel="noopener noreferrer">${esc(day(e.d))}</a>`:esc(day(e.d))}<small>${e.lab?`<span>${esc(e.lab)}</span> · `:''}<span>${SESS[e.s]||'heure inconnue'}</span></small></td>${num?`<td class="num">${M(e.rev)}</td><td class="num">${pctS(e.rev_g)}</td><td class="num">${nul(e.eps)?D:`<span class="notr">${fr(e.eps,2)} ${esc(curSym(cur))}</span>`}</td><td class="num">${pctS(e.eps_g)}</td>`:''}${['pre','r0','r1','r2','r5'].map(k=>R(e,k)).join('')}</tr>`;}).join('')}</tbody></table></div>
      <div class="help"><span>J : première séance après l'annonce. En petit : écart avec l'indice.</span></div></div>`;
}
function dilCard(c){
  const H=c.hist||{},A=H.A,sec=H.src==='sec'&&A&&A.sh&&A.sh.some(v=>v>0);
  const ys=sec?A.y:(c.shy||[]).map(x=>+x[0].slice(0,4)),v=sec?A.sh:(c.shy||[]).map(x=>x[1]);
  const R=ys.length?dilution(ys,v,c.break_year):null;if(!R||!R.s.length)return '';
  const tag={buy:'Rachète ses actions',flat:'Stable',dil:'Dilue'}[R.tag];
  let sb='';if(H.src==='sec'&&A&&A.sbc){let i=A.y.length-1;while(i>=0&&nul(A.sbc[i]))i--;if(i>=0&&A.rev&&A.rev[i]>0)sb=`<span>Rémunération en actions : ${plain(pct(A.sbc[i]/A.rev[i],1))} du CA en ${A.y[i]}.</span> `;}
  return hcols({labels:R.y,vals:R.s,fmt:shF,title:"Rachats d'actions et dilution",nocagr:true,color:'var(--bar-2)',
    ctl:R.tag?`<div style="margin:2px 0 8px"><span class="tag">${tag}</span> <span>${plain(pct(R.rate,1,true))} par an de ${R.y[0]} à ${R.y[R.y.length-1]}</span></div>`:'<div class="mut" style="margin:2px 0 8px">Moins de 3 exercices comparables : pas de taux annuel.</div>',
    help:`${sb}${c.break_year?`<span>Rupture de périmètre en ${c.break_year} : les exercices antérieurs sont écartés.</span>`:''}`});
}
function divCard(c){
  const V=c.dvh,R=c.dvr||[];if(!V&&!R.length&&!c.ex_div)return '';
  const px=v=>pxFmt(v,c),L=[];
  if(c.ex_div)L.push(['Prochain détachement',dfr(c.ex_div)]);
  if(c.pay_div)L.push(['Paiement',dfr(c.pay_div)]);
  if(R[0])L.push(['Dernier versement',`${px(R[0][1])} <span class="mut">(détaché le ${dfr(R[0][0])})</span>`]);
  if(V&&V.freq)L.push(['Fréquence',V.freq]);
  if(V&&!nul(V.cagr))L.push(['Croissance annuelle moyenne',`${plain(pct(V.cagr,1,true))} <span class="mut">sur ${V.cagr_n} ans</span>`]);
  if(V&&!nul(V.up))L.push(['Années consécutives de hausse',`${V.up}${V.up_min&&V.up?' <span class="mut">au moins (limite des données)</span>':''}`]);
  const info=L.map(([k,v])=>`<div class="dvl"><span class="mut">${k}</span> <b>${v}</b></div>`).join('');
  const note=V&&V.odd&&V.odd.length?` <span>Versement inhabituel ou changement de rythme :</span> <span class="notr">${V.odd.join(', ')}</span>. <span>La croissance n'est calculée qu'après la dernière de ces années.</span>`:'';
  const help=note.trim();
  return V?hcols({labels:V.y,vals:V.v,fmt:px,title:'Historique du dividende',nocagr:true,color:HC.div,ctl:info,help}):`<div class="chartc"><div class="ct">Dividende</div>${info}</div>`;
}
/* ---- pages Calendrier des résultats et Dividendes à venir ---- */
function pfIds(){return new Set((PF.data.ops||[]).map(o=>o.sid).filter(Boolean));}
function wlIds(){return new Set(WL.keys?[...WL.keys()]:[...WL]);}
const calF=()=>({mine:st.cmine==='wl'?wlIds():st.cmine==='pf'?pfIds():st.cmine==='my'?myIds():null,idx:st.cidx,sec:st.csec});
function calTools(){
  const opt=(v,t,cur)=>`<option value="${esc(v)}" ${cur===v?'selected':''}>${esc(t)}</option>`,secs=[...new Set(ALL.map(c=>c.sector))].filter(Boolean).sort();
  return `<select data-cf="cmine" aria-label="Sociétés affichées">${opt('','Toutes les sociétés',st.cmine)}${opt('wl','Ma liste',st.cmine)}${opt('pf','Mon portefeuille',st.cmine)}${opt('my','Ma liste et mon portefeuille',st.cmine)}</select>
    <select data-cf="cidx" aria-label="Indice">${opt('','Tous les indices',st.cidx)}${Object.entries(DATA.indices).map(([k,t])=>opt(k,t,st.cidx)).join('')}</select>
    <select data-cf="csec" aria-label="Secteur">${opt('','Tous les secteurs',st.csec)}${secs.map(x=>opt(x,x,st.csec)).join('')}</select>`;
}
function calWire(T,go){T.querySelectorAll('[data-cf]').forEach(s=>s.onchange=()=>{const k=s.dataset.cf;st[k]=s.value;go();writeHash();const n=T.querySelector(`[data-cf=${k}]`);if(n)n.focus();});}
function renderCal(){
  if(!st.cday)st.cday=TODAY;if(!st.cview)st.cview='w';
  const m=st.cview==='m',I=calItems(ALL,TODAY),f=calF(),my=myIds(),mo=st.cday.slice(0,7);
  const all=calDays(st.cday,st.cview),by={};let N=0;
  all.forEach(d=>{by[d]=(I[d]||[]).filter(x=>calMatch(x.c,f)).sort((a,b)=>my.has(b.c.id)-my.has(a.c.id)||(b.c.mcap||0)-(a.c.mcap||0));if(!m||d.slice(0,7)===mo)N+=by[d].length;});
  const we=d=>[0,6].includes(new Date(d+'T12:00:00Z').getUTCDay()),showWe=all.some(d=>we(d)&&by[d].length),days=all.filter(d=>showWe||!we(d));
  const F=(d,o)=>new Date(d+'T12:00:00').toLocaleDateString(LOC,o),cap=m?6:60;
  const item=x=>`<button type="button" class="calb ${my.has(x.c.id)?'mine':''}" data-cores="${esc(x.c.id)}"><b class="notr">${esc(x.c.ticker)}</b> ${m?'':`<span class="notr">${esc(x.c.name)}</span> `}<small>${x.past?'publié':x.s?SESS[x.s]:x.est?'date estimée':''}</small></button>`;
  const cell=d=>`<div class="cald ${d===TODAY?'now':''} ${m&&d.slice(0,7)!==mo?'off':''} ${by[d].length?'':'void'}"><h4>${esc(F(d,m?{weekday:'short',day:'numeric'}:{weekday:'long',day:'numeric',month:'short'}))}</h4>${by[d].slice(0,cap).map(item).join('')}${by[d].length>cap?`<button type="button" class="calb lnk" data-calmore="${d}">+ ${by[d].length-cap} ${by[d].length-cap>1?'autres':'autre'}</button>`:''}</div>`;
  const ti=m?F(mo+'-01',{month:'long',year:'numeric'}):`${F(all[0],{day:'numeric',month:'short'})} – ${F(all[6],{day:'numeric',month:'short',year:'numeric'})}`;
  const nx=N?'':Object.keys(I).filter(d=>d>=TODAY&&!all.includes(d)&&I[d].some(x=>calMatch(x.c,f))).sort()[0];
  $('#tab-cal').innerHTML=`<div class="hhead"><h1 class="sr">Calendrier des résultats</h1><span class="mut">${N} ${plur(N,'publication')}</span></div>
    <div class="ntool"><span class="sbtn" role="group" aria-label="Vue"><button data-cview="w" class="${m?'':'on'}" aria-pressed="${!m}">Semaine</button><button data-cview="m" class="${m?'on':''}" aria-pressed="${m}">Mois</button></span>
    <button class="chip" data-cstep="-1" aria-label="Période précédente">‹</button><b class="notr" aria-live="polite">${esc(ti)}</b><button class="chip" data-cstep="1" aria-label="Période suivante">›</button><button class="chip" data-cstep="0">Aujourd'hui</button>${calTools()}</div>
    ${N?'':`<div class="vide"><p>Aucune publication sur cette période.</p>${nx?`<button type="button" class="abtn sec" data-calmore="${nx}">Prochaine publication : ${dfr(nx)}</button>`:''}</div>`}<div class="calg" style="--cols:${showWe?7:5}">${days.map(cell).join('')}</div>
    `;
  const T=$('#tab-cal'),go=()=>{renderCal();writeHash();};
  T.querySelectorAll('[data-cview]').forEach(b=>b.onclick=()=>{st.cview=b.dataset.cview;go();T.querySelector(`[data-cview=${st.cview}]`).focus();});
  T.querySelectorAll('[data-cstep]').forEach(b=>b.onclick=()=>{const n=+b.dataset.cstep;st.cday=n?calStep(st.cday,st.cview,n):TODAY;go();T.querySelector(`[data-cstep="${n}"]`).focus();});
  T.querySelectorAll('[data-calmore]').forEach(b=>b.onclick=()=>{st.cview='w';st.cday=b.dataset.calmore;go();});
  T.querySelectorAll('[data-cores]').forEach(b=>b.onclick=()=>openDetail(b.dataset.cores,featOn('results')?'res':undefined));
  calWire(T,renderCal);
}
function renderDivs(){
  const f=calF(),my=myIds(),L=divItems(ALL,TODAY).filter(c=>calMatch(c,f));
  $('#tab-divs').innerHTML=`<div class="hhead"><h1 class="sr">Dividendes à venir</h1><span class="mut">${L.length} ${plur(L.length,'détachement')} ${plur(L.length,'annoncé')} dans les 30 prochains jours</span></div><div class="ntool">${calTools()}</div>
    ${L.length?`<div class="card tscroll" tabindex="0" role="region" aria-label="Dividendes à venir"><table class="biztab"><thead><tr><th class="l">Société</th><th>Détachement</th><th>Paiement</th><th>Dernier versement</th><th>Fréquence</th><th>Rendement</th></tr></thead><tbody>${
      L.map(c=>`<tr class="${my.has(c.id)?'mine':''}"><td class="l"><a data-open="${esc(c.id)}" class="wntk notr">${esc(c.ticker)}</a> <span class="mut notr">${esc(c.name)}</span></td><td>${dfr(c.ex_div)}</td><td>${c.pay_div?dfr(c.pay_div):D}</td><td class="num">${nul(c.div_last)?D:pxFmt(c.div_last,c)}</td><td>${c.div_freq||D}</td><td class="num">${c.div_yield>0?pct(c.div_yield,2):D}</td></tr>`).join('')}</tbody></table></div>`:'<div class="mut">Aucun détachement annoncé ne correspond.</div>'}
    `;
  dropND($('#tab-divs'));calWire($('#tab-divs'),renderDivs);
}

