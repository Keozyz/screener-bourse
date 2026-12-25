/* ============ colonnes ============ */
const COL = {
  ticker:{t:"Société",cls:"l sticky",v:c=>c.ticker,h:c=>`${wlBtn(c)}${cmpBtn(c)}<span class="tk">${esc(c.ticker)}</span>${st.idx==='ALL'||st.watch?`<span class="flag">${IDXSHORT[c.index]}</span>`:''}<span class="nm">${esc(c.name)}</span>${c.cyc_peak?' <span class="tag cyc" title="Cyclique — bénéfices possiblement au pic">Pic ?</span>':''}`},
  sector:{t:"Secteur",cls:"l sct",v:c=>c.sector,h:c=>`<span class="mut">${esc(c.sector)}</span>`},
  country:{t:"Pays",cls:"l",v:c=>c.country,h:c=>`<span class="mut">${esc(c.country)}</span>`},
  last_px:{t:"Cours",g:"last_px",v:c=>liveVal(c,'last_px'),h:c=>nul(c.last_px)?D:`<b class="num">${pxFmt(liveVal(c,'last_px'),c)}</b>`},
  chg_1d:{t:"Jour",g:"chg_1d",v:c=>dayV(c),h:c=>chgPill(dayV(c))},
  trend:{t:"Tendance",g:"trend",cls:"l",v:c=>c.dist_sma200,h:c=>trendTxt(c.trend)},
  spark:{t:"12 mois",g:"spark",cls:"c opt2",v:c=>c.perf_1y,h:c=>!c.spark&&SPK.wait?`<i class="spk0" data-spk="${esc(c.id)}"></i>`:spark(c.spark)},
  moat:{t:"MOAT",g:"moat",cls:"l opt",v:c=>c.moat?(c.moat.w==='Large'?3:2):(c.moat_eval==='Aucun'?1:0),h:c=>moatTag(c)||NEV},
  mstruct:{t:"Structure",g:"mstruct",cls:"l",v:c=>c.mstruct?({"Monopole":4,"Quasi-monopole":3,"Duopole":2,"Oligopole":1}[c.mstruct.t]):0,h:c=>structTag(c)||NEV},
  ai:{t:"Exposition IA",g:"ai",cls:"l opt",v:c=>c.ai?({"Gagnant":4,"Résilient":3,"Modéré":2,"Débattu":1,"Menacé":0}[c.ai.e]):null,h:c=>aiTag(c)},
  tnote:{t:"Pourquoi ce thème",cls:"l",v:c=>c.ticker,h:c=>{const t=TBYID[st.theme];const m=t&&t.members[c.id];const why=m||(c.moat&&/^moat/.test(st.theme)?c.moat.why:'')||(c.mstruct&&/poly/.test(st.theme)?c.mstruct.why:'')||(c.ai&&/^ai_/.test(st.theme)?c.ai.why:'');return why?`<span class="note">${orig(esc(why),'fr',1)}</span>`:''}},
  mcap:{t:"Capi.",g:"mcap",v:c=>c.mcap,h:c=>money(c.mcap)},
  revenue:{t:"CA",g:"revenue",v:c=>c.revenue,h:c=>money(c.revenue)},
};
// écart à la moyenne historique : texte neutre (une décote n'est pas une recommandation)
const vsAvg = v => nul(v) ? '<span class="mut" title="Moins de 3 exercices exploitables">non évalué</span>' : `<span class="num">${v>0?'+':''}${fr(v*100,0)} %</span> <span class="mut">${v<0?'décote':'prime'}</span>`;
// Moyenne et zone habituelle (la moitié centrale des mois) d'une série mensuelle ; null en dessous de 36 mois
function vcStat(v){const a=v.filter(x=>!nul(x)).sort((x,y)=>x-y),q=p=>{const i=p*(a.length-1),k=Math.floor(i);return a[k]+(i-k)*((a[k+1]===undefined?a[k]:a[k+1])-a[k]);};
  return a.length<36?null:{n:a.length,avg:a.reduce((s,x)=>s+x,0)/a.length,lo:q(.25),hi:q(.75)};}
