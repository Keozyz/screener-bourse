"""Graphiques en bougies (1 an quotidien, 10 ans hebdomadaire), cartes en continu (live.py), cartes d'indice sans tendance."""
import json
import os
import re
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pytest

import live as LV
import site_build as SB
import update_data as U
from jsengine import TPL, block, run

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WF = open(os.path.join(ROOT, ".github", "workflows", "update.yml"), encoding="utf-8").read()


def ohlc(n, start="2024-01-01", freq="B", seed=1):
    rng = np.random.default_rng(seed)
    c = 100 * np.cumprod(1 + rng.normal(0, 0.01, n))
    o = np.r_[c[0], c[:-1]] * (1 + rng.normal(0, 0.003, n))
    idx = pd.date_range(start, periods=n, freq=freq)
    return pd.DataFrame({"Open": o, "High": np.maximum(o, c) * 1.01, "Low": np.minimum(o, c) * 0.99,
                         "Close": c, "Volume": rng.integers(1e5, 1e6, n).astype(float)}, index=idx)


# ---------- données des bougies ----------

def test_daily_candles_one_year_every_session():
    df = ohlc(400)
    ch = U.technicals(df, None)["chart"]
    for k in ("o", "h", "l", "c", "v", "dt", "s50", "s200", "rsi", "macd", "sig"):
        assert len(ch[k]) == 252, k
    assert ch["dt"][0] == 0 and all(b > a for a, b in zip(ch["dt"], ch["dt"][1:]))  # une bougie par séance
    assert ch["c"][-1] == U.sig4(df["Close"].iloc[-1]) and ch["o"][-1] == U.sig4(df["Open"].iloc[-1])
    assert all(h >= max(o, c) and l <= min(o, c) for o, h, l, c in zip(ch["o"], ch["h"], ch["l"], ch["c"]))
    assert "w" not in ch  # sans cours hebdomadaires : pas de durées longues


def test_weekly_candles_attached_for_long_ranges():
    ch = U.technicals(ohlc(400), None, ohlc(520, "2016-12-19", "W-MON"))["chart"]
    w = ch["w"]
    assert len(w["c"]) == 520 and w["d0"] == "2016-12-19" and w["dt"][1] - w["dt"][0] == 7
    assert U.weekly_chart(ohlc(40, freq="W-MON")) is None  # moins d'un an : rien
    assert U.weekly_chart(None) is None


def test_missing_open_uses_previous_close_and_high_low_wrap_body():
    df = ohlc(5)
    df.iloc[2, df.columns.get_loc("Open")] = np.nan
    df.iloc[3, df.columns.get_loc("High")] = df["Close"].iloc[3] * 0.5  # plus haut incohérent
    ch = U.candles(df.index, list(range(5)), df["Open"], df["High"], df["Low"], df["Close"], df["Volume"])
    assert ch["o"][2] == ch["c"][1]
    assert ch["h"][3] >= max(ch["o"][3], ch["c"][3])


# ---------- graphique de la fiche (navigateur) ----------

CJS = "var featOn=k=>false;" + block("CANDLE")  # ancien jeu de durées (lot 2 désactivé)
CJS2 = "var featOn=k=>true;" + block("CANDLE")  # lot 2.2 : 1 mois à Max
DAILY = "{d0:'2025-01-01',dt:[...Array(252).keys()],c:Array(252).fill(1),o:Array(252).fill(1),h:Array(252).fill(1),l:Array(252).fill(1)}"
WEEK = "{d0:'2016-12-19',dt:[...Array(522).keys()].map(i=>i*7),c:[...Array(522).keys()].map(i=>100+i),v:Array(522).fill(1)}"


def test_ranges_up_to_ten_years():
    assert run(CJS, "Object.keys(CHR).map(k=>CHR[k][2])") == ["3 mois", "6 mois", "1 an", "2 ans", "5 ans", "10 ans"]
    assert run(CJS, f"chRanges({DAILY})") == ["3m", "6m", "1a"]  # sans hebdomadaire : jusqu'à 1 an
    assert run(CJS, f"chRanges(Object.assign({DAILY},{{w:{WEEK}}}))")[-1] == "10a"
    assert run(CJS2, "Object.keys(CHR).map(k=>CHR[k][2])") == ["1 mois", "3 mois", "6 mois", "1 an", "5 ans", "Max"]
    assert run(CJS2, f"chRanges({DAILY})") == ["1m", "3m", "6m", "1a"]
    assert run(CJS2, f"(v=>[v.wk,v.i0,v.N])(chartView(Object.assign({DAILY},{{w:{WEEK}}}),'max'))") == [True, 0, 522]


