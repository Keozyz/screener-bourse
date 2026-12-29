"""Fiche dense, plein graphique et menu Actions / ETF. Aucun accès réseau.

Les indicateurs calculés dans la page sont comparés aux formules de la collecte (pandas), sur une série fictive puis sur les données réelles."""
import json
import math
import os

import numpy as np
import pandas as pd
import pytest

import update_data as U
from chrome import Chrome, served
from jsengine import block, run

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
READY = "typeof ALL!=='undefined'&&ALL.length>1000&&document.querySelector('#tab-home .icard')"
need_web = pytest.mark.skipif(not os.path.exists(os.path.join(ROOT, "web", "index.html")), reason="page non construite")


def bars(n=320, seed=7):
    r = np.random.default_rng(seed)
    c = 100 * np.exp(np.cumsum(r.normal(.0004, .015, n)))
    o = c * (1 + r.normal(0, .006, n))
    h, l = np.maximum(o, c) * (1 + r.uniform(0, .01, n)), np.minimum(o, c) * (1 - r.uniform(0, .01, n))
    return pd.DataFrame({"o": o, "h": h, "l": l, "c": c, "v": r.integers(1000, 9000, n).astype(float)})


def same(js, ref, start, tol=1e-6):
    ref = list(ref)
    assert len(js) == len(ref)
    for i in range(start, len(ref)):
        assert js[i] is not None and math.isclose(js[i], ref[i], rel_tol=tol, abs_tol=1e-7), (i, js[i], ref[i])


def test_indicators_match_pandas():
    d = bars()
    c, h, l, v = d.c, d.h, d.l, d.v
    code = block("TA") + f"\nconst S={json.dumps({k: list(d[k]) for k in 'ohlcv'})};"
    r = run(code, """{sma:taSma(S.c,20),ema:taEma(S.c,21),sd:taSd(S.c,20),hi:taHi(S.h,55),rsi:taRSI(S.c,14),macd:taMACD(S.c,12,26,9),adx:taADX(S,14),mfi:taMFI(S,14),obv:taOBV(S),sto:taStochRaw(S.c,S.h,S.l,14),
      wma:taWma(S.c,10),cci:taCCI(S,20),vol:taVol(S.c,20,252),aroon:taAroon(S,25),chop:taChop(S,14)}""")
    same(r["sma"], c.rolling(20).mean(), 19)
    same(r["ema"], c.ewm(span=21, adjust=False).mean(), 20)
    same(r["sd"], c.rolling(20).std(), 19)
    same(r["hi"], h.rolling(55).max(), 54)
    assert r["sma"][18] is None and r["ema"][19] is None  # rien d'affiché tant que la période n'est pas complète
    same(r["rsi"], U.rsi(c), 150, 1e-3)
    m = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
    s = m.ewm(span=9, adjust=False).mean()
    same(r["macd"]["m"], m, 25)
    same(r["macd"]["s"], s, 33)
    same(r["macd"]["h"], m - s, 33)
    a, p, n, _ = U.adx(h, l, c)
    same(r["adx"]["a"], a, 200, 1e-3)
    same(r["adx"]["p"], p, 200, 1e-3)
    same(r["adx"]["m"], n, 200, 1e-3)
    tp = (h + l + c) / 3
    mf = tp * v
    up, dn = mf.where(tp > tp.shift(), 0).rolling(14).sum(), mf.where(tp < tp.shift(), 0).rolling(14).sum()
    same(r["mfi"], 100 - 100 / (1 + up / dn), 14)
    same(r["obv"], (np.sign(c.diff()).fillna(0) * v).cumsum(), 0)
    lo, hi = l.rolling(14).min(), h.rolling(14).max()
    same(r["sto"], 100 * (c - lo) / (hi - lo), 13)
    w = np.arange(1, 11)
    same(r["wma"], c.rolling(10).apply(lambda x: (x * w).sum() / w.sum(), raw=True), 9)
    ma = tp.rolling(20).mean()
    same(r["cci"], (tp - ma) / (.015 * tp.rolling(20).apply(lambda x: np.abs(x - x.mean()).mean(), raw=True)), 19)
    same(r["vol"], 100 * np.log(c).diff().rolling(20).std() * math.sqrt(252), 20)
    same(r["aroon"]["u"], h.rolling(26).apply(lambda x: 100 * (25 - (25 - (len(x) - 1 - np.argmax(x[::-1])))) / 25, raw=True), 25)
    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    same(r["chop"], 100 * np.log10(tr.rolling(14).sum() / (hi - lo)) / math.log10(14), 14)