function vcCard(c){
  if(!c.vc||!c.vc.m0)return '';
  const a=mIdx(c.vc.m0),f=v=>fr(v,1)+'×';
  const one=(k,t)=>{const v=c.vc[k],s=v&&vcStat(v);if(!s)return '';const i0=v.findIndex(x=>!nul(x)),V=v.slice(i0),M=V.map((_,i)=>a+i0+i),y=Math.max(1,Math.ceil(V.length/12/6));
    return hlines({title:t,g:'vcurve',nozero:1,fmt:f,axis:f,band:s,labels:M.map(i=>new Date(mEnd(i)).toLocaleDateString(LOC,{month:'short',year:'numeric',timeZone:'UTC'})),
      lab:M.map((i,j)=>i%12===0&&j>1&&j<M.length-1&&(Math.floor(i/12)%y===0)?String(Math.floor(i/12)):''),series:[{n:t,v:V,c:'var(--accent)'}]});};
  const h=one('pe','PER')+one('eve','VE / EBITDA');return h?`<div class="charts2" id="vcurve" style="margin-top:12px">${h}</div>`:'';
}
function valHistCard(c){
  const ys=(c.val_hist||[]).filter(y=>!nul(y.pe)||!nul(y.ev_ebitda));
  const line=(k,lab,now,avg,nn,vs)=>`<tr><td>${lab}</td>${ys.map(y=>`<td class="num">${nul(y[k])?D:fr(y[k],1)+'×'}</td>`).join('')}<td class="num"><b>${nul(avg)?D:avg.toFixed(1)+'×'}</b>${nn?`<div class="mut" style="font-size:11px">${nn} ${plur(nn,'exercice')}</div>`:''}</td><td class="num"><b>${nul(now)?D:fr(now,1)+'×'}</b></td><td>${vsAvg(vs)}</td></tr>`;
  const fx=v=>fr(v,1)+'×';
  const sum=(lab,now,avg,nn,vs)=>nul(vs)?'':`<div style="margin:2px 0 6px"><b>${lab}</b> : ${fx(now)} contre ${fx(avg)} en moyenne sur ${nn} ${plur(nn,'exercice')}, soit une <b>${vs<0?'décote':'prime'} de ${fr(Math.abs(vs*100),0)} %</b> par rapport à son historique.</div>`;
  const syn=sum('PER',c.pe,c.pe_avg,c.pe_n,c.pe_vs_avg)+sum('VE / EBITDA',c.ev_ebitda,c.eve_avg,c.eve_n,c.eve_vs_avg);
  const body=ys.length?`${syn}<div style="overflow-x:auto"><table class="cmp" style="min-width:0"><thead><tr><th></th>${ys.map(y=>`<th>${esc(y.y)}<div class="mut" style="font-size:11px;font-weight:500">clôture ${esc(dfr(y.end))}</div></th>`).join('')}<th>Moyenne</th><th>Actuel</th><th>Écart</th></tr></thead><tbody>
      ${line('pe','PER',c.pe,c.pe_avg,c.pe_n,c.pe_vs_avg)}${line('ev_ebitda','VE / EBITDA',c.ev_ebitda,c.eve_avg,c.eve_n,c.eve_vs_avg)}</tbody></table></div>`
    :`<div class="mut">Historique insuffisant pour cette société (comptes annuels ou cours de clôture indisponibles).</div>`;
  return `<div class="chartc" style="margin-top:12px"><div class="ct">Valorisation par rapport à son propre historique ${qi('pe_vs_avg',c)}</div>${body}
    <div class="help mut" style="font-size:12px;margin-top:6px">Multiples recalculés à la date de clôture de chaque exercice publié (Yahoo en fournit 4 au plus) : capitalisation à cette date (cours non ajusté des dividendes × nombre d'actions de l'exercice) rapportée au bénéfice net ou à l'EBITDA de l'exercice. Moyenne publiée seulement à partir de 3 exercices exploitables (bénéfice positif, multiple ≤ 100 pour le PER, ≤ 60 pour la VE/EBITDA). Le multiple actuel porte sur les 12 derniers mois. Une décote peut aussi refléter une dégradation des perspectives : ce n'est pas un signal d'achat.</div></div>`;
}
const MET = {
  pe:["PER",xx],pe_vs_avg:["PER vs moy.",vsAvg],eve_vs_avg:["VE/EBITDA vs moy.",vsAvg],fpe:["PER att.",xx],peg:["PEG",v=>n(v,2)],ps:["P/S",xx],pb:["P/B",xx],ev_ebitda:["VE/EBITDA",xx],ev_fcf:["VE/FCF",xx],
  fcf_yield:["Rdt FCF",pctC],upside:["Potentiel",pctC],rev_growth:["Croiss. CA",pctC],eps_growth:["Croiss. BPA",pctC],eps_fwd_growth:["BPA att.",pctC],
  rev_cagr3:["CAGR CA 3a",pctC],ni_cagr3:["CAGR RN 3a",pctC],gross_margin:["Mg brute",v=>pct(v)],op_margin:["Mg op.",pctC],net_margin:["Mg nette",pctC],
  fcf_margin:["Mg FCF",pctC],roic:["ROIC",pctC],roe:["ROE",pctC],roa:["ROA",pctC],fcf_conv:["FCF/RN",v=>pct(v,0)],rule40:["Règle 40",pctC],
  op_margin_trend:["Δ mg op. 3a",v=>nul(v)?D:`<span class="${v>0?'pos':'neg'}">${v>0?'+':''}${fr(v*100,1)} pt</span>`],
  debt_eq:["Dette/FP",v=>xx(v,2)],net_debt_ebitda:["DN/EBITDA",v=>nul(v)?D:v<0?'<span class="pos">Tréso. nette</span>':xx(v)],interest_cov:["Couv. int.",xx],
  current_ratio:["Liquidité",v=>n(v,2)],piotroski:["Piotroski",v=>nul(v)?D:`<b class="${v>=7?'pos':v<=3?'neg':''}">${v}</b>/9`],altman_z:["Altman Z",v=>nul(v)?D:`<span class="${v>3?'pos':v<1.8?'neg':''}">${fr(v,1)}</span>`],
  div_yield:["Rdt div.",v=>pct(v,2)],nf:["Fonds suivis",v=>nul(v)?D:v],div_net:["Après retenue",v=>pct(v,2)],div_fr:["Après impôt FR",v=>pct(v,2)],payout:["Payout",v=>pct(v,0)],buyback_yield:["Rdt rachats",pctC],shareholder_yield:["Rdt total",v=>pct(v,1)],shares_cagr3:["Δ actions/an",v=>nul(v)?D:`<span class="${v<0?'pos':v>0.01?'neg':''}">${v>0?'+':''}${fr(v*100,1)} %</span>`],
  beta:["Bêta",v=>n(v,2)],volatility:["Volatilité",v=>pct(v,0)],sharpe:["Sharpe",v=>n(v,2)],sortino:["Sortino",v=>n(v,2)],max_dd:["Drawdown",pctC],
  rsi:["RSI 14",rsiGauge],stoch:["Stoch.",v=>n(v,0)],mfi:["MFI",v=>n(v,0)],adx:["ADX",v=>n(v,0)],dist_sma50:["vs MM50",pctC],dist_sma200:["vs MM200",pctC],
  pct_b:["%B",v=>n(v,2)],rs_6m:["Force rel. 6m",pctC],mom_12_1:["Mom. 12-1",pctC],from_high:["vs + haut",pctC],obv_trend:["OBV",v=>nul(v)?D:`<span class="${v>0?'pos':'neg'}">${v>0?'▲':'▼'}</span>`],
  perf_1w:["1 sem.",pctC],perf_1m:["1 mois",pctC],perf_3m:["3 mois",pctC],perf_6m:["6 mois",pctC],perf_ytd:["YTD",pctC],perf_1y:["1 an",pctC],
};
Object.entries(MET).forEach(([k,[t,f]])=>COL[k]=k in PERFK?{t,g:k,v:c=>pv(c,k),h:c=>f(pv(c,k))}:{t,g:k,v:c=>c[k],h:c=>f(c[k])});
COL.target={t:"Objectif",g:"target",v:c=>tgtOf(c)?c.tgt[0]:null,h:c=>tgtOf(c)?`<span class="num">${tgtFmt(c.tgt[0],c)}</span>`:D};
COL.macd={t:"MACD",g:"macd",cls:"c",v:c=>c.macd_hist_pct,h:c=>nul(c.macd_pos)?D:`<span class="${c.macd_pos?'pos':'neg'}">${c.macd_pos?'▲':'▼'}</span>${c.macd_cross?` <span class="mut">crois.</span>`:''}`};
COL.sma_cross={t:"Croisement",g:"sma_cross",cls:"c",v:c=>c.sma_cross==='golden'?1:c.sma_cross==='death'?-1:0,h:c=>c.sma_cross==='golden'?`<span class="pos">Golden</span> <span class="mut">${c.sma_cross_days} j</span>`:c.sma_cross==='death'?`<span class="neg">Death</span> <span class="mut">${c.sma_cross_days} j</span>`:D};
COL.ichimoku={t:"Ichimoku",g:"ichimoku",cls:"c",v:c=>({"au-dessus":1,"dans le nuage":0,"en dessous":-1}[c.ichimoku]),h:c=>!c.ichimoku?D:`<span class="${c.ichimoku==='au-dessus'?'pos':c.ichimoku==='en dessous'?'neg':''}">${esc(c.ichimoku)}</span>`};

