"""Pondérations personnalisables : le recalcul fait dans le navigateur (template.html, reweight)
doit donner exactement les mêmes notes et rangs que scoring.score() pour les mêmes poids.
Exécute le JavaScript avec node ou, sur macOS, JavaScriptCore (osascript) ; ignoré sinon."""
import json
import math
import os
import shutil
import subprocess

import pandas as pd
import pytest

import scoring as S
from test_scoring import frame

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TPL = open(os.path.join(ROOT, "template.html"), encoding="utf-8").read()
JS = TPL[TPL.index("/*REWEIGHT>*/"):TPL.index("/*<REWEIGHT*/")]
PILLARS = ["valuation", "growth", "profitability", "health", "dividend", "technical"]


def run_js(companies, weights):
    code = JS + f"\nconst __r=reweight({json.dumps(companies)},{json.dumps(weights)});" \
                "\nJSON.stringify(__r?Object.fromEntries(__r):null);"
    if shutil.which("node"):
        cmd, code = ["node", "-p", code], None
    elif shutil.which("osascript"):
        cmd = ["osascript", "-l", "JavaScript", "-"]
    else:
        pytest.skip("aucun moteur JavaScript (node ou osascript)")
    out = subprocess.run(cmd, input=code, capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def universe():
    a, b = frame(40), frame(30)
    b["index"], b["id"] = "STOXX600", [f"E{i}" for i in range(30)]
    b.loc[:3, "pe"] = None  # piliers incomplets -> 50
    df = S.score(pd.concat([a, b], ignore_index=True))
    df.loc[5, "s_growth"] = None
    df.loc[6:9, [f"s_{p}" for p in S.WEIGHTS]] = 60.0  # ex aequo exacts
    return df


def records(df):
    cols = ["id", "index", "sector"] + [f"s_{p}" for p in PILLARS]
    return [{k: (None if isinstance(v, float) and math.isnan(v) else v) for k, v in r.items()}
            for r in df[cols].to_dict("records")]


def python_expected(df, w):
    """Même formule que scoring.score() (total, note centile, rangs), poids donnés."""
    out = {}
    for idx in df["index"].unique():
        m = df["index"] == idx
        tot = sum(df.loc[m, "s_" + p].fillna(50) * x for p, x in w.items())
        sc = (tot.rank(pct=True) * 100).round(0)
        rk = tot.rank(ascending=False, method="min")
        srk = tot.groupby(df.loc[m, "sector"]).rank(ascending=False, method="min")
        for i in tot.index:
            out[df.at[i, "id"]] = (sc[i], rk[i], srk[i], round(tot[i], 3))
    return out


def check(df, got, exp):
    assert set(got) == set(exp)
    for cid, (sc, rk, srk, raw) in exp.items():
        g = got[cid]
        assert (g["score"], g["rank"], g["sector_rank"]) == (sc, rk, srk), cid
        assert abs(g["score_raw"] - raw) < 1e-9, cid


def test_default_weights_reproduce_python_score():
    df = S.score(pd.concat([frame(40), frame(30).assign(index="STOXX600", id=[f"E{i}" for i in range(30)])],
                           ignore_index=True))
    got = run_js(records(df), {k: round(S.WEIGHTS.get(k, 0) * 100) for k in PILLARS})
    for r in df.itertuples():
        g = got[r.id]
        assert (g["score"], g["rank"], g["sector_rank"]) == (r.score, r.rank, r.sector_rank), r.id
        assert abs(g["score_raw"] - r.score_raw) < 1e-9


def test_custom_weights_ties_and_missing_pillars():
    df = universe()
    w = {"valuation": 50, "growth": 0, "profitability": 10, "health": 20, "dividend": 20, "technical": 0}
    check(df, run_js(records(df), w), python_expected(df, {k: v / 100 for k, v in w.items() if v}))


def test_weights_are_normalised_and_timing_can_be_included():
    df = universe()
    w = {"valuation": 10, "growth": 10, "profitability": 10, "health": 0, "dividend": 0, "technical": 30}
    check(df, run_js(records(df), w), python_expected(df, {k: v / 60 for k, v in w.items() if v}))


def test_all_zero_weights_is_refused():
    assert run_js(records(universe()), {k: 0 for k in PILLARS}) is None
