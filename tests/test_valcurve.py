"""Courbe du PER et du VE/EBITDA (valcurve.py), et comptes de la SEC pollués par les documents d'assemblée générale."""
import json
import os

import pytest

import history as H
import valcurve as V
from chrome import Chrome, need_chrome, served

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
E = lambda s, e, v, form, filed: {"start": s, "end": e, "val": v, "form": form, "filed": filed}


def test_proxy_statement_amounts_are_ignored():
    """« DEF 14A » reprend le bénéfice net en millions, déposé après le 10-K : 4 801 au lieu de 4 801 000 000."""
    ni = [E("2024-01-01", "2024-12-31", 4e9, "10-K", "2025-02-01")]
    for a, b, v in (("2025-01-01", "2025-03-31", 1e9), ("2025-01-01", "2025-06-30", 2.4e9), ("2025-01-01", "2025-09-30", 3.5e9)):
        ni.append(E(a, b, v, "10-Q", "2025-11-01"))
    ni += [E("2025-01-01", "2025-12-31", 4.8e9, "10-K", "2026-02-01"), E("2025-01-01", "2025-12-31", 4800, "DEF 14A", "2026-04-01")]
    d = H.from_facts({"us-gaap": {"NetIncomeLoss": {"units": {"USD": ni}}}})
    assert d["A"]["ni"][-1] == 4.8e9
    assert d["Q"]["ni"][d["Q"]["end"].index("2025-12-31")] == pytest.approx(1.3e9)


def month(i):
    return f"{2016 + i // 12}-{i % 12 + 1:02d}"


def fake(src="sec", n=120, **k):
    """Cours de 100 à 219 ; 10 actions ; bénéfice de 50 $ par an ; dernier mois : décembre 2025."""
    ys = list(range(2015, 2026))
    A = {"end": [f"{y}-12-31" for y in ys], "ni": [50] * 11, "op": [90] * 11, "da": [10] * 11, "debt": [300] * 11, "cash": [100] * 11, "sh": [10] * 11}
    A.update(k)
    c = {"last_px": 219, "mcap": 2190, "pe": 43.8, "ev_ebitda": 23.9, "px_ccy": "USD"}
    return c, {"src": src, "cur": "USD", "A": A}, {"m0": month(120 - n), "c": [100 + 120 - n + i for i in range(n)]}


def test_multiples_use_price_shares_and_published_accounts():
    v = V.curve(*fake())
    assert v["m0"] == "2016-03" and v["pe"][0] == 20.4 and v["pe"][-1] == 43.8                # 102 × 10 / 50 ; exercice 2015 connu fin mars
    assert v["eve"][-1] == 23.9
    c, h, m = fake(ni=[50] * 9 + [25, 50])
    v = V.curve(dict(c, pe=87.6), h, m)
    i = (2025 - 2016) * 12 + 2 - 2                                                             # comptes 2024 : pas avant fin mars 2025
    assert v["pe"][i - 1] == round(2090 / 50, 1) and v["pe"][i] == round(2100 / 25, 1)
    v = V.curve(*fake(sh=[20] * 6 + [15, 12, 10, 10, 10]))                                     # rachats d'actions
    assert v["pe"][0] == round(102 * 20 / 50, 1)


def test_gaps_stay_empty_and_short_or_doubtful_history_is_hidden():
    v = V.curve(*fake(ni=[50, 50, -5] + [50] * 8))
    assert v["pe"][24:36] == [None] * 12 and v["pe"][36]
    c, h, m = fake(n=30)
    assert V.curve(c, h, m) is None
    c, h, m = fake()
    assert "pe" not in V.curve(dict(c, pe=80), h, m) and V.curve(dict(c, pe=None, ev_ebitda=None), h, m) is None
    c, h, m = fake(sh=[1] * 5 + [10] * 6)                                                      # nombre d'actions incohérent : coupé
    assert V.curve(c, h, m)["m0"] >= "2021-01"
    assert V.curve(c, None, m) is None and V.curve(c, h, None) is None


def test_twelve_months_of_quarters_and_wrong_quarter():
    c, h, m = fake()
    ends = [f"{y}-{q}" for y in range(2016, 2026) for q in ("03-31", "06-30", "09-30", "12-31")]
    h["Q"] = {"end": ends, "ni": [12.5] * 39 + [12.5], "op": [22.5] * 40}
    assert V.curve(c, h, m)["pe"][-1] == 43.8
    h["Q"]["ni"] = [12.5] * 35 + [-37.5] + [12.5] * 4                                          # 4e trimestre 2024 incompatible avec l'exercice
    assert None not in V.curve(c, h, m)["pe"]


def test_other_currency_uses_the_rate_of_the_month():
    c, h, m = fake()
    h["cur"], c["px_ccy"] = "EUR", "USD"
    fx = {"EUR": {"m0": "2016-01", "c": [1.0] * 60 + [1.25] * 60}}
    assert V.curve(c, h, m) is None or V.curve(c, h, m, None) is None                          # taux inconnu : pas de courbe
    v = V.curve(c, h, m, fx)
    assert v["pe"][-1] == 43.8 and v["pe"][0] == round(1020 / 50 * 1.25, 1)


@need_chrome
def test_card_on_the_stock_page():
    with served(ROOT) as b, Chrome(1440, 900) as ch:
        ch.goto(b + "/web/index.html", "typeof ALL!=='undefined'&&ALL.length>1000&&document.querySelector('#tab-home .icard')")
        ch.js("openDetail('AAPL','valo');true")
        ch.wait("window._dc&&_dc.id==='AAPL'&&document.querySelector('#vcurve')")
        t = ch.js("$('#vcurve').innerText")
        assert "Moyenne" in t and "Zone habituelle" in t and ch.js("document.querySelectorAll('#vcurve svg').length") >= 1
        r = ch.js("(()=>{const v=BYID.AAPL.vc.pe.filter(x=>x!==null).sort((a,b)=>a-b),s=vcStat(BYID.AAPL.vc.pe);return [v[0]<=s.lo,s.lo<=s.hi,s.hi<=v[v.length-1],Math.abs(s.avg-v.reduce((a,b)=>a+b)/v.length)<1e-9]})()")
        assert r == [True] * 4
        assert ch.js("(()=>{const c={...BYID.AAPL,vc:null};return vcCard(c)})()") == ""
