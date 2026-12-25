/* ============ fiche société : composants ============ */
const SECARR={};
function pctile(c,k,dir){
  if(!dir) return null; const v=c[k]; if(nul(v)) return null;
  const peers=(SECARR[uni(c)+'|'+c.sector]||[]).map(x=>x[k]).filter(x=>!nul(x)&&typeof x==='number');
  if(peers.length<6) return null;
  const worse=peers.filter(x=>dir>0?x<v:x>v).length;
  return worse/(peers.length-1);
}
function ktile(c,k,label,fmt,o={}){
  const v=c[k],md=(SECMED[uni(c)+'|'+c.sector]||{})[k],g=G[k]||{},p=o.nop?null:pctile(c,k,g.dir);
  if(isND(fmt(v)))return '';  // valeur indisponible : pas de tuile
  return `<div class="kt"><div class="kl">${label} ${G[k]?qi(k,c):''}</div><div class="kv2">${fmt(v)}</div>
    ${p===null?'':`<div class="pb" role="img" title="mieux que ${Math.round(p*100)} % du secteur" aria-label="mieux que ${Math.round(p*100)} % du secteur"><i style="width:${Math.max(3,p*100)}%;background:${p>=.5?'var(--accent-2)':'var(--div-neg)'}"></i></div>`}
    <div class="ks"><span>${p===null?(o.sub||''):''}</span><span>${nul(md)||typeof md!=='number'||o.nomed?'':'méd. '+plain(fmt(md))}</span></div></div>`;
}
// Lot 2.4 : mode Débutant, 6 indicateurs clés expliqués chacun en une phrase
const KEY6=[['pe','PER',v=>xx(v,1),"Prix payé pour chaque unité de bénéfice annuel : plus il est bas, moins l'action est chère par rapport à ses profits."],
  ['rev_growth',"Croissance du chiffre d'affaires",v=>pctC(v,1),"Progression des ventes sur un an : elle montre si l'activité grandit."],
  ['op_margin','Marge opérationnelle',v=>pct(v,1),"Part des ventes qui reste une fois payés les coûts d'exploitation."],
  ['roic','Rentabilité du capital investi (ROIC)',v=>pct(v,1),"Ce que rapporte chaque année l'argent investi dans l'entreprise ; au-dessus d'environ 10 %, elle crée en général de la valeur."],
  ['fcf_yield','Rendement du free cash-flow',v=>pct(v,1),"Cash disponible chaque année, rapporté au prix de l'action, comme un rendement."],
  ['net_debt_ebitda','Dette nette / EBITDA',v=>nul(v)?D:v<0?'Tréso. nette':xx(v,1),"Années de résultat d'exploitation qu'il faudrait pour rembourser la dette nette ; « Tréso. nette » : plus de cash que de dettes."]];
