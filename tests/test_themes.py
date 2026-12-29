"""Thèmes : précis, sans liste fourre-tout, traduits, et sans colonne « Pourquoi ce thème »."""
import json
import os
import re

import knowledge as K

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = "".join(open(os.path.join(HERE, "src", "js", f), encoding="utf-8").read() for f in sorted(os.listdir(os.path.join(HERE, "src", "js"))))


def companies():
    ids = {k for t in K.CURATED_THEMES for k in t["members"]} | set(K.MOAT)
    return [{"id": i, "sector": "Industrie", "industry": ""} for i in sorted(ids)]


def test_removed_themes_and_column():
    ids = {t["id"] for t in K.apply_themes(companies())}
    assert not ids & {"glp1", "ai_debated", "ai_resilient", "ai_threatened", "ai_winners", "rule40", "turnaround", "regulated"}
    assert "Pourquoi ce thème" not in SRC and "tnote" not in SRC


def test_themes_are_consistent_and_translated():
    cs = companies()
    themes = K.apply_themes(cs)
    en = json.load(open(os.path.join(HERE, "i18n", "en.json"), encoding="utf-8"))
    order = re.findall(r'order=(\["Avantage[^\]]*\])', SRC)
    assert len({t["id"] for t in themes}) == len(themes) and len(order) == 2 and len(set(order)) == 1
    for t in themes:
        assert t["cat"] in json.loads(order[0]), t["cat"]
        for f in ("cat", "name", "desc", "rule", "risks"):
            if t.get(f):
                n = iter(range(99))
                assert t[f] in en or re.sub(r"\d+(?:[.,]\d+)?(?:\s?%)?", lambda m: "{%d}" % next(n), t[f]) in en, (t["id"], f)
    for t in K.CURATED_THEMES:
        assert 8 <= len(t["members"]) <= 40, t["id"]
    assert all(set(c["themes"]) <= {t["id"] for t in themes} for c in cs)
