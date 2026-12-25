"""Suivi des sources, garde-fou de la collecte complète, workflow de tests."""
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone

import pytest

import garde
import sources as S

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T0 = datetime(2026, 12, 21, 18, 0, tzinfo=timezone.utc)
day = lambda n: T0 + timedelta(days=n)


@pytest.fixture(autouse=True)
def tmp(monkeypatch, tmp_path):
    monkeypatch.setenv("SCREENER_SOURCES", str(tmp_path / "sources.json"))
    monkeypatch.setenv("SCREENER_DATA", str(tmp_path))
    return tmp_path


def row(k, now):
    return next(r for r in S.table(now) if r["l"] == S.SOURCES[k][0])


def test_success_failure_and_delay():
    assert S.mark("events", 500, now=T0)
    assert row("events", day(5))["late"] is False and row("events", day(6))["late"] is True
    assert not S.mark("events", 0, now=day(1))              # aucune donnée
    assert not S.mark("events", 200, now=day(1))            # résultat fondu de moitié
    assert not S.mark("events", 500, (3, 40), now=day(1))   # la source refuse presque toutes les requêtes
    assert row("events", day(1))["ok"].startswith("2026-12-21") and row("events", day(1))["n"] == 500


def test_a_dead_feed_is_seen_even_if_the_others_work():
    S.feeds([("A", 12), ("B", 30)], now=T0)
    S.feeds([("A", 0), ("B", 30)], now=day(4))
    L = {r["l"]: r["late"] for r in S.table(day(4))}
    assert L == {"A": True, "B": False}
    S.feeds([("B", 30)], now=day(5))                        # flux retiré de la liste
    assert [r["l"] for r in S.table(day(5))] == ["B"]


def test_one_alert_a_day_and_only_on_scheduled_runs():
    assert S.check(T0, True) == ([], False)                 # premier passage : le délai part d'aujourd'hui
    msgs, go = S.check(day(10), False)
    assert msgs and not go
    assert S.check(day(10), True)[1] and not S.check(day(10) + timedelta(hours=3), True)[1] and S.check(day(11), True)[1]
    assert S.check(T0, True, {"at": "2026-12-20 08:00", "why": ["900 sociétés contre 1159"]})[0][-1].endswith("900 sociétés contre 1159")


def test_shrunken_result_never_replaces_the_file(tmp):
    p = str(tmp / "x.json")
    assert S.write_items("segments", p, {str(i): 1 for i in range(100)}, now=T0)
    assert not S.write_items("segments", p, {"1": 1}, now=day(1))
    assert len(json.load(open(p))["items"]) == 100
    assert S.write_items("segments", p, {str(i): 1 for i in range(90)}, now=day(2)) and len(json.load(open(p))["items"]) == 90


def rows(n=200, **k):
    return [dict({"id": f"S{i}", "index": "SP500", "ix": ["SP500"], "currency": "USD", "sector": "X", "chart": {"c": [1]}, "last_px": 50. + i,
                  **{f: 10. + i for f in ("mcap", "revenue", "net_income", "ebitda", "debt", "cash", "pe", "ev_ebitda", "pb", "roe", "roic", "op_margin", "net_margin", "rev_growth", "debt_eq")}}, **k) for i in range(n)]


def test_guard_accepts_an_ordinary_week():
    new = rows()
    for i, r in enumerate(new):
        r["mcap"] *= 1.04
        if i < 5:
            r["revenue"] *= 3
    assert garde.compare(rows(), new) == [] and garde.compare([], new) == [] and garde.compare(rows(), rows(196)) == []


@pytest.mark.parametrize("change,word", [
    (lambda L: L[:180], "sociétés contre"),
    (lambda L: [dict(r, pe=None) if i < 30 else r for i, r in enumerate(L)], "champ pe"),
    (lambda L: [dict(r, mcap=r["mcap"] * 100) if i < 20 else r for i, r in enumerate(L)], "champ mcap"),
    (lambda L: [dict(r, currency="GBp") if i < 10 else r for i, r in enumerate(L)], "devise"),
])
def test_guard_refuses_a_collapse(change, word):
    assert any(word in w for w in garde.compare(rows(), change(rows())))


def test_guard_ignores_splits_but_not_missing_profiles():
    new = [dict(r, last_px=r["last_px"] / 10, spl=[["2026-12-01", 10]]) if i < 40 else r for i, r in enumerate(rows())]
    assert garde.compare(rows(), new) == []
    assert garde.compare(rows(), rows(), failed=["S1"] * 30)


def test_refused_collection_keeps_the_previous_files(monkeypatch, tmp):
    """update_data.main : rien n'est écrasé, la page est construite avec les anciennes données, code de sortie 3."""
    src = open(os.path.join(ROOT, "update_data.py"), encoding="utf-8").read()
    i = src.index("why = garde.compare(")
    assert i < src.index("history_and_previous(companies, generated)", i) < src.index("save_json(MAIN_JSON, payload)", i)
    block = src[i:src.index("garde.accept()", i)]
    assert "build_html(prev_payload)" in block and "sys.exit(REFUSED)" in block and "save_json" not in block
    garde.refuse(["a"], "2026-12-20 08:00")
    assert garde.last_refusal() == {"at": "2026-12-20 08:00", "why": ["a"]}
    garde.accept()
    assert garde.last_refusal() is None


def test_plan_waits_a_day_after_a_refusal(monkeypatch, tmp):
    import plan_run as P
    monkeypatch.chdir(tmp)
    os.makedirs("data")
    open("data/screener.json", "w").write("{}")
    monkeypatch.setenv("MODE", "auto")
    monkeypatch.setattr(P, "now", datetime(2026, 12, 26, 8, 0))  # samedi
    st = {"full": "2026-12-19T09:00:00"}
    json.dump(st, open("data/state.json", "w"))
    assert P.choose() == "full"
    json.dump(dict(st, refus="2026-12-26T07:30:00"), open("data/state.json", "w"))
    assert P.choose() == "news"
    monkeypatch.setattr(P, "now", datetime(2026, 12, 27, 10, 0))
    assert P.choose() == "full"


def test_check_command(tmp):
    out = tmp / "out"
    env = dict(os.environ, GITHUB_OUTPUT=str(out), GITHUB_EVENT_NAME="schedule")
    r = subprocess.run([sys.executable, "sources.py", "check"], cwd=ROOT, env=env, capture_output=True, text=True)
    assert r.returncode == 0 and out.read_text() == "alert=0\n"


def test_workflows():
    up = open(os.path.join(ROOT, ".github/workflows/update.yml"), encoding="utf-8").read()
    assert up.index("python sources.py check") < up.index("actions/cache/save") < up.index("id: deploy2") < up.index("steps.src.outputs.alert == '1'")
    t = open(os.path.join(ROOT, ".github/workflows/tests.yml"), encoding="utf-8").read()
    assert "secrets." not in t and re.search(r"permissions:\n  contents: read\n\n", t) and "write" not in t
    assert all(re.fullmatch(r"[0-9a-f]{40}", u) for u in re.findall(r"uses: \S+@(\S+)", t))
    assert "push:" in t and "pull_request:" in t and "pull_request_target" not in t and "--require-hashes" in t


def test_every_source_is_marked_somewhere():
    code = "".join(open(os.path.join(ROOT, f), encoding="utf-8").read() for f in os.listdir(ROOT) if f.endswith(".py") and f != "sources.py")
    for k in S.SOURCES:
        assert re.search(rf'SRC\.(mark|mark_n|write_items)\("{k}"', code), k
