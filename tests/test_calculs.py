"""Partie 3 : performances, dividendes, mise à jour du soir, ratios (points 11 à 18)."""
import json
import os
from datetime import date

import numpy as np
import pandas as pd
import pytest
from chrome import ROOT, Chrome, chrome_path, served

need = pytest.mark.skipif(chrome_path() is None or not os.path.exists(os.path.join(ROOT, "web", "index.html")), reason="Chrome ou page absents")
READY = "typeof ALL!=='undefined'&&ALL.length>1000&&document.querySelector('#tab-home .icard')"


def frame(start="2025-06-02", end="2026-12-18", p0=100.0, step=0.0, div=None):
    ix = pd.bdate_range(start, end)
    c = p0 + step * np.arange(len(ix), dtype=float)
    df = pd.DataFrame({"Open": c, "High": c * 1.01, "Low": c * .99, "Close": c, "Adj Close": c, "Volume": 1000.0, "Dividends": 0.0, "Stock Splits": 0.0}, index=ix)
    for d, v in (div or {}).items():
        i = ix.get_loc(pd.Timestamp(d))
        df.iloc[i, df.columns.get_loc("Dividends")] = v
        df.iloc[:i, df.columns.get_loc("Adj Close")] *= 1 - v / c[i - 1]
    return df


# ------------------------------------------------------------------ 11
def test_ytd_starts_at_last_close_of_previous_year():
    import update_data as U
    df = frame()
    df.loc["2026-01-01":, ["Open", "High", "Low", "Close"]] = 110.0   # +10 % dès la première séance de janvier
    assert abs(U.technicals(df, None)["perf_ytd"] - 0.10) < 1e-6
    assert U.technicals(frame(start="2026-01-05"), None)["perf_ytd"] is None  # pas encore coté fin décembre


# ------------------------------------------------------------------ 12
def test_price_performance_excludes_dividends_and_total_return_includes_them():
    import update_data as U
    df = frame(div={"2026-05-20": 5.0})
    t = U.technicals(df, None)
    assert t["perf_1y"] == 0 and t["perf_ytd"] == 0
    r = U.total_returns(df)
    assert abs(r["perf_ytd"] - 1 / 19) < 1e-4 and abs(r["perf_1y"] - 1 / 19) < 1e-4
    assert U.total_returns(df.drop(columns="Adj Close")) == {}
    ldn = df.copy()                                                 # Londres : dividende compté cent fois trop petit par la source
    ldn["Adj Close"] = np.where(ldn.index < "2026-05-20", 100 * (1 - 5 / 100 / 100), 100.0)
    assert abs(U.total_returns(ldn)["perf_1y"] - 1 / 19) < 1e-4
    bad = df.copy(); bad.loc[:"2026-06-01", "Adj Close"] *= .01     # série corrigée incohérente : rien
    assert U.total_returns(bad).get("perf_ytd") is None


def test_history_is_requested_without_dividend_adjustment(monkeypatch):
    import live
    import update_data as U
    seen = []

    class P:
        def history(self, syms, **k):
            seen.append(k.get("adjusted", True))
            return {s: frame() for s in syms}

        def last_quote(self, s):
            return None
    monkeypatch.setattr(U, "P", P())
    U.download_history(["A"]); U.download_weekly(["A"])
    assert seen and not any(seen), seen
    assert "adjusted=False" in open(os.path.join(ROOT, "live.py"), encoding="utf-8").read()


def test_adjusted_close_follows_unit_repair_and_last_session():
    import update_data as U
    from price_clean import clean_history
    df = frame()
    k = df.index[100:103]
    df.loc[k, ["Open", "High", "Low", "Close", "Adj Close"]] /= 100
    assert np.allclose(clean_history(df)["Adj Close"], 100)
    x = U.add_last_session(frame(end="2026-12-17"), {"day": date(2026, 12, 18), "px": 101.0, "prev": 100.0}, date(2026, 12, 18))
    assert x["Adj Close"].iloc[-1] == 101.0 and np.isnan(x["Dividends"].iloc[-1])
    # détachement connu ce jour-là : montant pas encore publié, performance dividendes réinvestis masquée
    assert U.total_returns(x, "2026-12-18") == {} and U.total_returns(x)["perf_ytd"] is not None


