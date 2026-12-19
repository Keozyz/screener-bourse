"""Lot 6 : ETF, compositions N-PORT, chevauchement, transparence du portefeuille, simulateur. Aucun accès réseau."""
import json
import os
import re

import pytest

import etf as E
import site_build as SB
from jsengine import block, run

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TPL = open(os.path.join(ROOT, "template.html"), encoding="utf-8").read()
LIST = json.load(open(os.path.join(ROOT, "etf.json"), encoding="utf-8"))
JS = "const DAY=864e5;" + block("ETF") + block("SIM")


# ---------------------------------------------------------------- liste
def test_list_is_complete_and_sourced():
    us = [v for v in LIST.values() if v["z"] == "US"]
    eu = [v for v in LIST.values() if v["z"] == "EU"]
    assert len(us) == len(eu) == 100
    for t, v in LIST.items():
        assert v["n"] and v["cat"], t
        if any(k in v for k in ("fee", "aum", "pea")):
            assert v.get("src"), t  # une valeur relevée à la main a toujours sa source
        if "aum" in v:
            assert v["aum_c"] and re.match(r"20\d\d-\d\d-\d\d$", v["d"]), t
        if "fee" in v:
            assert 0 < v["fee"] < 1.5, t
        if "isin" in v:
            assert E.F13 and re.match(r"[A-Z]{2}[A-Z0-9]{9}\d$", v["isin"]), t


def test_estimates_follow_the_same_index():
    fam = lambda s: re.sub(r"[^a-z0-9]", "", s.lower().replace("investable market", "imi"))
    for t, v in LIST.items():
        if v.get("twin"):
            w = LIST[v["twin"]]
            assert w["z"] == "US"
            if v.get("idx") and w.get("idx"):
                assert fam(v["idx"]) == fam(w["idx"]), t
    assert "twin" not in LIST["PE500.PA"] and "twin" not in LIST["PANX.PA"]  # indices ESG : composition différente


def test_gold_products_are_not_called_ucits():
    assert {t for t, v in LIST.items() if v.get("etc")} == {"SGLN.L", "SGLD.L", "4GLD.DE", "PHAU.L", "PHAG.L"}


# ---------------------------------------------------------------- N-PORT
def line(name, w, cat="EC", iss="CORP", isin="", cusip="", lei="", cc="US", prof="Long", cond=False):
    c = f'<assetConditional desc="x" assetCat="{cat}"/>' if cond else f"<assetCat>{cat}</assetCat>"
    return (f'<invstOrSec><name>{name}</name><lei>{lei}</lei><title>{name}</title><cusip>{cusip}</cusip><identifiers><isin value="{isin}"/></identifiers>'
            f"<curCd>USD</curCd><pctVal>{w}</pctVal><payoffProfile>{prof}</payoffProfile>{c}<issuerCat>{iss}</issuerCat><invCountry>{cc}</invCountry></invstOrSec>")


def nport(*lines):
    return ('<edgarSubmission xmlns="http://www.sec.gov/edgar/nport"><formData><genInfo><repPdDate>2026-09-30</repPdDate></genInfo><invstOrSecs>'
            + "".join(lines) + "</invstOrSecs></formData></edgarSubmission>").encode()


GOOG = "5493006MHB84DD0ZWV18"


def test_nport_keeps_shares_and_sorts_the_rest():
    d = E.parse_nport(nport(line("A", 60, isin="US0000000001"), line("Short", 5, prof="Short"), line("Cash", 12, "STIV", "RF"), line("Bond", 20, "DBT", "UST"),
                            line("Bill", 10, "STIV", "UST"), line("Mtg", 4, "ABS-MBS", "USGSE"), line("Fut", 1, "DE"), line("Odd", 3, "EC", cond=True)))
    assert d["per"] == "2026-09-30" and [x[0] for x in d["eq"]] == ["A", "Odd"]
    assert d["bd"] == {"Trésor américain": 30.0, "Créances hypothécaires": 4.0}
    assert d["cash"] == 12 and d["oth"] == 6


