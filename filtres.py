# -*- coding: utf-8 -*-
"""Valeurs des filtres chiffrés et cours de clôture, à la dernière séance et à la précédente (data/table.json).

Sert aux alertes « cours au-dessus ou au-dessous d'un prix » et « société qui entre dans un filtre ou en sort » : les critères de
chacun restent dans son compte ; ici, seulement des données de marché, les mêmes pour tous. Lu par la page (centre d'alertes) et
transmis à la fonction Supabase « alertes ».

{at, eur, k: [métriques], r: {id: [séance, séance précédente, vu à (s), [valeurs], {rang: valeur précédente si elle a changé},
                                   code, divisions ou 0, [indices, secteur, pays, pea, moat, ia, thèmes] ou 0 (ETF), devise]}}
Unités : celles de l'écran (pourcentages en %, capitalisation en milliards de dollars). Une valeur absente vaut null.
"""
import json
import os
import time
from datetime import date, timedelta

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.environ.get("SCREENER_DATA") or os.path.join(ROOT, "data"), "table.json")
# métriques des filtres, dans l'ordre de la page (FM dans template.html, comparé par tests/test_filtres.py) ; « % » : multipliée par 100
METRICS = ("pe fpe peg ps pb ev_ebitda ev_fcf fcf_yield% pe_vs_avg% eve_vs_avg% "
           "roic% roe% roa% gross_margin% op_margin% net_margin% fcf_margin% fcf_conv% "
           "rev_growth% eps_growth% eps_fwd_growth% rev_cagr3% ni_cagr3% rule40% "
           "net_debt_ebitda debt_eq interest_cov current_ratio piotroski altman_z "
           "div_yield% payout% buyback_yield% shareholder_yield% shares_cagr3% "
           "mcap upside% n_analysts insb sk_new "
           "trend_n rsi adx stoch mfi dist_sma50% dist_sma200% from_high% rs_6m% mom_12_1% bb_squeeze pct_b gc "
           "chg_1d% perf_1w% perf_1m% perf_3m% perf_6m% perf_ytd% perf_1y% beta volatility% sharpe max_dd%").split()
KEYS = ["px"] + [m.rstrip("%") for m in METRICS]
TREND = {"Baissière forte": 1, "Baissière": 2, "Neutre": 3, "Haussière": 4, "Haussière forte": 5}


def num(v):
    return float(f"{v:.7g}") if isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and abs(v) != float("inf") else None


def value(c, m):
    k = m.rstrip("%")
    if k == "mcap":
        v = c.get(k)
        return num(v / 1e9) if num(v) else None
    if k == "insb":
        return num(c["insb"][1] / 1e6) if c.get("insb") else None
    if k == "sk_new":
        return 1 if c.get(k) else None
    if k == "trend_n":
        return TREND.get(c.get("trend"))
    if k == "gc":
        return num(c.get("sma_cross_days")) if c.get("sma_cross") == "golden" else None
    if k == "net_debt_ebitda":  # même règle que ndFix() : sans objet pour une banque ou un assureur, trésorerie nette = -1
        if c.get("sector") == "Finance":
            return None
        if (num(c.get("net_cash")) or 0) > 0:
            return -1
    v = num(c.get(k))
    return num(v * 100) if v is not None and m.endswith("%") else v


def meta(c):
    moat = c.get("moat")
    return [c.get("ix") or [c.get("index")], c.get("sector"), c.get("country"), 1 if c.get("pea") is True else 0,
            (moat or {}).get("w") or c.get("moat_eval") or "", (c.get("ai") or {}).get("e") or "", c.get("themes") or []]


def build(companies, etfs, fx=None, now=None, save=True, prev=None):
    now = int(now or time.time())
    if prev is None:
        try:
            with open(OUT, encoding="utf-8") as f:
                prev = json.load(f)
        except (OSError, ValueError):
            prev = {}
    pk, pr, rows = prev.get("k") or [], prev.get("r") or {}, {}
    low = (date.today() - timedelta(days=800)).isoformat()
    for c in list(companies) + list(etfs or []):
        day = c.get("last_date")
        if not day or c.get("stale"):
            continue
        vals = [num(c.get("last_px"))] + ([] if c.get("etf") else [value(c, m) for m in METRICS])
        o = pr.get(c["id"])
        old = dict(zip(pk, o[3])) if o else {}
        before = None  # valeurs à la séance précédente
        if o and o[0] < day:
            before, pday, t = old, o[0], now
        elif o and o[0] == day:  # même séance recollectée : la comparaison reste faite avec la séance d'avant
            was = {pk[int(i)]: v for i, v in o[4].items()}
            before, pday = {**old, **was}, o[1]
            t = now if [old.get(k) for k in KEYS[:len(vals)]] != vals else o[2]
        elif o:
            rows[c["id"]] = o if pk == KEYS else None
            continue
        else:
            pday, t = None, now
        ch = {str(i): before.get(k) for i, (k, v) in enumerate(zip(KEYS, vals)) if k in before and before[k] != v} if before and pday else {}
        spl = [x for x in c.get("spl") or [] if x[0] >= low]
        rows[c["id"]] = [day, pday, t, vals, ch, c.get("ticker") or c["id"], spl or 0, 0 if c.get("etf") else meta(c), c.get("px_ccy") or c.get("currency") or ""]
    out = {"at": now, "eur": num((fx or {}).get("EUR")), "k": KEYS, "r": {k: v for k, v in rows.items() if v}}
    if save:
        tmp = OUT + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
        os.replace(tmp, OUT)
    return out


def recent(seconds, now=None):
    """Table limitée aux sociétés dont la dernière séance a été vue il y a moins de `seconds` ; None s'il n'y en a pas."""
    try:
        with open(OUT, encoding="utf-8") as f:
            t = json.load(f)
    except (OSError, ValueError):
        return None
    lim = (now or time.time()) - seconds
    t["r"] = {k: v for k, v in (t.get("r") or {}).items() if v[2] >= lim and v[1]}
    return t if t["r"] else None