def test_every_indicator_survives_odd_series():
    """Série courte, cours figé, volumes nuls : ni erreur, ni valeur infinie, jamais de valeur inventée."""
    code = block("TA") + block("TAI") + """
    const mk=(n,f)=>{const S={o:[],h:[],l:[],c:[],v:[],mo:[],py:252};for(let i=0;i<n;i++){const x=f(i);S.o.push(x);S.h.push(x*1.01);S.l.push(x*.99);S.c.push(x);S.v.push(0);S.mo.push(Math.floor(i/21));}S.bx=S.c.map(()=>null);return S;};
    const flat=mk(300,()=>50);flat.h=[...flat.c];flat.l=[...flat.c];const bad=[];
    for(const [nm,S] of [['un',mk(1,()=>10)],['cinq',mk(5,i=>10+i)],['plat',flat],['long',mk(700,i=>20+Math.sin(i/9)*4)]])for(const k of Object.keys(TAI)){
      try{const N=S.c.length;for(const s of TAI[k].f(S,taSet([k])[k],Math.floor(N/2),N-1))for(const a of [s.v,s.a,s.b].filter(Array.isArray)){if(a.length!==N)bad.push([nm,k,'longueur']);if(a.some(x=>x!==null&&!Number.isFinite(x)))bad.push([nm,k,'valeur']);}}
      catch(e){bad.push([nm,k,String(e)]);}}"""
    r = run(code, "{bad,n:Object.keys(TAI).length,m:Object.values(TAM).every(([t,L])=>L.every(k=>TAI[k]))}")
    assert r["bad"] == [] and r["n"] >= 50 and r["m"]


def test_stored_settings_are_checked():
    r = run(block("TA") + block("TAI"), """[taNorm({sma1:[9999],rsi:['<img>'],zzz:[1],macd:[5.4,20,3],constructor:[1]}),taNorm(null),taNorm([1]),taNorm('x')]""")
    assert r[0] == {"sma1": [20], "rsi": [14], "macd": [5, 20, 3]} and r[1:] == [{}, {}, {}]


def test_bars_window_and_months():
    code = "const nul=v=>v===null||v===undefined;" + block("PGS")
    r = run(code, """[pgClamp(-5,3,100),pgClamp(95,130,100),pgClamp(0,500,8),pgRows({d0:'2026-01-30',dt:[0,3,4],o:[1,null,5],h:[2,9,4],l:[1,9,6],c:[2,null,5],v:[1,2,3]}),
      pgMonths([[20483,1,3,1,2,10],[20484,2,5,2,4,10],[20485,4,4,3,3,10]]).length,pgMerge({d0:'2026-01-01',dt:[0,29],c:[7,8]},{d0:'2026-01-30',dt:[0],c:[9]}).map(x=>x[4])]""")
    assert r[0] == [0, 11] and r[1] == [64, 99] and r[2] == [0, 7]
    assert [x[4] for x in r[3]] == [2, 5] and all(x[2] >= max(x[1], x[4]) and x[3] <= min(x[1], x[4]) for x in r[3])  # séance sans clôture écartée
    assert r[4] in (1, 2) and r[5] == [7, 9]  # pas de séance en double au raccord


def test_collection_keeps_two_years_but_not_for_indices():
    d = bars(520)
    d.index = pd.bdate_range("2024-12-02", periods=520)
    df = d.rename(columns={"o": "Open", "h": "High", "l": "Low", "c": "Close", "v": "Volume"})
    ch = U.technicals(df, None)["chart"]
    assert len(ch["c"]) == 252 and len(ch["p"]["c"]) == 252 and set(ch["p"]) == {"d0", "dt", "o", "h", "l", "c", "v"}
    import datetime as D
    last = D.date.fromisoformat(ch["p"]["d0"]) + D.timedelta(days=ch["p"]["dt"][-1])
    assert last < D.date.fromisoformat(ch["d0"]) + D.timedelta(days=ch["dt"][0])
    assert "p" not in U.technicals(df.iloc[-240:], None)["chart"]
    assert '("w", "p")' in open(os.path.join(ROOT, "site_build.py"), encoding="utf-8").read()