def hold(**k):
    return {"items": {t: dict(E.parse_nport(nport(*v)), acc="a", filed="2026-11-28") for t, v in k.items()}}


CO = [{"id": "GOOG", "index": "SP500", "isin": None}, {"id": "GOOGL", "index": "SP500", "isin": None}, {"id": "ASML.AS", "index": "STOXX600", "isin": "NL0010273215"}]


def test_share_classes_and_receipts_are_one_company():
    h = hold(X=[line("Alphabet C", 5, isin="US02079K1079", cusip="02079K107", lei=GOOG), line("Alphabet A", 6, isin="US02079K3059", cusip="02079K305", lei=GOOG),
                line("ASML ADR", 2, isin="USN070592100", lei="724500Y6DUVHQD6OXN27")],
             Y=[line("ASML", 3, isin="NL0010273215", lei="724500Y6DUVHQD6OXN27", cc="NL")])
    cus = {"02079K107": ["2026-01-01", "GOOG", ""], "02079K305": ["2026-01-01", "GOOGL", ""]}
    H, alias = E.holdings(h, CO, cus)
    assert [(r[2], r[3]) for r in H["X"]["r"]] == [("GOOG", 11.0), ("ASML.AS", 2.0)]
    assert alias == {"GOOGL": "GOOG"}
    assert H["X"]["r"][1][0] == H["Y"]["r"][0][0]  # même clé dans tous les fonds : chevauchement possible


def test_custodian_identifier_is_not_a_company():
    h = hold(X=[line(f"S{i}", 1, isin=f"US000000000{i}", lei=GOOG) for i in range(8)])
    assert len(E.holdings(h, [], {})[0]["X"]["r"]) == 8


# ---------------------------------------------------------------- cours
def test_total_return_reinvests_dividends():
    m = {"m0": "2025-01", "c": [100.0] + [100.0] * 11 + [110.0], "d": [[6, 10.0]]}
    assert E.total_return(m, 12) == pytest.approx(1.1 * 1.1 - 1, abs=1e-4)
    assert E.total_return(m, 13) is None


def test_last_point_is_the_last_close_unless_split():
    m = {"m0": "2026-11", "c": [100.0, 101.0], "d": []}
    assert E.fresh(m, 103.0, "2026-12-18", "2026-12-15")["c"] == [100.0, 103.0]
    assert E.fresh(m, 50.0, "2026-12-18", "2026-12-15") == dict(m, e="2026-12-15")
    assert E.fresh(m, 99.0, "2027-01-04", "2026-12-31")["c"] == [100.0, 101.0, 99.0]


FX = {"GBP": {"m0": "2020-01", "c": [1.5] * 24}, "EUR": {"m0": "2020-01", "c": [1.1] * 24}}


def test_prices_in_another_currency_are_dropped_not_guessed():
    m = {"m0": "2020-01", "c": [100.0, 101.0, 152.0, 102.0, 103.0], "d": [[4, 1.0]]}
    assert E.clean_month(m, FX)["c"] == [100.0, 101.0, None, 102.0, 103.0]
    late = E.clean_month({"m0": "2020-01", "c": [150.0, 151.0, 100.5, 101.0], "d": [[0, 1.0], [3, 2.0]]}, FX)
    assert late == {"m0": "2020-03", "c": [100.5, 101.0], "d": [[1, 2.0]]}
    real = {"m0": "2020-01", "c": [100.0, 70.0, 71.0, 72.0], "d": []}
    assert E.clean_month(real, FX) == real  # une vraie baisse de 30 % est gardée
    real = {"m0": "2020-01", "c": [100.0, 80.0, 98.0, 99.0], "d": []}
    assert E.clean_month(real, FX) == real
    fx = {"GBP": {"m0": "2020-01", "c": [1.24] * 12}, "EUR": {"m0": "2020-01", "c": [1.1] * 12}}
    real = {"m0": "2020-01", "c": [36.63, 29.055, 33.445, 34.0], "d": []}  # fonds Russell 2000, février à avril 2020
    assert E.clean_month(real, fx) == real