# ------------------------------------------------------------------ 13
def test_evening_update_recomputes_multiples_from_the_last_full_collection():
    import ratios as RT
    row = {"id": "A", "mcap": 1000., "ev": 1200., "pe": 20., "fpe": 10., "peg": 2., "ps": 4., "pb": 5., "ev_ebitda": 12., "ev_sales": 3., "ev_fcf": 24.,
           "fcf_yield": .05, "earn_yield": .05, "div_yield": .02, "buyback_yield": .01, "shareholder_yield": .03, "altman_z": 3., "tgt": [120., 90., 150.],
           "pe_avg": 25., "last_px": 100., "val_hist": [{"pe": 25., "ev_ebitda": 10.}] * 3}
    b = RT.price_base(row, {}, {}, 100., "2026-12-18", az=.6)
    for px in (90., 130., 110.):                        # plusieurs soirs de suite : aucune dérive
        row["last_px"] = px
        assert RT.reprice(row, b, [])
    assert row["mcap"] == pytest.approx(1100) and row["ev"] == pytest.approx(1300) and row["pe"] == pytest.approx(22) and row["fpe"] == pytest.approx(11)
    assert row["peg"] == pytest.approx(2.2) and row["ps"] == pytest.approx(4.4) and row["pb"] == pytest.approx(5.5)
    assert row["ev_ebitda"] == pytest.approx(13) and row["ev_sales"] == pytest.approx(3.25) and row["ev_fcf"] == pytest.approx(26)
    assert row["fcf_yield"] == pytest.approx(.05 / 1.1) and row["div_yield"] == pytest.approx(.02 / 1.1) and row["shareholder_yield"] == pytest.approx(.03 / 1.1)
    assert row["upside"] == pytest.approx(120 / 110 - 1) and row["altman_z"] == pytest.approx(3.06)
    # division par deux après la collecte : même capitalisation, objectif divisé
    row["last_px"] = 55.
    RT.reprice(row, b, [["2026-12-21", 2.0], ["2026-06-01", 3.0]])
    assert row["mcap"] == pytest.approx(1100) and row["tgt"][0] == 60 and row["upside"] == pytest.approx(60 / 55 - 1)
    # cours sans rapport (autre unité) : rien ne change
    row["last_px"] = 1.1
    assert not RT.reprice(row, b, []) and row["mcap"] == pytest.approx(1100)


def test_quick_update_uses_the_base(monkeypatch, tmp_path):
    import update_data as U
    prev = json.load(open(os.path.join(ROOT, "data", "screener.json"), encoding="utf-8"))
    rows = [c for c in prev["companies"] if c["id"] in ("AAPL", "MSFT", "KO")]
    prev["companies"] = rows
    prev["base"] = {"AAPL": U.RT.price_base(next(c for c in rows if c["id"] == "AAPL"), {}, {}, 100., "2026-12-17")}
    pe0, cap0 = prev["base"]["AAPL"]["v"]["pe"], prev["base"]["AAPL"]["v"]["mcap"]
    out = {}
    monkeypatch.setattr(U, "load_json", lambda p, d: prev if p == U.MAIN_JSON else d)
    monkeypatch.setattr(U, "save_json", lambda p, o: out.update(o) if p == U.MAIN_JSON else None)
    monkeypatch.setattr(U, "download_history", lambda s: {x: frame(p0=120.) for x in s})
    monkeypatch.setattr(U, "download_weekly", lambda s: {})
    monkeypatch.setattr(U, "fx_history", lambda p: None)
    monkeypatch.setattr(U, "history_and_previous", lambda *a: None)
    monkeypatch.setattr(U, "score_tracking", lambda *a: None)
    monkeypatch.setattr(U, "build_html", lambda *a, **k: None)
    monkeypatch.setattr(U.EV, "LOG", str(tmp_path / "log.json"))
    assert U.quick_update()
    a = next(c for c in out["companies"] if c["id"] == "AAPL")
    assert a["pe"] == pytest.approx(pe0 * 1.2, rel=1e-3) and a["mcap"] == pytest.approx(cap0 * 1.2, rel=1e-3) and a["last_px"] == 120
    assert out["base"]["AAPL"]["v"]["pe"] == pe0          # la base reste celle de la collecte complète


def test_base_is_not_published():
    import site_build as SB
    main, det = SB.split_payload({"companies": [], "base": {"A": 1}})
    assert "base" not in main and "base" not in json.dumps(det)


# ------------------------------------------------------------------ 14
@pytest.mark.parametrize("src,dvr,exp", [
    (None, [["2026-05-26", 1.38]], None),      # ML.PA : versement connu, rendement inconnu
    (0.0, [["2026-05-26", .71]], None),        # SWKS : 0 annoncé malgré des versements
    (None, [["2026-11-05", 2.0]], None),       # BBOX.L
    (None, [], 0.0), (0.0, [["2024-05-01", 1.0]], 0.0), (.03, [["2026-05-01", 1.0]], .03)])