@pytest.fixture(scope="module")
def page():
    with served(ROOT) as b, Chrome(1440, 900) as ch:
        ch.goto(b + "/web/index.html", READY)
        ch.js("localStorage.setItem('level','adv');true")
        ch.goto("about:blank", "true")
        ch.goto(b + "/web/index.html", READY)
        yield ch


def show(ch, cid, tab="gen"):
    ch.js(f"openDetail('{cid}','{tab}');true")
    ch.wait(f"window._dc&&_dc.id==='{cid}'&&st.dtab==='{tab}'&&document.querySelector('#drawer .dbody').children.length")


@need_web
def test_page_indicators_match_the_collection(page):
    """Recalculés à partir des bougies de la fiche, les indicateurs retombent sur ceux de la collecte."""
    show(page, "AAPL")
    r = page.js("""(()=>{const K=['from_high','from_low','range_pos','dist_res3m','dist_sup3m','dist_sma20','dist_sma50','dist_sma200','adx','rsi','stoch','willr','pct_b','atr_pct','mfi','vol_ratio','obv_trend','breakout55','trend','di_pos','macd_pos','ichimoku'];
      const c=BYID.AAPL,e={...c};K.forEach(k=>e[k]=null);const f=ttFill(e);return K.map(k=>[k,c[k],f[k]]);})()""")
    near = any(abs(a or 0) < .001 for k, a, b in r if k in ("dist_sma50", "dist_sma200"))
    for k, a, b in r:
        if k == "trend" and near:  # cours collé à une moyenne mobile : l'arrondi suffit à changer le libellé
            continue
        if isinstance(a, (int, float)) and not isinstance(a, bool):
            assert b is not None and abs(a - b) <= max(.02 * abs(a), .02), (k, a, b)
        else:
            assert a == b, (k, a, b)


@need_web
def test_dense_table(page):
    show(page, "AAPL")
    r = page.js("""(()=>{const T=[...document.querySelectorAll('.ttab .tt1')],b=document.querySelector('.ttab').getBoundingClientRect(),g=document.querySelector('#chartBox').getBoundingClientRect();
      return {n:T.length,empty:T.filter(x=>!x.children[1].textContent.trim()||/n\\.d\\.|—|NaN|undefined/.test(x.children[1].textContent)).length,cut:T.filter(x=>x.children[1].scrollWidth>x.children[1].clientWidth+1).length,
      nodef:T.filter(x=>!G[x.children[0].dataset.g]).map(x=>x.textContent),names:T.every(x=>/^Définition : ./.test(x.children[0].getAttribute('aria-label')||'')||x.children[0].getAttribute('role')==='button'),h:b.height,bot:g.bottom,gauges:document.querySelectorAll('#drawer .gauge').length}})()""")
    assert r["n"] >= 45 and r["empty"] == 0 and r["cut"] == 0 and r["nodef"] == [] and r["names"]
    assert r["h"] < 260 and r["bot"] <= 900 and r["gauges"] == 0  # tableau et graphique tiennent sur un écran 1440 × 900
    page.js("document.querySelector('.ttab [data-g=rsi]').click();true")
    page.wait("document.querySelector('#tip').style.display==='block'&&/RSI/.test(document.querySelector('#tip').textContent)")
    # une valeur absente : la ligne disparaît
    assert "ADX" not in page.js("techTable({...BYID.AAPL,adx:null})")


@need_web
def test_etf_table_is_filled_from_the_candles(page):
    show(page, "SPY")
    assert page.js("document.querySelectorAll('.ttab .tt1').length") >= 25
    assert "Perf. 1 an" not in page.js("document.querySelector('.ttab').textContent")  # déjà dans la carte Performances


