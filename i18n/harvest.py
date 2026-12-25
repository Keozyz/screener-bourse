"""Recense les textes d'interface affichés par le site local (web/, update_data.py --html-only), pour le dictionnaire anglais.

Parcourt dans Chrome headless les pages, les vues de la liste, les onglets de plusieurs fiches, les infobulles « ? »,
les paramètres, la palette… et note chaque texte affiché (nombres et dates remplacés par {0}, {1}…, comme tr()).
Les textes de données (noms, tickers, lieux, textes marqués .notr) sont écartés.

Usage : .venv/bin/python i18n/harvest.py [--lang en]    -> i18n/harvest.json (fr) ou i18n/missing_en.json (en)
En anglais, ne garde que les textes encore en français (clés absentes du dictionnaire).
"""
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests"))
from chrome import Chrome, served  # noqa: E402

COLLECT = r"""(tag=>{window.__H=window.__H||{};const H=window.__H;
const skip=new Set(window.__DATA_TXT||[]);
const add=s=>{if(!s)return;s=String(s).replace(/\s+/g,' ').trim();if(!s||!/\p{L}/u.test(s)||skip.has(s))return;const k=i18nKey(s)[0];if(skip.has(k))return;
  const e=H[k]||(H[k]={n:0,ex:s,v:[]});e.n++;if(e.v.length<3&&!e.v.includes(tag))e.v.push(tag);};
const w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT|NodeFilter.SHOW_ELEMENT,{acceptNode:n=>n.nodeType===1&&n.matches(I18N_SKIP)?NodeFilter.FILTER_REJECT:NodeFilter.FILTER_ACCEPT});
let n;while((n=w.nextNode())){if(n.nodeType===3)add(n.nodeValue);else for(const a of I18N_ATTR){const v=n.getAttribute(a);if(v)add(v);}}
add(document.title);return Object.keys(H).length;})"""

# textes de données à ne pas traduire : noms, tickers, symboles, lieux, industries (déjà dans la langue choisie)
DATA_TXT = r"""window.__DATA_TXT=[].concat(...ALL.map(c=>[c.name,c.ticker,c.id,placeName(c.hq,c.country,LANG),indName(c.industry,LANG),
  c.ticker+' · '+c.name,c.long_name]).filter(Boolean),...ETFS.map(c=>[c.name,c.ticker,c.id,c.idx,c.ticker+' · '+c.name,c.id+' — '+c.name].filter(Boolean)),...NEWS.map(it=>[it.t,it.s,it.d]),Object.values(DATA.indices||{}));true"""


