"""Partie 4 : divisions d'actions, change à la date d'achat, moyennes, séance (points 19 à 22)."""
import os

import pandas as pd
import pytest
from chrome import ROOT, Chrome, chrome_path, served
from jsengine import block, run

need = pytest.mark.skipif(chrome_path() is None or not os.path.exists(os.path.join(ROOT, "web", "index.html")), reason="Chrome ou page absents")
READY = "typeof ALL!=='undefined'&&ALL.length>1000&&document.querySelector('#tab-home .icard')"
JS = block("SERIES") + "\n" + block("PF")
near = lambda a, b, e=1e-6: abs(a - b) < e


# ------------------------------------------------------------------ 19
def _px(start, end, splits=None, freq="B"):
    ix = pd.date_range(start, end, freq=freq)
    df = pd.DataFrame({"Close": 100.0, "Stock Splits": 0.0}, index=ix)
    for d, r in (splits or {}).items():
        df.loc[pd.Timestamp(d), "Stock Splits"] = r
    return df


def test_ten_years_of_splits_with_exact_dates(monkeypatch):
    import update_data as U
    asked = []

    class P:
        def history(self, syms, **k):
            asked.append(list(syms))
            return {"NVDA": _px("2017-01-02", "2026-12-18", {"2021-07-20": 4.0, "2024-06-10": 10.0})}
    monkeypatch.setattr(U, "P", P())
    hist = {"NVDA": _px("2024-12-18", "2026-12-18"), "KLAC": _px("2024-12-18", "2026-12-18", {"2026-06-12": 10.0}), "GE": _px("2024-12-18", "2026-12-18")}
    wk = {"NVDA": _px("2017-01-02", "2026-12-14", {"2021-07-19": 4.0, "2024-06-10": 10.0}, "W-MON"),
          "KLAC": _px("2017-01-02", "2026-12-14", {"2026-06-08": 10.0}, "W-MON"), "GE": _px("2017-01-02", "2026-12-14", {"2019-02-25": 1.04, "2023-01-02": 1.281}, "W-MON")}
    r = U.split_history(list(hist), hist, wk)
    assert r == {"NVDA": [["2021-07-20", 4.0], ["2024-06-10", 10.0]], "KLAC": [["2026-06-12", 10.0]], "GE": []}
    assert asked == [["NVDA"]]
    U.split_history(list(hist), hist, wk, r)     # le lendemain : dates déjà connues, aucune requête de plus
    assert len(asked) == 1


def test_free_share_grants_count_outside_the_us():
    import events as EV
    df = _px("2026-06-01", "2026-06-12", {"2026-06-08": 1.1})
    assert EV.splits(df, "AI.PA") == [["2026-06-08", 1.1]] and EV.splits(df, "FDX") == []
    assert EV.splits(_px("2026-06-01", "2026-06-12", {"2026-06-08": 1.241}), "X.PA") == []


BY = "{X:{id:'X',px_ccy:'USD',last_px:30,chg_1d:0,spl:[['2025-06-02',4],['2026-02-02',0.333333]]},Y:{id:'Y',px_ccy:'USD',last_px:30}}"


def test_quantities_and_cost_follow_splits_without_touching_the_input():
    js = ("(()=>{const ops=[{id:'a',t:'B',sid:'X',q:3,p:120,f:6,d:'2025-01-02'},{id:'b',t:'B',sid:'X',q:12,p:30,f:0,d:'2025-01-03',a:1},"
          "{id:'c',t:'S',sid:'X',q:8,p:60,f:0,d:'2025-09-01'},{id:'d',t:'B',sid:'Y',q:1,p:5,f:0,d:'2020-01-01'}],"
          f"s=JSON.stringify(ops),A=pfAdj(ops,{BY});return {{same:s===JSON.stringify(ops),A,P:pfPositions(A)}}}})()")
    r = run(JS, js)
    assert r["same"]
    a = {o["id"]: o for o in r["A"]}
    assert near(a["a"]["q"], 4) and near(a["a"]["p"], 90) and a["b"]["q"] == 12 and a["d"]["q"] == 1   # × 4 puis ÷ 3
    assert near(a["c"]["q"], 8 / 3) and near(a["c"]["p"], 180)                      # vendu après la division, avant le regroupement
    x = r["P"]["X"]
    assert near(x["q"], 16 - 8 / 3) and near(x["cost"], (366 + 360) * (1 - (8 / 3) / 16)) and x["over"] is False
    # vente exacte de tout après un regroupement : la ligne est soldée
    r = run(JS, f"pfPositions(pfAdj([{{t:'B',sid:'X',q:3,p:10,f:0,d:'2026-01-05'}},{{t:'S',sid:'X',q:1,p:40,f:0,d:'2026-03-02'}}],{BY})).X")
    assert r["q"] == 0 and r["over"] is False and near(r["real"], 10)


