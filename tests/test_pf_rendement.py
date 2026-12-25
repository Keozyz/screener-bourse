"""Portefeuille : dividendes encaissés, rendement annualisé, mêmes versements dans un indice (point 8)."""
import json
import os

import pytest

from chrome import ROOT, Chrome, need_chrome
from fake_supa import supa
from jsengine import block, run

JS = block("SERIES") + "\n" + block("PF") + "\n" + block("SIM") + "\nconst R1=()=>({k:1,unk:false});"
J = json.dumps
op = lambda t, q, p, d, sid="A", f=0, **k: dict({"t": t, "q": q, "p": p, "d": d, "sid": sid, "f": f}, **k)
READY = "typeof ALL!=='undefined'&&ALL.length>1000&&document.querySelector('#tab-home .icard')"


def test_dividends_follow_the_shares_held_the_day_before():
    ops = [op("B", 10, 100, "2025-03-10"), op("S", 4, 110, "2025-06-12"), op("B", 5, 100, "2025-09-15")]
    data = {"A": {"dvr": [["2025-09-15", 2], ["2025-06-12", 1.5], ["2025-03-10", 1]]}}
    r = run(JS, f"pfDivs({J(ops)},{J(data)},R1)")
    # acheté le jour du détachement : rien ; vendu ce jour-là : dividende acquis ; 6 titres la veille du troisième
    assert [(x["d"], x["q"], x["m"]) for x in r["list"]] == [("2025-06-12", 10, 15), ("2025-09-15", 6, 12)] and r["miss"] == []


def test_older_dividends_by_month_never_counted_twice():
    ops = [op("B", 10, 100, "2023-01-05"), op("S", 6, 100, "2024-03-20")]
    data = {"A": {"dvr": [["2025-03-14", 1]], "mo": {"m0": "2023-01", "c": [1] * 30, "d": [[2, 5], [14, 5], [26, 1]]}}}
    r = run(JS, f"pfDivs({J(ops)},{J(data)},R1)")["list"]
    assert [(x["d"][:7], x["q"], x["a"]) for x in r] == [("2023-03", 10, 5), ("2024-03", 4, 5), ("2025-03", 4, 1)]
    r = run(JS, f"pfDivs({J(ops)},{J({'A': {}})},R1)")
    assert r == {"list": [], "miss": ["A"]}


def test_gain_and_annual_rate_with_and_without_dividends():
    ops = [op("B", 10, 100, "2024-01-01")]
    r = run(JS, f"(()=>{{const f=pfFlows({J(ops)},R1);return pfSince(f,[{{d:'2024-12-31',m:50}}],1100,'2024-12-31')}})()")
    assert r["gain"] == 100 and r["gainD"] == 150 and r["pct"] == pytest.approx(.1) and r["pctD"] == pytest.approx(.15)
    assert r["irr"] == pytest.approx(.1, abs=1e-6) and r["irrD"] == pytest.approx(.15, abs=1e-6)
    r = run(JS, f"pfSince(pfFlows({J(ops)},R1),[],1100,'2024-06-30')")
    assert r["irr"] is None and r["long"] is False                              # moins d'un an : pas de taux annualisé
    assert run(JS, f"pfSince(pfFlows({J(ops)},()=>null),[],1100,'2025-06-30')") is None


def test_same_amounts_same_days_in_the_index():
    ops = [op("B", 10, 100, "2024-01-01"), op("B", 1, 500, "2024-07-01"), op("S", 5, 120, "2024-10-01")]
    f = f"pfFlows({J(ops)},R1)"
    at = "d=>({'2024-01-01':50,'2024-07-01':100,'2024-10-01':60,'2025-01-01':80})[d]"
    assert run(JS, f"pfBench({f},{at},'2025-01-01')") == {"val": (1000 / 50 + 500 / 100 - 600 / 60) * 80, "out": False}
    assert run(JS, f"pfBench({f},d=>d<'2024-08'?100:1,'2025-01-01')") == {"val": None, "out": True}
    assert run(JS, f"pfBench({f},d=>d<'2024-02'?null:1,'2025-01-01')") == {"val": None, "out": False}
    # un portefeuille investi dans l'indice lui-même donne exactement la même valeur
    own = [op("B", 3, 50, "2024-01-01"), op("S", 1, 60, "2024-10-01")]
    assert run(JS, f"pfBench(pfFlows({J(own)},R1),{at},'2025-01-01').val") == pytest.approx(160)


def test_oversold_quantity_is_ignored():
    r = run(JS, f"pfFlows({J([op('S', 9, 10, '2024-01-02'), op('B', 4, 10, '2024-01-02')])},R1).map(f=>f.m)")
    assert r == [-40, 40]


@need_chrome
def test_performance_tab():
    with supa() as S, Chrome(1440, 900) as ch:
        ch.goto(S.base + "/manifest.webmanifest")
        ch.js("localStorage.setItem('screenx_session',%s);true" % J(J(S.session("u1"))))
        ch.goto(S.base + "/index.html", READY)
        ch.wait("ACCT.sync&&ACCT.sync!=='…'")
        ch.js("pfPut([{t:'B',sid:'AAPL',q:10,p:150,f:1,d:'2024-01-15'},{t:'B',sid:'MC.PA',q:2,p:700,f:0,d:'2024-05-02'}]);st.pft='perf';switchTab('pf');true")
        ch.wait("$('#pfSince')&&$('#pfIx')")
        t = ch.js("$('#pfSince').innerText")
        for w in ("Gain hors dividendes", "Dividendes encaissés", "Gain dividendes compris", "Annualisé hors dividendes", "Annualisé dividendes compris", "S&P 500", "Écart"):
            assert w.lower() in t.lower(), w
        x = ch.js("(()=>{const o=pfAdj(PF.data.ops,BYID),r=pfRate(),d=pfDivs(o,BYID,r);return [d.miss,d.list.map(x=>x.sid+x.d),d.list.reduce((s,x)=>s+x.m,0)]})()")
        assert x[0] == [] and sum(k.startswith("AAPL") for k in x[1]) >= 8 and len(set(x[1])) == len(x[1]) and x[2] > 20
        # niveau de l'indice à deux dates : celui de la série de cours (et non des volumes)
        lv = ch.js("(()=>{const at=pfIxAt('SP500',()=>({k:1})),w=EXT.idx_w.SP500,m=DATA.markets.SP500,i=300,d=new Date(Date.parse(w.d0+'T12:00:00Z')+(w.dt[i]+3)*864e5).toISOString().slice(0,10);return [at(d),w.c[i],at(m.last_date),m.last_px]})()")
        assert lv[0] == lv[1] and 1000 < lv[0] < 20000 and lv[2] == pytest.approx(lv[3], rel=.001)
        ch.js("(()=>{const s=$('#pfIx');s.value='FR1B';s.dispatchEvent(new Event('change',{bubbles:true}));})();true")
        ch.wait("$('#pfIx')&&$('#pfIx').value==='FR1B'&&/CAC 40/.test($('#pfSince table').innerText)")
        assert ch.js("document.querySelectorAll('#pfSince [data-open=undefined]').length") == 0
