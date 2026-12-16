import pandas as pd
import pytest

import valhist as V


def frames():
    cols = pd.to_datetime(["2025-12-31", "2024-12-31", "2023-12-31", "2022-12-31", "2021-12-31"])
    inc = pd.DataFrame({c: v for c, v in zip(cols, [(100, 200), (80, 160), (50, 120), (-10, 90), (None, None)])},
                       index=["Net Income Common Stockholders", "Normalized EBITDA"])
    bs = pd.DataFrame({c: v for c, v in zip(cols[:4], [(1000, 300, 100), (1010, 300, 100), (1020, 300, 100), (1030, 300, 100)])},
                      index=["Ordinary Shares Number", "Total Debt", "Cash Cash Equivalents And Short Term Investments"])
    return inc, bs


def test_from_statements_oldest_first_and_skips_empty_years():
    vh = V.from_statements(*frames())
    assert [e["end"] for e in vh] == ["2022-12-31", "2023-12-31", "2024-12-31", "2025-12-31"]
    assert vh[-1] == {"end": "2025-12-31", "ni": 100, "ebitda": 200, "shares": 1000, "debt": 300, "cash": 100}


def test_years_multiples():
    vh = V.from_statements(*frames())
    closes = {"2022-12": 10.0, "2023-12": 12.0, "2024-12": 8.0, "2025-12": 20.0}
    # cours actuel 20, capitalisation actuelle 20 000 (USD), comptes en devise à 2 USD pour 1
    ys = V.years(vh, closes, 20000, 20.0, 2.0)
    y25 = ys[-1]
    assert y25["pe"] == pytest.approx(20000 / 200)                 # bénéfice 100 × 2 USD
    assert y25["ev_ebitda"] == pytest.approx((20000 + 400) / 400)
    y24 = ys[2]
    assert y24["pe"] == pytest.approx(20000 * 8 / 20 * 1.01 / 160)  # cours et actions de l'exercice
    assert ys[0]["pe"] is None and ys[0]["ev_ebitda"] is not None  # perte : pas de PER


def test_missing_price_or_split_like_share_jump_is_skipped():
    vh = V.from_statements(*frames())
    ys = V.years(vh, {"2025-12": 20.0}, 20000, 20.0, 2.0)
    assert [y["pe"] is None for y in ys] == [True, True, True, False]
    vh[1]["shares"] = 250  # division d'actions non retraitée
    ys = V.years(vh, {"2023-12": 12.0, "2025-12": 20.0}, 20000, 20.0, 2.0)
    assert ys[1]["pe"] is None and ys[1]["ev_ebitda"] is None


def test_outlier_multiples_dropped():
    vh = [{"end": "2025-12-31", "ni": 1, "ebitda": 1, "shares": 1, "debt": 0, "cash": 0}]
    ys = V.years(vh, {"2025-12": 10.0}, 1000, 10.0, 1.0)
    assert ys[0]["pe"] is None and ys[0]["ev_ebitda"] is None


def test_summary_needs_three_years():
    ys = [{"pe": 10, "ev_ebitda": 8}, {"pe": 20, "ev_ebitda": None}, {"pe": 30, "ev_ebitda": 12}]
    s = V.summary(ys, 15, 12)
    assert s["pe_avg"] == 20 and s["pe_n"] == 3 and s["pe_vs_avg"] == pytest.approx(-0.25)
    assert s["eve_avg"] is None and s["eve_vs_avg"] is None      # 2 exercices seulement
    assert V.summary(ys, None, None)["pe_vs_avg"] is None


def test_monthly_closes_and_last():
    df = pd.DataFrame({"Close": [10.0, None, 12.5]}, index=pd.to_datetime(["2025-11-01", "2025-12-01", "2026-01-01"]))
    c = V.monthly_closes(df)
    assert c == {"2025-11": 10.0, "2026-01": 12.5} and V.last_close(c) == 12.5
    assert V.monthly_closes(None) == {} and V.last_close({}) is None
