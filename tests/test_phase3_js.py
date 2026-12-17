"""Phase 3 côté page : recherche (U1), CSV (U2), logos locaux (U4), formats français (U5)."""
import json
import re

from jsengine import TPL, block, run

SEARCH = block("SEARCH")
CSV = re.search(r"const nul = .*?;.*?\n", TPL).group(0) + block("CSV")
FMT = ("var st={ccy:'USD'},DATA={fx:{EUR:1.08}};" + re.search(r"const nul = .*?;.*?\n", TPL).group(0)
       + re.search(r"const D = .*?;\n", TPL).group(0) + block("FMT"))

CO = [{"id": "NESN.SW", "ticker": "NESN", "name": "Nestlé SA", "industry": "Packaged Foods", "mcap": 2e11},
      {"id": "OR.PA", "ticker": "OR", "name": "L’Oréal SA", "industry": "Household & Personal Products", "mcap": 2.2e11},
      {"id": "AAPL", "ticker": "AAPL", "name": "Apple Inc.", "industry": "Consumer Electronics", "mcap": 3e12},
      {"id": "MRK", "ticker": "MRK", "name": "Merck & Co., Inc.", "industry": "Drug Manufacturers", "mcap": 2.5e11},
      {"id": "MRK.DE", "ticker": "MRK.DE", "name": "Merck KGaA", "industry": "Drug Manufacturers", "mcap": 7e10}]


def hits(q):
    return run(SEARCH + f"var ALL={json.dumps(CO)};",
               f"(q=>ALL.map(c=>[rankQ(c,q),c]).filter(x=>x[0]<9).sort((a,b)=>a[0]-b[0]||b[1].mcap-a[1].mcap).map(x=>x[1].ticker))(fold({json.dumps(q)}))")


def test_search_trim_fold_and_apostrophes():
    assert hits("nestle") == ["NESN"]
    assert hits("oreal") == ["OR"]
    assert hits("l'oreal") == ["OR"] and hits("L’ORÉAL") == ["OR"] and hits("loreal") == ["OR"]
    assert hits(" aapl ") == ["AAPL"]
    assert hits("mrk") == ["MRK", "MRK.DE"]  # deux résultats distincts


def test_csv_french_excel():
    out = run(CSV, "csvText([{a:1234.5,b:'=HYPERLINK(1)',c:null,d:'Santé',e:0.1}],[['Prix (x)',c=>c.a],['Nom',c=>c.b],['Vide',c=>c.c],['Secteur',c=>c.d],['Taux (%)',c=>c.e*100]],'fr')")
    head, row = out.lstrip("﻿").split("\r\n")[:2]
    assert head == '"Prix (x)";"Nom";"Vide";"Secteur";"Taux (%)"'
    assert row == '1234,5;"\'=HYPERLINK(1)";;"Santé";10'


def test_csv_international_and_injection():
    out = run(CSV, "csvText([{a:0.25,b:'+cmd',c:'-1'}],[['A',c=>c.a],['B',c=>c.b],['C',c=>c.c]],'intl')")
    assert out.lstrip("﻿").split("\r\n")[1] == '0.25,"\'+cmd","\'-1"'
    assert run(CSV, "[csvCell(Infinity,'fr'),csvCell(NaN,'fr'),csvCell('@x','fr'),csvCell(true,'fr')]") == ["", "", '"\'@x"', "oui"]


def test_french_number_format_and_no_minus_zero():
    assert run(FMT, "[n(1234.56,1),xx(12.34),fr(-0.04,1),fr(-0.0001,0)]") == ["1 234,6", "12,3×", "0,0", "0"]
    assert run(FMT, "pct(-0.0001,1)") == "0,0 %" and run(FMT, "pct(0.1234,1,true)") == "+12,3 %"
    assert run(FMT, "pct(0.00001,1,true)") == "0,0 %"
    assert run(FMT, "[money(-1e3),money(2.5e9)]") == ["-1 000 $", "2,5 Md$"]
    assert run(FMT, "money(-0.2)") == "0 $"


def test_readable_date():
    assert run(FMT, "dateFR('2026-12-16 20:20')") == "16 décembre 2026 à 20 h 20"
    assert run(FMT, "dateFR('2026-12-16')") == "16 décembre 2026"


def test_no_third_party_logo_requests():
    assert "financialmodelingprep" not in TPL and "google.com/s2/favicons" not in TPL
    assert "LOGO_OK.test(c.logo)" in TPL


def test_logo_initials_fit():
    m = re.search(r"function logoHTML\(c,sz\)\{.*?\n\}", TPL, re.S).group(0)
    js = "const esc=x=>x;const LOGO_OK=/^data:image\\/png;base64,/;" + m
    small = run(js, "logoHTML({ticker:'MRK.DE',name:'x'},22)")
    assert ">MR<" in small and "font-size:11px" in small  # audit U4 : jamais sous 11 px
    assert run(js, "logoHTML({ticker:'X',name:'x',logo:'javascript:alert(1)'},40)").count("<img") == 0
