import quality as QA

OK = {"id": "AZN.L", "index": "STOXX600", "px_ccy": "GBp", "currency": "GBP", "mcap": 2.7e11, "last_px": 12000.0,
      "pe": 24.6, "op_margin": 0.25, "net_margin": 0.15, "roe": 0.22, "pb": 5.6, "upside": 0.08, "div_yield": 0.02,
      "score": 35, "s_valuation": 40, "next_earnings": "2027-02-09"}


def test_coherent_company_has_no_violation():
    assert QA.check_company(OK, "2026-12-16") == []


def test_each_rule_fires():
    bad = dict(OK, op_margin=-50.8, pe=-3.0, mcap=0, roe=26.8, pb=1394.0, score=101,
               currency="GBp", upside=99.0, div_yield=2.5, next_earnings="2026-10-20")
    fields = {k for k, _ in QA.check_company(bad, "2026-12-16")}
    assert fields == {"op_margin", "pe", "mcap", "roe", "pb", "score", "currency", "upside", "div_yield", "next_earnings"}


def test_gbp_vs_gbx_consistency():
    assert QA.check_company(dict(OK, px_ccy="GBp", currency="GBP")) == []
    assert QA.check_company(dict(OK, px_ccy="GBX", currency="GBP")) == []
    assert QA.check_company(dict(OK, px_ccy="CHF", currency="CHF")) == []
    assert QA.check_company(dict(OK, px_ccy="CHF", currency="EUR"))[0][0] == "currency"


def test_fill_rates_and_build():
    comp = [dict(OK), dict(OK, id="X.L", pe=None), {"id": "MMM", "index": "SP500", "pe": 26.0}]
    rep = QA.build(comp, "2026-12-16 14:00", fixed={"pb": ["MCD", "DVA"]}, failed=["FDXF"], stale=["HUBB"])
    pe = next(r for r in rep["fill"] if r["k"] == "pe")
    assert pe["STOXX600"] == 50.0 and pe["SP500"] == 100.0
    assert rep["fixed"]["pb"]["n"] == 2 and rep["failed"] == ["FDXF"] and rep["n_stale"] == 1
    assert rep["violations"] == {} and rep["no_price"] == ["AZN.L", "X.L", "MMM"]
