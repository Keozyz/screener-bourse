"""Lot 2 : barre d'onglets mobile, mode Débutant / Avancé, filtres d'actualités, graphique (curseur, comparaison), performances en euros."""
import json
import os
import re
import time

import pytest

import site_build as SB
from chrome import Chrome, need_chrome, served, SLOW
from jsengine import TPL, block, run

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FOLD = re.search(r"const fold = .*?\n", TPL).group(0)
NEWS = FOLD + block("NEWSF")
SERIES = block("SERIES")
NUL = "const nul=v=>v==null||(typeof v==='number'&&!Number.isFinite(v));"


# ---------- 2.1 barre d'onglets et glissement
def test_tabbar_active_entry():
    js = block("TABBAR")
    assert run(js, "[tbKey({tab:'home'}),tbKey({tab:'list'}),tbKey({tab:'list',watch:true}),tbKey({tab:'pf'}),tbKey({tab:'news'})]") == ["home", "list", "watch", "pf", ""]


def test_swipe_threshold_and_direction():
    js = block("TABBAR")
    assert run(js, "[swipeDir(-80,10,300),swipeDir(80,10,300),swipeDir(-40,0,200),swipeDir(-80,60,300),swipeDir(-80,10,1200)]") == [1, -1, 0, 0, 0]


# ---------- 2.4 mode Débutant / Avancé
def test_level_new_visitor_beginner_existing_advanced():
    js = block("LEVEL")
    assert run(js, "levelOf(k=>null)") == "beg"
    assert run(js, "levelOf(k=>k==='hv'?'{}':null)") == "adv"  # visiteur existant : rien ne change
    assert run(js, "levelOf(k=>k==='watchlist'?'[]':null)") == "adv"
    assert run(js, "levelOf(k=>k==='level'?'beg':'x')") == "beg"  # choix enregistré prioritaire


def test_beginner_hides_advanced_indicators():
    tt = TPL[TPL.index("function techTable"):]
    assert "if(!BEG)add('macd'" in tt and "if(!BEG)add('pct_b'" in tt and "if(!BEG)add('bb_squeeze'" in tt and tt.index("add('bb_squeeze'") < tt.index("add('atr_pct'")
    assert "DTABS.filter(([k])=>!(BEG&&k==='sk')" in TPL
    assert '<div class="charts2 adv"' in TPL  # Piotroski et Altman
    key6 = re.search(r"const KEY6=\[([\s\S]*?)\]\];", TPL).group(1)
    assert re.findall(r"\['(\w+)',", key6) == ["pe", "rev_growth", "op_margin", "roic", "fcf_yield", "net_debt_ebitda"]


# ---------- 2.3 actualités
def types(t, d=""):
    return run(NEWS, f"newsTypes({json.dumps({'t': t, 'd': d})})")


def test_news_types_french_and_english():
    assert types("Nvidia publie des résultats trimestriels supérieurs aux attentes") == ["res"]
    assert types("Apple beats estimates as quarterly revenue jumps") == ["res"]
    assert "ma" in types("Sanofi va acquérir Blueprint pour 9,5 milliards")
    assert "ma" in types("Novartis agrees to buy Avidity in takeover deal")
    assert "ma" not in types("TotalEnergies annonce un rachat d'actions de 2 milliards")
    assert types("Le PDG de Nestlé démissionne") == ["mgmt"]
    assert types("Intel CEO steps down after board shake-up") == ["mgmt"]
    assert types("La BCE maintient ses taux directeurs, l'inflation ralentit") == ["macro"]
    assert types("US payrolls beat forecasts as unemployment falls") == ["macro"]
    assert types("Bruxelles inflige une amende à Google") == ["reg"]
    assert "reg" in types("FTC lawsuit targets Amazon pricing")
    assert types("Le marché termine en légère hausse") == []
    assert run(NEWS, "newsTypes({t:'Dominica heads to polls',c:'macro'})") == ["macro"]


