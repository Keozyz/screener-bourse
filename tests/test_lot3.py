"""Lot 3 : concurrents, réaction aux résultats, calendriers, dilution, dividendes."""
import json
import os
import re
from datetime import date, datetime, timezone

import pandas as pd

import events as EV
from chrome import Chrome, need_chrome, served, SLOW
from jsengine import TPL, block, run

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PEERS = block("PEERS")
RES = PEERS + block("RES")


# ---------- dates SEC
def test_session_from_filing_time():
    assert EV.session_of("2026-10-28T20:04:44.000Z", "2026-10-28") == ("2026-10-28", "16:04", "ap")  # heure d'été
    assert EV.session_of("2026-11-02T21:30:23.000Z", "2026-11-02") == ("2026-11-02", "16:30", "ap")  # heure d'hiver
    assert EV.session_of("2026-10-13T10:30:38.000Z", "2026-10-13") == ("2026-10-13", "06:30", "av")
    assert EV.session_of("2026-10-13T15:00:00.000Z", "2026-10-13")[2] == "se"
    # dépôt postérieur à l'événement : heure du communiqué inconnue
    assert EV.session_of("2026-10-14T11:00:00.000Z", "2026-10-13") == ("2026-10-13", None, None)


def _f(form, filed, report, items="", h="20:30"):
    return dict(form=form, filed=filed, accepted=f"{filed}T{h}:00.000Z", report=report, items=items, acc=form + filed)


def test_one_publication_per_quarter_keeps_the_last_before_the_report():
    rows = [_f("10-Q", "2026-10-30", "2026-09-30"), _f("8-K", "2026-10-28", "2026-10-28", "2.02,9.01"),
            _f("8-K", "2026-10-08", "2026-10-08", "2.02"),  # chiffres préliminaires
            _f("8-K", "2026-09-10", "2026-09-10", "5.02"),
            _f("10-Q", "2026-07-30", "2026-06-30"), _f("8-K", "2026-07-29", "2026-07-29", "2.02,9.01")]
    L = EV.from_filings(rows, date(2026, 12, 19))
    assert [(e["d"], e["per"]) for e in L] == [("2026-10-28", "2026-09-30"), ("2026-07-29", "2026-06-30")]


# ---------- réaction du cours
D = ["2026-01-%02d" % i for i in (5, 6, 7, 8, 9, 12, 13, 14, 15, 16, 19, 20, 21)]
PX = [100, 101, 102, 103, 104, 105, 110, 111, 112, 113, 114, 115, 116]
IX = dict(zip(D, [1000 + i * 10 for i in range(13)]))


def test_reaction_before_open_and_after_close():
    a = EV.reaction(D, PX, IX, "2026-01-13", "av")
    assert a["j"] == "2026-01-13"
    assert a["r0"] == [round(110 / 105 - 1, 5), round(110 / 105 - 1060 / 1050, 5)]
    assert a["r1"][0] == round(111 / 105 - 1, 5) and a["r2"][0] == round(112 / 105 - 1, 5) and a["r5"][0] == round(115 / 105 - 1, 5)
    assert a["pre"][0] == round(105 / 101 - 1, 5)  # clôture de J-5 à clôture de J-1
    b = EV.reaction(D, PX, IX, "2026-01-12", "ap")  # après la clôture : J est la séance suivante
    assert b == a
    assert EV.reaction(D, PX, IX, "2026-01-10", "ap")["j"] == "2026-01-12"  # week-end


def test_reaction_never_invented():
    assert EV.reaction(D, PX, IX, "2026-01-13", None) is None       # heure inconnue
    assert EV.reaction(D, PX, IX, "2026-01-21", "ap") is None       # pas encore de séance
    assert EV.reaction(D, PX, IX, "2026-01-05", "av") is None       # aucune clôture avant
    assert EV.reaction(D, PX, IX, "2025-06-01", "av") is None       # hors de l'historique
    r = EV.reaction(D, PX, {}, "2026-01-20", "av")
    assert r["r0"][1] is None and r["r5"] is None                   # indice absent, séances futures