def test_absurd_wicks_are_cut():
    n = 30
    ch = {"d0": "2020-01-02", "dt": list(range(n)), "o": [100.0] * n, "c": [100.5] * n, "h": [101.0] * n, "l": [99.5] * n, "v": [1] * n}
    ch["h"][3], ch["l"][5], ch["h"][7] = 121.0, .4, 102.0
    r = E.clean_chart(ch, FX, .03, 4)
    assert r["h"][3] == 100.5 and r["l"][5] == 100.0 and r["h"][7] == 102.0


# ---------------------------------------------------------------- chevauchement : exemple calculé à la main
A = [[1, "A", "AAA", 50], [2, "B", 0, 30], [3, "C", 0, 20]]
B = [[1, "A", "AAA", 10], [2, "B", 0, 60], [4, "D", 0, 30]]


def test_overlap_by_hand():
    # A : min(50, 10) = 10 ; B : min(30, 60) = 30 ; C et D ne sont pas communes -> 40 %, 2 sociétés
    assert run(JS, f"ovRate(ovMap({json.dumps(A)}),ovMap({json.dumps(B)}))") == {"rate": 40, "n": 2}
    x = run(JS, f"ovExpo([{json.dumps(A)},{json.dumps(B)}],[75,25]).map(o=>[o.n,o.tot,o.nb])")
    # A : .75*50 + .25*10 = 40 ; B : .75*30 + .25*60 = 37,5 ; C : 15 ; D : 7,5
    assert x == [["A", 40, 2], ["B", 37.5, 2], ["C", 15, 1], ["D", 7.5, 1]]


def test_portfolio_look_through_by_hand():
    rows = [{"sid": "ETF1", "open": True, "val": 600, "c": {"etf": 1}}, {"sid": "AAB", "open": True, "val": 300, "c": {"name": "A"}},
            {"sid": "ETF2", "open": True, "val": 100, "c": {"etf": 1}}]
    r = run(JS, f"pfLook({json.dumps(rows)},{{ETF1:{json.dumps(A)}}},{{AAB:'AAA'}})")
    top = r["rows"][0]  # société A : 300 en direct + 50 % de 600 via l'ETF = 600 sur 1 000
    assert (top["id"], top["dir"], top["via"], top["w"], top["wv"]) == ("AAA", 300, 300, .6, .3)
    assert r["miss"] == ["ETF2"] and r["etf"] == 700 and r["cov"] == 600


# ---------------------------------------------------------------- simulateur : cas calculés à la main
def sim(mo, **o):
    base = dict(start="2025-01", init=0, monthly=0, reinv=True, feePct=0, feeFix=0)
    base.update(o)
    return run(JS, f"(()=>{{const r=simRun({json.dumps(mo)},Object.assign({json.dumps(base)},{{rate:i=>1}}));if(r)delete r.pts;return r;}})()")


MO = {"m0": "2025-01", "c": [100] * 12 + [110], "d": [[6, 10]], "e": "2026-01-31"}


def test_sim_lump_sum_by_hand():
    # 1 000 à 100 = 10 titres ; dividende 10 par titre = 100 réinvestis à 100 = 1 titre ; 11 titres à 110 = 1 210, un an après
    r = sim(MO, init=1000)
    assert r["val"] == pytest.approx(1210) and r["inv"] == 1000 and r["irr"] == pytest.approx(.21, abs=1e-6)
    # non réinvestis : 10 titres à 110 + 100 encaissés = 1 200
    r = sim(MO, init=1000, reinv=False)
    assert r["val"] == pytest.approx(1200) and r["cash"] == pytest.approx(100) and r["irr"] == pytest.approx(.21, abs=1e-3)


def test_sim_monthly_by_hand():
    # cours 100, 50, 100 : 100 par mois pendant deux mois = 1 + 2 = 3 titres -> 300 pour 200 versés
    r = sim({"m0": "2025-01", "c": [100, 50, 100], "d": [], "e": "2025-03-31"}, monthly=100)
    assert r["val"] == pytest.approx(300) and r["inv"] == 200 and r["irr"] is None  # moins d'un an : pas de taux annuel