def test_near_identical_headlines_grouped():
    items = [
        {"t": "Nvidia shares jump after record quarterly revenue", "s": "CNBC", "l": "en", "k": ["NVDA"]},
        {"t": "Nvidia Shares Jump After Record Quarterly Revenue, Beating Estimates", "s": "MarketWatch", "l": "en", "k": []},
        {"t": "Nvidia shares jump after record quarterly revenue", "s": "CNBC", "l": "en"},
        {"t": "Oil prices fall as OPEC raises output", "s": "CNBC", "l": "en"},
        {"t": "Nvidia : les actions bondissent après un chiffre d'affaires record", "s": "Investing.com Actions", "l": "fr"},
    ]
    g = run(NEWS, f"newsGroup({json.dumps(items)}).map(x=>[x.s,x.also.map(a=>a.s),x.k||[]])")
    assert g[0] == ["CNBC", ["MarketWatch"], ["NVDA"]]  # même source en double : pas répétée
    assert len(g) == 3  # autre sujet et autre langue : séparés


def test_my_companies_filter_on_test_set():
    co = {"NVDA": {"id": "NVDA", "index": "SP500", "sector": "Technologie", "country": "États-Unis"},
          "MC.PA": {"id": "MC.PA", "index": "STOXX600", "sector": "Consommation discrétionnaire", "country": "France"},
          "JPM": {"id": "JPM", "index": "SP500", "sector": "Finance", "country": "États-Unis"}}
    items = [{"t": "A", "k": ["NVDA"]}, {"t": "B", "k": ["JPM"]}, {"t": "C", "k": ["MC.PA", "JPM"]}, {"t": "D", "k": []},
             {"t": "E", "k": ["UNKNOWN"]}]
    pre = f"const CO={json.dumps(co, ensure_ascii=False)},IT={json.dumps(items)},co=id=>CO[id]||null;"
    f = lambda o: run(NEWS, f"(()=>{{{pre}return IT.filter(it=>newsMatch(it,{o},co)).map(x=>x.t);}})()")
    assert f("{mine:new Set(['NVDA','MC.PA'])}") == ["A", "C"]
    assert f("{mine:new Set()}") == []
    assert f("{idx:'STOXX600'}") == ["C"]
    assert f("{sec:'Finance'}") == ["B", "C"]
    assert f("{ctry:'France',mine:new Set(['MC.PA'])}") == ["C"]
    assert f("{}") == ["A", "B", "C", "D", "E"]


def test_news_search_ignores_accents():
    it = json.dumps({"t": "La Réserve fédérale relève ses taux", "d": ""})
    for q in ("reserve federale", "Réserve Fédérale", "RESERVE fédérale", "federale reserve"):
        assert run(NEWS, f"newsMatch({it},{{q:{json.dumps(q)}}},()=>null)") is True
    assert run(NEWS, f"newsMatch({it},{{q:'banque'}},()=>null)") is False


def test_news_filters_in_url():
    js = block("HASH")
    o = {"tab": "news", "nmine": "1", "ntype": "res", "nidx": "SP500", "nsec": "Finance", "nq": "réserve"}
    h = run(js, f"encodeState({json.dumps(o, ensure_ascii=False)})")
    assert "nm=1" in h and "nt=res" in h and "ni=SP500" in h and "ns=Finance" in h
    assert run(js, f"decodeState({json.dumps(h)})") == o


# ---------- 2.2 / 2.5 séries
CH = {"d0": "2026-01-05", "dt": [0, 1, 2, 3, 4, 7], "c": [100, 102, 101, 105, 110, 99]}
FX = {"d0": "2026-01-01", "dt": [0, 4, 5, 6, 7, 8, 11], "v": [1.10, 1.10, 1.12, 1.15, 1.20, 1.25, 1.00]}


