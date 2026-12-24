import pandas as pd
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


# ---------- dernière séance vide dans l'historique (nuit du 23/12/2026) : complétée par le dernier cours de la même source
def _hist():
    import pandas as pd
    i = pd.to_datetime(["2026-12-18", "2026-12-21", "2026-12-22"])
    return pd.DataFrame({"Open": [368.0, 369, 371], "High": [370.0, 372, 373], "Low": [366.0, 367, 367], "Close": [368.05, 369.8, 367.5],
                         "Volume": [1e5, 2e5, 4e5], "Dividends": 0.0, "Stock Splits": 0.0}, index=i)


Q = {"day": date(2026, 12, 23), "px": 372.3, "prev": 367.5, "hi": 374.1, "lo": 368.3, "vol": 394183}


def test_blank_last_session_is_filled_from_the_last_quote():
    import math
    from update_data import add_last_session
    x = add_last_session(_hist(), Q, date(2026, 12, 23))
    assert x.index[-1].date() == date(2026, 12, 23) and len(x) == 4
    assert x["Close"].iloc[-1] == 372.3 and round(x["Close"].iloc[-1] / x["Close"].iloc[-2] - 1, 4) == 0.0131
    assert math.isnan(x["Open"].iloc[-1])  # ouverture inconnue : pas inventée


def test_doubtful_last_quote_is_ignored():
    from update_data import add_last_session
    d = date(2026, 12, 23)
    for bad in ({"day": date(2026, 12, 22)}, {"prev": 369.8}, {"prev": None}, {"px": None}, {"px": 900.0}, {"px": float("nan")}):
        assert add_last_session(_hist(), {**Q, **bad}, d) is None, bad
    assert add_last_session(_hist(), None, d) is None
    assert add_last_session(_hist().iloc[:-1], Q, d) is None  # une séance manque entre les deux


def test_refresh_uses_the_quote_only_for_late_stocks(monkeypatch):
    import update_data as U
    asked = []

    class P:
        def history(self, symbols, **k):
            return {}

        def last_quote(self, s):
            asked.append(s)
            if s == "KO.PA":
                raise RuntimeError
            return Q
    monkeypatch.setattr(U, "P", P())
    fresh = U.add_last_session(_hist(), Q, date(2026, 12, 23))
    out = {"MC.PA": _hist(), "KO.PA": _hist(), "OK.PA": fresh}
    late = U.refresh_stale(out, datetime(2026, 12, 23, 23, 9, tzinfo=timezone.utc))
    assert late == ["KO.PA"] and set(asked) == {"KO.PA", "MC.PA"}
    assert out["MC.PA"]["Close"].iloc[-1] == 372.3


def test_last_quote_reads_both_answer_formats(monkeypatch):
    """Nuit du 24/12/2026 : sur GitHub, la clôture précédente manquait dans la réponse et rien n'était complété."""
    import data_provider.yfinance_provider as Y
    from update_data import add_last_session
    base = {"regularMarketTime": 1798043710, "exchangeTimezoneName": "Europe/Paris", "regularMarketPrice": 372.3, "regularMarketDayHigh": 374.1,
            "regularMarketDayLow": 368.3, "regularMarketVolume": 394183, "chartPreviousClose": 362.95}
    for extra, ok in (({"previousClose": 367.5}, True), ({"fulldayPrice": 372.3, "fulldayChange": 4.8}, True),
                      ({"fulldayPrice": 380.0, "fulldayChange": 4.8}, False), ({}, False)):
        class T:
            history_metadata = {**base, **extra}

            def __init__(self, s):
                pass

            def history(self, **k):
                pass
        monkeypatch.setattr(Y.yf, "Ticker", T)
        q = Y.YFinanceProvider().last_quote("MC.PA")
        assert q["day"] == date(2026, 12, 23) and q["px"] == 372.3
        assert (add_last_session(_hist(), q, date(2026, 12, 23)) is not None) is ok, extra
        # yfinance récent : heure déjà convertie en horodatage (journal GitHub du 24 décembre 2026 : 0 titre complété sur 1157)
        T.history_metadata["regularMarketTime"] = pd.Timestamp(1798043710, unit="s", tz="UTC").tz_convert("Europe/Paris")
        assert Y.YFinanceProvider().last_quote("MC.PA") == q