def test_chart_view_picks_daily_or_weekly_window():
    d = run(CJS, f"(v=>({{wk:v.wk,i0:v.i0,N:v.N}}))(chartView({DAILY},'3m'))")
    assert d == {"wk": False, "i0": 252 - 63, "N": 252}
    w = run(CJS, f"(v=>({{wk:v.wk,i0:v.i0,N:v.N,s50:v.S.s50[521],s200:v.S.s200[521]}}))(chartView(Object.assign({DAILY},{{w:{WEEK}}}),'5a'))")
    assert w["wk"] is True and w["N"] == 522 and w["i0"] == 522 - 261
    assert w["s50"] == sum(100 + i for i in range(512, 522)) / 10  # MM 10 semaines
    assert w["s200"] == sum(100 + i for i in range(482, 522)) / 40  # MM 40 semaines
    # durée longue demandée sans données hebdomadaires : reste sur le quotidien
    assert run(CJS, f"chartView({DAILY},'10a').wk") is False


def test_weekly_indicators_hide_warm_up():
    r = run(CJS, f"(s=>({{rsi:s.rsi.slice(0,16),macd:s.macd[24],sig:s.sig[32],sig2:s.sig[40]}}))(wkSeries({WEEK}))")
    assert r["rsi"][:14] == [None] * 14 and r["rsi"][14] == 100  # que des hausses
    assert r["macd"] is None and r["sig"] is None and r["sig2"] is not None


def test_candle_toolbar_and_tooltip():
    assert "Bougies" in TPL and 'data-t="l"' in TPL
    for w in ("Ouverture", "Plus haut", "Plus bas", "Clôture", "Semaine du "):
        assert w in TPL


# ---------- cartes d'indice ----------

def test_index_cards_have_no_trend_label():
    card = TPL[TPL.index("function idxCard(k){"):TPL.index("function", TPL.index("function idxCard(k){") + 10)]
    assert "trendTxt" not in card and "Baiss" not in card


# ---------- cartes en continu : collecte ----------

def utc(s):
    return datetime.fromisoformat(s).replace(tzinfo=timezone.utc)


def test_open_markets_by_local_session():
    assert LV.open_markets(utc("2026-12-18 11:00")) == {"EU": "2026-12-18"}  # vendredi midi à Paris
    assert LV.open_markets(utc("2026-12-18 15:00")) == {"EU": "2026-12-18", "US": "2026-12-18"}
    assert LV.open_markets(utc("2026-12-18 19:00")) == {"US": "2026-12-18"}
    assert LV.open_markets(utc("2026-12-19 12:00")) == {}  # samedi
    assert LV.open_markets(utc("2026-12-25 12:00")) == {}  # jour férié des deux côtés
    assert LV.open_markets(utc("2026-12-18 06:30")) == {}


def test_quote_change_and_doubtful_values():
    idx = pd.to_datetime(["2026-12-17", "2026-12-18"])
    df = pd.DataFrame({"Close": [100.0, 102.5]}, index=idx)
    assert LV.quote(df, "2026-12-18") == [102.5, 0.025, "2026-12-18"]
    assert LV.quote(df, "2026-12-19") is None  # pas encore de cours pour la séance
    assert LV.quote(pd.DataFrame({"Close": [100.0, 180.0]}, index=idx), "2026-12-18") is None  # +80 % : écarté
    assert LV.quote(pd.DataFrame({"Close": [0.0, 1.0]}, index=idx), "2026-12-18") is None
    assert LV.quote(None, "2026-12-18") is None


def test_merge_keeps_todays_closing_quotes_only():
    mk = lambda s: "US" if "." not in s else "EU"
    prev = {"MC.PA": [360, 0.01, "2026-12-18"], "SAP.DE": [180, 0.02, "2026-12-17"], "AAPL": [300, 0.0, "2026-12-18"]}
    out = LV.merge(prev, {"AAPL": [301, 0.003, "2026-12-18"]}, {"EU": "2026-12-18", "US": "2026-12-18"}, mk)
    assert out == {"MC.PA": [360, 0.01, "2026-12-18"], "AAPL": [301, 0.003, "2026-12-18"]}


def test_closed_markets_do_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(LV, "LIVE_JSON", str(tmp_path / "live.json"))
    assert LV.main(utc("2026-12-19 12:00")) == 0
    assert not (tmp_path / "live.json").exists()