def main(lang="fr"):
    out = {}
    with served(ROOT) as base, Chrome(1440, 1000) as ch:
        pre = "localStorage.clear();localStorage.setItem('feat_i18n','1');localStorage.setItem('lang','%s');" % lang
        ch.goto(base + "/web/index.html", "true")
        ch.js(pre + "true")
        ready = "typeof ALL!=='undefined'&&ALL.length>1000&&typeof renderHome==='function'&&document.querySelector('#tab-home .icard')"
        ch.goto(base + "/web/index.html", ready)
        ch.js(DATA_TXT)
        col = lambda tag: ch.js(f"({COLLECT})({json.dumps(tag)})")
        settle = lambda: time.sleep(0.25)
        col("accueil")
        for t in ("news", "method", "wn", "pf", "compare"):
            ch.js(f"switchTab('{t}');true"); settle(); col(t)
        ch.js("goWatch();true"); settle(); col("ma liste vide")
        for ix in ("SP500", "STOXX600"):
            ch.js(f"navTo('{ix}/map');true"); settle(); col("carte")
            for m in ch.js("[...document.querySelectorAll('#mapMetric option')].map(o=>o.value)"):
                ch.js(f"$('#mapMetric').value='{m}';renderMap();true"); col("carte " + m)
            ch.js(f"navTo('{ix}/sectors');true"); settle(); col("secteurs")
            ch.js(f"navTo('{ix}/list:all');true"); settle()
            for v in ch.js("Object.keys(VIEWS)"):
                ch.js(f"st.view='{v}';$('#view').value='{v}';renderTable();true"); col("liste " + v)
            for p in ch.js("PRESETS.map(p=>p.k)"):
                ch.js(f"navTo('{ix}/preset:{p}');true"); col("sélection " + p)
            for th in ch.js("THEMES.map(t=>t.id)"):
                ch.js(f"navTo('{ix}/theme:{th}');true"); col("thème " + th)
            ch.js("st.view='essential';$('#view').value='essential';true")
        ch.js("switchTab('themes');true"); settle(); col("thèmes")
        # fiches : grandes sociétés US et européennes, banque, assureur, foncière
        ids = ch.js("""(()=>{const pick=f=>ALL.filter(f).sort((a,b)=>(b.mcap||0)-(a.mcap||0))[0];
          return [pick(c=>c.id==='AAPL'),pick(c=>c.id==='MC.PA'),pick(c=>c.sector==='Finance'&&/Bank/.test(c.industry||'')),
            pick(c=>/Insurance/.test(c.industry||'')&&c.index==='STOXX600'),pick(c=>c.sector==='Immobilier'),pick(c=>c.sector==='Énergie'),
            pick(c=>c.index==='STOXX600'&&c.sector==='Santé'),pick(c=>c.sector==='Services publics')].filter(Boolean).map(c=>c.id)})()""")
        tabs = ch.js("DTABS.map(d=>d[0])")
        for cid in ids:
            ch.js(f"openDetail('{cid}');true")
            ch.wait("document.querySelector('#drawer').classList.contains('open')")
            time.sleep(0.8)
            for tb in tabs:
                ch.js(f"st.dtab='{tb}';renderDTab(window._dc);true"); time.sleep(0.5); col(f"fiche {cid} {tb}")
            for r in ("2a", "10a"):
                ch.js(f"st.dtab='gen';renderDTab(window._dc);CH.range='{r}';drawChart(window._dc);true"); time.sleep(0.3); col("graphique " + r)
            ch.js("CH.range='1a';CH.type='l';drawChart(window._dc);CH.type='k';true"); col("graphique ligne")
            ch.js("closeDetail();true"); time.sleep(0.3)
        # infobulles : toutes les définitions, avec et sans société
        ch.js("""(()=>{const b=document.createElement('div');b.id='__tips';document.body.appendChild(b);const c=BYID['AAPL']||ALL[0];
          b.innerHTML=Object.keys(G).map(k=>{try{return (tipHTML(k,null)||'')+(tipHTML(k,c)||'');}catch(e){return ''}}).join('');return true})()""")
        col("infobulles")
        ch.js("document.querySelector('#__tips').remove();true")
        ch.js("$('#setp').classList.add('open');document.querySelectorAll('#setp [hidden]').forEach(e=>e.hidden=false);true"); col("paramètres"); ch.js("$('#setp').classList.remove('open');true")
        ch.js("acctOpen();true"); col("compte"); ch.js("acctClose();true")
        ch.js("ckOpen();true"); col("palette")
        ch.js("$('#ckIn').value='zzzz';ckRender();true"); col("palette vide")
        ch.js("ckClose();true")
        # comparateur et liste avec des sociétés, portefeuille d'exemple
        ch.js("['AAPL','MSFT','MC.PA'].forEach(id=>{if(BYID[id]&&!CMP.includes(id))toggleCmp(id)});switchTab('compare');true"); time.sleep(0.8); col("comparateur")
        ch.js("['AAPL','MC.PA'].forEach(id=>BYID[id]&&!WL.has(id)&&toggleWL(id));goWatch();true"); settle(); col("ma liste")
        ch.js("switchTab('wn');true"); settle(); col("quoi de neuf")
        # lot 2 : filtres d'actualités, comparaison sur le graphique, performances en euros, mode Avancé et Débutant
        ch.js("switchTab('news');st.nmine='1';st.ntype='res';st.nidx='SP500';renderNews();true"); time.sleep(1.5); col("actualités filtrées")
        ch.js("st.nmine=st.ntype=st.nidx='';renderNews();true")
        ch.js("openDetail('AAPL');true"); time.sleep(1)
        ch.js("$('#chCmpBtn').click();document.querySelector('[data-cmpk=idx]').click();$('#chCmpQ').value='micro';$('#chCmpQ').dispatchEvent(new Event('input'));true"); time.sleep(0.8); col("comparaison graphique")
        ch.js("$('#chartBox').focus();$('#chartBox').dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowLeft',bubbles:true}));true"); col("curseur clavier")
        ch.js("CH.cmp=[];closeDetail();localStorage.setItem('fxp','1');localStorage.setItem('ccy','EUR');st.ccy='EUR';extLoad().then(()=>{refreshAll();openDetail('AAPL');});true"); time.sleep(1.5); col("performances en euros")
        ch.js("navTo('SP500/list:all');true"); settle(); col("liste en euros")
        ch.js("closeDetail();localStorage.setItem('fxp','0');true")
        # lot 3 : résultats, concurrents, dilution, dividendes sur des sociétés variées, calendriers
        ch.js("localStorage.setItem('ccy','USD');st.ccy='USD';true")
        for cid in ("NVDA", "NESN.SW", "JPM", "T", "AZN.L", "VOD.L", "SOF.BR", "BNP.PA"):
            if ch.js(f"!!BYID['{cid}']"):
                ch.js(f"openDetail('{cid}','res');true"); ch.wait(f"window._dc&&_dc.id==='{cid}'&&st.dtab==='res'"); col("résultats " + cid)
                for tb in ("gen", "health"):
                    ch.js(f"st.dtab='{tb}';renderDTab(window._dc);true"); time.sleep(0.4); col(f"lot 3 {cid} {tb}")
        ch.js("closeDetail();st.cview='w';st.cday=TODAY;navTo('cal');true"); col("calendrier semaine")
        ch.js("st.cview='m';st.cday='2027-01-28';renderCal();true"); col("calendrier mois")
        ch.js("st.cview='w';renderCal();true"); col("calendrier semaine de résultats")
        ch.js("st.cday='2031-01-01';renderCal();st.cday=TODAY;true"); col("calendrier vide")
        ch.js("navTo('divs');true"); col("dividendes")
        ch.js("st.fund='';navTo('funds');true"); col("grands fonds")
        ch.js("openFund('viking');true"); ch.wait("document.querySelectorAll('#tab-funds .biztab').length>1"); col("page d'un fonds")
        ch.js("navTo('etf');true"); col("ETF"); ch.js("st.etq='zzzz';renderEtf();true"); col("ETF vide"); ch.js("st.etq='';true")
        for cid in ("CSPX.L", "CW8.PA", "VWCE.DE", "PE500.PA", "SGLN.L", "BND", "SPY", "ESE.PA", "JEPI", "IBIT", "EMB"):
            for tb in ("gen", "hold"):
                ch.js(f"openDetail('{cid}','{tb}');true"); ch.wait(f"window._dc&&_dc.id==='{cid}'&&st.dtab"); time.sleep(0.3); col(f"ETF {cid} {tb}")
        # plein graphique : panneau des indicateurs, tous les modèles, recherche sans résultat
        ch.js("openDetail('AAPL','gen');true"); time.sleep(.4); ch.js("pgOpen(BYID.AAPL);true"); time.sleep(.4); col("plein graphique")
        ch.js("PG.on=taSet(Object.keys(TAI));pgSide();pgAsk();true"); time.sleep(.6); col("plein graphique, tous les indicateurs")
        ch.js("pgIv('m');pgMark();pgSide();pgAsk();PG.q='zzzz';pgSide();true"); time.sleep(.4); col("plein graphique, vide"); ch.js("PG.q='';pgClose();true")
        ch.js("closeDetail();ovSet([]);navTo('etfx');true"); col("chevauchement vide")
        ch.js("ovSet(['CSPX.L','CW8.PA','VT']);true"); ch.wait("document.querySelector('.ovm')"); col("chevauchement"); ch.js("ovSet([]);true")
        ch.js("st.simid='';navTo('sim');true"); col("simulateur vide")
        ch.js("openSim('AAPL');true"); ch.wait("document.querySelector('#simR .ktiles')"); col("simulateur")
        ch.js("SIMF.reinv=false;SIMF.pct=1;renderSim();true"); ch.wait("document.querySelector('#simR .ktiles')"); col("simulateur frais")
        ch.js("SIMF.init=SIMF.monthly=0;renderSim();true"); col("simulateur sans montant"); ch.js("SIMF.init=1000;true")
        # filtres chiffrés, vues, seuils
        ch.js("navTo('SP500/preset:garp');true"); settle(); col("critères repliés")
        ch.js("$('#critBtn').click();true"); settle(); col("critères")
        ch.js("critSet([...CR.rows,['sk_new',1,null],['mcap',1,null],['insb',.01,null]]);true"); col("critères modifiés")
        ch.js("document.querySelector('[data-cact=new]').click();true"); col("nom du filtre")
        ch.js("$('#critAct input').value='ZZ1';$('#critAct form button').click();true"); settle(); col("filtre enregistré")
        ch.js("critSet(CR.rows.slice(0,2));true"); col("filtre modifié"); ch.js("document.querySelector('[data-cact=upd]').click();true"); col("filtre mis à jour")
        ch.js("$('#colBtn').click();$('#colDlg input').value='ZZ1';true"); col("colonnes"); ch.js("$('#colDlg form .abtn').click();$('#colBtn').click();true"); col("colonnes d'une vue"); ch.js("colClose();true")
        ch.js("svPut('',{k:'t',id:'AAPL',o:'>',p:500,d:TODAY,a:1});svPut('',{k:'t',id:'AAPL',o:'<',p:50,d:TODAY,a:1});navTo('al');true"); ch.wait("AL.f"); col("seuils")
        for v in ("zzzz|1", "AAPL|-1", "AAPL|500"):
            ch.js("(()=>{const f=$('[data-thform]'),v='%s'.split('|');f.t.value=v[0];f.o.value='>';f.p.value=v[1];thSubmit(f);})();true" % v); col("seuil refusé")
        # lot 7 : notes et alertes (compte fictif, aucun appel réseau)
        ch.js("['AAPL','MSFT','CSPX.L'].forEach(i=>WL.has(i)||toggleWL(i));NOTE_ID='AAPL';noteSave('ZZ1');NOTE_ID='CSPX.L';noteSave('ZZ1');true"); col("ajout à la liste")
        ch.js("navTo('watch');true"); col("liste avec notes"); ch.js("navTo('wn');true"); col("quoi de neuf avec notes")
        ch.js("openDetail('AAPL');true"); time.sleep(0.4); col("fiche avec note"); ch.js("noteOpen('AAPL');true"); col("note"); ch.js("noteClose();closeDetail();true")
        ch.js("navTo('al');true"); ch.wait("AL.f"); time.sleep(0.3); col("alertes")
        ch.js("AL.f=[['res','AAPL','2026-12-18',null,9e9],['exp','AAPL','2026-12-18',1,9e9],['exp','MSFT','2026-12-18',0,9e9],['div','AAPL','2026-12-18','2026-12-22',9e9],"
              "['ins','AAPL','2026-12-18',[1,50000],9e9],['ins','MSFT','2026-12-18',[2,5e6],9e9],['ma','AAPL','2026-12-18',1,9e9],['ma','MSFT','2026-12-18',-1,9e9],['mv','AAPL','2026-12-18',-.06,9e9],['th','AAPL','2026-12-18',[1,500,'USD'],9e9,'AAPL','a'],['th','AAPL','2026-12-18',[-1,50,'USD'],9e9,'AAPL','b'],['in','AAPL','2026-12-18','ZZ1',9e9,'AAPL','c'],['out','MSFT','2026-12-18','ZZ1',9e9,'MSFT','c']];"
              "store.set('al_seen','1');AL.edit='AAPL';renderAl();true"); col("alertes, tous les types")
        ch.js("AL.f=[];renderAl();true"); col("alertes vides")
        ch.js("AL.msg='Alerte de test envoyée.';AL.err='Autorisation refusée : aucune notification ne sera envoyée.';renderAl();AL.msg=AL.err='';WL.clear();AL.ids=null;true"); col("messages d'alerte")
        ch.js("renderAl();true"); col("alertes sans titre")
        ch.js("CMP=['CSPX.L','CW8.PA'];switchTab('compare');true"); time.sleep(0.5); col("comparateur ETF")
        ch.js("CMP=['CSPX.L','AAPL'];renderCompare();true"); time.sleep(0.5); col("comparateur mixte"); ch.js("CMP=['AAPL','MSFT'];true")
        ch.js("toggleWL('CSPX.L');goWatch();true"); settle(); col("ma liste avec ETF")
        ch.js("st.cmine='pf';renderDivs();true"); col("dividendes vides"); ch.js("st.cmine='';true")
        ch.js("""PF.data=pfNorm({v:1,u:1,ops:[{t:'B',sid:'AAPL',q:10,p:150,f:1,d:'2025-03-03'},{t:'B',sid:'MC.PA',q:5,p:600,f:2,d:'2025-06-02'},{t:'B',sid:'CW8.PA',q:3,p:500,f:0,d:'2025-07-01'},{t:'B',sid:'VWCE.DE',q:3,p:130,f:0,d:'2025-07-01'},
          {t:'S',sid:'AAPL',q:2,p:200,f:1,d:'2026-02-02'}]});PF.hist=null;switchTab('pf');true""")
        time.sleep(1.5); col("portefeuille")
        for k in ch.js("PFT.map(x=>x[0])"):
            ch.js(f"st.pft='{k}';renderPF();true"); time.sleep(0.6); col("portefeuille " + k)
        ch.js("PF.form={t:'B',sid:'',q:'',p:'',f:'',d:TODAY};st.pft='ops';renderPF();true"); time.sleep(0.3); col("portefeuille formulaire")
        # infobulles des métriques pour des sociétés variées (les états dépendent de la valeur)
        ch.js("""(()=>{const b=document.createElement('div');b.id='__tips';document.body.appendChild(b);
          const S=ALL.filter((c,i)=>i%9===0);b.innerHTML=S.map(c=>Object.keys(G).map(k=>{try{return tipHTML(k,c)||''}catch(e){return ''}}).join('')).join('');return true})()""")
        col("infobulles variées")
        ch.js("document.querySelector('#__tips').remove();true")
        out = ch.js("window.__H")
        miss = ch.js("[...I18N_MISS]") if lang == "en" else []
    if lang == "en":
        en = json.load(open(os.path.join(ROOT, "i18n", "en.json"), encoding="utf-8"))
        fr_like = ch_fr = None
        import re as _re
        FRW = _re.compile(r"[àâçéèêëîïôûùüÿœ]|\b(?:le|la|les|des|du|une?|et|ou|sur|dans|pour|par|avec|sans|est|sont|aux?|ces?|cette|qui|que)\b", _re.I)
        rest = {k: v for k, v in out.items() if FRW.search(k)}  # textes affichés encore en français
        json.dump({"miss": sorted(set(miss)), "rest": rest}, open(os.path.join(ROOT, "i18n", "missing_en.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
        print(len(miss), "textes manquants notés,", len(rest), "textes affichés encore en français")
    else:
        json.dump(out, open(os.path.join(ROOT, "i18n", "harvest.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(len(out), "textes")


if __name__ == "__main__":
    main("en" if "--lang" in sys.argv and sys.argv[-1] == "en" else "fr")
