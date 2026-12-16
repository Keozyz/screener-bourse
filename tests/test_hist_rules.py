"""Phase 2 (D1-D6) : règles des séries pluriannuelles et des lignes du tableau (hist_rules.py)."""
import pytest

import hist_rules as HR
import update_data as U


# ---------------------------------------------------------------- D1 : zéros
def test_zero_revenue_shares_cogs_eps_become_none():
    # TUB.BR (holding) : CA publié à 0, « marge brute » = −coût ; CEG 2020-2021 : 0 action
    X = {"y": [2022, 2023], "end": ["2022-12-31", "2023-12-31"], "rev": [0.0, 0.0], "cogs": [1968000, 0.0],
         "gp": [-1968000, -2237000], "sh": [0, 329e6], "eps": [0.0, 2.1], "ni": [0.0, 5.0]}
    HR.clean_frame(X)
    assert X["rev"] == [None, None] and X["gp"] == [None, None]
    assert X["cogs"] == [1968000, None] and X["sh"] == [None, 329e6] and X["eps"] == [None, 2.1]
    assert X["ni"] == [0.0, 5.0]  # un bénéfice nul est une vraie valeur


def test_row_zero_revenue_drops_margins_computed_without_revenue():
    r = {"id": "TUB.BR", "sector": "Finance", "revenue": 0.0, "gross_margin": 0.0, "net_margin": 0.0, "op_margin": 0.12}
    HR.row_rules(r)
    assert r["revenue"] is None and r["gross_margin"] is None and r["net_margin"] is None
    assert r["op_margin"] == 0.12  # une marge non nulle vient d'un autre calcul : conservée


# ---------------------------------------------------------------- D2 : trous
def test_gaps_detected_and_no_cagr_across():
    ys = [2021, 2022, 2023, 2026]  # ZEG.L
    assert HR.gaps(ys) == [[2023, 2026]]
    assert HR.cagr([1, 2, 3, 9], ys) is None
    assert HR.cagr([1, 2, 3, 9], ys, start=HR.comparable_start(ys, (), HR.gaps(ys))) is None  # un seul point
    assert HR.cagr([100, 110, 121], [2021, 2022, 2023]) == pytest.approx(0.10)


def test_cagr_uses_real_year_span_and_positive_values():
    assert HR.cagr([None, 100, None, 121], [2020, 2021, 2022, 2023]) == pytest.approx(0.10)  # 2 ans, pas 3
    assert HR.cagr([-5, 10], [2022, 2023]) is None
    assert HR.cagr([5, 0], [2022, 2023]) is None


def test_update_data_cagr_ignores_zero_years():
    # LGEN.L / ZEG.L : la série de 4 ans du tableau passe par la même règle
    assert HR.cagr([None, None, None, 3.9e9], [2021, 2022, 2023, 2026]) is None


# ---------------------------------------------------------------- D3 : ruptures
def test_restated_breaks_detects_spin_off():
    # 3M : 2021 vient du rapport 2022 (qui donnait 2022 = 34,2 Md) ; 2022 retraité ensuite à 26,2 Md (Solventum)
    labels, rev = [2020, 2021, 2022, 2023], [32.2, 35.4, 26.2, 24.6]
    latest = {0: "10K-2022", 1: "10K-2022", 2: "10K-2024", 3: "10K-2025"}
    filings = {("10K-2022", 2): 34.2, ("10K-2022", 1): 35.4, ("10K-2024", 3): 24.6}
    br = HR.restated_breaks(labels, rev, latest.get, lambda f, i: filings.get((f, i)))
    assert br == [2022]


def test_minor_restatement_is_not_a_break():
    labels, rev = [2022, 2023], [100.0, 104.0]
    assert HR.restated_breaks(labels, rev, lambda i: "f", lambda f, i: 102.0) == []


def test_growth_only_since_last_break():
    hist = {"A": {"y": [2021, 2022, 2023, 2024, 2025], "rev": [35.4, 35.0, 32.0, 24.6, 24.9],
                  "ni": [5.9, 5.8, -7, 4.2, 4.4]}, "flags": {"breaks": [2024]}}
    r = {"id": "MMM", "rev_cagr3": -0.12, "ni_cagr3": -0.09, "rev_growth": 0.01}
    HR.row_rules(r, hist)
    assert r["break_year"] == 2024
    assert r["rev_cagr3"] == pytest.approx(24.9 / 24.6 - 1, abs=1e-4)
    assert r["ni_cagr3"] == pytest.approx(4.4 / 4.2 - 1, abs=1e-4)
    assert r["rev_growth"] == 0.01


def test_break_in_last_year_drops_yearly_growth():
    hist = {"A": {"y": [2023, 2024, 2025], "rev": [10, 11, 6]}, "flags": {"breaks": [2025]}}
    r = {"id": "X", "rev_cagr3": 0.2, "rev_growth": -0.4}
    HR.row_rules(r, hist)
    assert r["rev_growth"] is None and r["rev_cagr3"] is None


