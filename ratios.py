# -*- coding: utf-8 -*-
"""Contrôle des ratios, prochaine date de résultats et bénéfices normalisés des cycliques.

Fonctions pures (sans accès réseau), testées dans tests/test_ratios.py.
Règle : une valeur manquante, de mauvais signe ou aberrante devient None (« n.d. » dans la page),
jamais une valeur inventée.
"""
import math
from datetime import date, datetime, timezone

# ------------------------------------------------------------------ Seuils d'aberration
# P/B > 100 : les fonds propres valent moins de 1 % de la capitalisation (rachats massifs, pertes
#   cumulées). Le ratio ne dit plus rien de la valorisation (ex. CL 1 395).
PB_MAX = 100.0
# |ROE| > 200 % : même cause, le dénominateur est presque nul ; le ratio ne mesure plus la
#   rentabilité (ex. HPQ 2 680 %, CL 232 %). Les ROE élevés mais réels (Apple ~150 %) restent.
ROE_MAX = 2.0
# Dette > 50 fois les fonds propres : fonds propres quasi nuls, ratio sans signification.
DEBT_EQ_MAX = 50.0
# Une marge est comprise entre -100 % et +100 % ; au-delà, CA quasi nul ou élément exceptionnel.
MARGIN_MIN, MARGIN_MAX = -1.0, 1.0
MARGINS = ("gross_margin", "op_margin", "ebitda_margin", "net_margin", "fcf_margin")
# Multiples qui n'ont de sens que positifs : un multiple négatif (bénéfice ou VE négatif) ne doit
# jamais être classé « bon marché ».
POSITIVE_ONLY = ("pe", "fpe", "peg", "pb", "ps", "ev_ebitda", "ev_sales", "ev_fcf")
EQUITY_RATIOS = ("pb", "roe", "debt_eq")


def _f(v):
    try:
        if v is None:
            return None
        x = float(v)
        return None if (math.isnan(x) or math.isinf(x)) else x
    except (TypeError, ValueError):
        return None


def sanitize_row(row):
    """Met à None les ratios aberrants de `row` (modifié sur place). Renvoie la liste des champs annulés.
    Idempotent : peut être rappelé sur une ligne déjà nettoyée."""
    fixed = []

    def drop(k):
        if row.get(k) is not None:
            fixed.append(k)
        row[k] = None

    eq, pb = _f(row.get("equity")), _f(row.get("pb"))
    # P/B négatif = fonds propres négatifs (seule source quand l'équité n'est pas connue)
    if (eq is not None and eq <= 0) or (pb is not None and pb < 0):
        row["equity_neg"] = True
    if row.get("equity_neg"):
        for k in EQUITY_RATIOS:
            drop(k)
    if (_f(row.get("pb")) or 0) > PB_MAX:
        drop("pb")
    if abs(_f(row.get("roe")) or 0) > ROE_MAX:
        drop("roe")
    if (_f(row.get("debt_eq")) or 0) > DEBT_EQ_MAX:
        drop("debt_eq")
    for k in MARGINS:
        v = _f(row.get(k))
        if v is not None and not (MARGIN_MIN <= v <= MARGIN_MAX):
            drop(k)
    for k in POSITIVE_ONLY:
        v = _f(row.get(k))
        if v is not None and v <= 0:
            drop(k)
    mc = _f(row.get("mcap"))
    if mc is not None and mc <= 0:
        drop("mcap")
    # marge brute < marge opérationnelle : impossible (coût des ventes mal défini dans la source, ex. ABF 7 %)
    gm, om = _f(row.get("gross_margin")), _f(row.get("op_margin"))
    if gm is not None and om is not None and gm < om - 1e-4:
        drop("gross_margin")
    # plus de 100 % du capital détenu par les institutions : double comptage de la source
    if (_f(row.get("institutions")) or 0) > 1.0:
        drop("institutions")
    return fixed


# ------------------------------------------------------------------ Prochains résultats
EARN_KEYS = ("earningsTimestampStart", "earningsTimestamp", "earningsTimestampEnd", "earningsCallTimestampStart")


def _ts_date(ts):
    try:
        return datetime.fromtimestamp(int(ts), timezone.utc).date()
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def pick_next_earnings(info, today):
    """Prochaine date de résultats >= today parmi les champs Yahoo, sinon None.
    (earningsTimestamp seul désigne souvent la DERNIÈRE publication.)"""
    cands = [d for d in (_ts_date(info.get(k)) for k in EARN_KEYS if info.get(k)) if d and d >= today]
    return min(cands).isoformat() if cands else None