@need_web
def test_no_holes_in_tile_rows(page):
    """Chaque rangée de tuiles va jusqu'au bord droit de la fiche."""
    for cid, tabs in (("AAPL", ("biz", "hist", "valo", "health", "sk", "exp")), ("MC.PA", ("hist", "valo", "health")), ("JPM", ("sk", "hist", "health"))):
        for t in tabs:
            show(page, cid, t)
            # tableau à colonnes : la première rangée va jusqu'au bord et aucune colonne n'est vide
            bad = page.js("""[...document.querySelectorAll('#drawer .ktiles')].filter(k=>k.children.length&&k.offsetWidth).map(k=>{const R=k.getBoundingClientRect(),
              r=[...k.children].map(x=>x.getBoundingClientRect()),top=Math.min(...r.map(x=>x.top)),n=new Set(r.map(x=>Math.round(x.left))).size;
              return Math.max(...r.filter(x=>x.top<top+3).map(x=>x.right))<R.right-16||n!==getComputedStyle(k).gridTemplateColumns.split(' ').length||k.scrollWidth>k.clientWidth+1?1:0}).reduce((a,b)=>a+b,0)""")
            assert bad == 0, (cid, t)
    show(page, "AAPL")
    a, b = page.js("[...document.querySelectorAll('.gen2>.card')].map(x=>{const r=x.getBoundingClientRect();return [Math.round(r.top),Math.round(r.bottom)]})")
    assert a == b  # concurrents et actualités côte à côte, même hauteur


@need_web
def test_full_chart(page):
    show(page, "AAPL")
    page.js("store.set('pg','{\"on\":{\"rsi\":[999],\"zz\":[1]}}');document.querySelector('#pgBtn').focus();document.querySelector('#pgBtn').click();true")
    page.wait("PG.R")
    assert page.js("JSON.stringify(PG.on)") == '{"rsi":[14]}'
    assert page.js("topModal()&&topModal().id") == "pg" if page.js("typeof topModal") == "function" else True
    r = page.js("(()=>{const r=document.querySelector('#pg').getBoundingClientRect();return [r.width,r.height,innerWidth,innerHeight,document.activeElement.id]})()")
    assert r[:2] == r[2:4] and r[4] == "pgBox"
    page.js("PG.on=taSet(Object.keys(TAI));pgDraw();true")
    r = page.js("[PG.R.n,PG.R.panes.length,document.querySelector('#pgBox').scrollHeight>document.querySelector('#pgBox').clientHeight]")
    assert r[0] >= 50 and r[1] >= 25 and r[2]
    assert page.js("(()=>{const t=performance.now();PG.ca.clear();pgDraw();return performance.now()-t})()") < 400
    assert page.js("(()=>{const t=performance.now();for(let i=0;i<20;i++){PG.cur={i:PG.i0+i,x:50,y:50};pgOver();}return (performance.now()-t)/20})()") < 16
    # toutes les durées, unités et modèles se dessinent
    bad = page.js("""(()=>{const bad=[];for(const r of document.querySelectorAll('#pgRg button'))for(const m of Object.keys(TAM)){r.click();PG.on=taSet(TAM[m][1]);PG.ty='k';PG.log=1;try{pgDraw();if(!(PG.i1>PG.i0)||PG.i1>=PG.S.t.length)bad.push([r.textContent,m]);}catch(e){bad.push([r.textContent,m,String(e)]);}}
      for(const iv of ['d','w','m']){try{pgIv(iv);pgDraw();}catch(e){bad.push([iv,String(e)]);}}return bad})()""")
    assert bad == []
    page.js("document.querySelector('[data-pgm=ess]').click();document.querySelector('[data-pgr=\"1a\"]').click();true")
    n = page.js("PG.i1-PG.i0")
    page.js("document.querySelector('#pgBox').dispatchEvent(new KeyboardEvent('keydown',{key:'+',bubbles:true}));document.querySelector('#pgBox').dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowLeft',bubbles:true}));true")
    assert page.js("PG.i1-PG.i0") < n and "O " in page.js("document.querySelector('#pgLive').textContent") or page.js("document.querySelector('#pgLive').textContent.length") > 20
    page.js("(()=>{const x=document.querySelector('[data-pgk=bb]');x.click();return 1})()")
    assert "bb" in page.js("store.get('pg')")
    page.js("document.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}));true")
    assert page.js("[document.querySelector('#pg').classList.contains('open'),document.querySelector('#drawer').classList.contains('open'),document.activeElement.id]") == [False, True, "pgBtn"]


