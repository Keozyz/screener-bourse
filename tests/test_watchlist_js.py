"""Ma liste (watchlist) : lecture tolérante du stockage local et performance depuis l'ajout (template.html)."""
import json

from jsengine import block, run

JS = block("WATCH")


def parse(raw):
    return run(JS, f"wlParse({json.dumps(raw)})")


def test_parse_current_format_and_dedup():
    raw = json.dumps([{"id": "MC.PA", "d": "2026-12-01", "px": 512.3}, {"id": "MC.PA"}, {"id": "AAPL", "px": -3}])
    assert parse(raw) == [{"id": "MC.PA", "d": "2026-12-01", "px": 512.3}, {"id": "AAPL", "d": None, "px": None}]


def test_parse_legacy_and_garbage():
    assert parse('["AAPL","MSFT","AAPL"]') == [{"id": "AAPL", "d": None, "px": None}, {"id": "MSFT", "d": None, "px": None}]
    for bad in (None, "", "{", '{"id":"X"}', "42", '[null, 3, {"x":1}]'):
        assert parse(bad) == []  # jamais d'erreur : liste vide


def test_perf_since_added():
    assert abs(run(JS, "wlPerf({px:100},112)") - 0.12) < 1e-12
    assert run(JS, "wlPerf({px:null},112)") is None   # cours d'ajout inconnu : n.d., pas 0
    assert run(JS, "wlPerf({px:100},null)") is None
    assert run(JS, "wlPerf(undefined,50)") is None
