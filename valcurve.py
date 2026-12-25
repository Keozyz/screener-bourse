# -*- coding: utf-8 -*-
"""Courbe mensuelle du PER et du VE/EBITDA d'une société, à partir des données déjà collectées (comptes longs, cours mensuels).

Pour chaque fin de mois, sur 10 ans au plus :
    capitalisation = capitalisation actuelle × (cours du mois / cours actuel) × (actions de l'exercice / actions du dernier exercice)
    PER            = capitalisation / bénéfice net des 12 derniers mois publiés (4 trimestres à la SEC ; ailleurs, dernier exercice)
    VE/EBITDA      = (capitalisation + dette − trésorerie) / (résultat opérationnel + amortissements)
Des comptes ne comptent que LAG_Q (trimestre) ou LAG_Y (exercice) jours après leur clôture : on n'utilise pas un résultat qui n'était pas publié.
Les cours sont corrigés des divisions d'actions, pas des dividendes. Une devise de cotation différente de celle des comptes est convertie au taux du mois.

Jamais de valeur inventée : un mois sans cours, avec une perte ou un multiple non significatif reste vide ; aucune courbe en dessous
de MIN_MONTHS mois valables, sans multiple actuel, ou si le dernier point s'écarte de plus de MAX_GAP du multiple affiché par le site.
"""
from datetime import date, timedelta

from valhist import MAX_EVE, MAX_PE

MONTHS, MIN_MONTHS, MAX_GAP = 120, 36, .15
LAG_Q, LAG_Y = 45, 90
STEP = (0.6, 1.6)  # nombre d'actions d'un exercice à l'autre : hors bornes, opération non retraitée -> historique coupé là


def _d(s):
    x = date.fromisoformat(s)
    return x - timedelta(days=1) if x.day == 1 else x  # rapports ESEF : clôture notée au lendemain (1er janvier)


def _mi(s):
    return int(s[:4]) * 12 + int(s[5:7]) - 1


def _end(i):
    return date(i // 12 + (i % 12 == 11), (i + 1) % 12 + 1, 1) - timedelta(days=1)


def usd(fx_m, cur, i):
    """Dollars pour 1 unité de `cur` au mois i (dernier taux connu) ; None si inconnu."""
    if cur == "USD":
        return 1.0
    if cur in ("GBp", "GBX"):
        v = usd(fx_m, "GBP", i)
        return v / 100 if v else None
    s = (fx_m or {}).get(cur)
    if not s:
        return None
    k = min(i - _mi(s["m0"]), len(s["c"]) - 1)
    while k >= 0:
        if s["c"][k]:
            return s["c"][k]
        k -= 1
    return None


def accounts(h):
    """Comptes par date de disponibilité : [(disponible, {ni, ebitda, nd, sh})], montants en dollars au taux du jour."""
    A, Q = h.get("A") or {}, h.get("Q") or {}
    n = len(A.get("end") or [])
    at = lambda T, k, i: (T.get(k) or [None] * (i + 1))[i]
    years = []
    for i in range(n):
        op, da, debt, cash = (at(A, k, i) for k in ("op", "da", "debt", "cash"))
        years.append({"end": A["end"][i], "ni": at(A, "ni", i), "op": op, "da": da, "sh": at(A, "sh", i),
                      "nd": debt - cash if debt is not None and cash is not None else None})
    ref = next((y["sh"] for y in reversed(years) if y["sh"]), None)
    keep, last = [], ref
    for y in reversed(years):  # du plus récent au plus ancien, jusqu'à une rupture du nombre d'actions
        if ref:
            if y["sh"] and not STEP[0] <= y["sh"] / last <= STEP[1]:
                break
            last = y["sh"] or last
        keep.append(dict(y, k=last / ref if ref else None))
    years = keep[::-1]
    out = [(_d(y["end"]) + timedelta(days=LAG_Y), y["end"], y) for y in years]
    ends = Q.get("end") or []
    # un exercice dont les quatre trimestres ne redonnent pas le total (retraitement, trimestre faux) : le total annuel sert à la place
    q4 = lambda k, j: (lambda v: sum(v) if None not in v else None)([at(Q, k, x) for x in range(j - 3, j + 1)])
    bad = {k: {y["end"] for y in years for j in range(3, len(ends)) if ends[j] == y["end"] and y[k] is not None and q4(k, j) is not None
               and abs(q4(k, j) - y[k]) > .1 * abs(y[k])} for k in ("ni", "op")}
    for j in range(3, len(ends)):
        if not 250 <= (_d(ends[j]) - _d(ends[j - 3])).days <= 290:
            continue
        s = lambda k: None if bad[k] & set(ends[j - 3:j + 1]) else q4(k, j)
        y = next((y for y in reversed(years) if y["end"] <= ends[j]), None)  # dernier exercice clos : amortissements, dette, actions
        if y and (_d(ends[j]) - _d(y["end"])).days < 370 and s("ni") is not None:
            out.append((_d(ends[j]) + timedelta(days=LAG_Q), ends[j], dict(y, ni=s("ni"), op=y["op"] if s("op") is None else s("op"))))
    return sorted(out, key=lambda x: (x[0], x[1]))


def curve(c, h, mo, fx_m=None):
    """Société, comptes longs (data/history.json), cours mensuels (data/monthly.json) -> {m0, pe, eve} ou None."""
    px, cap = c.get("last_px"), c.get("mcap")
    if not h or not mo or not px or not cap or not c.get("pe") and not c.get("ev_ebitda"):
        return None
    acc, quote, fin = accounts(h), c.get("px_ccy") or c.get("currency"), h.get("cur") or c.get("fin_currency")
    a, L = _mi(mo["m0"]), mo["c"]
    e = a + len(L) - 1
    now = [usd(fx_m, x, e) for x in (quote, fin)]
    same = quote == fin or quote in ("GBp", "GBX") and fin == "GBP"
    pe, eve, j, cur = [], [], 0, None
    start = max(a, e - MONTHS + 1)
    for i in range(start, e + 1):
        while j < len(acc) and acc[j][0] <= _end(i):
            if cur is None or acc[j][1] >= cur[1]:
                cur = acc[j]
            j += 1
        p, x, r1, r2 = L[i - a], None, None, None
        if p and cur and (_end(i) - _d(cur[1])).days < 480:
            y, k = cur[2], 1.0
            if not same:
                t = [usd(fx_m, z, i) for z in (quote, fin)]
                k = (t[0] / now[0]) / (t[1] / now[1]) if all(t) and all(now) else None
            if k:
                x = cap * p / px * k * (y["k"] or 1)
                if y["ni"] and y["ni"] > 0 and x / y["ni"] <= MAX_PE:
                    r1 = round(x / y["ni"], 1)
                eb = y["op"] + y["da"] if y["op"] is not None and y["da"] is not None else None
                if eb and eb > 0 and y["nd"] is not None and 0 < (x + y["nd"]) / eb <= MAX_EVE:
                    r2 = round((x + y["nd"]) / eb, 1)
        pe.append(r1)
        eve.append(r2)
    out = {}
    for k, v, ref in (("pe", pe, c.get("pe")), ("eve", eve, c.get("ev_ebitda"))):
        if ref and ref > 0 and sum(x is not None for x in v) >= MIN_MONTHS and v[-1] and abs(v[-1] / ref - 1) <= MAX_GAP:
            out[k] = v
    if not out:
        return None
    s = min(next(i for i, x in enumerate(v) if x is not None) for v in out.values())
    return dict({"m0": f"{(start + s) // 12}-{(start + s) % 12 + 1:02d}"}, **{k: v[s:] for k, v in out.items()})