# ---------------------------------------------------------------- D4 : CA négatif
def test_negative_revenue_insurer():
    X = {"y": [2022, 2023], "end": ["2022-12-31", "2023-12-31"], "rev": [-121.9e9, 41.99e9]}
    assert HR.clean_frame(X) == {"rev_neg": [2022]}
    assert X["rev"] == [None, 41.99e9]
    r = {"id": "LGEN.L", "sector": "Finance", "rev_growth": 0.153, "rev_cagr3": 0.1,
         "series": {"years": ["2022", "2023"], "revenue": [-120e9, 41e9], "op_margin": [-0.01, 0.01]}}
    HR.row_rules(r)
    assert r["rev_neg"] is True and r["rev_growth"] is None and r["rev_cagr3"] is None
    assert r["series"]["revenue"] == [None, 41e9] and r["series"]["op_margin"] == [None, 0.01]


# ---------------------------------------------------------------- D5 : VE des financières
def test_finance_sector_has_no_enterprise_value():
    r = {"id": "BNP.PA", "sector": "Finance", "ev": -2.1e11, "ev_ebitda": 3.0, "ev_sales": 1.2, "ev_fcf": None, "pe": 7.5}
    HR.row_rules(r)
    assert all(r[k] is None for k in HR.EV_FIELDS) and r["pe"] == 7.5
    r = {"id": "MU", "sector": "Technologie", "ev": 1e11, "ev_ebitda": 9.0}
    HR.row_rules(r)
    assert r["ev"] == 1e11 and r["ev_ebitda"] == 9.0


def test_row_rules_idempotent():
    r = {"id": "LGEN.L", "sector": "Finance", "revenue": 1.0, "rev_growth": 0.15, "ev": 3.0,
         "series": {"revenue": [-1.0, 2.0]}}
    HR.row_rules(r)
    snap = dict(r)
    HR.row_rules(r)
    assert r == snap


# ---------------------------------------------------------------- D6 : pays
@pytest.mark.parametrize("de,fr", [("Deutschland", "Allemagne"), ("Vereinigte Staaten von Amerika", "États-Unis"),
                                   ("Australien", "Australie"), ("Bermudas", "Bermudes"), ("China", "Chine"),
                                   ("Singapur", "Singapour"), ("Chile", "Chili"), ("Brasilien", "Brésil"),
                                   ("Jordanien", "Jordanie"), ("Georgien", "Géorgie"), ("Schweiz", "Suisse")])
def test_country_names_translated(de, fr):
    assert U.country_fr(de) == fr


def test_finalize_rows_translates_reused_rows():
    rows = [{"id": "X", "country": "Singapur", "sector": "Industrie"}]
    U.finalize_rows(rows, "2026-12-16", hist={})
    assert rows[0]["country"] == "Singapour"


def test_no_german_country_left_in_map_values():
    german = {"Deutschland", "Schweiz", "Australien", "Singapur", "Brasilien", "Vereinigte Staaten von Amerika"}
    assert not german & set(U.COUNTRY_FR.values())


# ---------------------------------------------------------------- D7 : tickers en double
def test_duplicate_tickers_get_exchange_suffix():
    rows = [{"id": "MRK", "ticker": "MRK", "index": "SP500"}, {"id": "MRK.DE", "ticker": "MRK", "index": "STOXX600"},
            {"id": "BA", "ticker": "BA", "index": "SP500"}, {"id": "BA.L", "ticker": "BA", "index": "STOXX600"},
            {"id": "OR.PA", "ticker": "OR", "index": "STOXX600"}]
    U.finalize_rows(rows, "2026-12-16", hist={})
    assert [r["ticker"] for r in rows] == ["MRK", "MRK.DE", "BA", "BA.L", "OR"]
    U.finalize_rows(rows, "2026-12-16", hist={})  # idempotent
    assert [r["ticker"] for r in rows] == ["MRK", "MRK.DE", "BA", "BA.L", "OR"]


def test_negative_current_revenue_and_zero_gross_margin():
    r = {"id": "EXO.AS", "sector": "Finance", "revenue": -4.3e9, "rev_growth": 0.2, "net_margin": 0.0, "ps": None}
    HR.row_rules(r)
    assert r["revenue"] is None and r["rev_neg"] is True and r["rev_growth"] is None and r["net_margin"] is None
    r = {"id": "BNP.PA", "sector": "Finance", "revenue": 5.6e10, "gross_margin": 0.0}
    HR.row_rules(r)
    assert r["gross_margin"] is None and r["revenue"] == 5.6e10


def test_q_eps_after_splits_blanks_pre_split_quarters():
    ends = ["2020-03-31", "2020-06-30", "2020-09-30", "2020-12-31"]
    eps = [4.0, 4.2, 1.1, 1.2]
    out = HR.q_eps_after_splits(ends, eps, [("2020-08-31", 4)])
    assert out == [None, None, 1.1, 1.2]
    assert HR.q_eps_after_splits(ends, eps, []) == eps