const VIEWS = {
  essential:["Essentielle",["ticker","sector","last_px","chg_1d","mcap","pe","rev_growth","roic","fcf_yield","upside","trend","spark","moat","ai"]],
  themes:["Thèmes & MOAT",["ticker","sector","moat","mstruct","ai","tnote","mcap","roic","gross_margin","pe"]],
  valuation:["Valorisation",["ticker","sector","pe","pe_vs_avg","fpe","peg","ps","ev_ebitda","eve_vs_avg","ev_fcf","fcf_yield","target","upside"]],
  quality:["Qualité & rentabilité",["ticker","sector","roic","roe","gross_margin","op_margin","net_margin","fcf_margin","fcf_conv","op_margin_trend","rule40"]],
  growth:["Croissance",["ticker","sector","rev_growth","rev_cagr3","eps_growth","ni_cagr3","eps_fwd_growth","rule40","revenue"]],
  health:["Solidité du bilan",["ticker","sector","net_debt_ebitda","debt_eq","interest_cov","current_ratio","piotroski","altman_z"]],
  yield:["Rendement actionnaire",["ticker","sector","div_yield",...(FEATURES.divnet?["div_net","div_fr"]:[]),"payout","buyback_yield","shareholder_yield","shares_cagr3","fcf_yield"]],
  technical:["Analyse technique",["ticker","sector","chg_1d","trend","rsi","macd","adx","dist_sma50","dist_sma200","sma_cross","ichimoku","pct_b","obv_trend"]],
  risk:["Momentum & risque",["ticker","sector","spark","chg_1d","perf_1w","perf_1m","perf_ytd","perf_1y","mom_12_1","rs_6m","from_high","beta","volatility","sharpe","max_dd"]],
};
COL.insb={t:"Achats dirigeants 3 mois",g:"insb",v:c=>c.insb?c.insb[1]:null,h:c=>c.insb?money(c.insb[1]):D};
COL.insb_n={t:"Opérations",g:"insb_n",v:c=>c.insb?c.insb[0]:null,h:c=>c.insb?c.insb[0]:D};
COL.insb_d={t:"Dernier achat",g:"insb_d",cls:"l",v:c=>c.insb?c.insb[2]:null,h:c=>c.insb?`<span class="mut">${dfrY(c.insb[2])}</span>`:D};
if(FEATURES.insiders||FEATURES.funds)VIEWS.own=["Dirigeants & fonds",["ticker","sector","last_px","chg_1d",...(FEATURES.insiders?["insb","insb_n","insb_d"]:[]),...(FEATURES.funds?["nf"]:[]),"mcap"]];
/* ============ KPI sectoriels ============ */
const SKD=(DATA.sector_kpi||{}).defs||{}, SKG=(DATA.sector_kpi||{}).groups||{};
const SKSHORT={roe_t:"ROE 12m",roa_t:"ROA 12m",eff:"Coef. exploit.",nii_g:"Marge int. a/a",prov:"Coût risque",eq_assets:"FP/actif",p_tbv:"P/ANT",cost_rev:"Charges/rev.",bv_g:"Actif net a/a",
  p_b_t:"P/B",rev_g:"CA trim. a/a",opm_t:"Mg op. 12m",gm_t:"Mg brute 12m",gm_d:"Δ mg brute",fcfm_t:"Mg FCF 12m",ebitdam:"Mg EBITDA",r40:"Règle 40",rd:"R&D/CA",sbc:"SBC/CA",
  defrev_g:"Rev. diff. a/a",sga:"SG&A/CA",runway:"Autonomie",inv_turn:"Rot. stocks",dio:"Jours stock",dso:"Délai clients",ccc:"Cycle cash",asset_turn:"Rot. actif",capex_s:"Capex/CA",
  capex_da:"Capex/amort.",nd_ebitda:"DN/EBITDA",reinv:"Réinvest.",payout_fcf:"Retour/FCF",int_cov:"Couv. int.",div_ocf:"Div./CFO",ffo_m:"Mg FFO",p_ffo:"P/FFO",div_ffo:"Div./FFO",ltv:"LTV"};