def test_quarter_figures_and_growth():
    Q = {"end": ["2025-09-27", "2025-12-27", "2026-09-26"], "rev": [100, 50, 110], "eps": [-1, 2, 3]}
    assert EV.quarter(Q, "2026-09-26") == {"rev": 110, "rev_g": 0.1, "eps": 3, "eps_g": None}  # base négative
    assert EV.quarter(Q, "2025-12-27")["rev_g"] is None  # trimestre comparable absent
    assert EV.quarter(Q, "2026-06-27") == {} and EV.quarter(Q, None) == {}


def test_european_dates_have_official_links():
    for k, v in json.load(open(EV.EU_FILE)).items():
        if k.startswith("_"):
            continue
        host = {"MC.PA": "https://www.lvmh.com/", "NESN.SW": "https://www.nestle.com/"}[k]
        assert all(e["url"].startswith(host) and e["s"] in ("av", "ap", "jm") for e in v)
        assert len({e["d"] for e in v}) == len(v)


# ---------- dividendes
def _m(years, per=(3, 6, 9, 12), amt=1.0, g=0.1):
    return {f"{y}-{m:02d}": round(amt * (1 + g) ** i, 5) for i, y in enumerate(years) for m in per}


def test_dividend_growth_over_complete_years():
    r = EV.dividends(_m(range(2017, 2027)), "2016-12", 2026)
    assert r["y"] == list(range(2017, 2026))  # année en cours exclue
    assert abs(r["cagr"] - 0.1) < 1e-3 and r["cagr_n"] == 8 and r["up"] == 8 and r["up_min"] and r["freq"] == "trimestriel"


def test_no_dividend_growth_across_a_missing_year():
    r = EV.dividends(_m([2017, 2018, 2019, 2021, 2022, 2023, 2024, 2025]), "2016-12", 2026)
    assert r["v"][r["y"].index(2020)] is None
    assert r["cagr_n"] == 4 and r["up"] == 4  # 2021 -> 2025 seulement
    r = EV.dividends(_m([2017, 2018, 2019, 2020, 2021, 2024, 2025]), "2016-12", 2026)
    assert r["cagr"] is None  # trop peu d'années depuis l'interruption
    r = EV.dividends(_m(range(2017, 2025)), "2016-12", 2026)
    assert r["cagr"] is None and r["up"] is None  # dividende suspendu la dernière année


def test_special_dividend_and_first_partial_year_are_excluded():
    m = _m(range(2017, 2026))
    m["2020-05"] = 9.0
    r = EV.dividends(m, "2016-12", 2026)
    assert r["odd"] == [2020] and r["cagr_n"] == 4
    assert EV.dividends(_m(range(2019, 2026)), "2019-04", 2026)["y"][0] == 2020
    assert EV.dividends({}, "2016-12", 2026) is None


def test_next_dates_only_if_announced():
    ts = lambda s: datetime.fromisoformat(s).replace(tzinfo=timezone.utc).timestamp()
    t = date(2026, 12, 19)
    i = {"exDividendDate": ts("2027-01-06"), "dividendDate": ts("2027-01-31"), "exchangeTimezoneName": "America/New_York",
         "earningsTimestampStart": ts("2027-01-28T21:00:00"), "isEarningsDateEstimate": False}
    r = EV.info_dates(i, t, [])
    assert (r["ex_div"], r["pay_div"], r["ne_s"], r["ne_est"]) == ("2027-01-06", "2027-01-31", "ap", None)
    r = EV.info_dates(dict(i, exDividendDate=ts("2026-11-12"), dividendDate=ts("2025-04-24"), isEarningsDateEstimate=True), t, [])
    assert r["ex_div"] is None and r["pay_div"] is None and r["ne_s"] is None and r["ne_est"] is True


def test_recent_dividends_come_from_the_price_series():
    df = pd.DataFrame({"Close": [1, 2, 3], "Dividends": [0, 0.5, 0]}, index=pd.to_datetime(["2026-01-05", "2026-01-06", "2026-01-07"]))
    assert EV.recent(df) == [["2026-01-06", 0.5]] and EV.recent(df[["Close"]]) == []