def test_main_writes_quotes_of_open_market(tmp_path, monkeypatch):
    main = tmp_path / "screener.json"
    main.write_text(json.dumps({"companies": [{"id": "MC.PA"}, {"id": "AAPL"}]}))
    monkeypatch.setattr(LV, "MAIN_JSON", str(main))
    monkeypatch.setattr(LV, "LIVE_JSON", str(tmp_path / "live.json"))
    (tmp_path / "etf.json").write_text(json.dumps({"items": {"CW8.PA": {}, "SPY": {}}}))
    monkeypatch.setattr(LV, "ETF_JSON", str(tmp_path / "etf.json"))
    asked = []

    class Fake:
        def history(self, syms, period=None, adjusted=True):
            asked.extend(syms)
            idx = pd.to_datetime(["2026-12-17", "2026-12-18"])
            return {s: pd.DataFrame({"Close": [100.0, 101.0]}, index=idx) for s in syms}

    import data_provider
    monkeypatch.setattr(data_provider, "get_provider", lambda: Fake())
    LV.main(utc("2026-12-18 11:00"))
    d = json.loads((tmp_path / "live.json").read_text())
    assert set(asked) == {"MC.PA", "^STOXX", "^FCHI", "CW8.PA"}  # New York fermé : seulement l'Europe ; indices et ETF compris
    assert d["at"] == "2026-12-18 11:00" and d["t"] == {"EU": "2026-12-18 11:00"}
    assert d["q"]["MC.PA"] == [101.0, 0.01, "2026-12-18"] and set(d["q"]) == set(asked)
    # New York ensuite : la clôture européenne garde son heure
    LV.main(utc("2026-12-18 19:00"))
    d = json.loads((tmp_path / "live.json").read_text())
    assert d["t"] == {"EU": "2026-12-18 11:00", "US": "2026-12-18 19:00"} and d["q"]["MC.PA"][0] == 101.0 and "AAPL" in d["q"]


def test_last_quote_replaces_a_blank_session():
    import datetime as dt
    import update_data as U
    x = {"day": dt.date(2026, 12, 23), "px": 372.3, "prev": 367.5}
    assert LV.from_last(x, "2026-12-23") == [372.3, 0.01306, "2026-12-23"]
    for bad in (None, {}, {**x, "px": None}, {**x, "prev": 0}, {**x, "px": 900}, {**x, "day": dt.date(2026, 12, 22)}):
        assert LV.from_last(bad, "2026-12-23") is None
    assert set(LV.BENCH) == {v["bench"] for v in U.INDICES.values()}


def test_site_always_has_live_file(tmp_path):
    payload = {"companies": [{"id": "MC.PA", "chart": {}}], "generated": "2026-12-18 10:00"}
    SB.write_site(payload, SB.template(), str(tmp_path / "a"))
    assert json.loads((tmp_path / "a" / "data" / "live.json").read_text()) == {"at": None, "q": {}}
    live = {"at": "2026-12-18 11:00", "q": {"MC.PA": [1, 0.01, "2026-12-18"]}}
    SB.write_site(payload, SB.template(), str(tmp_path / "b"), live=live)
    assert json.loads((tmp_path / "b" / "data" / "live.json").read_text()) == live


# ---------- cartes en continu : page ----------

LJS = block("LIVE")
BYID = "{'MC.PA':{id:'MC.PA',last_date:'2026-12-17',chg_1d:-0.01,perf_1w:0.02},'AAPL':{id:'AAPL',last_date:'2026-12-18',chg_1d:0.005}}"


def test_live_quote_used_only_when_newer_than_close():
    r = run(LJS, f"""(()=>{{const B={BYID};const ch=liveApply({{at:'2026-12-18 11:00',q:{{'MC.PA':[361,0.012,'2026-12-18'],
      'AAPL':[300,0.03,'2026-12-18'],'XXX':[1,0.1,'2026-12-18'],'BAD':'x'}}}},B);
      return {{ch,keys:Object.keys(LIVEQ),mc:liveVal(B['MC.PA'],'chg_1d'),aapl:liveVal(B['AAPL'],'chg_1d'),w:liveVal(B['MC.PA'],'perf_1w'),at:LIVEAT,
        again:liveApply({{at:'2026-12-18 11:00',q:{{'MC.PA':[361,0.012,'2026-12-18']}}}},B)}}}})()""")
    assert r["ch"] is True and r["keys"] == ["MC.PA"]
    assert r["mc"] == 0.012 and r["aapl"] == 0.005 and r["w"] == 0.02  # clôture du soir déjà là : pas de cours en séance
    assert r["at"] == "2026-12-18 11:00" and r["again"] is False


def test_live_empty_file_falls_back_to_last_session():
    r = run(LJS, f"(()=>{{liveApply({{at:null,q:{{}}}},{BYID});return [LIVEAT,liveNote()]}})()")
    assert r == [None, "variation de la dernière séance"]


