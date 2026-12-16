from datetime import date, datetime, timezone

import ratios as RT

TODAY = date(2026, 12, 16)


def ts(y, m, d):
    return int(datetime(y, m, d, 21, tzinfo=timezone.utc).timestamp())


# ---------------------------------------------------------------- fonds propres / ratios aberrants
def test_negative_equity_nulls_pb_roe_debt_eq():
    r = {"equity": -2.6e9, "pb": None, "roe": 0.97, "debt_eq": 11.9}
    RT.sanitize_row(r)
    assert r["pb"] is None and r["roe"] is None and r["debt_eq"] is None and r["equity_neg"]


def test_negative_pb_from_yahoo_means_negative_equity():  # MCD -582, DELL -413, DVA -16,9
    r = {"pb": -581.7, "roe": 0.5, "debt_eq": 3.0}
    fixed = RT.sanitize_row(r)
    assert r["pb"] is None and r["roe"] is None and r["debt_eq"] is None
    assert set(fixed) == {"pb", "roe", "debt_eq"}


def test_absurd_thresholds():
    hpq = {"equity": 1e8, "pb": 46.1, "roe": 26.8, "debt_eq": 19.8}  # ROE 2 680 %
    RT.sanitize_row(hpq)
    assert hpq["roe"] is None and hpq["pb"] == 46.1 and hpq["debt_eq"] == 19.8
    cl = {"equity": 5e7, "pb": 1394.6, "roe": 2.32, "debt_eq": 12.1}
    RT.sanitize_row(cl)
    assert cl["pb"] is None and cl["roe"] is None
    aapl = {"equity": 7e10, "pb": 50.0, "roe": 1.5, "debt_eq": 1.5}
    RT.sanitize_row(aapl)
    assert aapl == {"equity": 7e10, "pb": 50.0, "roe": 1.5, "debt_eq": 1.5}


def test_negative_multiples_are_never_cheap():
    r = {"pe": 10.0, "ev_sales": -3.2, "ev_ebitda": -23.1, "ev_fcf": 0.0, "fpe": 8.0}
    RT.sanitize_row(r)
    assert r["ev_sales"] is None and r["ev_ebitda"] is None and r["ev_fcf"] is None
    assert r["pe"] == 10.0 and r["fpe"] == 8.0


def test_margins_bounded():
    r = {"op_margin": -50.8, "net_margin": 1.567, "gross_margin": 0.6, "fcf_margin": -1.0}
    RT.sanitize_row(r)
    assert r["op_margin"] is None and r["net_margin"] is None
    assert r["gross_margin"] == 0.6 and r["fcf_margin"] == -1.0


def test_sanitize_is_idempotent():
    r = {"pb": -16.9, "roe": 0.97, "op_margin": 0.2}
    RT.sanitize_row(r)
    snap = dict(r)
    assert RT.sanitize_row(r) == [] and r == snap


# ---------------------------------------------------------------- prochains résultats
def test_next_earnings_skips_past_dates():  # MMM : earningsTimestamp = 2026-10-20 (passé)
    info = {"earningsTimestamp": ts(2026, 10, 20), "earningsTimestampStart": ts(2027, 1, 20),
            "earningsTimestampEnd": ts(2027, 1, 26)}
    assert RT.pick_next_earnings(info, TODAY) == "2027-01-20"


def test_next_earnings_none_when_only_past():
    assert RT.pick_next_earnings({"earningsTimestamp": ts(2026, 10, 20)}, TODAY) is None
    assert RT.pick_next_earnings({}, TODAY) is None


def test_next_earnings_today_counts():
    assert RT.pick_next_earnings({"earningsTimestamp": ts(2026, 12, 16)}, TODAY) == "2026-12-16"


def test_calendar_fallback():
    cal = {"Earnings Date": [date(2026, 10, 20), date(2027, 1, 22)]}
    assert RT.next_from_calendar(cal, TODAY) == "2027-01-22"
    assert RT.next_from_calendar({"Earnings Date": [date(2026, 1, 1)]}, TODAY) is None
    assert RT.next_from_calendar(None, TODAY) is None


def test_future_or_none():
    assert RT.future_or_none("2026-10-20", "2026-12-16") is None
    assert RT.future_or_none("2027-01-20", "2026-12-16") == "2027-01-20"
    assert RT.future_or_none(None, "2026-12-16") is None


# ---------------------------------------------------------------- cycliques
def test_memory_and_energy_are_cyclical():
    assert RT.is_cyclical({"id": "SNDK", "industry": "Technology Hardware, Storage & Peripherals"})
    assert RT.is_cyclical({"id": "EOG", "industry": "Oil & Gas Exploration & Production"})
    assert not RT.is_cyclical({"id": "AAPL", "industry": "Technology Hardware, Storage & Peripherals"})


def test_normalized_pe_and_peak_flag():
    row = {"id": "MU", "industry": "Semiconductors", "mcap": 100.0, "revenue": 50.0, "net_margin": 0.40,
           "series": {"revenue": [40.0, 30.0, 25.0, 50.0], "net_income": [4.0, -3.0, 2.5, 20.0]}}
    f = RT.cyclical_fields(row)
    avg = (0.1 - 0.1 + 0.1 + 0.4) / 4
    assert f["cyclical"] and abs(f["margin_avg"] - avg) < 1e-9
    assert abs(f["pe_norm"] - 100.0 / (avg * 50.0)) < 1e-9   # 16 au lieu d'un PER de 5
    assert f["cyc_peak"]


def test_normalized_pe_none_without_history_or_with_losses():
    short = {"id": "MU", "mcap": 1.0, "revenue": 1.0, "series": {"revenue": [1, 1], "net_income": [0.1, 0.2]}}
    assert RT.cyclical_fields(short)["pe_norm"] is None
    loss = {"id": "MU", "mcap": 1.0, "revenue": 1.0, "series": {"revenue": [1, 1, 1], "net_income": [-1, -1, 0.5]}}
    assert RT.cyclical_fields(loss)["pe_norm"] is None


def test_sndk_losses_on_cycle_is_flagged_peak():  # SNDK : pertes 2023-2025, marge actuelle 67 %
    row = {"id": "SNDK", "mcap": 94.0, "revenue": 20.0, "net_margin": 0.67,
           "series": {"revenue": [6.1, 6.7, 7.4, 20.3], "net_income": [-2.1, -0.7, -1.6, 11.4]}}
    f = RT.cyclical_fields(row)
    assert f["cyc_peak"] and f["norm_loss"] and f["pe_norm"] is None


def test_non_cyclical_fields():
    assert RT.cyclical_fields({"id": "KO", "industry": "Soft Drinks"}) == \
        {"cyclical": False, "pe_norm": None, "margin_avg": None, "op_margin_avg": None,
         "cyc_peak": False, "norm_loss": False}
