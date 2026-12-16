from datetime import date, datetime, timezone

import freshness as FR


def utc(*a):
    return datetime(*a, tzinfo=timezone.utc)


def test_market_of():
    assert FR.market_of("MMM") == "US" and FR.market_of("QGEN") == "US" and FR.market_of("EDV.TO") == "US"
    assert FR.market_of("AZN.L") == "EU" and FR.market_of("^GSPC") == "US" and FR.market_of("^STOXX") == "EU"


def test_expected_session_at_13h17_paris():  # cas du 16/12/2026 13:17 (12:17 UTC)
    now = utc(2026, 12, 16, 12, 17)
    assert FR.expected_session("US", now) == date(2026, 12, 15)   # séance US du 15 terminée
    assert FR.expected_session("EU", now) == date(2026, 12, 15)   # séance européenne du 16 en cours


def test_expected_session_weekend_and_holiday():
    assert FR.expected_session("US", utc(2026, 12, 19, 12)) == date(2026, 12, 18)   # samedi -> vendredi
    assert FR.expected_session("US", utc(2026, 12, 26, 12)) == date(2026, 12, 24)   # Noël férié


def test_sessions_late():
    assert FR.sessions_late("2026-12-14", "2026-12-15", "US") == 1
    assert FR.sessions_late("2026-12-15", "2026-12-15", "US") == 0
    assert FR.sessions_late("2026-12-11", "2026-12-14", "US") == 1   # week-end ignoré
    assert FR.sessions_late("2026-12-24", "2026-12-28", "US") == 1   # 25 férié


def test_report_flags_us_one_session_behind():
    now = utc(2026, 12, 16, 18, 0)  # après la clôture européenne
    comp = [{"id": f"U{i}", "index": "SP500", "last_date": "2026-12-14"} for i in range(10)] + \
           [{"id": f"E{i}.PA", "index": "STOXX600", "last_date": "2026-12-16"} for i in range(10)] + \
           [{"id": "QGEN", "index": "STOXX600", "last_date": "2026-12-15"}]
    rep = FR.report(comp, {"SP500": {"last_date": "2026-12-14"}, "STOXX600": {"last_date": "2026-12-16"}}, now)
    assert rep["SP500"]["alert"] and rep["SP500"]["lag"] == 1 and rep["SP500"]["n_late"] == 10
    assert not rep["STOXX600"]["alert"] and rep["STOXX600"]["n_late"] == 0   # QGEN à jour sur sa place
