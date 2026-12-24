# -*- coding: utf-8 -*-
"""Contrôle des ratios, prochaine date de résultats et bénéfices normalisés des cycliques.

Fonctions pures (sans accès réseau), testées dans tests/test_ratios.py.
Règle : une valeur manquante, de mauvais signe ou aberrante devient None (« n.d. » dans la page),
jamais une valeur inventée.
"""
import math
from datetime import date, datetime, timedelta, timezone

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
# Bénéfice, EBITDA ou capital investi presque nuls : le ratio existe mais ne mesure plus rien. Hors bornes -> n.d.
BOUNDS = {"pe": (None, 500), "fpe": (2, 500), "ev_ebitda": (None, 300), "peg": (None, 20), "roic": (-2, 2),
          "eps_growth": (None, 10), "eps_fwd_growth": (None, 10)}
PEG_MIN_GROWTH = 0.01   # PEG = PER / croissance : sans signification quand la croissance attendue est presque nulle
SUB_UNITS = ("GBp", "GBX", "ZAc", "ILA")  # cotation au centième de la devise (bénéfices par action en devise entière)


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
    g, had_growth = _f(row.get("eps_fwd_growth")), row.get("eps_fwd_growth") is not None
    for k, (lo, hi) in BOUNDS.items():
        v = _f(row.get(k))
        if v is not None and ((lo is not None and v < lo) or (hi is not None and v > hi)):
            drop(k)
    if row.get("peg") is not None and had_growth and (g is None or g < PEG_MIN_GROWTH or row.get("eps_fwd_growth") is None):
        drop("peg")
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


# ------------------------------------------------------------------ PER prévisionnel
def forward_pe(info, qc, fc, fxq, fxf):
    """-> (PER prévisionnel, BPA attendu utilisable). PER = cours / BPA attendu, tous deux en devise de cotation entière
    (Londres : cours en pence / 100). Yahoo convertit le BPA attendu dans cette devise. None si l'unité est ambiguë :
    - désaccord avec le PER prévisionnel de la source, ou aucun recoupement possible (pence, devises différentes) ;
    - BPA attendu plus de 5 fois supérieur ou inférieur à celui attendu pour l'exercice en cours (ex. DNP.WA : 18,18 contre 1,66) ;
    - devises très différentes et BPA visiblement resté dans la devise des comptes."""
    px = _f(info.get("currentPrice")) or _f(info.get("regularMarketPrice"))
    e, ref = _f(info.get("forwardEps")) or _f(info.get("epsForward")), _f(info.get("forwardPE"))
    if e is None or e <= 0:
        return None, e
    if not px or px <= 0:
        return None, None
    sub, same = qc in SUB_UNITS, SUB_MAJOR.get(qc, qc) == SUB_MAJOR.get(fc, fc)
    v = (px / 100 if sub else px) / e
    if ref and ref > 0:
        if abs(v / ref - 1) > 0.10:
            return None, None
    elif sub or not same:
        return None, None
    k = fxq / fxf  # devise des comptes pour 1 unité de la devise de cotation
    cy = _f(info.get("epsCurrentYear"))
    if cy and cy > 0 and not any(0.2 <= r <= 5 for r in (e / cy, e * k / cy)):
        return None, None
    ni, sh = _f(info.get("netIncomeToCommon")), _f(info.get("sharesOutstanding"))
    if not same and not 0.5 < k < 2 and ni and ni > 0 and sh:
        base = ni / sh
        if abs(math.log(e / base)) < abs(math.log(e * k / base)):
            return None, None
    return v, e


SUB_MAJOR = {"GBp": "GBP", "GBX": "GBP", "ZAc": "ZAR", "ILA": "ILS"}


# ------------------------------------------------------------------ Dividende inconnu
def div_rule(row, today_iso, days=395):
    """Rendement 0 seulement si aucun versement n'a eu lieu depuis 12 mois (plus un mois : les détachements annuels ne tombent
    pas à date fixe) ; un rendement absent, ou nul malgré des versements, est inconnu. Sans historique : laissé tel quel."""
    if "dvr" in row and row["dvr"] is not None and not _f(row.get("div_yield")):
        lim = date.fromisoformat(today_iso[:10]) - timedelta(days=days)
        row["div_yield"] = None if any(d >= lim.isoformat() for d, v in row["dvr"] if v) else 0.0
    if "div_yield" in row and "shareholder_yield" in row:
        dy = _f(row["div_yield"])
        row["shareholder_yield"] = None if dy is None else dy + (_f(row.get("buyback_yield")) or 0)


# ------------------------------------------------------------------ Mise à jour du soir
UP = ("mcap", "pe", "fpe", "peg", "ps", "pb")                       # proportionnels au cours
DOWN = ("fcf_yield", "earn_yield", "div_yield", "buyback_yield")     # inversement proportionnels
ON_EV = ("ev_ebitda", "ev_sales", "ev_fcf")                          # proportionnels à la valeur d'entreprise
MOVE = (0.2, 5.0)  # cours du jour / cours de la collecte : au-delà, unité douteuse, rien n'est recalculé


def price_base(row, raw, fixed, px, day, az=None):
    """Valeurs de la collecte complète, avec le cours et la date auxquels elles correspondent. `row` : ligne contrôlée ;
    une valeur écartée par un seuil (`fixed`) est reprise de `raw` : elle peut repasser sous le seuil avec le cours."""
    if not px or px <= 0 or not day:
        return None
    v = {}
    for k in UP + DOWN + ON_EV + ("ev", "altman_z", "tgt"):
        x = row.get(k)
        if x is None and k in BOUNDS and row.get("id") in (fixed.get(k) or ()):
            x = raw.get(k)
        if x is not None:
            v[k] = x
    return {"px": px, "d": day, "az": az, "v": v}


def reprice(row, base, spl):
    """Recalcule au dernier cours les valeurs qui en dépendent, toujours à partir de la dernière collecte complète (aucune dérive
    d'un soir à l'autre). spl : divisions d'actions [[date, rapport]]. Renvoie False si rien n'a été recalculé."""
    px = _f(row.get("last_px"))
    if not base or not px or px <= 0:
        return False
    sf = 1.0
    for d, r in spl or []:
        if d > base["d"]:
            sf *= r
    k, v = px * sf / base["px"], base["v"]
    if not MOVE[0] <= k <= MOVE[1]:
        return False
    for n in UP:
        if n in v:
            row[n] = v[n] * k
    for n in DOWN:
        if n in v:
            row[n] = v[n] / k
    if "ev" in v and "mcap" in v:
        row["ev"] = v["ev"] + v["mcap"] * (k - 1)
        for n in ON_EV:
            if n in v:
                row[n] = v[n] * row["ev"] / v["ev"] if v["ev"] > 0 and row["ev"] > 0 else None
    if "altman_z" in v and base.get("az") is not None:
        row["altman_z"] = v["altman_z"] + base["az"] * (k - 1)
    if v.get("tgt"):
        t = [x / sf if x else None for x in v["tgt"]]
        up = lambda x: x / px - 1 if x else None
        row.update(tgt=t, upside=up(t[0]), target_low=up(t[1]), target_high=up(t[2]))
    if "div_yield" in v and row.get("shareholder_yield") is not None:
        row["shareholder_yield"] = row["div_yield"] + (_f(row.get("buyback_yield")) or 0)
    return True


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