def test_unknown_dividend_is_not_zero(src, dvr, exp):
    import ratios as RT
    r = {"div_yield": src, "buyback_yield": .02, "shareholder_yield": (src or 0) + .02, "dvr": dvr}
    RT.div_rule(r, "2026-12-19")
    assert r["div_yield"] == exp
    assert r["shareholder_yield"] == (None if exp is None else pytest.approx(exp + .02))
    q = {"div_yield": None}
    RT.div_rule(q, "2026-12-19")
    assert q["div_yield"] is None               # aucun historique de versements : inconnu


def _df(n=40):
    r = np.random.RandomState(1)
    return pd.DataFrame([{"id": f"S{i}", "index": "SP500", "sector": "Industrie", "div_yield": .01 + r.rand() * .04, "buyback_yield": r.rand() * .03, "payout": r.rand(),
                          "shareholder_yield": .02 + r.rand() * .05, "shares_cagr3": r.randn() * .02, "net_debt_ebitda": r.rand() * 4, "debt_eq": r.rand(), "current_ratio": 1 + r.rand(),
                          "net_cash": -1., "tech_raw": 0} for i in range(n)])


def test_scores_with_unknown_dividend():
    from scoring import score
    d = _df()
    d.loc[0, ["div_yield", "shareholder_yield", "buyback_yield"]] = np.nan
    d.loc[1, ["div_yield", "buyback_yield"]] = 0
    s = score(d)
    assert s.loc[1, "s_dividend"] == 0 and s.loc[0, "s_dividend"] > 0


# ------------------------------------------------------------------ 15
def test_scoring_leaves_displayed_values_untouched():
    from scoring import score
    d = _df()
    d.loc[0, "payout"] = 3.2
    d.loc[1, ["net_debt_ebitda", "net_cash"]] = [-.7, 5.]
    d.loc[2, ["net_debt_ebitda", "net_cash"]] = [np.nan, 5.]
    s = score(d)
    assert s.loc[0, "payout"] == 3.2 and s.loc[1, "net_debt_ebitda"] == -.7 and np.isnan(s.loc[2, "net_debt_ebitda"])
    assert not [c for c in s.columns if c.startswith("v_")]


def test_no_net_debt_ratio_for_finance():
    import hist_rules as HR
    r = {"sector": "Finance", "net_debt_ebitda": 7.}
    HR.row_rules(r)
    assert r["net_debt_ebitda"] is None


# ------------------------------------------------------------------ 16
FX = {"USD": 1.0, "GBP": 1.34, "PLN": .27, "EUR": 1.17, "TWD": .031, "DKK": .157}


def fpe(**k):
    import update_data as U
    i = {"currency": "USD", "financialCurrency": "USD", "marketCap": 1e9}
    i.update(k)
    return U.fundamentals(i, FX, {}, date(2026, 12, 19))


def test_forward_pe_is_price_over_expected_eps():
    omc = fpe(currentPrice=89.52, forwardEps=10.95385, forwardPE=8.172469, epsCurrentYear=10.10575, trailingEps=1.01, netIncomeToCommon=7.0e8, marketCap=2.44e10)
    assert omc["fpe"] == pytest.approx(8.172, abs=.01)
    hbr = fpe(currency="GBp", currentPrice=260.2, forwardEps=.62574846, forwardPE=4.1582203, epsCurrentYear=.76248, trailingEps=.12)
    assert hbr["fpe"] == pytest.approx(4.158, abs=.01)
    dnp = fpe(currency="PLN", financialCurrency="PLN", currentPrice=37.36, forwardEps=18.18, forwardPE=2.055, epsCurrentYear=1.66443, trailingEps=1.6)
    assert dnp["fpe"] is None and dnp["eps_fwd_growth"] is None and dnp["peg"] is None   # BPA attendu incohérent avec celui de l'exercice
    tsm = fpe(financialCurrency="TWD", currentPrice=349.85, forwardEps=23.42453, forwardPE=14.935, epsCurrentYear=17.50426, netIncomeToCommon=2.5276e12, sharesOutstanding=5.186e9)
    assert tsm["fpe"] == pytest.approx(14.935, abs=.01)
    assert fpe(currency="GBp", financialCurrency="GBP", currentPrice=260., forwardEps=.62)["fpe"] is None   # pence, sans recoupement
    assert fpe(currency="GBp", financialCurrency="GBP", currentPrice=260., forwardEps=62., forwardPE=4.19)["fpe"] is None  # BPA en pence
    assert fpe(currentPrice=10., forwardEps=-1.)["fpe"] is None
    ml = fpe(currency="EUR", financialCurrency="EUR", currentPrice=32.94, epsForward=3.48, forwardPE=9.4655, epsCurrentYear=2.758)
    assert ml["fpe"] == pytest.approx(9.466, abs=.01)