def test_value_at_date_uses_last_known_quote():
    ch = json.dumps(CH)
    n0 = "Math.round(Date.parse('2026-01-05T12:00:00Z')/864e5)"
    assert run(SERIES, f"((ch,n0)=>[valAt(ch,ch.c,n0),valAt(ch,ch.c,n0+5),valAt(ch,ch.c,n0+6),valAt(ch,ch.c,n0-1),valAt(ch,ch.c,n0+30)])({ch},{n0})") == [100, 110, 110, None, None]


def test_base100_starts_at_first_value_of_period():
    assert run(SERIES, "base100([50,null,80,100,120],1,5)") == [None, None, 100, 125, 150]


def test_fx_conversion_of_prices():
    r = run(SERIES, f"fxConv({json.dumps(CH)},{json.dumps(FX)},'u2e').c.map(v=>v==null?null:Math.round(v*1000)/1000)")
    # 5 janv. -> 1,10 (4 janv.) ; 6 -> 1,12 ; 7 -> 1,15 ; 8 -> 1,20 ; 9 -> 1,25 ; 12 -> 1,00
    assert r == [round(100 / 1.10, 3), round(102 / 1.12, 3), round(101 / 1.15, 3), round(105 / 1.20, 3), round(110 / 1.25, 3), 99.0]
    assert run(SERIES, "[fxModeOf('USD','EUR'),fxModeOf('EUR','USD'),fxModeOf('USD','USD'),fxModeOf('GBp','EUR')]") == ["u2e", "e2u", None, None]


def test_performance_in_euros_formula():
    fmt = NUL + SERIES + re.search(r"const PERFK=[\s\S]*?\nconst dayS=.*?\n(function perfConv[\s\S]*?return r1==null[^\n]*\n)", TPL).group(0)
    fx = json.dumps({"d0": "2025-12-01", "dt": [0, 30, 380], "v": [1.20, 1.25, 1.00]})  # 31 déc. 2025 : 1,25 ; 16 déc. 2026 : 1,00
    # +10 % en dollars depuis janvier, euro de 1,25 à 1,00 dollar : (1,10 × 1/1,00) / (1/1,25) − 1 = +37,5 % en euros
    assert abs(run(fmt, f"perfConv(0.10,'perf_ytd','2026-12-16','u2e',{fx})") - 0.375) < 1e-9
    assert abs(run(fmt, f"perfConv(0.10,'perf_ytd','2026-12-16','e2u',{fx})") - (1.10 * 1.00 / 1.25 - 1)) < 1e-9
    assert run(fmt, f"perfConv(null,'perf_1y','2026-12-16','u2e',{fx})") is None
    assert run(fmt, "perfConv(0.1,'perf_1y','2026-12-16','u2e',null)") is None  # taux absents : n.d., jamais une valeur inventée


def test_long_series_are_a_separate_file():
    payload = {"companies": [], "markets": {"SP500": {"chart": {"c": [1], "w": {"c": [1, 2]}}}}, "fx_hist": {"d0": "2020-01-01", "dt": [0], "v": [1.1]}}
    main, det = SB.split_payload(payload)
    assert "w" not in main["markets"]["SP500"]["chart"] and "fx_hist" not in main
    assert main["ext"] == ["fx", "idx_w"] and det["__ext__"]["idx_w"]["SP500"] == {"c": [1, 2]}


def test_fx_history_keeps_previous_series_when_source_fails(monkeypatch):
    import inspect
    import update_data as U
    old = {"d0": "2020-01-01", "dt": [0], "v": [1.1]}

    def down(*a, **k):
        raise OSError("source indisponible")
    monkeypatch.setattr(U.P, "history", down)
    assert U.fx_history({"fx_hist": old}) == old
    assert U.fx_history({}) is None
    # collecte complète : « prev » y est un dictionnaire de sociétés, la série est dans prev_payload
    assert "fx_history(prev_payload)" in inspect.getsource(U.main)
    assert "fx_history(prev)" in inspect.getsource(U.quick_update)