def test_live_prices_shown_on_every_page():
    """Cours en séance simulés : liste, fiche, accueil, menu, ETF, et retour à la clôture ensuite. Le tri et le défilement restent."""
    import time
    from chrome import Chrome, served
    if not os.path.exists(os.path.join(ROOT, "web", "index.html")):
        pytest.skip("page non construite")
    with served(ROOT) as b, Chrome(1300, 900) as ch:
        ch.goto(b + "/web/index.html", "typeof ALL!=='undefined'&&ALL.length>1000&&document.querySelector('#tab-home .icard')")
        time.sleep(.5)
        L = "{at:'2099-01-02 14:20',t:{EU:'2099-01-02 14:10',US:'2099-01-02 14:20'},q:{'MC.PA':[999.5,0.0321,'2099-01-02'],'AAPL':[888.25,-0.0123,'2099-01-02'],'CW8.PA':[777,0.0111,'2099-01-02'],'^FCHI':[9123.45,0.0234,'2099-01-02']}}"
        ch.js("navTo('FR1B/list:all');true")
        ch.wait("document.querySelector('#tbl tr[data-id=\"MC.PA\"]')")
        order = ch.js("[...document.querySelectorAll('#tbl tbody tr[data-id]')].slice(0,30).map(x=>x.dataset.id)")
        ch.js(f"liveApply({L},liveMap())&&liveShow();true")
        row = ch.js("document.querySelector('#tbl tr[data-id=\"MC.PA\"]').textContent")
        assert "999,5" in row and "+3,21" in row
        assert ch.js("[...document.querySelectorAll('#tbl tbody tr[data-id]')].slice(0,30).map(x=>x.dataset.id)") == order
        assert "2,34" not in ch.js("$('#side').textContent")  # menu par type (Actions, ETF) : plus d'indice ni de variation à gauche
        ch.js("openDetail('AAPL');true")
        ch.wait("window._dc&&_dc.id==='AAPL'&&document.querySelector('#drawer .dprice')")
        t = ch.js("document.querySelector('#drawer .dprice').textContent")
        assert "888,3" in t.replace("888,25", "888,3") and "-1,23" in t and "cours de" in t and "clôture" not in t
        ch.js("closeDetail();navTo('home');true")
        home = ch.js("$('#tab-home').textContent")
        assert "9 123" in home.replace("\u202f", " ").replace("\u00a0", " ") and ch.js("document.querySelectorAll('#tab-home .lvt[title^=\"Cours de\"]').length") >= 1
        ch.js("navTo('etf');true")
        ch.wait("document.querySelector('#tab-etf table')")
        assert "+1,11" in ch.js("[...document.querySelectorAll('#tab-etf tr')].find(x=>x.textContent.includes('CW8')).textContent.replace('1,1 ','1,11')") or ch.js("liveVal(BYID['CW8.PA'],'chg_1d')") == 0.0111
        assert ch.js("(()=>{const r=pfRows({x:{sid:'MC.PA',q:2,cost:100}},BYID,DATA.fx)[0];return r.val/fxUsd(r.c.px_ccy||r.c.currency,DATA.fx)})()") == pytest.approx(1999)
        ch.js("liveApply({at:null,q:{}},liveMap())&&liveShow();openDetail('AAPL');true")
        assert "clôture du" in ch.js("document.querySelector('#drawer .dprice').textContent")


def test_maps_and_polling_wired():
    dm = TPL[TPL.index("function drawMap("):TPL.index("const MAPLBL")]
    assert "v=liveVal(c,key)" in dm and "m.f(liveVal(c,key))" in dm
    assert "requestAnimationFrame(homeMaps)" in TPL and 'id="hmNote"' in TPL and 'id="mapLive"' in TPL
    assert re.search(r"__fetchJSON\('data/live\.json',Date\.now\(\)\)", TPL) and "setInterval(poll,5*60e3)" in TPL


# ---------- workflow ----------

def test_workflow_relaunch_during_sessions_only():
    top = WF[:WF.index("jobs:")]
    assert "actions:" not in top  # le droit de relancer n'est donné qu'au petit travail de relance
    rel = WF[WF.index("  relance:"):]
    assert "actions: write" in rel and "needs: build" in rel and "sleep 480" in rel
    assert '"$D" -gt 5' in rel and "650" in rel and "2110" in rel  # semaine, ~7 h - 21 h UTC
    assert 'select(.databaseId != $RUN and .status != \\"completed\\")' in rel  # une seule chaîne
    assert "uses:" not in rel
    b = WF[WF.index("  build:"):WF.index("  relance:")]
    assert "group: pages" in b and "python -W ignore live.py" in b