function keyCard(c){
  const t=KEY6.map(([k,l,f,why])=>{const h=ktile(c,k,l,f,{nomed:true});return h?h.replace(/<\/div>$/,`<div class="kwhy">${why}</div></div>`):'';}).join('');
  return t?`<div class="card full"><h4>L'essentiel</h4><div class="ktiles key6">${t}</div></div>`:'';
}
function bigBars(labels,vals,fmt,title){
  if(!vals||!vals.length||vals.every(nul)) return `<div class="chartc"><div class="ct">${title}</div><div class="mut">Données indisponibles.</div></div>`;
  const W=520,H=190,top=22,bot=24,N=vals.length,bw=Math.min(64,W/N-18);
  const nums=vals.filter(x=>!nul(x)),mx=Math.max(...nums,0),mn=Math.min(...nums,0),rng=(mx-mn)||1;
  const y=v=>top+(mx-v)/rng*(H-top-bot);
  let g=`<line x1="0" x2="${W}" y1="${y(0)}" y2="${y(0)}" stroke="var(--border-2)"/>`;
  vals.forEach((v,i)=>{const X=i*(W/N)+(W/N-bw)/2;g+=`<text x="${X+bw/2}" y="${H-6}" font-size="12" text-anchor="middle" fill="var(--text-3)">${esc(labels[i]||'')}</text>`;if(nul(v))return;
    const y0=y(Math.max(v,0)),h=Math.max(1.5,Math.abs(y(v)-y(0)));
    g+=`<rect x="${X}" y="${v>=0?y0:y(0)}" width="${bw}" height="${h}" rx="4" fill="${v<0?'var(--div-neg)':i===N-1?'var(--bar)':'var(--bar-2)'}"><title>${esc(labels[i]||'')} : ${plain(fmt(v))}</title></rect>`;
    if(i===N-1||i===0) g+=`<text x="${X+bw/2}" y="${v>=0?y0-6:y(v)+14}" font-size="12" font-weight="700" text-anchor="middle" fill="var(--text)">${plain(fmt(v))}</text>`;});
  const r=gcagr(vals,labels,0),cg=r?r.g:null;
  return `<div class="chartc"><div class="ct"><span>${title}</span>${nul(cg)?'':`<span class="mut">${plain(pct(cg,1,true))} par an</span>`}</div><svg viewBox="0 0 ${W} ${H}" width="100%">${g}</svg></div>`;
}
function hbarsCmp(rows,o){
  // rows : [label, valeur société, valeur référence, fmt]
  const W=520,rh=30,H=rows.length*rh+6,L=96,R=58;
  const all=rows.flatMap(r=>[r[1],r[2]]).filter(x=>!nul(x)),MX=Math.max(...all.map(Math.abs),1e-9),NEG=all.some(x=>x<0),POS=all.some(x=>x>0);
  // échelle commune : le zéro est au même endroit sur toutes les lignes, les longueurs sont comparables
  const lo=NEG?-MX:0,hi=POS?MX:0,sc=(W-L-R)/(hi-lo||1),zx=L-lo*sc;
  let g='';
  rows.forEach(([lab,a,b,fmt],i)=>{const y=i*rh+4;
    g+=`<text x="0" y="${y+15}" font-size="12" fill="var(--text-2)">${esc(lab)}</text><line x1="${zx}" x2="${zx}" y1="${y}" y2="${y+26}" stroke="var(--border-2)"/>`;
    [[a,'var(--bar)',0],[b,'var(--neutral)',13]].forEach(([v,col,dy])=>{if(nul(v))return;const w=Math.abs(v)*sc;const x=v>=0?zx:zx-w;
      g+=`<rect x="${x}" y="${y+dy}" width="${Math.max(1.5,w)}" height="11" rx="3" fill="${v<0&&col!=='var(--neutral)'?'var(--div-neg)':col}"><title>${lab} : ${plain(fmt(v))}</title></rect><text x="${v>=0?x+w+5:zx+5}" y="${y+dy+10}" font-size="11" text-anchor="start" fill="${dy?'var(--text-3)':'var(--text)'}" font-weight="${dy?400:700}">${plain(fmt(v))}</text>`;});
  });
  return `<svg viewBox="0 0 ${W} ${H}" width="100%">${g}</svg><div class="leg"><span><i style="background:var(--bar)"></i>${esc(o.a)}</span><span><i style="background:var(--neutral)"></i>${esc(o.b)}</span></div>`;
}
// Objectifs des analystes : tgt = [moyen, bas, haut] en prix (devise de cotation), tgt_d = date du relevé. Le potentiel suit le cours affiché.
// Données d'avant l'enregistrement des prix : seul le potentiel calculé à la collecte est connu.
const tgtFmt=(v,c)=>pxFmt(v,c).replace(/[.,]0+(?=\s)/,''); // 350 $ plutôt que 350,0 $
const tgtOf=c=>Array.isArray(c.tgt)&&c.tgt[0]>0?c.tgt:null;
function tgtNow(L){L.forEach(c=>{const g=tgtOf(c),p=g&&liveVal(c,'last_px');if(!(p>0))return;c.upside=g[0]/p-1;c.target_low=g[1]>0?g[1]/p-1:null;c.target_high=g[2]>0?g[2]/p-1:null;});}
function analystBox(c){
  tgtNow([c]);
  if(nul(c.upside)) return '<div class="mut">Pas de consensus d\'analystes disponible.</div>';
  const g=tgtOf(c),lo=Math.min(c.target_low??c.upside,0),hi=Math.max(c.target_high??c.upside,0),r=(hi-lo)||1,X=v=>((v-lo)/r*100).toFixed(1)+'%';
  const end=(k,v,p)=>nul(v)?'':`${k} ${g?`<b>${plain(tgtFmt(p,c))}</b> (${plain(pct(v,0,true))})`:plain(pct(v,0,true))}`;
  return `<div style="display:flex;gap:18px;flex-wrap:wrap;align-items:baseline"><div><div class="kl mut" style="font-size:11.5px">${g?'Objectif moyen':"Potentiel vers l'objectif moyen"}</div><div class="tgtv" style="font-size:28px;font-weight:750${g?'':`;color:${c.upside>=0?'var(--good-ink)':'var(--crit-ink)'}`}">${g?`${plain(tgtFmt(g[0],c))} <span class="${c.upside>=0?'pos':'neg'}" style="font-size:17px">${plain(pct(c.upside,0,true))}</span>`:plain(pct(c.upside,0,true))}</div>${g&&c.tgt_d?`<div class="mut" style="font-size:11.5px">relevé du ${dfr(c.tgt_d)}</div>`:''}</div>
    <div><div class="mut" style="font-size:11.5px">Consensus</div><div style="font-size:17px;font-weight:700">${recoFR[c.reco]||'—'}</div><div class="mut" style="font-size:11.5px">${n(c.n_analysts,0)} analystes${nul(c.reco_mean)?'':` · note ${n(c.reco_mean,1)}/5`}${nul(c.reco_mean)?'':' (1 = achat fort)'}</div></div></div>
    <div class="tgtbar" style="position:relative;height:42px;margin:14px 6px 0"><div style="position:absolute;top:14px;left:0;right:0;height:6px;border-radius:3px;background:linear-gradient(90deg,var(--div-neg),var(--div-mid) ${X(0)},var(--div-pos))"></div>
      <div title="Cours actuel" style="position:absolute;left:${X(0)};top:6px;width:3px;height:22px;background:var(--text);border-radius:2px;transform:translateX(-50%)"></div>
      <div title="Objectif moyen" style="position:absolute;left:${X(c.upside)};top:9px;width:14px;height:14px;border-radius:50%;background:var(--accent-2);border:2px solid var(--surface);transform:translateX(-50%)"></div>
      <span class="mut" style="position:absolute;left:0;top:28px;font-size:11px">${end('bas',c.target_low,g&&g[1])}</span><span class="mut" style="position:absolute;right:0;top:28px;font-size:11px">${end('haut',c.target_high,g&&g[2])}</span>
      <span style="position:absolute;left:${X(0)};top:-6px;font-size:11px;transform:translateX(-50%)" class="mut">cours</span></div>`;
}
function techCard(c){
  const tchecks=c.tech_checks||{};
  return `<div class="card full"><h4>Indicateurs techniques</h4>
      <div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-bottom:8px"><span>Tendance ${qi('trend',c)} : ${trendTxt(c.trend)}</span></div>
      <div class="checks" style="margin-bottom:8px">${Object.entries(tchecks).map(([k,v])=>`<div><span class="${v?'ok':'ko'}">${v?'✓':'✗'}</span>${esc(k)}</div>`).join('')}</div>
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:0 24px">
      <div>
        <div class="sub">Tendance</div>
        ${indRow(c,'dist_sma20','Écart MM20',pctC(c.dist_sma20))}
        ${indRow(c,'dist_sma50','Écart MM50',pctC(c.dist_sma50))}
        ${indRow(c,'dist_sma200','Écart MM200',pctC(c.dist_sma200))}
        ${indRow(c,'sma_cross','Golden / death cross',c.sma_cross==='golden'?'<span class="pos">Golden</span>':c.sma_cross==='death'?'<span class="neg">Death</span>':D,c.sma_cross?`<b>Lecture :</b> ${c.sma_cross==='golden'?'MM50 passée au-dessus de la MM200':'MM50 passée sous la MM200'} il y a ${c.sma_cross_days} séances (signal ${c.sma_cross==='golden'?'haussier':'baissier'} de long terme).`:'<span class="mut">Pas de croisement dans les 60 dernières séances.</span>')}
        ${indRow(c,'adx','ADX / ±DI',n(c.adx,0))}
        ${indRow(c,'ichimoku','Nuage Ichimoku',c.ichimoku?`<span class="${c.ichimoku==='au-dessus'?'pos':c.ichimoku==='en dessous'?'neg':''}">${esc(c.ichimoku)}</span>`:D,c.ichimoku?`<b>Lecture :</b> ${c.ichimoku==='au-dessus'?'tendance haussière, le nuage sert de support':c.ichimoku==='en dessous'?'tendance baissière, le nuage sert de résistance':'zone d\'indécision'}.`:'')}
        ${indRow(c,'breakout55','Donchian 55 j',c.breakout55?`<span class="${c.breakout55==='haussière'?'pos':'neg'}">${c.breakout55}</span>`:D,c.breakout55?`<b>Lecture :</b> cassure ${c.breakout55} du canal de 55 séances : ${c.breakout55==='haussière'?'nouveaux plus hauts, signal de suivi de tendance':'nouveaux plus bas, la tendance baissière s\'accélère'}.`:'<span class="mut">Le cours évolue à l\'intérieur de son canal de 55 séances.</span>')}
        <div class="sub">Niveaux</div>
        ${indRow(c,'range_pos','Range 52 semaines',pct(c.range_pos,0),gauge((c.range_pos||0)*100,0,100,'var(--div-neg),var(--div-mid),var(--div-pos)',[`plus bas (${plain(pct(c.from_low,0,true))})`,`plus haut (${plain(pct(c.from_high,0,true))})`]))}
        ${indRow(c,'dist_res3m','Résistance 3 mois',pctC(c.dist_res3m))}
        ${indRow(c,'dist_sup3m','Support 3 mois',pctC(c.dist_sup3m))}
      </div>
      <div>
        <div class="sub">Momentum &amp; oscillateurs</div>
        ${indRow(c,'rsi','RSI 14',n(c.rsi,0),nul(c.rsi)?'':gauge(c.rsi,0,100,'#b9cbe2 0 30%,var(--surface-3) 30% 70%,#e5bcb6 70%','0|30 survendu|70 suracheté|100'.split('|')))}
        ${indRow(c,'macd','MACD',nul(c.macd_pos)?D:`<span class="${c.macd_pos?'pos':'neg'}">${c.macd_pos?'▲':'▼'}</span>`)}
        ${indRow(c,'stoch','Stochastique',n(c.stoch,0))}
        ${indRow(c,'willr','Williams %R',n(c.willr,0))}
        ${indRow(c,'mfi','MFI (flux)',n(c.mfi,0))}
        <div class="sub">Volatilité &amp; volumes</div>
        ${indRow(c,'pct_b','Bollinger %B',n(c.pct_b,2))}
        ${indRow(c,'bb_squeeze','Compression Bollinger',n(c.bb_squeeze,2))}
        ${indRow(c,'atr_pct','ATR',pct(c.atr_pct,1),nul(c.atr_pct)?'':`<b>Lecture :</b> le titre bouge en moyenne de ${plain(pct(c.atr_pct,1))} par séance ; un stop à 2,5 ATR se placerait environ ${plain(pct(c.atr_pct*2.5,0))} sous le cours.`)}
        ${indRow(c,'vol_regime','Régime de volatilité',xx(c.vol_regime,2))}
        ${indRow(c,'obv_trend','OBV (1 mois)',nul(c.obv_trend)?D:`<span class="${c.obv_trend>0?'pos':'neg'}">${c.obv_trend>0?'▲':'▼'}</span>`)}
        ${indRow(c,'vol_ratio','Volume relatif',xx(c.vol_ratio,2))}
      </div></div>
      </div>`;
}
function perfCard(c){
  const m=(DATA.markets||{})[c.index]||{};
  const P=[['chg_1d','Jour'],['perf_1w','1 semaine'],['perf_1m','1 mois'],['perf_3m','3 mois'],['perf_6m','6 mois'],['perf_ytd','Depuis janv.'],['perf_1y','1 an']];
  const fxa=fxActive()&&(fxModeOf(c.px_ccy||c.currency,st.ccy)||fxModeOf(IDX_CCY[c.index],st.ccy)),mm=Object.assign({last_date:m.last_date},m);
  return `<div class="card"><h4>Performance vs ${esc(benchName(c.index))} ${qi('perf_cmp')}</h4>${fxa?`<div class="fxnote">En ${st.ccy}, effet de change inclus.</div>`:''}${hbarsCmp(P.map(([k,l])=>[l,pv(c,k),pv(mm,k,IDX_CCY[c.index]),v=>pct(v,1,true)]),{a:c.ticker,b:benchName(c.index)})}${trLine(c)}</div>`;
}
function trLine(c){const L=[['Depuis janv.','tr_ytd'],['1 an','tr_1y']].map(([l,k])=>[l,pv(c,k)]).filter(x=>!nul(x[1]));
  return L.length?`<div class="trl"><span class="mut">Dividendes réinvestis</span>${L.map(([l,v])=>`<span>${l} ${pctC(v)}</span>`).join('')}</div>`:'';}
function riskCard(c){
  return `<div class="card"><h4>Risque</h4>${kv(c,[["beta","Bêta",v=>n(v,2)],["corr","Corrélation à l'indice",v=>n(v,2)],["volatility","Volatilité annualisée",v=>pct(v,0)],["sharpe","Sharpe (1 an)",v=>n(v,2)],["sortino","Sortino (1 an)",v=>n(v,2)],["max_dd","Drawdown max (1 an)",pctC],["short_float","Vente à découvert",v=>pct(v,1)],["institutions","Détention institutionnelle",v=>pct(v,0)],["mom_12_1","Momentum 12-1",pctC],["rs_6m","Force relative 6 mois",pctC]])}</div>`;
}

