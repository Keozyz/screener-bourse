# -*- coding: utf-8 -*-
"""Règles de qualité des séries pluriannuelles (bug bounty du 16/12/2026, phase 2).

Fonctions pures, testées dans tests/test_hist_rules.py. Règle générale : une valeur douteuse devient None
(« n.d. » dans la page), jamais une valeur inventée.

- D1 : un zéro n'est pas une donnée pour le CA, le nombre d'actions, le coût des ventes et le BPA
  (Yahoo renvoie 0 quand le poste n'est pas publié : holdings, sociétés pré-revenus) -> None.
- D2 : années manquantes dans une série (ex. 2023 puis 2026) -> signalées, aucune croissance moyenne à travers.
- D3 : ruptures de périmètre (scission, fusion retraitée : GE, 3M) -> signalées, croissance calculée depuis.
- D4 : CA négatif (assureurs : variations de juste valeur des placements comptées en produits) -> None,
  pas de croissance du CA, note explicative.
- D5 : secteur Finance -> pas de valeur d'entreprise ni de multiples VE (dette = matière première d'une banque).
"""
import math

ZERO_IS_MISSING = ("rev", "sh", "cogs", "eps")
ROW_ZERO_IS_MISSING = ("revenue", "eps", "shares_out", "cogs")
# marges et multiples qui n'existent pas sans CA
NEEDS_REVENUE = ("gross_margin", "op_margin", "ebitda_margin", "net_margin", "fcf_margin", "ps", "ev_sales")
EV_FIELDS = ("ev", "ev_ebitda", "ev_sales", "ev_fcf")
NO_EV_SECTORS = {"Finance"}
# un exercice republié plus tard avec un CA différent de plus de 10 % : changement de périmètre
RESTATE_TOL = 0.10


def _num(v):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return None if (math.isnan(x) or math.isinf(x)) else x


def clean_frame(X):
    """Nettoie une série {y/end, rev, sh, …} sur place. Renvoie {"rev_neg": [libellés d'exercices]}."""
    n = len(X.get("end") or X.get("y") or [])
    labels = X.get("y") or X.get("end") or [None] * n
    neg = []
    for k in ZERO_IS_MISSING:
        if k in X:
            X[k] = [None if (_num(v) is not None and _num(v) == 0) else v for v in X[k]]
    if "rev" in X:
        rev = X["rev"]
        for i, v in enumerate(rev):
            if _num(v) is not None and v < 0:
                neg.append(labels[i])
                rev[i] = None
        # marge brute sans CA (holding : « marge brute » = −coût des ventes) : sans objet
        if "gp" in X:
            X["gp"] = [None if rev[i] is None else g for i, g in enumerate(X["gp"])]
    return {"rev_neg": neg} if neg else {}


def gaps(years):
    """Trous dans une liste d'exercices entiers : [[2023, 2026]] si 2024 et 2025 manquent."""
    out = []
    ys = [y for y in years if isinstance(y, int)]
    for a, b in zip(ys, ys[1:]):
        if b - a > 1:
            out.append([a, b])
    return out


def comparable_start(years, breaks=(), gap_list=()):
    """Indice du premier exercice comparable au dernier : après la dernière rupture ou le dernier trou."""
    start = 0
    for b in breaks or ():
        if b in years:
            start = max(start, years.index(b))
    for a, b in gap_list or ():
        if b in years:
            start = max(start, years.index(b))
    return start


def cagr(vals, years, start=0):
    """Croissance annuelle moyenne du premier exercice renseigné (>= start) au dernier.
    None si valeurs <= 0, moins d'un an d'écart ou année manquante dans la fenêtre."""
    if not vals or len(vals) != len(years):
        return None
    j = len(vals) - 1
    last = _num(vals[j])
    i = next((k for k in range(start, j) if _num(vals[k]) is not None), None)
    if i is None or last is None:
        return None
    first = _num(vals[i])
    win = years[i:j + 1]
    if any(not isinstance(y, int) for y in win) or gaps(win):
        return None
    span = years[j] - years[i]
    if first <= 0 or last <= 0 or span < 1:
        return None
    return (last / first) ** (1 / span) - 1


def restated_breaks(labels, rev, latest_filing_of, value_in_filing):
    """Ruptures de périmètre détectées par retraitement (SEC).

    labels[i] : exercice ; rev[i] : CA retenu (dernier dépôt) ;
    latest_filing_of(i) : identifiant du dernier rapport annuel qui publie l'exercice i ;
    value_in_filing(filing, i) : CA de l'exercice i dans ce rapport (None s'il ne le publie pas).
    Rupture avant l'exercice i si le dernier rapport publiant i-1 donnait pour i un CA différent
    de plus de RESTATE_TOL du chiffre retenu : i a été retraité ensuite (activité cédée ou scindée), i-1 non."""
    out = []
    for i in range(1, len(labels)):
        if rev[i] is None or rev[i - 1] is None:
            continue
        f = latest_filing_of(i - 1)
        v = value_in_filing(f, i) if f else None
        if v and abs(v / rev[i] - 1) > RESTATE_TOL:
            out.append(labels[i])
    return out


def series_rules(series):
    """Série annuelle de la fiche (update_data : years, revenue, op_margin…) : zéros et CA négatifs -> None."""
    if not series or "revenue" not in series:
        return False
    rev = series["revenue"]
    neg = False
    for i, v in enumerate(rev):
        x = _num(v)
        if x is not None and x <= 0:
            neg = neg or x < 0
            rev[i] = None
            if series.get("op_margin") and i < len(series["op_margin"]):
                series["op_margin"][i] = None
    return neg


