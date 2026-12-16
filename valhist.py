# -*- coding: utf-8 -*-
"""Valorisation par rapport à l'historique propre de la société.

Pour chaque exercice publié (Yahoo en fournit 4, parfois 5) :
    capitalisation à la clôture = capitalisation actuelle × (cours à la clôture / cours actuel)
                                   × (actions à la clôture / actions au dernier exercice)
    PER de l'exercice       = capitalisation à la clôture / bénéfice net de l'exercice
    VE/EBITDA de l'exercice = (capitalisation + dette − trésorerie à la clôture) / EBITDA de l'exercice
Cours non ajustés des dividendes (mais corrigés des divisions d'actions, comme le nombre d'actions
publié par Yahoo). Montants des comptes convertis au taux de change actuel.

Jamais de valeur inventée : un exercice sans cours, avec un bénéfice ou un EBITDA <= 0, ou avec une
variation du nombre d'actions invraisemblable (division d'actions non retraitée) est écarté ; il faut
au moins MIN_YEARS exercices valables pour publier une moyenne.
"""
import math

MIN_YEARS = 3
MAX_PE, MAX_EVE = 100, 60        # au-delà : bénéfice quasi nul, multiple non significatif -> écarté
SHARE_RATIO = (0.67, 1.5)        # actions de l'exercice / actions récentes : hors bornes -> écarté
REV = ["Total Revenue", "Operating Revenue"]
NI = ["Net Income Common Stockholders", "Net Income"]
EBITDA = ["EBITDA", "Normalized EBITDA"]
SHARES = ["Ordinary Shares Number", "Share Issued"]
DEBT = ["Total Debt"]
CASH = ["Cash Cash Equivalents And Short Term Investments", "Cash And Cash Equivalents"]


def _num(v):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(v) or math.isinf(v) else v


def _get(df, names, col):
    if df is None or getattr(df, "empty", True) or col >= df.shape[1]:
        return None
    for n in names:
        if n in df.index:
            return _num(df.loc[n].iloc[col])
    return None


def from_statements(inc, bs, n=5):
    """Comptes annuels Yahoo -> [{end, ni, ebitda, shares, debt, cash}] du plus ancien au plus récent.
    Les colonnes de bilan sont associées par date de clôture (pas par position)."""
    if inc is None or getattr(inc, "empty", True):
        return []
    bcols = {c.date().isoformat(): j for j, c in enumerate(bs.columns)} if bs is not None and not bs.empty else {}
    out = []
    for j, c in enumerate(list(inc.columns)[:n]):
        end = c.date().isoformat()
        b = bcols.get(end)
        e = {"end": end, "ni": _get(inc, NI, j), "ebitda": _get(inc, EBITDA, j),
             "shares": _get(bs, SHARES, b) if b is not None else None,
             "debt": _get(bs, DEBT, b) if b is not None else None,
             "cash": _get(bs, CASH, b) if b is not None else None}
        if e["ni"] is not None or e["ebitda"] is not None:
            out.append(e)
    return out[::-1]


def monthly_closes(df):
    """DataFrame mensuel (index date, colonne Close non ajustée) -> {"AAAA-MM": cours}."""
    if df is None or getattr(df, "empty", True) or "Close" not in df:
        return {}
    out = {}
    for t, v in df["Close"].items():
        v = _num(v)
        if v is not None and v > 0:
            out[t.strftime("%Y-%m")] = v
    return out


def last_close(closes):
    return closes[max(closes)] if closes else None


def years(vh, closes, mcap_now, px_now, fx_fin):
    """Multiples de chaque exercice. mcap_now (USD) et px_now (devise de cotation) au même instant ;
    fx_fin : USD pour 1 unité de la devise des comptes. -> [{y, end, pe, ev_ebitda}]"""
    if not vh or not closes or not mcap_now or not px_now or not fx_fin:
        return []
    ref = next((e["shares"] for e in reversed(vh) if e.get("shares")), None)
    out = []
    for e in vh:
        p = closes.get(e["end"][:7])
        r = (e["shares"] / ref) if (ref and e.get("shares")) else None
        row = {"y": e["end"][:4], "end": e["end"], "pe": None, "ev_ebitda": None}
        if p and r and SHARE_RATIO[0] <= r <= SHARE_RATIO[1]:
            mcap = mcap_now * (p / px_now) * r
            ni = e["ni"] * fx_fin if e.get("ni") is not None else None
            eb = e["ebitda"] * fx_fin if e.get("ebitda") is not None else None
            if ni and ni > 0:
                pe = mcap / ni
                row["pe"] = round(pe, 2) if pe <= MAX_PE else None
            if eb and eb > 0 and e.get("debt") is not None and e.get("cash") is not None:
                ev = mcap + (e["debt"] - e["cash"]) * fx_fin
                eve = ev / eb
                row["ev_ebitda"] = round(eve, 2) if 0 < eve <= MAX_EVE else None
        out.append(row)
    return out


def summary(ys, pe_now, eve_now):
    """Moyenne des exercices valables et écart du multiple actuel (positif = prime, négatif = décote)."""
    out = {}
    for k, now, key in (("pe", pe_now, "pe"), ("eve", eve_now, "ev_ebitda")):
        vals = [y[key] for y in ys if y.get(key)]
        avg = sum(vals) / len(vals) if len(vals) >= MIN_YEARS else None
        out[k + "_avg"] = round(avg, 2) if avg else None
        out[k + "_n"] = len(vals) if avg else None
        out[k + "_vs_avg"] = round(now / avg - 1, 4) if (avg and now and now > 0) else None
    return out
