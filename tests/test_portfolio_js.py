"""Portefeuille : opérations, coût moyen, plus-values, change (dont pence britanniques), répartition, historique, import CSV."""
from jsengine import block, run

JS = block("PF")
FX = "{USD:1,EUR:1.1,GBP:1.25,CHF:1.15}"
BY = ("{AAPL:{id:'AAPL',ticker:'AAPL',px_ccy:'USD',last_px:120,chg_1d:0.02,sector:'Tech',div_yield:0.005},"
      "'MC.PA':{id:'MC.PA',ticker:'MC',px_ccy:'EUR',last_px:500,chg_1d:-0.01,sector:'Luxe',div_yield:0.03},"
      "'LGEN.L':{id:'LGEN.L',ticker:'LGEN',px_ccy:'GBp',last_px:300,chg_1d:0,sector:'Finance',div_yield:null}}")


def test_operations_are_validated_and_sorted():
    r = run(JS, "pfNorm({u:5,ops:[{t:'B',sid:'AAPL',q:10,p:100,d:'2025-03-01'},{t:'X',sid:'AAPL',q:1,p:1,d:'2025-01-01'},"
                "{t:'S',sid:'AAPL',q:-1,p:1,d:'2025-01-01'},{t:'B',sid:'AAPL',q:2,p:90,f:'',d:'2024-12-31',id:'a1'},{t:'B',sid:'AAPL',q:1,p:1,d:'31/12/2024'}]})")
    assert r["u"] == 5 and [o["d"] for o in r["ops"]] == ["2024-12-31", "2025-03-01"]
    assert r["ops"][0]["id"] == "a1" and r["ops"][0]["f"] == 0 and r["ops"][1]["id"]
    assert run(JS, "pfNorm('pas du json').ops.length") == 0 and run(JS, "pfNorm(null).ops.length") == 0


def test_average_cost_and_realized_gain():
    ops = ("[{t:'B',sid:'AAPL',q:10,p:100,f:10,d:'2025-01-01'},{t:'B',sid:'AAPL',q:10,p:120,f:10,d:'2025-02-01'},"
           "{t:'S',sid:'AAPL',q:5,p:150,f:5,d:'2025-03-01'}]")
    x = run(JS, f"pfPositions({ops}).AAPL")
    # coût moyen (2200+20)/20 = 111 ; vente de 5 à 150 moins 5 de frais : 750-5-555 = 190
    assert x["q"] == 15 and abs(x["cost"] - 1665) < 1e-9 and abs(x["real"] - 190) < 1e-9 and x["over"] is False
    assert run(JS, f"pfPositions({ops},'2025-01-15').AAPL.q") == 10  # positions à une date


def test_overselling_is_flagged_not_negative():
    x = run(JS, "pfPositions([{t:'B',sid:'A',q:3,p:10,f:0,d:'2025-01-01'},{t:'S',sid:'A',q:5,p:12,f:0,d:'2025-02-01'}]).A")
    assert x["q"] == 0 and x["over"] is True and abs(x["real"] - 6) < 1e-9


def test_rows_convert_currencies_including_pence():
    ops = ("[{t:'B',sid:'AAPL',q:10,p:100,f:0,d:'2025-01-01'},{t:'B',sid:'MC.PA',q:2,p:400,f:0,d:'2025-01-01'},"
           "{t:'B',sid:'LGEN.L',q:100,p:250,f:0,d:'2025-01-01'}]")
    rows = run(JS, f"pfRows(pfPositions({ops}),{BY},{FX})")
    by = {r["sid"]: r for r in rows}
    assert abs(by["AAPL"]["val"] - 1200) < 1e-9 and abs(by["MC.PA"]["val"] - 1100) < 1e-9
    assert abs(by["LGEN.L"]["val"] - 375) < 1e-9 and abs(by["LGEN.L"]["cost"] - 312.5) < 1e-9  # 100 × 300 pence × 1,25 $ / 100
    assert abs(sum(r["w"] for r in rows) - 1) < 1e-9 and rows[0]["sid"] == "AAPL"
    t = run(JS, f"pfTotals(pfRows(pfPositions({ops}),{BY},{FX}))")
    assert abs(t["val"] - 2675) < 1e-9 and abs(t["pl"] - (2675 - 2192.5)) < 1e-9
    assert abs(t["day"] - (1200 * 0.02 / 1.02 + 1100 * -0.01 / 0.99)) < 1e-9