@need_web
def test_full_chart_opens_on_an_immediate_click(page):
    """Les boutons du graphique répondent dès l'affichage de la fiche, sans attendre l'image suivante."""
    show(page, "AAPL")
    assert page.js("closeDetail();openDetail('AAPL','gen');document.querySelector('#pgBtn').click();document.querySelector('#pg').classList.contains('open')")
    page.wait("PG.R")
    page.js("pgClose();closeDetail();true")
    # une définition ouverte aussitôt n'est pas refermée par le premier dessin du graphique
    assert page.js("(async()=>{openDetail('AAPL','gen');document.querySelector('.ttab [data-g=rsi]').click();const f=()=>new Promise(r=>requestAnimationFrame(()=>r()));await f();await f();await f();return document.querySelector('#tip').style.display==='block'&&!!document.querySelector('#chartBox svg')})()")
    page.js("closeDetail();true")


@need_web
def test_full_chart_covers_a_visible_scrollbar(page):
    """Windows et Linux : la barre de défilement de la page ne reste pas à côté du plein graphique."""
    show(page, "AAPL")
    page.js("(()=>{const s=document.createElement('style');s.id='sbar';s.textContent='::-webkit-scrollbar{width:15px;height:15px}html{overflow-y:scroll}html.pgopen{overflow-y:hidden}';document.head.prepend(s);return 1})()")
    page.js("document.querySelector('#pgBtn').click();true")
    page.wait("PG.R")
    assert page.js("Math.round(document.querySelector('#pg').getBoundingClientRect().width)===innerWidth&&getComputedStyle(document.documentElement).overflowY==='hidden'")
    page.js("pgClose();true")
    assert page.js("getComputedStyle(document.documentElement).overflowY") != "hidden"
    page.js("document.querySelector('#sbar').remove();true")


@need_web
def test_full_chart_texts_do_not_cover_the_curves(page):
    show(page, "AAPL")
    page.js("""(()=>{const P=CanvasRenderingContext2D.prototype,f=P.fillText;window._T=[];window._ft=f;P.fillText=function(t,x,y){if(this.canvas.id==='pgC1')_T.push([t,x,y]);return f.apply(this,arguments);};
      document.querySelector('#pgBtn').click();PG.on=taSet([...TAM.max[1],'fib']);_T=[];pgDraw();return 1})()""")
    r = page.js("""(()=>{const R=PG.R,S=PG.S,lv=_T.filter(q=>/^(R\d|S\d|P|[\d.]+) · /.test(q[0])),z=[...new Map(lv.map(q=>[q[0],q[2]])).values()].sort((a,b)=>a-b);CanvasRenderingContext2D.prototype.fillText=_ft;
      return {n:lv.length,out:lv.filter(q=>q[1]<R.L+R.PW||q[1]>=R.L+R.PW+R.GL).length,gap:Math.min(...z.slice(1).map((v,i)=>v-z[i])),legend:12+16*R.brk.size+7<=R.TP-2,tp:R.TP}})()""")
    assert r["n"] >= 8 and r["out"] == 0 and r["gap"] >= 11 and r["legend"], r
    page.js("pgClose();true")


@need_web
def test_table_columns_are_grouped_and_balanced(page):
    show(page, "AAPL")
    n = page.js("[...document.querySelectorAll('.ttcol')].map(x=>x.children.length)")
    assert len(n) == 6 and max(n) - min(n) <= 3, n
    # le vert et le rouge disent un sens de variation, pas un écart avec le secteur
    assert page.js("document.querySelectorAll('.ttab .ttv.pos,.ttab .ttv.neg').length") == 0
    assert "NaN" not in page.js("techTable({...BYID.AAPL,adx:null,rsi:null,stoch:null,willr:null,mfi:null,pct_b:null})")