def test_sim_fees_by_hand():
    # 1 000 - 1 % - 5 = 985 placés -> 9,85 titres à 100
    r = sim({"m0": "2025-01", "c": [100, 100], "d": [], "e": "2025-02-28"}, init=1000, feePct=1, feeFix=5)
    assert r["val"] == pytest.approx(985) and r["fees"] == pytest.approx(15)


def test_sim_converts_currencies():
    fx = {"EUR": {"m0": "2025-01", "c": [1.0, 1.25]}, "GBP": {"m0": "2025-01", "c": [1.25, 1.25]}}
    mo = {"m0": "2025-01", "c": [100, 125], "d": [], "e": "2025-02-28"}
    go = lambda a, b: run(JS, f"simRun({json.dumps(mo)},{{start:'2025-01',init:1000,monthly:0,reinv:true,rate:i=>simRate({json.dumps(fx)},'{a}','{b}',i)}}).val")
    assert go("USD", "EUR") == pytest.approx(1000)  # +25 % en dollars, dollar -20 % face à l'euro
    assert go("GBp", "GBP") == pytest.approx(1250)
    assert run(JS, "simRate({},'SEK','EUR',24300)") is None


def test_sim_refuses_impossible_input():
    assert sim(MO) is None and sim(MO, init=100, start="2026-01") is None


# ---------------------------------------------------------------- page
def test_heavy_data_is_loaded_on_demand(tmp_path):
    e = {"id": "X.PA", "ticker": "X", "name": "X", "etf": 1, "chart": {"c": [1]}, "mo": {}, "hs": {}, "sec": []}
    main, det = SB.split_payload({"companies": [{"id": "A", "mo": {"c": [1]}}], "etfs": [e], "ehold": {"X": {"r": []}}, "fx_m": {"EUR": {}}})
    assert "mo" not in main["companies"][0] and det["A"]["mo"]
    assert set(main["etfs"][0]) == {"id", "ticker", "name", "etf"} and det["X.PA"]["chart"] and "ehold" not in main and "fx_m" not in main
    assert det["__ehold__"] and det["__ext__"]["fx_m"]


def test_mandatory_notices_and_neutral_words():
    b = TPL[TPL.index("/* ============ lot 6"):TPL.index("function wBanner(){")]
    assert "Performances passées, ne préjugent pas des performances futures." in b and "Estimation d'après" in b
    for w in ("acheter", "vendre", "opportunité", "à saisir", "top picks"):
        assert w not in b.lower(), w
    assert "cusip" not in b.lower()


def test_flags_and_links():
    assert re.search(r"etf:true,etfx:true,sim:true", TPL)
    assert "own(BYID,o.simid)" in TPL and "o.ov.filter(ovOK)" in TPL


# ---------------------------------------------------------------- données réelles (si la collecte a tourné)
@pytest.fixture(scope="module")
def real():
    p = os.path.join(ROOT, E.OUT)
    main = os.path.join(ROOT, "data", "screener.json")
    if not (os.path.exists(p) and os.path.exists(main)):
        pytest.skip("pas de collecte")
    return E.attach(json.load(open(main, encoding="utf-8"))["companies"])


def test_real_data_is_coherent(real):
    co, L, H, fx, alias = real
    ids = {c["id"] for c in co}
    by = {e["id"]: e for e in L}
    assert len(L) >= 190 and not ids & set(by)
    for t, h in H.items():
        assert 85 < sum(r[3] for r in h["r"]) < 105, t
        assert all(r[2] == 0 or r[2] in ids for r in h["r"])
    for e in L:
        if e["full"]:
            assert (e["id"] if e.get("own") else e["twin"]) in H
        assert e["fee"] is None or 0 < e["fee"] < .015
    ws = {r[2]: r[3] for r in H["IVV"]["r"] if r[2]}
    assert len(ws) > 480 and ws["AAPL"] > 3
    assert abs(by["VOO"]["perf_5y"] - by["IVV"]["perf_5y"]) < .002 and -.004 < by["IVV"]["td5"] < .001