# ------------------------------------------------------------------ 17
@pytest.mark.parametrize("k,bad,ok", [("pe", 501, 499), ("fpe", 501, 499), ("fpe", 1.9, 2.1), ("ev_ebitda", 301, 299), ("peg", 21, 19), ("roic", 2.1, 1.9), ("roic", -2.1, -1.9),
                                      ("eps_growth", 10.1, 9.9), ("eps_fwd_growth", 10.1, 9.9)])
def test_meaningless_ratios_are_dropped(k, bad, ok):
    import ratios as RT
    r = {k: bad}
    assert RT.sanitize_row(r) == [k] and r[k] is None
    r = {k: ok}
    assert RT.sanitize_row(r) == [] and r[k] == ok


def test_peg_needs_real_growth():
    import ratios as RT
    for g in (.005, -.1, 12.):
        r = {"peg": 1.5, "eps_fwd_growth": g}
        RT.sanitize_row(r)
        assert r["peg"] is None
    r = {"peg": 1.5, "eps_fwd_growth": .02}
    RT.sanitize_row(r)
    assert r["peg"] == 1.5


# ------------------------------------------------------------------ 15, 17, 18 : page
@need
def test_page_net_cash_finance_dual_classes_and_total_return():
    with served(ROOT) as b, Chrome(1440, 900) as ch:
        ch.goto(b + "/web/index.html", READY)
        ch.js("Object.assign(BYID.MSFT,{net_cash:5,net_debt_ebitda:null});BYID.JPM.net_debt_ebitda=3;Object.assign(BYID.KO,{net_cash:-5,net_debt_ebitda:1.8});ndFix(ALL);true")
        assert "Tréso. nette" in ch.js("COL.net_debt_ebitda.h(BYID.MSFT)") and ch.js("BYID.JPM.net_debt_ebitda") is None and "1,8" in ch.js("COL.net_debt_ebitda.h(BYID.KO)")
        assert ch.js("csvText([BYID.MSFT],CSV_COLS().filter(([h])=>/Dette nette/.test(h)),'intl').trim().split('\\n')[1]||''") == ""
        # une seule capitalisation pour les deux catégories d'actions, toutes les fiches gardées
        r = ch.js("(()=>{const L=ALL.filter(c=>c.index==='SP500'),w=capW(L),g=L.filter(c=>/^GOOGL?$/.test(c.id));return [g.length,g.reduce((s,c)=>s+w(c),0),Math.min(...g.map(c=>c.mcap)),Math.max(...g.map(c=>c.mcap)),capW([BYID.GOOG])(BYID.GOOG)===BYID.GOOG.mcap]})()")
        assert r[0] == 2 and r[2] <= r[1] <= r[3] and r[4] is True
        ch.js("switchTab('map');true")
        ch.wait("document.querySelector('#treemap .tm-cell[data-id=GOOG]')&&document.querySelector('#treemap .tm-cell[data-id=GOOGL]')")
        a = ch.js("(()=>{const s=i=>{const e=document.querySelector(`#treemap .tm-cell[data-id=${i}]`);return parseFloat(e.style.width)*parseFloat(e.style.height)},m=ALL.find(c=>c.id==='META');return (s('GOOG')+s('GOOGL'))/s('META')*m.mcap/BYID.GOOGL.mcap})()")
        assert .99 < a < 1.01, a
        # performances dividendes réinvestis sur la fiche
        ch.js("Object.assign(BYID.KO,{tr_ytd:.123,tr_1y:.156});true")
        h = ch.js("techTable(BYID.KO).replace(/[\\u202f\\u00a0]/g,' ')")
        assert "Dividendes réinvestis" in h and "12,3" in h and "15,6" in h
        assert "Dividendes réinvestis" not in ch.js("techTable({...BYID.KO,tr_ytd:null,tr_1y:null})")
        m = ch.js("(renderMethod(),document.querySelector('#tab-method').textContent)")
        assert "PER > 500" in m and "PEG > 20" in m