def test_unknown_price_or_currency_is_not_zero():
    rows = run(JS, "pfRows(pfPositions([{t:'B',sid:'X',q:1,p:10,f:0,d:'2025-01-01'}]),{X:{id:'X',px_ccy:'ZZZ',last_px:12}},{USD:1})")
    assert rows[0]["val"] is None and rows[0]["pl"] is None and rows[0]["w"] is None


def test_groups_weighted_average_and_concentration():
    rows = "[{open:true,val:300,c:{sector:'A',pe:10}},{open:true,val:100,c:{sector:'B',pe:null}},{open:true,val:100,c:{sector:'A',pe:30}},{open:false,val:0,c:{sector:'C'}}]"
    g = run(JS, f"pfGroup({rows},r=>r.c.sector)")
    assert g == [{"k": "A", "v": 400, "w": 0.8}, {"k": "B", "v": 100, "w": 0.2}]
    w = run(JS, f"pfWavg({rows},r=>r.c.pe)")
    assert w["v"] == 15 and w["cover"] == 0.8  # la donnée absente n'est pas comptée comme 0
    c = run(JS, "pfConc([{w:.5},{w:.25},{w:.25}])")
    assert abs(c["eff"] - 1 / 0.375) < 1e-9 and c["top5"] == 1


def test_history_uses_holdings_at_each_date():
    ops = "[{t:'B',sid:'AAPL',q:10,p:100,f:0,d:'2025-01-02'},{t:'B',sid:'AAPL',q:10,p:110,f:0,d:'2025-01-04'}]"
    ch = "{AAPL:{d0:'2025-01-01',dt:[0,1,2,3,4],c:[95,100,105,110,115]}}"
    h = run(JS, f"pfHist({ops},{ch},{BY},{FX})")
    assert [p["d"] for p in h] == ["2025-01-02", "2025-01-03", "2025-01-04", "2025-01-05"]  # pas avant le premier achat
    assert [p["val"] for p in h] == [1000, 1050, 2200, 2300] and [p["inv"] for p in h] == [1000, 1000, 2100, 2100]


def test_csv_import_french_and_errors():
    find = "(s=>({'MC.PA':{id:'MC.PA'},'FR0000121014':{id:'MC.PA'},'AAPL':{id:'AAPL'}})[s.toUpperCase()]||null)"
    txt = "date;type;titre;quantité;prix;frais\\n15/03/2025;achat;mc.pa;10;612,40;4,90\\n2025-04-01;Vente;FR0000121014;2;1 650,5;\\n01/05/2025;achat;XYZ;1;10;0\\n01/05/2025;don;AAPL;1;10;0"
    r = run(JS, f"pfCsvParse('{txt}',{find})")
    assert r["ops"] == [{"t": "B", "sid": "MC.PA", "q": 10, "p": 612.4, "f": 4.9, "d": "2025-03-15"},
                        {"t": "S", "sid": "MC.PA", "q": 2, "p": 1650.5, "f": 0, "d": "2025-04-01"}]
    assert r["errs"] == ["Ligne 4 : titre « XYZ » introuvable", "Ligne 5 : type (achat ou vente) illisible"]
    r2 = run(JS, f"pfCsvParse('2025-01-02,buy,AAPL,3,150.25,1',{find})")
    assert r2["ops"][0]["p"] == 150.25 and r2["ops"][0]["t"] == "B"


def test_pence_and_unknown_fx():
    assert run(JS, "fxUsd('GBp',{GBP:1.25})") == 0.0125
    assert run(JS, "fxUsd('NOK',{USD:1})") is None


def test_merge_of_portfolios_saved_before_dated_operations():
    """Portefeuilles d'avant les dates de modification : le plus récent fait foi, une suppression ancienne ne revient pas."""
    op = lambda i, m="": f"{{id:'{i}',t:'B',sid:'A',q:1,p:1,d:'2026-01-01'{m}}}"
    ids = lambda a, b: sorted(o["id"] for o in run(JS, f"pfMerge(pfNorm({a}),pfNorm({b}))")["ops"])
    old, new = f"{{u:80,ops:[{op('x')},{op('y')}]}}", f"{{u:100,ops:[{op('x')}]}}"
    assert ids(old, new) == ids(new, old) == ["x"]
    # une opération datée n'est jamais perdue, quel que soit l'autre côté
    assert ids(f"{{u:80,ops:[{op('z', ',m:90')}]}}", new) == ["x", "z"]
    assert ids(f"{{u:80,ops:[{op('x', ',m:90')}]}}", "{u:100,ops:[],del:{x:95}}") == []
    r = run(JS, f"pfApply(pfNorm({new}),[],500)")
    assert r["del"] == {"x": 500} and r["u"] == 500 and r["u0"] == 100
