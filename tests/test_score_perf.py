import json
from datetime import date, timedelta

import pandas as pd

import score_perf as SP


def closes_for(n, d0, growth):
    """n sociétés ; la société i progresse de growth(i) par jour (cours quotidiens, week-ends inclus)."""
    idx = pd.date_range(d0, periods=200, freq="D")
    return {f"T{i}": pd.Series([100 * (1 + growth(i)) ** k for k in range(200)], index=idx) for i in range(n)}


def rows_for(n, index="SP500"):
    return {f"T{i}": {"score": 100 - i, "index": index} for i in range(n)}  # T0 = meilleure note


def test_quintiles_ranked_best_first():
    cl = closes_for(50, "2026-01-01", lambda i: 0.001 * (50 - i) / 50)  # les mieux notées montent le plus
    r = SP.quintile_returns(rows_for(50), cl, "SP500", date(2026, 1, 1), date(2026, 1, 31))
    assert r["n"] == 50 and r["q"] == sorted(r["q"], reverse=True)
    assert abs(r["all"] - sum(r["q"]) / 5) < 1e-12  # groupes de même taille


def test_too_few_companies_or_prices():
    cl = closes_for(10, "2026-01-01", lambda i: 0.0)
    assert SP.quintile_returns(rows_for(10), cl, "SP500", date(2026, 1, 1), date(2026, 1, 31)) is None
    cl = closes_for(50, "2026-02-01", lambda i: 0.0)  # pas de cours au départ
    assert SP.quintile_returns(rows_for(50), cl, "SP500", date(2026, 1, 1), date(2026, 3, 1)) is None


def test_price_on_tolerates_weekends_not_long_gaps():
    s = pd.Series([10.0, 11.0], index=pd.to_datetime(["2026-01-02", "2026-01-20"]))
    assert SP.price_on(s, date(2026, 1, 4)) == 10.0      # samedi -> vendredi
    assert SP.price_on(s, date(2026, 1, 15)) is None     # 13 jours sans cours
    assert SP.price_on(s, date(2026, 1, 1)) is None      # avant le premier cours


def test_compute_horizons_and_next_date():
    cl = closes_for(50, "2026-01-01", lambda i: 0.0005)
    snaps = [("2026-01-05", rows_for(50)), ("2026-01-12", rows_for(50))]
    res = SP.compute(snaps, cl, date(2026, 1, 1) + timedelta(days=150))
    h1 = res["horizons"]["1m"]
    assert h1["n_starts"] == 2 and h1["SP500"]["n"] == 50 and h1["SP500"]["q1_beats_q5"] == 0
    assert "STOXX600" not in h1
    assert res["horizons"]["6m"]["n_starts"] == 0 and res["horizons"]["6m"]["next"] == "2026-07-06"


def test_from_history_missing_index_and_weekly_sampling(tmp_path):
    for day in ("2026-01-05", "2026-01-06", "2026-01-13"):  # deux dans la même semaine
        (tmp_path / f"snap_{day}_1800.json").write_text(json.dumps(
            {"generated": day, "fields": ["score"], "rows": {f"T{i}": [100 - i] for i in range(50)}}))
    hist = {k: pd.DataFrame({"Close": v}) for k, v in closes_for(50, "2026-01-01", lambda i: 0.001).items()}
    res = SP.from_history(str(tmp_path), hist, date(2026, 3, 1), index_of={f"T{i}": "SP500" for i in range(50)})
    assert res["n_snaps"] == 2 and res["first"] == "2026-01-05"
    assert res["horizons"]["1m"]["SP500"]["n_starts"] == 2
    assert SP.from_history(str(tmp_path / "vide"), {}, date(2026, 3, 1))["horizons"]["1m"]["next"] is None


def test_prune_keeps_one_per_day_after_14_days(tmp_path):
    import snapshots as SN
    names = ["snap_2026-11-01_0900.json", "snap_2026-11-01_1800.json", "2026-11-01.json",
             "snap_2026-12-10_0900.json", "snap_2026-12-10_1800.json"]
    for n in names:
        (tmp_path / n).write_text("{}")
    gone = SN.prune(str(tmp_path), "2026-12-16 18:00")
    assert gone == ["snap_2026-11-01_0900.json"]
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted(set(names) - set(gone))