# ---------- navigateur
def _open(ch, base, extra=""):
    ch.goto(base + "/web/index.html", "true")
    ch.js("localStorage.clear();localStorage.setItem('hv','{}');" + extra + "true")  # visiteur existant : mode Avancé
    ch.goto(base + "/web/index.html", "typeof ALL!=='undefined'&&ALL.length>1000&&document.querySelector('#tab-home .icard')")


@need_chrome
def test_tabbar_visible_only_below_700px():
    with served(ROOT) as base, Chrome(390, 800) as ch:
        _open(ch, base)
        assert ch.js("getComputedStyle($('#tabbar')).display") == "flex"
        assert ch.js("[...document.querySelectorAll('#tabbar button')].map(b=>b.dataset.tb)") == ["home", "list", "search", "watch", "pf"]
        assert ch.js("Math.min(...[...document.querySelectorAll('#tabbar button')].map(b=>b.getBoundingClientRect().height))") >= 44
        assert ch.js("$('#tabbar [aria-current]').dataset.tb") == "home"
        ch.js("$('#tabbar [data-tb=watch]').click();true")
        assert ch.js("$('#tabbar [aria-current]').dataset.tb") == "watch" and ch.js("st.watch") is True
        ch.js("$('#tabbar [data-tb=search]').click();true")
        assert ch.js("$('#cmdk').classList.contains('open')") is True
        ch.viewport(1440, 900)
        assert ch.js("getComputedStyle($('#tabbar')).display") == "none"


@need_chrome
def test_new_visitor_starts_in_beginner_mode():
    with served(ROOT) as base, Chrome(1440, 900) as ch:
        ch.goto(base + "/web/index.html", "true")
        ch.js("localStorage.clear();true")
        ch.goto(base + "/web/index.html", "typeof ALL!=='undefined'&&document.querySelector('#tab-home .icard')")
        assert ch.js("LEVEL") == "beg" and ch.js("localStorage.getItem('level')") == "beg"
        ch.js("openDetail('AAPL');true")
        ch.wait("document.querySelector('#drawer .key6')")
        assert ch.js("document.querySelectorAll('.key6 .kt').length") >= 5
        assert ch.js("[...document.querySelectorAll('#dtabs button')].some(b=>b.dataset.dtab==='sk')") is False
        assert ch.js("/MACD/.test($('#chartBox').innerHTML)") is False
        _open(ch, base)
        assert ch.js("LEVEL") == "adv"