# ---------- interface : calculs
def test_peers_same_industry_nearest_market_cap():
    U = [dict(id=i, name=n, ind=ind, ind_sec="Tech", mcap=m, index=x) for i, n, ind, m, x in [
        ("A", "Alpha", "Chips", 100, "SP500"), ("B", "Beta", "Chips", 110, "STOXX600"), ("C", "Gamma", "Chips", 1000, "SP500"),
        ("D", "Delta", "Chips", 60, "SP500"), ("E", "Eps Inc. (Class A)", "Chips", 400, "SP500"), ("E2", "Eps Inc. (Class C)", "Chips", 401, "SP500"),
        ("F", "Phi", "Chips", 5, "STOXX600"), ("G", "Eta", "Soft", 100, "SP500"), ("H", "Theta", "Chips", None, "SP500")]]
    r = run(PEERS, f"(()=>{{const U={json.dumps(U)},r=peersOf(U[0],U);return [r.wide,r.list.map(x=>x.id)];}})()")
    assert r == [False, ["B", "D", "E", "C", "F"]]  # distance en logarithme, une seule catégorie d'actions
    r = run(PEERS, f"(()=>{{const U={json.dumps(U)},r=peersOf(U[7],U,3);return [r.wide,r.n,r.list.map(x=>x.id)];}})()")
    assert r == [True, 0, ["A", "B", "D"]]


def test_reaction_summary():
    L = [{"r": {"r1": [0.10, 0.08]}}, {"r": {"r1": [-0.02, None]}}, {"r": None}, {"r": {"r1": [0.01, 0.02]}}, {"r": {"r1": None}}]
    r = run(RES, f"resStats({json.dumps(L)})")
    assert r["n"] == 3 and abs(r["avg"] - 0.03) < 1e-9 and r["med"] == 0.01 and abs(r["aavg"] - 0.05) < 1e-9 and (r["up"], r["down"]) == (2, 1)


def test_dilution_rules():
    js = block("DIL")
    r = run(js, "dilution([2019,2020,2021,2022,2023,2024,2025],[200,100,98,96,94,92,90],null)")
    assert r["y"] == [2020, 2021, 2022, 2023, 2024, 2025] and r["tag"] == "buy" and abs(r["rate"] - ((90 / 100) ** 0.2 - 1)) < 1e-9
    assert run(js, "dilution([2021,2022,2023,2024,2025],[50,100,101,102,103],2022).y") == [2022, 2023, 2024, 2025]  # rupture
    assert run(js, "dilution([2022,2023,2024,2025],[100,100.5,100.2,100.4],null).tag") == "flat"
    assert run(js, "dilution([2022,2023,2024,2025],[100,103,106,110],null).tag") == "dil"
    assert run(js, "dilution([2022,2024,2025],[100,103,106],null).rate") is None  # exercice manquant


def test_calendar_days_filters_and_items():
    js = block("CAL")
    assert run(js, "calDays('2026-12-19','w')")[0] == "2026-12-14" and len(run(js, "calDays('2026-12-19','w')")) == 7
    m = run(js, "calDays('2027-02-10','m')")
    assert m[0] == "2027-02-01" and m[-1] == "2027-02-28"
    assert run(js, "[calStep('2026-12-31','m',1),calStep('2026-01-31','m',-1),calStep('2026-12-28','w',1)]") == ["2027-01-01", "2025-12-01", "2027-01-04"]
    c = '[{id:"A",index:"SP500",sector:"S",next_earnings:"2027-01-28",ne_s:"ap",rl:["2026-10-30","av"]},{id:"B",index:"STOXX600",sector:"T",next_earnings:"2026-12-01"}]'
    r = run(js, f"calItems({c},'2026-12-19')")
    assert sorted(r) == ["2026-10-30", "2027-01-28"] and r["2026-10-30"][0]["past"] is True  # date dépassée ignorée
    assert run(js, f"{c}.filter(x=>calMatch(x,{{mine:new Set(['B']),idx:'',sec:''}})).map(x=>x.id)") == ["B"]
    d = '[{id:"A",ex_div:"2026-12-20"},{id:"B",ex_div:"2027-01-18"},{id:"C",ex_div:"2027-01-19"},{id:"D",ex_div:"2026-12-18"},{id:"E"}]'
    assert run(js, f"divItems({d},'2026-12-19').map(x=>x.id)") == ["A", "B"]


def test_release_summary_stays_off():
    assert "pr8k:false" in TPL


# ---------- navigateur
def _open(ch, base, extra="", h=""):
    ch.goto(base + "/web/index.html", "true")
    ch.js("localStorage.clear();localStorage.setItem('hv','{}');" + extra + "true")
    ch.goto("about:blank", "true")  # sinon un simple changement de # ne recharge pas la page
    ch.goto(base + "/web/index.html" + h, "typeof ALL!=='undefined'&&ALL.length>1000&&document.querySelector('#tab-home .icard,#tab-cal h1,#tab-divs h1')")