const skFmt=(id,v)=>{const f=(SKD[id]||{}).fmt;if(nul(v))return D;
  if(f==='pct')return pct(v,1);if(f==='pt')return `${v>0?'+':''}${fr(v*100,1)} pt`;if(f==='x')return xx(v,1);if(f==='d')return `${fr(v,0)} j`;if(f==='y')return v>=10?'> 10 ans':`${fr(v,1)} ${plur(v,'an')}`;return n(v,2);};
const isAnn=c=>c&&c.sk_freq==='A';
const prevLbl=c=>isAnn(c)?'Exercice précédent':'Trimestre précédent';
const skDelta=(id,v,p,c)=>{if(nul(v)||nul(p)||v===p)return '';const d=(SKD[id]||{}).dir||0,up=v>p,good=d===0?null:(d>0?up:!up);
  return `<span class="delta ${good===null?'mut':good?'pos':'neg'}" title="${prevLbl(c)} : ${plain(skFmt(id,p))}">${up?'▲':'▼'}</span>`;};
Object.entries(SKD).forEach(([id,k])=>{
  G['k_'+id]={n:k.n,d:k.d,f:k.f,r:k.r,dir:k.dir||undefined,i:(v,c)=>{const p=c['k_'+id+'_p'];return `${plain(skFmt(id,v))}${nul(p)?'':` (${prevLbl(c).toLowerCase()} : ${plain(skFmt(id,p))})${isAnn(c)?' — calculé sur les comptes annuels':''}`}`}};
  COL['k_'+id]={t:SKSHORT[id]||id,g:'k_'+id,v:c=>c['k_'+id],h:c=>`${skFmt(id,c['k_'+id])}${skDelta(id,c['k_'+id],c['k_'+id+'_p'],c)}`};
});
const qDate=s=>{if(!s)return '—';const d=new Date(s+'T12:00:00');return d.toLocaleDateString(LOC,{month:'short',year:'numeric'});};
const annTag=c=>isAnn(c)?' <span class="tag" title="Pas de comptes trimestriels publiés (société qui publie tous les six mois) : KPI calculés sur les comptes annuels">annuel</span>':'';
COL.sk_last_q={t:"Dernier bilan",cls:"l",v:c=>c.sk_last_q,h:c=>c.sk_last_q?`${qDate(c.sk_last_q)}${annTag(c)}${c.sk_new?' <span class="tag aiG">Nouveau</span>':''}`:D};
COL.sk_group={t:"Modèle",cls:"l",v:c=>c.sk_group,h:c=>c.sk_group&&SKG[c.sk_group]?`<span class="mut">${esc(SKG[c.sk_group].name)}</span>`:D};
COL.next_earnings={t:"Prochains rés.",g:"next_earnings",cls:"l",v:c=>nextEarn(c),h:c=>nextEarn(c)?`<span class="mut">${esc(nextEarn(c))}</span>`:'<span class="mut">non communiquée</span>'};
VIEWS.sector=["KPI sectoriels",null];
const isPhone = () => typeof matchMedia==='function' && matchMedia('(max-width:700px)').matches;
// U2 : téléphone : Société, Cours, Jour d'abord ; le secteur passe après (il reste visible en faisant défiler)
function phoneCols(cols){
  if(!isPhone()||st.view.startsWith('u_')) return cols; // vue composée par la personne : son ordre
  const i=cols.indexOf('sector'); if(i<0||!cols.includes('chg_1d')) return cols;
  const out=cols.filter(k=>k!=='sector'&&k!=='chg_1d'&&k!=='last_px'), head=['ticker'].filter(k=>cols.includes(k));
  const rest=out.filter(k=>k!=='ticker');
  return [...head, ...(cols.includes('last_px')?['last_px']:[]), 'chg_1d', 'sector', ...rest];
}
function viewCols(){ return phoneCols(viewCols0()); }
function viewCols0(){
  if(st.view!=='sector') return st.watch ? [...VIEWS[st.view][1],'wl_d','wl_perf',...(featOn('notes')?['wl_note']:[])] : VIEWS[st.view][1];
  const base=["ticker","mcap","sk_last_q"];
  if(!st.sector) return ["ticker","sector","sk_group","sk_last_q","k_rev_g","k_opm_t","k_fcfm_t","next_earnings"];
  const cnt={};U().filter(c=>c.sector===st.sector&&c.sk_group).forEach(c=>cnt[c.sk_group]=(cnt[c.sk_group]||0)+1);
  const gs=Object.keys(cnt).sort((a,b)=>cnt[b]-cnt[a]);const ks=[];
  gs.forEach(g=>(SKG[g].kpis||[]).forEach(k=>{if(!ks.includes('k_'+k))ks.push('k_'+k)}));
  return base.concat(gs.length>1?["sk_group"]:[],ks,["next_earnings"]);
}
// Modèles : mêmes critères que les filtres chiffrés, donc modifiables ; une valeur n.d. ne passe pas
const PRESETS = [
  {k:"garp",t:"Qualité à prix raisonnable",d:"ROIC ≥ 15 %, PER entre 0 et 25, dette nette / EBITDA < 2,5",m:{c:[["roic",15,null],["pe",0,25],["net_debt_ebitda",null,2.5]]}},
  {k:"wide",t:"MOAT large",m:{moat:"Large"}},
  {k:"compound",t:"Compounders",m:{th:"compounders"}},
  {k:"value",t:"Décotées",d:"Rendement FCF ≥ 7 % et marge nette positive",m:{c:[["fcf_yield",7,null],["net_margin",0,null]]}},
  {k:"growth",t:"Forte croissance",m:{c:[["rev_growth",15,null],["eps_growth",15,null]]}},
  {k:"div",t:"Dividendes solides",m:{c:[["div_yield",3,null],["payout",0,80],["net_debt_ebitda",null,3]]}},
  {k:"mom",t:"Momentum",m:{c:[["trend_n",5,null],["rs_6m",0,null]]}},
  {k:"golden",t:"Golden cross récent",m:{c:[["gc",0,null]]}},
  {k:"oversold",t:"Survendues (RSI < 30)",m:{c:[["rsi",null,30]]}},
  {k:"overbought",t:"Surachetées (RSI > 70)",m:{c:[["rsi",70,null]]}},
  {k:"squeeze",t:"Compression Bollinger",m:{c:[["bb_squeeze",null,0.7]]}},
  {k:"pio",t:"Piotroski ≥ 8",m:{c:[["piotroski",8,null]]}},
  {k:"upside",t:"Potentiel > 20 %",m:{c:[["upside",20,null],["n_analysts",8,null]]}},
  {k:"histlow",t:"Sous leur moyenne historique",m:{c:[["pe_vs_avg",null,-15],["eve_vs_avg",null,0]]}},
  {k:"newq",t:"Nouveaux résultats publiés",m:{c:[["sk_new",1,null]]}},
  ...(featOn('insiders')?[{k:"insb",t:"Achats récents de dirigeants",d:"Au moins 100 000 $ d'achats déclarés par des dirigeants sur 3 mois (États-Unis)",m:{c:[["insb",0.1,null]]},us:1}]:[]),
];
PRESETS.forEach(p=>{p.q=fltNorm(p.m);p.f=c=>fltOk(p.q,k=>FG(c,k));});

const presetsOf=ix=>PRESETS.filter(p=>!p.us||ix==='SP500'||ix==='ALL'); // sélection propre aux déclarations américaines

