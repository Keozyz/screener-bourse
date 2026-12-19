# -*- coding: utf-8 -*-
"""Rapport de qualité des données, produit à chaque génération (console + page Méthodologie).

- taux de remplissage des principaux champs, par indice ;
- valeurs aberrantes mises à n.d. pendant le run (ratios.sanitize_row, dates passées) ;
- contrôles de cohérence restants (check_company) : doivent être à zéro ;
- sociétés en échec (pas de données fraîches) et titres sans la dernière séance ;
- fraîcheur des cours par indice (freshness.report).
"""
import math

INDICES = ("SP500", "STOXX600", "FR1B")
SUB_UNITS = {"GBp": "GBP", "GBX": "GBP", "ZAc": "ZAR", "ILA": "ILS"}

FILL_FIELDS = [
    ("last_px", "Cours"), ("chg_1d", "Variation du jour"), ("mcap", "Capitalisation"),
    ("sector", "Secteur"), ("industry", "Industrie"),
    ("pe", "PER"), ("pe_vs_avg", "PER vs sa moyenne historique"), ("fpe", "PER prévisionnel"), ("ev_ebitda", "VE/EBITDA"), ("pb", "Cours / actif net"),
    ("fcf_yield", "Rendement FCF"), ("roe", "ROE"), ("roic", "ROIC"), ("op_margin", "Marge opérationnelle"),
    ("net_margin", "Marge nette"), ("rev_growth", "Croissance du CA"), ("rev_cagr3", "Croissance du CA 3 ans"),
    ("eps_growth", "Croissance du BPA"), ("debt_eq", "Dette / fonds propres"), ("piotroski", "Piotroski"),
    ("altman_z", "Altman Z"), ("div_yield", "Rendement du dividende"), ("next_earnings", "Prochains résultats"),
    ("sk_last_q", "Dernier bilan"), ("s_valuation", "Note valorisation"), ("s_growth", "Note croissance"),
    ("s_profitability", "Note rentabilité"), ("s_health", "Note bilan"), ("s_dividend", "Note rendement"),
    ("s_technical", "Timing technique"), ("score", "Note fondamentale"), ("moat_eval", "MOAT évalué"),
    ("chart", "Graphique"),
]
MARGINS = ("gross_margin", "op_margin", "ebitda_margin", "net_margin", "fcf_margin")
POSITIVE = ("pe", "fpe", "peg", "pb", "ps", "ev_ebitda", "ev_sales", "ev_fcf", "mcap", "last_px")
SCORES = ("score", "s_valuation", "s_growth", "s_profitability", "s_health", "s_dividend", "s_technical")


def _f(v):
    try:
        x = float(v)
        return None if (math.isnan(x) or math.isinf(x)) else x
    except (TypeError, ValueError):
        return None


def check_company(c, today_iso=None):
    """Contrôles de cohérence d'une société -> liste de (champ, message). Liste vide = cohérente."""
    out = []
    for k in MARGINS:
        v = _f(c.get(k))
        if v is not None and not (-1 <= v <= 1):
            out.append((k, f"marge hors de [-100 %, 100 %] : {v:.2f}"))
    for k in POSITIVE:
        v = _f(c.get(k))
        if v is not None and v <= 0:
            out.append((k, f"doit être > 0 ou n.d. : {v}"))
    roe = _f(c.get("roe"))
    if roe is not None and abs(roe) > 2:
        out.append(("roe", f"ROE aberrant : {roe:.2f}"))
    pb = _f(c.get("pb"))
    if pb is not None and pb > 100:
        out.append(("pb", f"P/B aberrant : {pb:.0f}"))
    for k in SCORES:
        v = _f(c.get(k))
        if v is not None and not (0 <= v <= 100):
            out.append((k, f"note hors de 0-100 : {v}"))
    # devises : cotation en sous-unité (GBp = pence) mais montants en devise majeure (GBP)
    px = c.get("px_ccy")
    if px and c.get("currency") and SUB_UNITS.get(px, px) != c.get("currency"):
        out.append(("currency", f"devise incohérente : cotation {px}, devise {c.get('currency')}"))
    up = _f(c.get("upside"))
    if up is not None and not (-0.95 < up < 10):  # écart pence / livre : x100 ou /100
        out.append(("upside", f"potentiel analystes invraisemblable ({up:.0%}) : unité de cours ?"))
    dy = _f(c.get("div_yield"))
    if dy is not None and not (0 <= dy < 0.25):
        out.append(("div_yield", f"rendement du dividende invraisemblable : {dy:.1%}"))
    ne = c.get("next_earnings")
    if today_iso and ne and str(ne) < today_iso:
        out.append(("next_earnings", f"date de résultats passée : {ne}"))
    return out


def fill_rates(companies, fields=FILL_FIELDS):
    rows = []
    for k, label in fields:
        r = {"k": k, "label": label}
        for idx in INDICES:
            sub = [c for c in companies if idx in (c.get("ix") or [c.get("index")])]
            r[idx] = round(100 * sum(1 for c in sub if c.get(k) not in (None, "", [], {})) / len(sub), 1) if sub else None
        rows.append(r)
    return rows


def build(companies, generated, freshness=None, failed=None, fixed=None, stale=None):
    today = (generated or "")[:10] or None
    viol = {}
    for c in companies:
        for k, msg in check_company(c, today):
            v = viol.setdefault(k, {"n": 0, "ex": []})
            v["n"] += 1
            if len(v["ex"]) < 8:
                v["ex"].append(f"{c['id']} ({msg})")
    return {
        "generated": generated, "n": len(companies),
        "by_index": {i: sum(1 for c in companies if i in (c.get("ix") or [c.get("index")])) for i in INDICES},
        "fill": fill_rates(companies),
        "fixed": {k: {"n": len(v), "ex": v[:8]} for k, v in sorted((fixed or {}).items(), key=lambda x: -len(x[1]))},
        "violations": viol,
        "failed": list(failed or []),
        "no_price": [c["id"] for c in companies if not c.get("last_date")],
        "stale": list(stale or [])[:50], "n_stale": len(stale or []),
        "freshness": {k: {kk: v.get(kk) for kk in ("expected", "last_date", "lag", "n_late", "n_missing", "alert")}
                      for k, v in (freshness or {}).items()},
    }


def log_report(rep, log):
    log(f"=== Rapport qualité ({rep['n']} sociétés : {rep['by_index']}) ===")
    for k, v in rep["freshness"].items():
        log(f"  Fraîcheur {k} : séance {v['last_date']} / attendue {v['expected']} "
            f"(retard {v['lag']}, {v['n_late']} titres en retard, {v['n_missing']} sans cours){' ALERTE' if v['alert'] else ''}")
    low = [r for r in rep["fill"] if any((r[i] or 0) < 80 for i in INDICES)]
    log("  Remplissage < 80 % : " + (", ".join(f"{r['label']} {r['SP500']}/{r['STOXX600']}/{r['FR1B']} %" for r in low) or "aucun"))
    log("  Aberrations mises à n.d. : " + (", ".join(f"{k} {v['n']}" for k, v in rep["fixed"].items()) or "aucune"))
    log("  Incohérences restantes : " + (", ".join(f"{k} {v['n']} (ex. {v['ex'][0]})" for k, v in rep["violations"].items()) or "aucune"))
    log(f"  En échec : {len(rep['failed'])} {rep['failed'][:10]} · sans cours : {len(rep['no_price'])} {rep['no_price'][:10]}"
        f" · sans la dernière séance : {rep['n_stale']} {rep['stale'][:10]}")