def test_csv_keeps_the_already_adjusted_mark():
    r = run(JS, "pfCsvParse('date;type;titre;quantité;prix;frais;nom;c\\n2025-01-02;achat;X;1;2;0;\"N\";oui\\n2025-01-02;achat;X;1;2;0;\"N\";',s=>({id:'X'}))")
    assert [o.get("a") for o in r["ops"]] == [1, None]


# ------------------------------------------------------------------ 20
BYF = "{U:{id:'U',px_ccy:'USD',last_px:110},E:{id:'E',px_ccy:'EUR',last_px:110},G:{id:'G',px_ccy:'GBp',last_px:1100},Z:{id:'Z',px_ccy:'SEK',last_px:10}}"
FX = "{USD:1,EUR:1.2,GBP:1.5,SEK:.1}"
H = "{EUR:{d0:'2025-01-01',dt:[0,1,2],v:[1.0,1.0,1.1]},GBP:{d0:'2025-01-01',dt:[0,1,2],v:[1.25,1.25,1.25]}}"


def _rows(ops, dc):
    r = run(JS, f"pfRows(pfPositions({ops},null,pfRater({BYF},{FX},{H},'{dc}')),{BYF},{FX})")
    return {x["sid"]: x for x in r}


def test_purchases_are_converted_at_their_own_rate():
    ops = ("[{t:'B',sid:'U',q:10,p:100,f:0,d:'2025-01-02'},{t:'B',sid:'E',q:10,p:100,f:0,d:'2025-01-02'},"
           "{t:'B',sid:'G',q:10,p:1000,f:0,d:'2025-01-02'},{t:'B',sid:'Z',q:10,p:10,f:0,d:'2025-01-02'}]")
    u = _rows(ops, "USD")                                    # montants en dollars
    assert near(u["U"]["pl"], 100) and near(u["U"]["fxp"], 0) and u["U"]["unk"] == 0
    assert near(u["E"]["cost"], 1000) and near(u["E"]["pl"], 1320 - 1000) and near(u["E"]["fxp"], 200)
    assert near(u["G"]["cost"], 125) and near(u["G"]["fxp"], 25)       # 10 000 pence = 100 £
    assert u["Z"]["unk"] == 1 and near(u["Z"]["fxp"], 0) and near(u["Z"]["cost"], 10)
    e = _rows(ops, "EUR")                                    # dollars au taux d'aujourd'hui : ÷ 1,2 pour l'affichage en euros
    assert near(e["E"]["pl"] / 1.2, 100) and near(e["E"]["fxp"], 0)
    assert near(e["U"]["cost"] / 1.2, 1000) and near(e["U"]["pl"] / 1.2, 1100 / 1.2 - 1000) and near(e["U"]["fxp"] / 1.2, 1000 / 1.2 - 1000)
    assert near(e["G"]["cost"] / 1.2, 125)


def test_realised_gain_uses_purchase_and_sale_rates():
    ops = "[{t:'B',sid:'E',q:10,p:100,f:0,d:'2025-01-02'},{t:'S',sid:'E',q:5,p:120,f:10,d:'2025-01-03'}]"
    r = _rows(ops, "USD")["E"]
    assert near(r["real"], (600 - 10) * 1.1 - 500) and near(r["cost"], 500)


def test_history_converts_each_day_at_its_own_rate():
    ops = "[{t:'B',sid:'E',q:10,p:100,f:0,d:'2025-01-02'}]"
    h = run(JS, f"pfHist({ops},{{E:{{d0:'2025-01-02',dt:[0,1],c:[100,100]}}}},{BYF},{FX},pfRater({BYF},{FX},{H},'USD'))")
    assert [round(p["val"], 6) for p in h] == [1000, 1100] and [round(p["inv"], 6) for p in h] == [1000, 1000]


# ------------------------------------------------------------------ 21
def test_harmonic_pe_and_exact_performance():
    rows = "[{open:true,val:300,c:{pe:10,p:.5}},{open:true,val:100,c:{pe:50,p:-.5}},{open:true,val:100,c:{pe:null,p:null}}]"
    m = run(JS, f"pfHarm({rows},r=>r.c.pe)")
    assert near(m["v"], 400 / (30 + 2)) and near(m["cover"], .8)
    p = run(JS, f"pfPerf({rows},r=>r.c.p)")
    assert near(p["v"], 400 / (200 + 200) - 1) and near(p["cover"], .8)