@need_chrome
def test_stock_page_results_peers_dilution_dividends():
    with served(ROOT) as base, Chrome(1440, 1000) as ch:
        _open(ch, base)
        for i in ("AAPL", "MSFT", "NVDA", "MC.PA", "NESN.SW"):
            ch.js(f"openDetail('{i}','res');true")
            ch.wait(f"window._dc&&window._dc.id==='{i}'&&document.querySelector('.rest tbody tr')")
            assert ch.js("document.querySelectorAll('.rest tbody tr').length") >= 7
            assert ch.js("/Réaction moyenne à J\\+1/.test($('#dbody').textContent)")
        ch.js("openDetail('AAPL');true")
        ch.wait("document.querySelector('.peert')")
        assert ch.js("document.querySelectorAll('.peert tbody tr').length") == 7
        assert ch.js("$('.peert tr.me').textContent").startswith("AAPL")
        ch.js("openDetail('AAPL','health');true")
        ch.wait("/Rachète ses actions/.test($('#dbody').textContent)")
        assert ch.js("/Historique du dividende/.test($('#dbody').textContent)")


@need_chrome
def test_calendars_filters_url_and_click():
    comps = {c["id"]: c for c in json.load(open(os.path.join(ROOT, "data", "screener.json"), encoding="utf-8"))["companies"]}
    day = comps["AAPL"]["next_earnings"]
    want = [i for i in ("AAPL", "MC.PA") if comps[i]["next_earnings"][:7] == day[:7]]
    with served(ROOT) as base, Chrome(390, 800) as ch:
        _open(ch, base, "localStorage.setItem('watchlist',JSON.stringify([{id:'AAPL'},{id:'MC.PA'}]));", f"#t=cal&lv=m&ld={day}&lm=wl")
        assert ch.js("[...document.querySelectorAll('#tab-cal [data-cores]')].map(b=>b.dataset.cores).sort()") == want
        assert ch.js("Math.min(...[...document.querySelectorAll('#tab-cal .calb,#tab-cal .ntool button,#tab-cal .ntool select')].map(b=>b.getBoundingClientRect().height))") >= 44
        assert ch.js("document.documentElement.scrollWidth<=innerWidth+1")
        ch.js("document.querySelector('#tab-cal [data-cores=AAPL]').click();true")
        ch.wait("st.dtab==='res'&&document.querySelector('.rest')")
        ch.js("closeDetail();navTo('divs');$('#tab-divs [data-cf=cmine]').value='';$('#tab-divs [data-cf=cmine]').dispatchEvent(new Event('change'));true")
        n = ch.js("document.querySelectorAll('#tab-divs tbody tr').length")
        assert n > 0 and n == ch.js("divItems(ALL,TODAY).length")
        assert "t=divs" in ch.js("location.hash")


@need_chrome
def test_performance_guardrails_with_lot3():
    with served(ROOT) as base, Chrome(1440, 1000) as ch:
        _open(ch, base)
        ids = ["AAPL", "MSFT", "JPM"]
        ch.js(f"Promise.all({ids}.map(id=>ensureDetail(BYID[id]))).then(()=>true)")
        r = ch.js("""(()=>{const T=f=>{const t=performance.now();f();document.body.offsetHeight;return performance.now()-t;},med=a=>a.sort((x,y)=>x-y)[a.length>>1];
          const o={};for(const tab of ['gen','res','health'])o[tab]=med(%s.map(id=>{const t=T(()=>openDetail(id,tab));closeDetail();return t;}));
          navTo('SP500/list:all');o.list=med([1,2,3,4,5].map(()=>{tblDirty();return T(renderTable);}));
          o.weights=med([1,2,3].map(i=>T(()=>setWeights({...WCUR,growth:10+i},false))));
          st.cview='m';o.cal=T(()=>navTo('cal'));o.divs=T(()=>navTo('divs'));return o;})()""" % ids)
        print("LOT3", r)
        assert max(r["gen"], r["res"], r["health"], r["cal"], r["divs"]) < 200 * SLOW and r["list"] < 50 * SLOW and r["weights"] < 150 * SLOW, r