def next_from_calendar(cal, today):
    """`cal` = yf.Ticker(s).calendar (dict) : première « Earnings Date » >= today, sinon None."""
    if not isinstance(cal, dict):
        return None
    out = []
    for d in cal.get("Earnings Date") or []:
        if isinstance(d, datetime):
            d = d.date()
        if isinstance(d, date) and d >= today:
            out.append(d)
    return min(out).isoformat() if out else None


def future_or_none(d, today_iso):
    """Une date passée n'est jamais une « prochaine » date."""
    return d if (d and str(d) >= today_iso) else None


# ------------------------------------------------------------------ Cycliques
# Mémoire et stockage : cycle propre, mais classés avec Apple ou Dell dans la nomenclature GICS.
CYCLICAL_IDS = {"MU", "SNDK", "WDC", "STX"}
CYCLICAL_INDUSTRIES = {
    # GICS (S&P 500, sous-industries Wikipedia)
    "Oil & Gas Exploration & Production", "Integrated Oil & Gas", "Oil & Gas Refining & Marketing",
    "Oil & Gas Equipment & Services", "Oil & Gas Drilling", "Coal & Consumable Fuels",
    "Steel", "Copper", "Gold", "Silver", "Aluminum", "Diversified Metals & Mining", "Precious Metals & Minerals",
    "Commodity Chemicals", "Diversified Chemicals", "Fertilizers & Agricultural Chemicals",
    "Construction Materials", "Forest Products", "Paper Products", "Paper & Plastic Packaging Products & Materials",
    "Automobile Manufacturers", "Automotive Parts & Equipment", "Tires & Rubber",
    "Marine Transportation", "Airlines", "Homebuilding", "Semiconductor Materials & Equipment",
    "Construction Machinery & Heavy Transportation Equipment", "Agricultural & Farm Machinery",
    # Yahoo (STOXX 600)
    "Oil & Gas E&P", "Oil & Gas Integrated", "Oil & Gas Midstream", "Oil & Gas Drilling",
    "Thermal Coal", "Coking Coal", "Other Industrial Metals & Mining", "Other Precious Metals & Mining",
    "Chemicals", "Agricultural Inputs", "Building Materials", "Paper & Paper Products",
    "Lumber & Wood Production", "Auto Manufacturers", "Auto Parts", "Marine Shipping",
    "Residential Construction", "Semiconductor Equipment & Materials", "Farm & Heavy Construction Machinery",
}
PEAK_FACTOR = 1.5   # marge actuelle > 1,5 x la moyenne pluriannuelle -> « bénéfices possiblement au pic »


def is_cyclical(row):
    return row.get("id") in CYCLICAL_IDS or (row.get("industry") or "") in CYCLICAL_INDUSTRIES


def avg_net_margin(series, min_years=3):
    """Marge nette moyenne des exercices disponibles (séries annuelles en USD). None si < min_years."""
    if not isinstance(series, dict):
        return None
    pairs = [(_f(n), _f(r)) for n, r in zip(series.get("net_income") or [], series.get("revenue") or [])]
    m = [n / r for n, r in pairs if n is not None and r and r > 0]
    return sum(m) / len(m) if len(m) >= min_years else None


def avg_op_margin(series, min_years=3):
    """Marge opérationnelle moyenne des exercices disponibles (bornée à [-100 %, 100 %])."""
    if not isinstance(series, dict):
        return None
    m = [_f(x) for x in series.get("op_margin") or []]
    m = [x for x in m if x is not None and MARGIN_MIN <= x <= MARGIN_MAX]
    return sum(m) / len(m) if len(m) >= min_years else None


def cyclical_fields(row):
    """Champs des cycliques : marge nette moyenne, PER sur bénéfice normalisé, drapeau de pic."""
    if not is_cyclical(row):
        return {"cyclical": False, "pe_norm": None, "margin_avg": None, "op_margin_avg": None,
                "cyc_peak": False, "norm_loss": False}
    avg = avg_net_margin(row.get("series"))
    rev, mcap, nm = _f(row.get("revenue")), _f(row.get("mcap")), _f(row.get("net_margin"))
    pe_norm = None
    if avg is not None and avg > 0 and rev and rev > 0 and mcap:
        pe_norm = mcap / (avg * rev)
    # pic : marge actuelle positive et > 1,5 x la moyenne, ou moyenne <= 0 (pertes en moyenne sur le cycle)
    peak = bool(avg is not None and nm is not None and nm > 0 and (avg <= 0 or nm > PEAK_FACTOR * avg))
    # bénéfice normalisé <= 0 : le PER normalisé n'existe pas (n.d.), et la société est classée la plus
    # chère du critère PER dans la note (scoring.py), jamais « bon marché »
    return {"cyclical": True, "pe_norm": pe_norm, "margin_avg": avg, "op_margin_avg": avg_op_margin(row.get("series")),
            "cyc_peak": peak,
            "norm_loss": bool(avg is not None and avg <= 0)}
