"""Objectifs des analystes en prix (point 9) et filtres des pages Calendrier et Dividendes (point 10)."""
import os
from datetime import date

import pytest
from chrome import ROOT, Chrome, chrome_path, served

need = pytest.mark.skipif(chrome_path() is None or not os.path.exists(os.path.join(ROOT, "web", "index.html")), reason="Chrome ou page absents")
READY = "typeof ALL!=='undefined'&&ALL.length>1000&&document.querySelector('#tab-home .icard')"
SP = "replace(/[\\u202f\\u00a0]/g,' ')"


def test_targets_are_kept_as_prices():
    import update_data as U
    d = date(2026, 12, 19)
    t = U.targets(350.0, 250.0, 425.0, 337.76, d)
    assert t["tgt"] == [350.0, 250.0, 425.0] and t["tgt_d"] == "2026-12-19" and abs(t["upside"] - 0.0362) < 1e-3
    assert U.targets(3.5, None, None, 350.0, d)["tgt"] is None        # livres au lieu de pence : écarté
    assert U.targets(350.0, 400.0, 425.0, 337.0, d)["tgt"] == [350.0, None, 425.0]  # borne basse au-dessus de la moyenne
    assert U.targets(None, 1.0, 2.0, 1.5, d)["upside"] is None and U.targets(5.0, 4.0, 6.0, None, d)["tgt"] is None
    info = {"currency": "GBp", "financialCurrency": "GBP", "marketCap": 1e9, "currentPrice": 300.0, "targetMeanPrice": 330.0}
    r = U.fundamentals(info, {"GBP": 1.3, "USD": 1.0}, {}, d)
    assert r["tgt"][0] == 330.0 and r["px_ccy"] == "GBp" and abs(r["upside"] - 0.1) < 1e-9


@need
def test_targets_follow_the_displayed_price():
    with served(ROOT) as b, Chrome(1440, 900) as ch:
        ch.goto(b + "/web/index.html", READY)
        ch.js("Object.assign(BYID.AAPL,{last_px:337.76,tgt:[350,250,425],tgt_d:'2026-12-19'});Object.assign(BYID['SHEL.L'],{tgt:[3300,2900,3900]});tgtNow(ALL);true")
        ch.js("openDetail('AAPL','valo');true")
        ch.wait("document.querySelector('#drawer .tgtbar')")
        box = ch.js(f"document.querySelector('#drawer .tgtbar').parentElement.textContent.{SP}")
        assert "350 $" in box and "+4 %" in box and "250 $" in box and "425 $" in box and "relevé du" in box, box
        # cours en séance : le potentiel suit partout
        ch.js("closeDetail();liveApply({at:'2099-01-02 14:20',q:{AAPL:[400,.01,'2099-01-02']}},liveMap());liveShow();navTo('SP500/list:all');st.view='valuation';renderTable();true")
        ch.wait("document.querySelector('#tbl tr[data-id=AAPL]')")
        row = ch.js(f"document.querySelector('#tbl tr[data-id=AAPL]').textContent.{SP}")
        assert "350 $" in row and "-12,5 %" in row.replace("−", "-"), row
        assert abs(ch.js("COL.upside.v(BYID.AAPL)") + 0.125) < 1e-9 and ch.js("PRESETS.find(p=>p.k==='upside').f({...BYID.AAPL,upside:.3,n_analysts:9})") is True
        ch.js("CMP=['AAPL','SHEL.L'];switchTab('compare');true")
        cmp_ = ch.js(f"document.querySelector('#cmpBox').textContent.{SP}")
        assert "Objectif de cours moyen" in cmp_ and "350 $" in cmp_ and "3 300 p" in cmp_
        # données d'avant (sans prix) : le potentiel seul, comme avant
        assert "Potentiel vers" in ch.js("analystBox({...BYID.MSFT,tgt:undefined})") and "NaN" not in ch.js("analystBox({...BYID.MSFT,tgt:undefined})")


@need
@pytest.mark.parametrize("order", [("cal", "divs"), ("divs", "cal")])
def test_calendar_and_dividend_filters_in_both_orders(order):
    with served(ROOT) as b, Chrome(1300, 900) as ch:
        ch.goto(b + "/web/index.html", READY)
        for tab in order:
            ch.js(f"navTo('{tab}');true")
        assert ch.js("(()=>{const i=[...document.querySelectorAll('[id]')].map(e=>e.id);return i.filter((x,k)=>i.indexOf(x)!==k)})()") == []
        for tab in (order[1], order[0]):
            ch.js(f"navTo('{tab}');true")
            for key, val in (("cidx", "FR1B"), ("csec", "Finance"), ("cmine", "wl")):
                assert ch.js(f"(()=>{{st.cidx=st.csec=st.cmine='';navTo('{tab}');const T=document.querySelector('#tab-{tab}'),s=[...T.querySelectorAll('select')].find(x=>[...x.options].some(o=>o.value==='{val}'));"
                             f"s.value='{val}';s.dispatchEvent(new Event('change'));return st.{key}}})()") == val, (tab, key)