@need_web
def test_list_fits_and_has_one_search_field(page):
    page.js("closeDetail();navTo('ALL/list:all');true")
    r = page.js("[$('#tbl').scrollWidth-$('.tablebox').clientWidth,$('#tab-list .bar').offsetHeight,$('#q').offsetParent===null,document.querySelectorAll('#tbl .q').length,/n\\.d\\./.test($('#tbl').textContent)]")
    assert r[0] <= 0 and r[1] <= 36 and r[2] and r[3] == 0 and not r[4], r
    page.js("$('#gq').focus();$('#gq').value='apple';$('#gq').oninput();true")
    assert page.js("[_rows.some(c=>c.id==='AAPL'),_rows.length<20,$('#gres').style.display]") == [True, True, "none"]
    # aucun titre de la liste ne correspond : les autres titres sont proposés
    page.js("$('#gq').value='SPY';$('#gq').oninput();true")
    assert page.js("[_rows.length,$('#gres').style.display]") == [0, "block"] and "SPY" in page.js("$('#gres').textContent")
    page.js("$('#gq').value='';$('#gq').oninput();$('#gq').blur();true")
    assert page.js("_rows.length===ALL.length")
    page.js("$('#gq').focus();$('#gq').value='apple';$('#gq').oninput();$('#gq').blur();navTo('home');true")
    assert page.js("$('#gq').value") == ""
    # accueil : la date de séance n'est écrite qu'une fois, les trois cartes ont la même disposition
    t = page.js("(()=>{const y=[...document.querySelectorAll('.icard')].map(c=>{const o=c.getBoundingClientRect().top;return ['.lv','.breadth','.br3'].map(s=>Math.round(c.querySelector(s).getBoundingClientRect().top-o)).join()});return [new Set(y).size,(document.querySelector('.ixt').textContent.match(/éance du/g)||[]).length]})()")
    assert t == [1, 0]
    h = page.js("[...document.querySelectorAll('#snav>a,#snav summary')].filter(e=>e.offsetParent).map(e=>e.offsetHeight)")
    assert max(h) - min(h) <= 1, h


@need_web
def test_left_menu_is_stocks_and_etfs(page):
    page.js("closeDetail();navTo('ALL/list:all');true")
    t = page.js("[...document.querySelectorAll('#side .snav .sec')].map(x=>x.textContent)")
    assert t[:2] == ["Actions", "ETF"]
    assert not any(x in page.js("document.querySelector('#side .snav').textContent") for x in ("S&P 500", "STOXX", "Mds€"))
    assert page.js("$('#ptitle').textContent") == "Toutes les actions" and page.js("U().length===ALL.length")
    # l'indice reste un filtre de la liste, et les anciens liens fonctionnent
    page.js("(()=>{const s=$('#fIdx');s.value='STOXX600';s.onchange({target:s});return 1})()")
    assert page.js("st.idx") == "STOXX600" and page.js("U().length") == 600 and "STOXX 600" in page.js("$('#ptitle').textContent")
    page.js("navTo('SP500/map');true")
    assert page.js("[st.idx,st.tab,$('#mapIdx').value,!!document.querySelector('#side a.on,#side .on')]") == ["SP500", "map", "SP500", True]
    page.js("navTo('ALL/list:all');true")
    assert page.js("[st.idx,$('#fIdx').value]") == ["ALL", "ALL"]


@need_web
def test_new_texts_are_all_in_the_dictionary(page):
    """Le relevé automatique ne reconnaît le français qu'à ses accents : ici, tout texte affiché doit figurer au dictionnaire (ou être un terme commun aux deux langues)."""
    en = set(json.load(open(os.path.join(ROOT, "i18n", "en.json"), encoding="utf-8")))
    same_word = {"Volume", "Golden", "Death", "+DI", "-DI", "OBV", "M", "k", "B", "Md", "Bn"}
    got = page.js(r"""(()=>{const s=new Set(),d=document.createElement('div');
      for(const c of ALL.concat(ETFS)){d.innerHTML=techTable(c);const w=document.createTreeWalker(d,NodeFilter.SHOW_TEXT);let n;while(n=w.nextNode()){const t=n.nodeValue.trim();if(t&&/\p{L}{2}/u.test(t))s.add(i18nKey(t)[0]);}}
      Object.values(TAI).forEach(x=>{s.add(x.n);(x.p||[]).forEach(p=>s.add(p[0]));});TAG.forEach(x=>s.add(x[1]));Object.values(TAM).forEach(x=>s.add(x[0]));PG_RG.forEach(x=>s.add(x[1]));PG_IV.forEach(x=>s.add(x[1]));return [...s]})()""")
    # sigles et noms propres : pas de minuscule française à traduire
    names = {"Bollinger %B", "Supertrend", "Momentum", "Awesome Oscillator", "Ultimate Oscillator", "Aroon", "Vortex", "Choppiness", "Force Index", "Williams %R", "Tenkan", "Kijun", "Senkou", "Accumulation / distribution", "Institutions", "# zł", "# – # zł", "Momentum #-#", "Momentum ##"}
    import re
    norm = {re.sub(r"\{\d+\}|\d+(?:[.,]\d+)*", "#", k) for k in en}
    got = {re.sub(r"\{\d+\}|\d+(?:[.,]\d+)*", "#", t) for t in got}
    left = [t for t in got if t not in norm and t not in en and t not in same_word and t not in names and t.upper() != t]
    assert not left, json.dumps(sorted(left), ensure_ascii=False)