def row_rules(row, hist=None):
    """Règles D1, D3, D4, D5 sur une ligne du tableau (modifiée sur place). Idempotent.
    Renvoie {champ: raison} pour le rapport de qualité."""
    done = {}

    def drop(k, why):
        if row.get(k) is not None:
            done[k] = why
        row[k] = None

    for k in ROW_ZERO_IS_MISSING:
        if k in row and _num(row[k]) == 0:
            drop(k, "zéro")
    rv = _num(row.get("revenue"))
    if rv is not None and rv < 0:  # D4 : CA négatif publié (assureur, holding) -> n.d.
        row["rev_neg"] = True
        drop("revenue", "CA négatif")
    # coût des ventes non publié (banques, holdings) : Yahoo calcule une marge brute de 0 exactement
    if _num(row.get("gross_margin")) == 0:
        drop("gross_margin", "zéro")
    if row.get("revenue") is None and "revenue" in row:
        for k in NEEDS_REVENUE:
            if _num(row.get(k)) == 0:
                drop(k, "sans CA")
    # Lot 4 : dividende exceptionnel compté comme récurrent (Argan : 11 € versés en plus des 3,45 € habituels)
    d, y, px = row.get("dvh") or {}, _num(row.get("div_yield")), _num(row.get("last_px"))
    last = _num((d.get("v") or [None])[-1])
    if y and px and last and d.get("freq") == "annuel" and y > 0.08 and y * px > 4 * last:
        for k in ("div_yield", "shareholder_yield"):
            drop(k, "versement exceptionnel inclus")
    # D5
    if row.get("sector") in NO_EV_SECTORS:
        for k in EV_FIELDS + ("eve_avg", "eve_n", "eve_vs_avg", "net_debt_ebitda"):
            drop(k, "finance")
        for y in row.get("val_hist") or []:
            if isinstance(y, dict):
                y["ev_ebitda"] = None
    # D4 : CA négatif publié (série de la fiche ou historique long)
    flags = (hist or {}).get("flags") or {}
    neg = series_rules(row.get("series")) or bool(flags.get("rev_neg")) or bool(row.get("rev_neg"))
    if neg:
        row["rev_neg"] = True
        drop("rev_growth", "CA négatif")
        drop("rev_cagr3", "CA négatif")
    # D3 : croissance sur 3 ans calculée seulement depuis la dernière rupture
    A = (hist or {}).get("A") or {}
    ys = A.get("y") or []
    brk = [b for b in flags.get("breaks") or [] if b in ys]
    if brk and ys:
        row["break_year"] = brk[-1]
        if brk[-1] > ys[-1] - 3:
            s = comparable_start(ys, brk)
            for k, src in (("rev_cagr3", "rev"), ("ni_cagr3", "ni")):
                if k in row and not (k == "rev_cagr3" and neg):
                    v = cagr(A.get(src) or [], ys, s)
                    row[k] = None if v is None else round(v, 5)
                    done[k] = "rupture"
            if brk[-1] == ys[-1]:
                drop("rev_growth", "rupture")
    fcf_rules(row, hist, done)
    return done


FCF_DERIVED = ("fcf_yield", "fcf_margin", "ev_fcf", "fcf_conv", "rule40")
FCF_YIELD_MAX = 0.5  # au-delà de 50 % du cours par an : donnée douteuse (assureurs, flux des contrats)


def _fcf_derived(row):
    f, mc, rv, ev, ni = (_num(row.get(k)) for k in ("fcf", "mcap", "revenue", "ev", "net_income"))
    row["fcf_yield"] = f / mc if (f is not None and mc) else None
    row["fcf_margin"] = f / rv if (f is not None and rv) else None
    row["ev_fcf"] = ev / f if (f is not None and f > 0 and ev is not None) else None
    row["fcf_conv"] = f / ni if (f is not None and ni and ni > 0) else None
    g = _num(row.get("rev_growth"))
    row["rule40"] = (g + row["fcf_margin"]) if (g is not None and row["fcf_margin"] is not None) else None


def fcf_rules(row, hist, done):
    """D8 : le flux de trésorerie disponible (FCF) ne peut pas dépasser le flux d'exploitation (FCF = flux
    d'exploitation - investissements). Le « freeCashflow » de Yahoo le dépasse pour une centaine de sociétés
    (autre définition, autre période) : il est remplacé par la somme des 4 derniers trimestres publiés quand
    elle existe dans la même devise, sinon il devient n.d. Un rendement FCF de plus de 50 % devient aussi n.d."""
    f, o = _num(row.get("fcf")), _num(row.get("ocf"))
    if f is not None and o is not None and f > o + 0.01 * abs(o):
        new = None
        h = hist or {}
        q = [_num(x) for x in ((h.get("Q") or {}).get("fcf") or [])[-4:]]
        if row.get("fin_currency") == "USD" and h.get("cur") == "USD" and len(q) == 4 and None not in q:
            new = float(sum(q))
        row["fcf"] = new
        done["fcf"] = "FCF > flux d'exploitation" + (" : 4 derniers trimestres" if new is not None else "")
        _fcf_derived(row)
    fy = _num(row.get("fcf_yield"))
    if fy is not None and abs(fy) > FCF_YIELD_MAX:
        row["fcf"] = None
        done["fcf"] = "rendement FCF aberrant"
        _fcf_derived(row)


def q_eps_after_splits(ends, eps, splits):
    """BPA trimestriels : les données SEC ne sont pas toutes retraitées des divisions d'actions.
    Seuls les trimestres clos après le dernier dépôt où une division apparaît sont sûrs ;
    les précédents deviennent None (affichés « n.d. ») plutôt qu'un BPA faux."""
    if not splits:
        return eps
    last = max(f for f, _ in splits)
    return [v if e > last else None for e, v in zip(ends, eps)]
