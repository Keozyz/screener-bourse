function init(){
  i18nStart();tbInit();
  const nI=k=>ALL.filter(c=>c.index===k).length,nF=nI('FR1B');
  $('#meta').innerHTML=`${nI('SP500')} + ${nI('STOXX600')}${nF?' + '+nF:''} sociétés · cours et signaux du ${esc(dateFR(DATA.generated))} · données financières du ${esc(dateFR(DATA.fundamentals_date||DATA.generated))} · actualités : ${NEWS.length} ${plur(NEWS.length,'article')}${(DATA.news||{}).updated?' ('+timeAgo(DATA.news.updated)+')':''}`;
  svLoad();
  applyWeights(); computeMedians(); computeGroupMedians(); renderWeights();
  $('#wSliders').oninput=e=>{const i=e.target.closest('[data-w]');if(!i)return;WCUR={...WCUR,[i.dataset.w]:+i.value};
    const lab=i.closest('.wrow');lab.classList.toggle('off',!WCUR[i.dataset.w]);
    $('#wSliders').querySelectorAll('[data-w]').forEach(x=>x.closest('.wrow').querySelector('b').textContent=wPct(x.dataset.w)+PSP+'%');
    clearTimeout(window._wt);window._wt=setTimeout(()=>{if(!WKEYS.some(k=>WCUR[k]>0))return;setWeights(WCUR);wMeta();},W_DEBOUNCE);}; // U1 : valeur affichée tout de suite, recalcul à la pause
  $('#wReset').onclick=()=>{setWeights({...W0});renderWeights();};
  $('#wBanner').onclick=e=>{if(e.target.closest('[data-wreset]')){setWeights({...W0});renderWeights();}};
  const setOpen=o=>{const was=$('#setp').classList.contains('open');$('#setp').classList.toggle('open',o);$('#setBtn').setAttribute('aria-expanded',o);
    if(!o&&was&&$('#setp').contains(document.activeElement))$('#setBtn').focus();
    if(o&&!was)setTimeout(()=>{const f=$('#setp').querySelector('button,input,select');if(f)f.focus();},0);
    if(o){$('#csvWatchN').textContent=wlShown().length+' '+plur(wlShown().length,'société');document.querySelectorAll('.csvN').forEach(x=>x.textContent=ALL.filter(c=>inIx(c,x.dataset.ix)).length+' sociétés, toutes les colonnes');const isL=st.tab==='list';$('[data-csv=list]').style.display=isL?'':'none';if(isL)$('#csvListN').textContent=`${(window._rows||U()).length} sociétés · ${ixT()}${listTitle()}`;markMode();}};
  const markMode=()=>{const m=pick(store.get('theme'),['light','dark'],'auto');document.querySelectorAll('#optMode button').forEach(b=>b.classList.toggle('on',b.dataset.v===m));};
  $('#setBtn').onclick=e=>{e.stopPropagation();setOpen(!$('#setp').classList.contains('open'));};
  $('#setp').onclick=e=>e.stopPropagation();
  document.addEventListener('click',()=>setOpen(false));
  document.addEventListener('keydown',e=>{if(e.key==='Escape')setOpen(false);});
  const markCsv=()=>{const m=pick(store.get('csvfmt'),['fr','intl'],'fr');document.querySelectorAll('#optCsv button').forEach(b=>b.classList.toggle('on',b.dataset.v===m));};markCsv();
  $('#optCsv').onclick=e=>{const b=e.target.closest('button');if(!b)return;store.set('csvfmt',b.dataset.v);markCsv();};
  if(I18N_ON){$('#sgLang').hidden=false;document.querySelectorAll('#optLang button').forEach(b=>{b.classList.toggle('on',b.dataset.v===LANG);b.setAttribute('aria-pressed',String(b.dataset.v===LANG));});
    $('#optLang').onclick=e=>{const b=e.target.closest('button');if(b&&b.dataset.v!==LANG)setLang(b.dataset.v);};}
  if(featOn('level')){$('#sgLevel').hidden=false;document.body.classList.toggle('beg',BEG);if(BEG){$('#view').classList.add('adv');$('#colBtn').classList.add('adv');st.view='essential';$('#view').value='essential';}
    $('#optLevel').querySelectorAll('button').forEach(b=>{b.classList.toggle('on',b.dataset.v===LEVEL);b.setAttribute('aria-pressed',b.dataset.v===LEVEL);});
    $('#optLevel').onclick=e=>{const b=e.target.closest('button');if(b&&b.dataset.v!==LEVEL){store.set('level',b.dataset.v);location.reload();}};}
  if(featOn('fxperf')){$('#fxpL').hidden=false;$('#fxp').checked=fxOn();
    const fxRefresh=()=>{refreshAll();if(st.tab==='home')renderHome();if(window._dc&&$('#drawer').classList.contains('open'))renderDTab(window._dc);};
    $('#fxp').onchange=e=>{store.set('fxp',e.target.checked?'1':'0');if(e.target.checked)extLoad().then(fxRefresh);else fxRefresh();};
    if(fxOn())extLoad().then(fxRefresh);}
  $('#optCcy').onclick=e=>{const b=e.target.closest('button');if(!b)return;st.ccy=b.dataset.v;store.set('ccy',st.ccy);refreshAll();if(st.tab==='home')renderHome();if(window._dc&&$('#drawer').classList.contains('open'))renderDTab(window._dc);};
  $('#optMode').onclick=e=>{const b=e.target.closest('button');if(!b)return;const r=document.documentElement,m=b.dataset.v;
    if(m==='auto'){delete r.dataset.theme;store.remove('theme');}else{r.dataset.theme=m;store.set('theme',m);}
    markMode();if(st.tab==='map')renderMap();if(st.tab==='home')renderHome();};
  $('#setp').querySelectorAll('[data-csv]').forEach(b=>b.onclick=()=>{const v=b.dataset.csv;if(v==='watch')exportWatch();else if(v==='list')exportCSV(null,st.idx);else exportCSV(ALL.filter(c=>inIx(c,v)),v);});
  $('#presets').onclick=e=>{const b=e.target.closest('.chip');if(!b)return;if(b.dataset.f){goFlt(b.dataset.f);chipsDraw();return;}const wasF=st.flt;st.crit=[];st.flt='';CR.rows=null;CR.v++;CR.f=1;if(wasF)goList('all');st.preset=st.preset===b.dataset.k?'':b.dataset.k;document.querySelectorAll('#presets .chip').forEach(x=>x.classList.toggle('on',x.dataset.k===st.preset));st.nav=st.preset?'preset:'+st.preset:st.theme?'theme:'+st.theme:'list:all';$('#ptitle').textContent=ixT()+listTitle();markSide();renderTable();};
  $('#q').oninput=e=>{st.q=e.target.value;renderTable()};
  $('#fTheme').onchange=e=>setTheme(e.target.value);
  [['#fSector','sector'],['#fCountry','country'],['#fPea','pea'],['#fSignal','signal'],['#fGrade','grade'],['#fMoat','moat'],['#fAI','ai'],['#fCap','cap']].forEach(([id,k])=>$(id).onchange=e=>{st[k]=e.target.value;renderTable()});
  $('#view').onchange=e=>{st.view=e.target.value;if(!viewCols().includes(st.sort)){st.sort=st.view==='risk'?'perf_1y':'mcap';st.dir=-1}renderTable()};
  document.querySelectorAll('.fidx').forEach(s=>s.onchange=e=>{setIdx(e.target.value);$('#ptitle').textContent=st.watch?listTitle():ixT()+(st.tab==='list'?listTitle():TTITLE[st.tab]||'');writeHash();});
  $('#tbl thead').onclick=e=>{if(e.target.closest('.qi'))return;const th=e.target.closest('th[data-k]');if(!th)return;const k=th.dataset.k;if(st.sort===k)st.dir*=-1;else{st.sort=k;st.dir=['ticker','sector','country','tnote'].includes(k)?1:((G[k]||{}).dir===-1?1:-1)}renderTable()};
  $('#tbl tbody').onclick=e=>{if(e.target.closest('[data-cmp],[data-wl],[data-note]'))return;const tr=e.target.closest('tr[data-id]');if(tr)openDetail(tr.dataset.id)};
  $('#snav').onclick=e=>{const a=e.target.closest('a[data-nav]');if(a){e.preventDefault();navTo(a.dataset.nav);}};
  $('#burger').onclick=()=>toggleSide(); $('#sideOv').onclick=()=>document.body.classList.remove('sideopen');
  if(store.get('sidecol')&&!matchMedia('(max-width:900px)').matches) document.body.classList.add('sidecol');
  $('#gq').oninput=gsearch; $('#gq').onfocus=gsearch;
  document.addEventListener('keydown',ckKey);
  $('#ckIn').oninput=()=>{CKI=0;ckRender();};
  $('#ckIn').onkeydown=e=>{
    if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();ckMove(e.key==='ArrowDown'?1:-1);}
    else if(e.key==='Home'&&e.ctrlKey||e.key==='PageUp'){e.preventDefault();ckMove(-CKI);}
    else if(e.key==='Enter'){e.preventDefault();ckGo(CKR[CKI]);}
    else if(e.key==='Escape'){e.preventDefault();e.stopPropagation();ckClose();}};
  $('#ckList').onclick=e=>{const li=e.target.closest('li[data-i]');if(li)ckGo(CKR[+li.dataset.i]);};
  $('#cmdk').onclick=e=>{if(e.target.id==='cmdk')ckClose();};
  $('#gq').onkeydown=e=>{const box=$('#gres'),items=[...box.querySelectorAll('a')];let i=items.findIndex(x=>x.classList.contains('on'));
    if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();if(!items.length)return;i=(i+(e.key==='ArrowDown'?1:-1)+items.length)%items.length;items.forEach((x,j)=>x.classList.toggle('on',j===i));}
    else if(e.key==='Enter'&&st.tab==='list'&&!items.length&&window._rows&&_rows.length&&$('#gq').value){e.preventDefault();openDetail(_rows[0].id);}
    else if(e.key==='Enter'){e.preventDefault();if(items[i]){openDetail(items[i].dataset.open);$('#gq').value='';box.style.display='none';$('#gq').blur();}}
    else if(e.key==='Escape'){box.style.display='none';$('#gq').blur();}};
  document.addEventListener('click',e=>{
    if(critClick(e)||colClick(e)||alClick(e))return;
    const nb=e.target.closest('[data-note]'); if(nb){e.preventDefault();noteOpen(nb.dataset.note);return;}
    if(e.target.closest('[data-note-x]')||e.target.id==='noteDlg'){noteClose();return;}
    if(e.target.closest('[data-note-del]')){noteSave('');return;}
    const ar=e.target.closest('[data-alreset]'); if(ar){const by={...alCfg().by};delete by[ar.dataset.alreset];AL.edit='';alSave({by},true);renderAl();return;}
    const ph=e.target.closest('[data-push]'); if(ph){pushDo(ph.dataset.push);return;}
    const wb=e.target.closest('[data-wl]'); if(wb){e.preventDefault();toggleWL(wb.dataset.wl);return;}
    if(e.target.closest('[data-wl-csv]')){exportWatch();return;}
    if(e.target.closest('[data-wl-clear]')){if(confirm('Retirer les '+WL.size+' sociétés de votre liste ? (cette action ne peut pas être annulée)'))wlClear();return;}
    const cb=e.target.closest('[data-cmp]'); if(cb){e.preventDefault();const inAdd=cb.closest('#cmpRes');toggleCmp(cb.dataset.cmp);if(inAdd&&$('#cmpQ'))$('#cmpQ').focus();return;}
    if(e.target.closest('[data-nav-cmp]')){st.nav='compare';switchTab('compare');return;}
    if(e.target.closest('#acctBtn,[data-acct-open]')){e.preventDefault();acctOpen();return;}
    const ac=e.target.closest('[data-acct]'); if(ac){e.preventDefault();acctAction(ac.dataset.acct);return;}
    const am=e.target.closest('[data-amode]'); if(am){e.preventDefault();ACCT.mode=am.dataset.amode;ACCT.err='';ACCT.msg='';acctRender();const i=$('#acctDlg input');if(i)i.focus();return;}
    if(e.target.id==='acctDlg'){acctClose();return;}
    const pt=e.target.closest('[data-pft]'); if(pt){e.preventDefault();st.pft=pt.dataset.pft;store.set('pft',st.pft);PF.msg='';PF.err='';renderPF();return;}
    const pa=e.target.closest('[data-pfadd]'); if(pa){e.preventDefault();pfAddFor(pa.dataset.pfadd);return;}
    const pe=e.target.closest('[data-pfedit]'); if(pe){const o=PF.data.ops.find(x=>x.id===pe.dataset.pfedit);if(o){PF.form={...o,f:o.f||''};PF.msg='';PF.err='';renderPF();window.scrollTo({top:0,behavior:'smooth'});}return;}
    const padj=e.target.closest('[data-pfadj]'); if(padj){PF.form=null;PF.msg='';PF.err='';pfPut(PF.data.ops.map(o=>{if(o.id!==padj.dataset.pfadj)return o;const {a,...x}=o;return padj.checked?{...x,a:1}:x;}));renderPF();return;}
    const pd=e.target.closest('[data-pfdel]'); if(pd){const o=PF.data.ops.find(x=>x.id===pd.dataset.pfdel),c=o&&BYID[o.sid];
      if(o&&confirm(`Supprimer cette opération (${o.t==='B'?'achat':'vente'} de ${fr(o.q,o.q%1?3:0)} ${dv(c?c.ticker:o.sid)} du ${dfr(o.d)}) ?`)){pfPut(PF.data.ops.filter(x=>x.id!==o.id));PF.msg='Opération supprimée.';PF.err='';renderPF();}return;}
    if(e.target.closest('[data-pfcancel]')){PF.form=null;PF.err='';renderPF();return;}
    if(e.target.closest('[data-pfexport]')){pfExport();return;}
    const ng=e.target.closest('[data-nav-go]'); if(ng){e.preventDefault();navTo(ng.dataset.navGo);return;}
    if(e.target.closest('[data-cmp-clear]')){CMP=[];saveCmp();syncCmp();return;}
    const rg=e.target.closest('[data-cmprange]'); if(rg){st.cmpRange=+rg.dataset.cmprange;const el=$('#cmpChart');if(el)el.innerHTML=cmpChart(CMP.map(id=>BYID[id]));return;}
    const nv=e.target.closest('#tab-home [data-nav]'); if(nv){e.preventDefault();navTo(nv.dataset.nav);return;}
    const o=e.target.closest('[data-open]'); if(o){e.preventDefault();openDetail(o.dataset.open);if(o.closest('#gres')){$('#gq').value='';$('#gres').style.display='none';}return;}
    const hb=e.target.closest('.hseg button'),hk=hb&&hb.closest('[data-hk]'); if(hb&&hk&&!hb.disabled&&window._dc){const k=hk.dataset.hk,cur=hvGet(st.hv,k);st.hv[k]=hb.dataset.hper?{...cur,p:hb.dataset.hper}:{...cur,s:+hb.dataset.hspan};store.set('hv',JSON.stringify(st.hv));
      const h=histPart(k,window._dc);document.querySelectorAll(`#dbody [data-hk="${k}"],#zoom [data-hk="${k}"]`).forEach(x=>x.outerHTML=h);return;}
    if(e.target.closest('.zclose')||e.target.id==='zoom'){closeZoom();return;}
    // toucher une couleur dans le graphique agrandi : infobulle (au doigt, il n'y a pas de survol)
    const tt=e.target.closest('#zoom [data-tr]'); if(tt){const f=TTR[+tt.dataset.tr];if(f)showTip(e,f(+tt.dataset.i,+tt.dataset.j));return;}
    if(e.target.closest('#zoom')) hideTip();
    const zc=e.target.closest('#dbody .chartc:not(.nozoom),#dbody .zoomable'); if(zc&&!e.target.closest('button,a,select,input,.hseg')){openZoom(zc);return;}
    const d=e.target.closest('[data-dtab]'); if(d&&window._dc){e.preventDefault();st.dtab=d.dataset.dtab;renderDTab(window._dc);writeHash();return;}
    if(!e.target.closest('.gsearch')) $('#gres').style.display='none';
  });
  $('#mapMetric').onchange=renderMap; $('#ov').onclick=closeDetail;
  document.addEventListener('keydown',e=>{if(e.key==='Escape'){if($('#colDlg').classList.contains('open'))colClose();else if($('#noteDlg').classList.contains('open'))noteClose();else if($('#acctDlg').classList.contains('open'))acctClose();else if($('#pg').classList.contains('open'))pgClose();else if($('#zoom').classList.contains('open'))closeZoom();else if(!$('#setp').classList.contains('open'))closeDetail();}});
  document.addEventListener('keydown',trapTab); document.addEventListener('keydown',kbdOpen);
  kbdify(document.body); new MutationObserver(ms=>{for(const m of ms)for(const n of m.addedNodes)if(n.nodeType===1)kbdify(n);}).observe(document.body,{childList:true,subtree:true});
  addEventListener('beforeprint',showAllRows);
  addEventListener('scroll',()=>{if(st.tab==='list')nearMore();},{passive:true,capture:true});
  matchMedia('(max-width:700px)').addEventListener('change',()=>{if(st.tab==='list')renderTable();});
  document.addEventListener('submit',e=>{const f=e.target.closest('[data-aform]');if(f){e.preventDefault();acctSubmit(f.dataset.aform,f);}
    if(e.target.closest('[data-cform]')){e.preventDefault();critSubmit(e.target);return;}if(e.target.closest('[data-colform]')){e.preventDefault();colSave(e.target);return;}if(e.target.closest('[data-thform]')){e.preventDefault();thSubmit(e.target);return;}
    if(e.target.closest('[data-noteform]')){e.preventDefault();noteSave($('#noteTx').value);return;}
    const pf=e.target.closest('[data-pfform]');if(pf){e.preventDefault();pfSubmit(pf);}});
  document.addEventListener('input',e=>{if(e.target.id==='noteTx')noteLeft();if(e.target.matches('#crit [data-cb]')){clearTimeout(CR.t);CR.t=setTimeout(()=>{if(!document.querySelector('#crit .crow'))return;critRead();critTitle();renderTable();},120);}});
  $('#crit').addEventListener('change',e=>{const x=e.target;if(x.matches('[data-cadd]')&&x.value){clearTimeout(CR.t);critRead();const n=CR.rows.length;if(n<12)critSet([...CR.rows,[x.value,x.value==='sk_new'?1:null,null]],`#crit [data-ci="${n}"] input,#crit [data-cadd]`);}
    else if(x.matches('[data-ck]')){clearTimeout(CR.t);const i=+x.closest('.crow').dataset.ci,k=x.value;critRead();const R=CR.rows.map((r,j)=>j===i?[k,k==='sk_new'?1:null,null]:r);critSet(R,`#crit [data-ci="${i}"] input`);}});
  $('#colDlg').addEventListener('change',e=>{const x=e.target;if(x.matches('[data-coladd]')&&x.value){CD.c.push(x.value);colDraw('#colDlg [data-coladd]');const l=$('#colDlg .clist');l.scrollTop=l.scrollHeight;}});
  document.addEventListener('change',e=>{if(st.tab==='al'&&alChange(e))return;if(e.target.id==='pfIx'){store.set('pf_ix',e.target.value);renderPF();const w=()=>$('#pfIx')?$('#pfIx').focus():0;setTimeout(w,80);return;}if(e.target.matches('[data-pfimport]')&&e.target.files[0]){pfImport(e.target.files[0]);e.target.value='';}});
  document.addEventListener('input',e=>{const i=e.target;if(!i.matches('[data-pfform] input[name=sid]'))return; // titre choisi : devise affichée et dernier cours proposé
    const c=pfFind(i.value),f=i.form;$('#pfCcy').textContent=c?pfCcy(c):'';if(c&&f&&!f.p.value&&c.last_px)f.p.value=String(c.last_px).replace('.',',');});
  $('#fBtn').onclick=()=>{const b=$('#fBtn').closest('.bar');b.classList.toggle('open');const o=b.classList.contains('open');$('#fBtn').classList.toggle('on',o);$('#fBtn').setAttribute('aria-expanded',o);};
  const saved=pick(store.get('theme'),['light','dark'],''); if(saved) document.documentElement.dataset.theme=saved;
  let TIPPIN=false;
  const pinTip=q=>{const el=q.closest('[data-g]'),h=el&&tipHTML(el.dataset.g,el.dataset.c?BYID[el.dataset.c]:null);if(!h)return false;const r=q.getBoundingClientRect();showTip({clientX:r.left,clientY:r.bottom},h);TIPPIN=true;return true;};
  document.addEventListener('click',e=>{const q=e.target.closest('.qi');if(q&&pinTip(q)){e.preventDefault();e.stopPropagation();return;}if(TIPPIN){TIPPIN=false;hideTip();}},true);
  document.addEventListener('keydown',e=>{if((e.key==='Enter'||e.key===' ')&&e.target.matches&&e.target.matches('.qi')){e.preventDefault();pinTip(e.target);}else if(e.key==='Escape'&&TIPPIN){TIPPIN=false;hideTip();}});
  document.addEventListener('mousemove',e=>{const tr=e.target.closest('[data-tr]');if(tr){const f=TTR[+tr.dataset.tr];if(f){showTip(e,f(+tr.dataset.i,+tr.dataset.j));return;}}
    const el=e.target.closest('[data-g]');if(!el){if(!TIPPIN&&!e.target.closest('.tm-cell,#chHit'))hideTip();return;}
    const h=tipHTML(el.dataset.g,el.dataset.c?BYID[el.dataset.c]:null);if(h)showTip(e,h);});
  // définition d'une colonne : survol du titre ; clic droit ou appui long quand il n'y a pas de survol
  $('#tbl thead').addEventListener('contextmenu',e=>{const th=e.target.closest('th[data-g]');if(th&&pinTip(th))e.preventDefault();});
  /*SIDEPEEK>*/
  $('#sideHot').addEventListener('mouseenter',()=>{if(document.body.classList.contains('dopen'))document.body.classList.add('sidepeek');});
  $('#side').addEventListener('mouseleave',()=>document.body.classList.remove('sidepeek'));
  document.addEventListener('mousemove',e=>{if(document.body.classList.contains('sidepeek')&&e.clientX>$('#side').offsetWidth+24)document.body.classList.remove('sidepeek');},{passive:true});
  $('#side').addEventListener('click',e=>{if(document.body.classList.contains('dopen')&&e.target.closest('a'))closeDetail();},true);
  /*<SIDEPEEK*/
  addEventListener('resize',()=>{clearTimeout(window._rz);window._rz=setTimeout(()=>{if(st.tab==='home')renderHome();},200);if(st.tab==='map')renderMap();if($('#drawer').classList.contains('open')&&window._dc&&!CH.live)drawChart(window._dc)});
  tgtNow(ALL);renderMethod(); refreshAll(); switchTab('home');
  requestAnimationFrame(()=>setTimeout(sparkLoad,0));setTimeout(sparkLoad,1500); // après le premier affichage (un onglet caché n'a pas d'image à dessiner)
  if(DATA.split&&window.__fetchJSON){ // cartes en continu (mode site seulement)
    const poll=()=>{if(document.hidden)return;window.__fetchJSON('data/live.json',Date.now()).then(d=>{if(liveApply(d,liveMap()))liveShow();}).catch(()=>{});};
    poll();setInterval(poll,5*60e3);document.addEventListener('visibilitychange',()=>{if(!document.hidden)poll();});
  }
  $('#shareBtn').onclick=copyLink;
  $('#forgetBtn').onclick=forgetDevice;
  if(featOn('alerts')&&(WL.size||(PF.data&&PF.data.ops.length)||store.get('screenx_session')))setTimeout(()=>alLoad().then(()=>{if(alCount()){buildSide();markSide();}},()=>{}),1500); // pastille du menu, après l'affichage
  acctBoot(); // lit d'abord un éventuel retour de lien e-mail (#access_token=…) et le retire de l'adresse
  const h0=decodeState(location.hash); HASH_LOCK=false;
  if(Object.keys(h0).length) applyState(h0);
  addEventListener('hashchange',()=>applyState(decodeState(location.hash)));
}
// libellés de données (secteurs, pays) : traduits par leurs tables, sans entrée à maintenir dans le dictionnaire
const i18nGo=()=>{if(LANG==='en'){for(const [f,e] of Object.entries(SECTOR_EN))if(!(f in I18N.en))I18N.en[f]=e;for(const [f,e] of Object.entries(COUNTRY_EN))if(!(f in I18N.en))I18N.en[f]=e;}init();};
// anglais : dictionnaire chargé à la demande (mode site), avant le premier affichage ; intégré à la page en fichier unique
if(LANG==='en'&&!Object.keys(I18N.en).length&&DATA.split&&window.__fetchJSON) window.__fetchJSON('data/i18n/en.json',DATA.generated).then(d=>{Object.assign(I18N.en,d||{});},()=>{}).then(i18nGo);
else i18nGo();
