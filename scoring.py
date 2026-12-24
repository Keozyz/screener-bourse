# -*- coding: utf-8 -*-
"""Notes 0-100 : cinq piliers fondamentaux -> « Note fondamentale » ; timing technique à part.

- Chaque indicateur est classé en centile au sein de l'indice (par secteur pour valorisation et santé),
  après écrêtage (winsorisation) au 2e-98e centile de l'indice.
- Un multiple négatif ou aberrant est None avant classement (ratios.sanitize_row) : il ne peut pas
  être classé « bon marché ».
- Cycliques (ratios.is_cyclical) : le PER est remplacé par un PER sur bénéfice normalisé (marge nette
  moyenne pluriannuelle x CA actuel), PER prévisionnel et PEG sont ignorés ; les marges nette et
  opérationnelle du pilier rentabilité sont les moyennes pluriannuelles ; le pilier croissance ne
  retient que les croissances sur 3 ans (les variations sur un an récompensent les sorties de creux).
- Le pilier « technique » n'entre plus dans la note : s_technical = timing technique, dérivé du même
  score que le signal (tech_raw de -10 à +10 -> 0 à 100). Une seule mesure technique.
"""
import numpy as np
import pandas as pd

PILLARS = {
    "valuation": [("v_pe", -1), ("v_fpe", -1), ("v_peg", -1), ("ev_ebitda", -1), ("ev_sales", -1), ("fcf_yield", +1)],
    "growth": [("g_rev", +1), ("g_eps", +1), ("g_eps_fwd", +1), ("rev_cagr3", +1), ("ni_cagr3", +1)],
    "profitability": [("roic", +1), ("roe", +1), ("p_op", +1), ("p_net", +1), ("fcf_margin", +1), ("gross_margin", +1)],
    "health": [("v_nde", -1), ("debt_eq", -1), ("interest_cov", +1), ("current_ratio", +1), ("piotroski", +1), ("altman_z", +1)],
    "dividend": [("shareholder_yield", +1), ("div_yield", +1), ("v_payout", -1), ("shares_cagr3", -1)],
}
# Anciennes pondérations (valorisation 20, croissance 18, rentabilité 22, santé 15, dividende 7,
# technique 18) ramenées à 100 % sans la technique.
WEIGHTS = {"valuation": 0.24, "growth": 0.22, "profitability": 0.27, "health": 0.18, "dividend": 0.09}
SECTOR_RELATIVE = {"valuation", "health"}
FIN_SECTORS = {"Finance", "Immobilier"}
WINSOR = (0.02, 0.98)


def timing_score(tech_raw):
    """tech_raw (-10..+10, somme des 10 contrôles du signal) -> 0..100."""
    try:
        v = float(tech_raw)
    except (TypeError, ValueError):
        return None
    return None if np.isnan(v) else round((v + 10) * 5)


def winsorize(s, lo=WINSOR[0], hi=WINSOR[1]):
    s = pd.to_numeric(s, errors="coerce")
    if s.notna().sum() < 10:
        return s
    a, b = s.quantile(lo), s.quantile(hi)
    return s.clip(lower=a, upper=b)


def _prepare(df):
    df = df.copy()
    base = {"pe", "fpe", "peg", "eps_growth", "eps_fwd_growth", "rev_growth", "op_margin", "net_margin",
            "pe_norm", "margin_avg", "op_margin_avg", "buyback_yield", "net_cash", "tech_raw", "net_debt_ebitda", "payout"}
    for k in base | {c for m in PILLARS.values() for c, _ in m if not c.startswith(("v_", "g_", "p_"))}:
        if k not in df:
            df[k] = np.nan
    if "cyclical" not in df:
        df["cyclical"] = False
    cyc = df["cyclical"].fillna(False).astype(bool)
    num = lambda k: pd.to_numeric(df[k], errors="coerce")
    df["v_pe"] = num("pe").where(~cyc, num("pe_norm"))
    if "norm_loss" in df:  # cyclique en perte sur le cycle : PER normalisé = le pire du classement
        df.loc[cyc & df["norm_loss"].fillna(False).astype(bool), "v_pe"] = 1e6
    df["v_fpe"] = num("fpe").where(~cyc)
    df["v_peg"] = num("peg").where(~cyc)
    df["g_eps"] = num("eps_growth").where(~cyc)
    df["g_eps_fwd"] = num("eps_fwd_growth").where(~cyc)
    df["g_rev"] = num("rev_growth").where(~cyc)
    df["p_net"] = num("net_margin").where(~cyc, num("margin_avg"))
    df["p_op"] = num("op_margin").where(~cyc, num("op_margin_avg"))
    for k in ("v_pe", "v_fpe", "v_peg", "ev_ebitda", "ev_sales"):
        df[k] = pd.to_numeric(df[k], errors="coerce").where(lambda s: s > 0)  # sécurité : jamais un multiple <= 0
    # ajustements pour le classement seulement (colonnes v_…) : les valeurs affichées ne changent pas
    df["v_nde"] = num("net_debt_ebitda").where(num("net_debt_ebitda") > 0)
    df.loc[num("net_cash") > 0, "v_nde"] = -1  # trésorerie nette = meilleur cas
    df["v_payout"] = num("payout").clip(upper=1.5)
    return df