# ------------------------------------------------------------------ page
@need
def test_portfolio_page_splits_currency_and_labels():
    with served(ROOT) as b, Chrome(1440, 900) as ch:
        ch.goto(b + "/web/index.html", READY)
        ch.js("ACCT.s={user:{id:'t',email:'a@b.c'}};acctQueue=()=>{};BYID.KLAC.spl=[['2026-06-12',10]];st.ccy='EUR';"
              "PF.data=pfNorm({ops:[{id:'k',t:'B',sid:'KLAC',q:2,p:1000,d:'2026-01-05'},{id:'m',t:'B',sid:'MC.PA',q:1,p:500,d:'2026-01-05'},{id:'g',t:'B',sid:'SHEL.L',q:10,p:3000,d:'2005-01-05'}]});"
              "st.pft='ov';navTo('pf');true")
        ch.wait("document.querySelector('#pfbody table')")
        t = ch.js("document.querySelector('#tab-pf').textContent.replace(/[\\u202f\\u00a0]/g,' ')")
        assert "Dont effet de change" in t and "Taux de change passé inconnu pour 1 opération" in t
        row = ch.js("[...document.querySelectorAll('#pfbody tr')].find(r=>/KLAC/.test(r.textContent)).textContent.replace(/[\\u202f\\u00a0]/g,' ')")
        assert "100" in row and "20" in row
        # séance : même source que le cours
        ch.js("liveApply({at:'2099-01-02 14:20',q:{KLAC:[222,.0321,'2099-01-02']}},liveMap());renderPF();true")
        ch.wait("document.querySelector('#pfbody table')")
        assert "3,2" in ch.js("[...document.querySelectorAll('#pfbody tr')].find(r=>/KLAC/.test(r.textContent)).lastElementChild.textContent")
        # onglet Opérations : division signalée, case « déjà corrigé », saisie intacte
        ch.js("st.pft='ops';renderPF();true")
        s = ch.js("document.querySelector('.pfspl').textContent.replace(/[\\u202f\\u00a0]/g,' ')")
        assert "Division 10 pour 1" in s and "20 × 100" in s, s
        ch.js("document.querySelector('[data-pfadj=k]').click();true")
        assert ch.js("PF.data.ops.find(o=>o.id==='k').a") == 1 and ch.js("PF.data.ops.find(o=>o.id==='k').q") == 2
        assert ch.js("document.querySelector('[data-pfadj=k]').checked") is True and "compté comme" not in ch.js("document.querySelector('.pfspl').textContent")
        ch.js("document.querySelector('[data-pfadj=k]').click();true")
        assert ch.js("'a' in PF.data.ops.find(o=>o.id==='k')") is False
        ch.js("st.pft='qual';renderPF();true")
        q = ch.js("document.querySelector('#pfbody').textContent")
        assert "Volatilité moyenne des lignes" in q and "Baisse maximale moyenne des lignes" in q
        # changement de devise affichée : l'onglet suit
        ch.js("st.pft='ov';renderPF();document.querySelector('#optCcy button[data-v=USD]').click();true")
        ch.wait("document.querySelector('#pfbody table')")
        assert "$" in ch.js("document.querySelector('.pfbig').textContent")
        # « Depuis l'ajout » et « depuis la note »
        p = ch.js("(()=>{WL.set('KLAC',{id:'KLAC',d:'2026-01-05',px:1000,n:'x',nd:'2026-01-05T10:00:00.000Z',np:1000});LIVEQ.KLAC=undefined;const c=BYID.KLAC;c.last_px=110;return [COL.wl_perf.v(c),noteSince(WL.get('KLAC'),c)]})()")
        assert near(p[0], .1) and "10" in p[1] and "-89" not in p[1]


def test_new_rates_are_loaded_on_demand_only():
    import site_build as SB
    main, det = SB.split_payload({"companies": [], "fx_d": {"GBP": {"d0": "2025-01-01", "dt": [0], "v": [1.2]}}})
    assert "fx_d" not in main and det["__ext__"]["fx_d"]["GBP"]["v"] == [1.2] and main["ext"] == ["fx_d"]


def test_splits_reach_the_page_and_stay_in_the_saved_data(monkeypatch):
    """Les divisions étaient retirées juste avant la publication : la page doit les recevoir."""
    import update_data as U
    monkeypatch.setattr(U, "log", lambda *a: None)
    monkeypatch.setattr(U.ETF, "OUT", "/nonexistent")
    p = {"companies": [{"id": "KLAC", "ticker": "KLAC", "index": "SP500", "country": "US", "hq": "", "last_px": 200.0, "spl": [["2026-06-12", 10.0]]}]}
    out = U.attach_news(p)
    assert out["companies"][0]["spl"] == [["2026-06-12", 10.0]] and p["companies"][0]["spl"]