@need_chrome
def test_chart_cursor_mouse_touch_keyboard_and_compare():
    with served(ROOT) as base, Chrome(1440, 1000) as ch:
        _open(ch, base)
        ch.js("openDetail('AAPL');true")
        ch.wait("document.querySelector('#chHit')&&window._dc&&window._dc._full")
        time.sleep(0.6)  # dessin final (détail chargé)
        pt = ch.js("(()=>{const r=$('#chHit').getBoundingClientRect();return [r.left+r.width*0.5,r.top+100];})()")
        ch.cmd("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": pt[0], "y": pt[1]})
        ch.wait("$('#tip').style.display==='block'")
        assert "Depuis le début de la période" in ch.js("$('#tip').innerText")
        ch.js("hideTip();true")
        ch.cmd("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 5})
        ch.cmd("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": pt[0] - 80, "y": pt[1]}]})
        ch.cmd("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        ch.wait("$('#tip').style.display==='block'")
        ch.js("$('#chartBox').focus();true")
        ch.key("End")
        last = ch.js("$('#chLive').textContent")
        ch.key("ArrowLeft")
        prev = ch.js("$('#chLive').textContent")
        assert last and prev and last != prev and "depuis le début de la période" in prev
        ch.key("Home")
        assert "0,0\u202f%" in ch.js("$('#chLive').textContent")
        ch.js("$('#chCmpBtn').click();document.querySelector('[data-cmpk=idx]').click();true")
        ch.wait("/Base 100/.test($('#chartBox .plab').textContent)")
        ch.js("$('#chCmpQ').value='msft';$('#chCmpQ').dispatchEvent(new Event('input'));true")
        ch.js("document.querySelector('#chCmpR [data-cmpk=MSFT]').click();true")
        ch.wait("/MSFT/.test($('#chartBox .plab').textContent)")
        assert ch.js("CH.cmp") == ["idx", "MSFT"]


@need_chrome
def test_compare_search_survives_late_data():
    """Les données de l'indice arrivent pendant la frappe : la recherche en cours n'est pas effacée."""
    with served(ROOT) as base, Chrome(1440, 1000) as ch:
        _open(ch, base)
        ch.js("openDetail('AAPL');true")
        ch.wait("document.querySelector('#chHit')&&window._dc&&window._dc._full")
        ch.js("EXT=null;extLoad=()=>new Promise(r=>window._late=r);$('#chCmpBtn').click();document.querySelector('[data-cmpk=idx]').click();true")
        ch.js("$('#chCmpQ').value='msft';$('#chCmpQ').dispatchEvent(new Event('input'));_late();true")
        time.sleep(0.2)
        assert ch.js("$('#chCmpQ').value") == "msft"
        assert ch.js("!!document.querySelector('#chCmpR [data-cmpk=MSFT]')")


@need_chrome
def test_performance_guardrails_with_lot2():
    with served(ROOT) as base, Chrome(1440, 1000) as ch:
        _open(ch, base, "localStorage.setItem('fxp','1');localStorage.setItem('ccy','EUR');")
        ch.js("extLoad().then(()=>true)")
        r = ch.js("""(()=>{const lay=()=>document.body.offsetHeight,T=f=>{const t=performance.now();f();lay();return performance.now()-t;};
          const med=a=>a.sort((x,y)=>x-y)[a.length>>1];navTo('SP500/list:all');lay();
          const list=[];for(let i=0;i<7;i++){tblDirty();list.push(T(renderTable));}
          st.sort='perf_1y';const srt=[];for(let i=0;i<5;i++){tblDirty();srt.push(T(renderTable));}
          const w=[];for(let i=0;i<5;i++)w.push(T(()=>setWeights({...WCUR,growth:10+i},false)));
          return {list:med(list),sorted:med(srt),weights:med(w),fx:fxActive()};})()""")
        ids = ["AAPL", "MSFT", "JPM"]
        ch.js(f"Promise.all({ids}.map(id=>ensureDetail(BYID[id]))).then(()=>true)")
        r["open"] = ch.js("""(()=>{const T=f=>{const t=performance.now();f();document.body.offsetHeight;return performance.now()-t;};
          const a=%s.map(id=>{const t=T(()=>openDetail(id));closeDetail();return t;});return a.sort((x,y)=>x-y)[1];})()""" % ids)
        print("LOT2", r)
        assert r["fx"] is True
        assert r["list"] < 50 * SLOW and r["sorted"] < 50 * SLOW and r["weights"] < 150 * SLOW and r["open"] < 200 * SLOW, r


@need_chrome
def test_my_companies_news_in_browser():
    with served(ROOT) as base, Chrome(1440, 1000) as ch:
        _open(ch, base, "localStorage.setItem('watchlist',JSON.stringify([{id:'NVDA'},{id:'AAPL'}]));")
        ch.js("switchTab('news');$('#nmine').click();true")
        ch.wait("location.hash.includes('nm=1')")
        time.sleep(2)
        bad = ch.js("[...document.querySelectorAll('#tab-news .nfeed .ni')].filter(n=>![...n.querySelectorAll('.tkchip')].some(x=>['NVDA','AAPL'].includes(x.textContent))).length")
        n = ch.js("document.querySelectorAll('#tab-news .nfeed .ni').length")
        assert n > 0 and bad == 0