def score(df):
    df = _prepare(df)
    df["s_technical"] = df["tech_raw"].map(timing_score)
    if "ix" not in df:
        df["ix"] = [[i] for i in df["index"]]
    main = list(df["index"].unique())
    done = {idx: _score_group(df[[idx in ix for ix in df["ix"]]].copy()) for idx in main}
    # une société présente dans plusieurs univers garde la note de son indice principal
    out = pd.concat([g[g["index"] == idx] for idx, g in done.items()])
    # notes de piliers dans ses autres univers : sans elles, la page ne peut pas reclasser un univers avec d'autres pondérations
    other = [{k: [None if pd.isna(v) else v for v in done[k].loc[i, ["s_" + p for p in WEIGHTS]]] for k in ix if k != main_ix and k in done} or None
             for i, ix, main_ix in zip(out.index, out["ix"], out["index"])]
    out["s_ix"] = pd.Series(other, index=out.index, dtype=object)
    return out.loc[df.index].drop(columns=["v_pe", "v_fpe", "v_peg", "g_eps", "g_eps_fwd", "g_rev", "p_net", "p_op", "v_nde", "v_payout"])


def _score_group(df):
    """Notes et rangs au sein d'un univers (df : tous ses membres)."""
    m_idx = pd.Series(True, index=df.index)
    sub = df[m_idx]
    for p, metrics in PILLARS.items():
        parts = []
        for k, d in metrics:
            s = winsorize(sub[k])
            if p == "health" and k in ("altman_z", "v_nde", "interest_cov", "current_ratio"):
                s = s.where(~sub["sector"].isin(FIN_SECTORS))
            grp = sub["sector"] if p in SECTOR_RELATIVE else pd.Series("all", index=sub.index)
            parts.append(s.groupby(grp).rank(pct=True, ascending=d > 0))
        m = pd.concat(parts, axis=1)
        mean = m.mean(axis=1, skipna=True).where(m.notna().sum(axis=1) >= 2)
        df.loc[m_idx, "s_" + p] = (mean.rank(pct=True) * 100).round(0)
    no_ret = m_idx & (pd.to_numeric(df["div_yield"], errors="coerce") <= 0) & \
        (pd.to_numeric(df["buyback_yield"], errors="coerce").fillna(0) <= 0)
    df.loc[no_ret, "s_dividend"] = 0  # dividende connu et nul ; un dividende inconnu n'est pas compté comme nul
    # U3 : règle unique (identique à reweight() dans la page) — tout se classe sur score_raw, le total
    # arrondi au millième : les écarts d'arrondi flottant entre Python et JavaScript ne changent aucun rang.
    tot = sum(df.loc[m_idx, "s_" + p].fillna(50) * w for p, w in WEIGHTS.items()).round(3)
    df.loc[m_idx, "score_raw"] = tot
    df.loc[m_idx, "score"] = (tot.rank(pct=True) * 100).round(0)
    df.loc[m_idx, "rank"] = tot.rank(ascending=False, method="min")
    df.loc[m_idx, "n_index"] = int(m_idx.sum())
    df.loc[m_idx, "sector_rank"] = tot.groupby(df.loc[m_idx, "sector"]).rank(ascending=False, method="min")
    return df
