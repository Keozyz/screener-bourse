import numpy as np
import pandas as pd

import scoring as S


def frame(n=40, **over):
    rng = np.random.default_rng(0)
    df = pd.DataFrame({
        "id": [f"T{i}" for i in range(n)], "index": "SP500", "sector": ["Santé", "Industrie"] * (n // 2),
        "pe": rng.uniform(8, 40, n), "fpe": rng.uniform(8, 35, n), "peg": rng.uniform(0.5, 3, n),
        "ev_ebitda": rng.uniform(5, 30, n), "ev_sales": rng.uniform(0.5, 10, n), "fcf_yield": rng.uniform(0, 0.1, n),
        "rev_growth": rng.uniform(-0.1, 0.3, n), "eps_growth": rng.uniform(-0.2, 0.5, n),
        "eps_fwd_growth": rng.uniform(-0.1, 0.3, n), "rev_cagr3": rng.uniform(0, 0.2, n), "ni_cagr3": rng.uniform(0, 0.2, n),
        "roic": rng.uniform(0, 0.3, n), "roe": rng.uniform(0, 0.4, n), "op_margin": rng.uniform(0, 0.4, n),
        "net_margin": rng.uniform(0, 0.3, n), "fcf_margin": rng.uniform(0, 0.3, n), "gross_margin": rng.uniform(0.2, 0.8, n),
        "debt_eq": rng.uniform(0, 3, n), "div_yield": rng.uniform(0, 0.05, n), "tech_raw": rng.integers(-10, 11, n),
    })
    for k, v in over.items():
        df[k] = v
    return df


def test_timing_score_follows_signal_scale():
    assert S.timing_score(-10) == 0 and S.timing_score(0) == 50 and S.timing_score(10) == 100
    assert S.timing_score(-6) == 20 and S.timing_score(None) is None


def test_technical_is_not_in_fundamental_score():
    assert "technical" not in S.WEIGHTS and abs(sum(S.WEIGHTS.values()) - 1) < 1e-9
    a = S.score(frame())
    b = S.score(frame(tech_raw=list(range(-10, 10)) * 2))
    assert (a["score"] == b["score"]).all()
    assert (b["s_technical"] == b["tech_raw"].map(S.timing_score)).all()


def test_negative_multiple_never_ranks_cheap():
    df = frame()
    df.loc[0, "ev_sales"] = -5.0
    df.loc[0, "ev_ebitda"] = -3.0
    out = S._prepare(df)
    assert pd.isna(out.loc[0, "ev_sales"]) and pd.isna(out.loc[0, "ev_ebitda"])


def test_winsorize_clips_extremes():
    s = pd.Series(list(range(100)) + [10_000])
    w = S.winsorize(s)
    assert w.max() < 10_000 and w.min() >= 0


def test_cyclical_uses_normalized_pe_and_ignores_eps_jump():
    df = frame()
    df.loc[0, ["pe", "fpe", "peg", "eps_growth"]] = [4.8, 3.0, 0.01, 69.0]
    df["cyclical"] = False
    df.loc[0, "cyclical"] = True
    df["pe_norm"] = np.nan
    df.loc[0, "pe_norm"] = 60.0
    out = S._prepare(df)
    assert out.loc[0, "v_pe"] == 60.0 and pd.isna(out.loc[0, "v_fpe"]) and pd.isna(out.loc[0, "v_peg"])
    assert pd.isna(out.loc[0, "g_eps"]) and pd.isna(out.loc[0, "g_rev"])
    df.loc[0, ["margin_avg", "op_margin_avg", "net_margin"]] = [0.05, 0.08, 0.6]
    out = S._prepare(df)
    assert out.loc[0, "p_net"] == 0.05 and out.loc[0, "p_op"] == 0.08
    assert out.loc[1, "p_net"] == df.loc[1, "net_margin"]   # non cyclique : marge actuelle
    plain = S.score(frame()).loc[0]
    cyc = S.score(df).loc[0]
    assert cyc["s_valuation"] <= plain["s_valuation"] or cyc["s_growth"] <= plain["s_growth"]


def test_cyclical_with_normalized_loss_ranks_most_expensive():
    df = frame()
    df["cyclical"] = False
    df["norm_loss"] = False
    df.loc[0, ["cyclical", "norm_loss", "pe"]] = [True, True, 4.8]
    out = S._prepare(df)
    assert out.loc[0, "v_pe"] == out["v_pe"].max()


def test_no_artificial_ties_at_rank_one():
    out = S.score(frame())
    assert (out["rank"] == 1).sum() == 1
