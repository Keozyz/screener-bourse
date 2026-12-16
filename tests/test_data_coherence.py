"""Contrôles de cohérence sur un fichier généré (data/screener.json par défaut, ou SCREENER_JSON).
Ignorés si le fichier n'existe pas (ex. dépôt sans données)."""
import json
import os

import pytest

import quality as QA

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.environ.get("SCREENER_JSON") or os.path.join(ROOT, "data", "screener.json")
pytestmark = pytest.mark.skipif(not os.path.exists(PATH), reason=f"pas de données : {PATH}")


@pytest.fixture(scope="module")
def data():
    with open(PATH, encoding="utf-8") as f:
        return json.load(f)


def _bad(data, field):
    today = data["generated"][:10]
    return [(c["id"], m) for c in data["companies"] for k, m in QA.check_company(c, today) if k == field]


@pytest.mark.parametrize("field", ["gross_margin", "op_margin", "ebitda_margin", "net_margin", "fcf_margin"])
def test_margins_between_minus_and_plus_100(data, field):
    assert _bad(data, field) == []


@pytest.mark.parametrize("field", ["pe", "fpe", "pb", "ev_ebitda", "ev_sales", "mcap", "last_px"])
def test_positive_or_null(data, field):
    assert _bad(data, field) == []


@pytest.mark.parametrize("field", ["roe", "currency", "upside", "div_yield", "next_earnings", "score"])
def test_other_rules(data, field):
    assert _bad(data, field) == []


def test_one_rank_one_per_index(data):
    for idx in ("SP500", "STOXX600"):
        assert sum(1 for c in data["companies"] if c["index"] == idx and c.get("rank") == 1) == 1


def test_freshness_present(data):
    assert set(data.get("freshness", {})) == {"SP500", "STOXX600"}