@need_web
def test_visual_rules(page):
    """Finition : cinq tailles de texte, trois graisses, vert réservé aux variations de cours, recherche fixe, un seul format de date."""
    seen, w = set(), set()
    pos = set()
    for h in ("home", "ALL/list:all", "ALL/sectors", "news", "etf", "al", "cal", "funds"):
        page.js(f"closeDetail();navTo('{h}');true")
        a, b, x = page.js("""(()=>{const f=new Set(),g=new Set();for(const e of document.querySelectorAll('body *')){if(e.closest('svg')||!e.offsetWidth)continue;
          if([...e.childNodes].some(n=>n.nodeType===3&&n.nodeValue.trim())){const s=getComputedStyle(e);f.add(s.fontSize);g.add(s.fontWeight);}}
          return [[...f],[...g],Math.round($('#gq').getBoundingClientRect().left)]})()""")
        seen |= set(a); w |= set(b); pos.add(x)
    assert seen <= {"11px", "12px", "13px", "16px", "22px"}, seen
    assert w <= {"400", "500", "600"}, w
    assert len(pos) == 1, pos
    assert page.js("[...document.querySelectorAll('.hhead h1:not(.sr)')].filter(e=>e.offsetParent&&e.textContent===$('#ptitle').textContent).length") == 0
    page.js("navTo('ALL/list:all');true")
    assert page.js("(()=>{const i=[...document.querySelectorAll('#tbl th')].findIndex(t=>/ROIC/.test(t.textContent));return i>0&&document.querySelectorAll(`#tbl tbody td:nth-child(${i+1}) .pos`).length})()") == 0
    for t in ("valo", "hist", "health", "res", "profile"):
        show(page, "AAPL", t)
        assert not page.js("/\\d{4}-\\d\\d-\\d\\d|\\d USD/.test($('#dbody').innerText)"), t
        big = page.js("[...document.querySelectorAll('#dbody svg[viewBox][width=\"100%\"]')].flatMap(s=>{const k=s.clientWidth/s.viewBox.baseVal.width;return k>1?[...s.querySelectorAll('text')].map(x=>parseFloat(getComputedStyle(x).fontSize)*k):[]}).filter(v=>v>12.6||v<10.9).length")
        assert big == 0, t
    show(page, "AAPL", "valo")  # percentile du secteur : la barre et le nombre écrit à côté disent la même chose
    assert page.js("[...document.querySelectorAll('#dbody .kp .pb')].length>=5&&[...document.querySelectorAll('#dbody .kp .pb')].every(p=>{const k=p.closest('.kp'),n=parseInt(k.textContent);return n===parseInt(k.title.match(/\\d+/)[0])&&Math.abs(parseFloat(p.querySelector('i').style.width)-Math.max(3,n))<=.6;})")


@need_web
def test_list_fits_with_classic_scrollbar(page):
    """Windows et Linux : la barre de défilement prend de la place ; la liste tient quand même en largeur."""
    page.js("closeDetail();navTo('ALL/list:all');const s=document.createElement('style');s.id='sbt';s.textContent='.tablebox::-webkit-scrollbar{width:15px}';document.head.append(s);true")
    try:
        for w in (1240, 1400, 1440):
            page.viewport(w, 900)
            page.js("new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(1))))")
            r = page.js("[$('#tbl').scrollWidth-$('.tablebox').clientWidth,$('.tablebox').offsetWidth-$('.tablebox').clientWidth]")
            assert r[1] >= 15 and r[0] <= 0, (w, r)
    finally:
        page.viewport(1440, 900)
        page.js("$('#sbt').remove();true")
