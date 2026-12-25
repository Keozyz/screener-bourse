# -*- coding: utf-8 -*-
"""Fraîcheur des cours : quelle séance devrait être la dernière, et quel retard on constate.

La place de cotation compte, pas l'indice : QGEN, FRO (NYSE) ou EDV.TO (Toronto) font partie du
STOXX 600 mais suivent le calendrier nord-américain.
"""
from collections import Counter
from datetime import date, datetime, time, timedelta, timezone
from functools import lru_cache

try:
    from zoneinfo import ZoneInfo
except ImportError:  # Python < 3.9
    from backports.zoneinfo import ZoneInfo

# Fuseau, heure à partir de laquelle la séance du jour est attendue (clôture + marge de publication)
MARKETS = {
    "US": ("America/New_York", time(16, 15)),
    "EU": ("Europe/Paris", time(17, 45)),
}
HOLIDAYS = {
    "US": {  # NYSE
        "2025-01-01", "2025-01-09", "2025-01-20", "2025-02-17", "2025-04-18", "2025-05-26", "2025-06-19",
        "2025-07-04", "2025-09-01", "2025-11-27", "2025-12-25",
        "2026-01-01", "2026-01-19", "2026-02-16", "2026-04-03", "2026-05-25", "2026-06-19", "2026-07-03",
        "2026-09-07", "2026-11-26", "2026-12-25",
        "2027-01-01", "2027-01-18", "2027-02-15", "2027-03-26", "2027-05-31", "2027-06-18", "2027-07-05",
        "2027-09-06", "2027-11-25", "2027-12-24",
    },
    "EU": {  # jours sans calcul du STOXX Europe 600
        "2025-01-01", "2025-04-18", "2025-04-21", "2025-12-25", "2025-12-26",
        "2026-01-01", "2026-04-03", "2026-04-06", "2026-12-25",
        "2027-01-01", "2027-03-26", "2027-03-29",
    },
}
# Jours de semaine sans séance, place par place (suffixe du symbole), d'après des règles : en 2025 et 2026 elles retombent
# exactement sur les jours sans cotation constatés (tests/test_bugbounty2.py). HOLIDAYS["EU"] ne vaut que pour l'indice.
def _easter(y):
    a, b, c = y % 19, y // 100, y % 100
    h = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    k = (32 + 2 * (b % 4) + 2 * (c // 4) - h - c % 4) % 7
    m = (a + 11 * h + 22 * k) // 451
    return date(y, (h + k - 7 * m + 114) // 31, (h + k - 7 * m + 114) % 31 + 1)


def _easter_orthodox(y):
    d = (19 * (y % 19) + 15) % 30
    e = (2 * (y % 4) + 4 * (y % 7) - d + 34) % 7
    return date(y, (d + e + 114) // 31, (d + e + 114) % 31 + 1) + timedelta(days=13)


# [jours fixes (mois, jour)], [écarts avec Pâques] ; partout : 1er janvier, Vendredi saint, lundi de Pâques, 25 et 26 décembre
_EURONEXT, _EVES = [(5, 1)], [(12, 24), (12, 31)]
PLACES = {
    **{p: (_EURONEXT, []) for p in ("PA", "AS", "BR", "LS", "MC", "IR")},
    "L": ([], []), "IL": ([], []),
    "DE": ([(5, 1), *_EVES], []), "MI": ([(5, 1), (8, 15), *_EVES], []), "VI": ([(5, 1), (10, 26), *_EVES], []),
    "SW": ([(1, 2), (5, 1), (8, 1), *_EVES], [39, 50]),
    "ST": ([(1, 6), (5, 1), (6, 6), *_EVES], [39]), "HE": ([(1, 6), (5, 1), (12, 6), *_EVES], [39]),
    "CO": ([(6, 5), *_EVES], [-3, 39, 40, 50]), "OL": ([(5, 1), (5, 17), *_EVES], [-3, 39, 50]),
    "WA": ([(1, 6), (5, 1), (5, 3), (8, 15), (11, 1), (11, 11), *_EVES], [60]),
    "AT": ([(1, 6), (3, 25), (5, 1), (8, 15), (10, 28), (12, 24)], []),
}


@lru_cache(maxsize=None)
def closed_days(place, y):
    """Jours de fermeture d'une place européenne pour une année ; None si la place n'est pas connue."""
    if place not in PLACES:
        return None
    fixed, moving = PLACES[place]
    e, mon = _easter(y), lambda m, last: next(d for d in (date(y, m, x) for x in (range(31, 24, -1) if last else range(1, 8))) if d.weekday() == 0)
    out = {date(y, m, d) for m, d in [(1, 1), (12, 25), (12, 26), *fixed]} | {e + timedelta(days=n) for n in [-2, 1, *moving]}
    if place in ("L", "IL"):  # jours fériés bancaires, reportés quand ils tombent un week-end
        out |= {mon(5, False), mon(5, True), mon(8, True)}
        if date(y, 1, 1).weekday() >= 5:
            out.add(mon(1, False))
        wd = date(y, 12, 25).weekday()
        out |= {date(y, 12, x) for x in {4: (28,), 5: (27, 28), 6: (27,)}.get(wd, ())}
    if place == "IR":
        out.add(mon(5, False))
    if place in ("ST", "HE"):  # veille de la Saint-Jean : vendredi entre le 19 et le 25 juin
        out.add(next(d for d in (date(y, 6, x) for x in range(19, 26)) if d.weekday() == 4))
    if place == "AT":
        o = _easter_orthodox(y)
        out |= {o + timedelta(days=n) for n in (-48, -2, 1, 50)}
    return frozenset(out)


def is_open(sym, d):
    """Vrai si la place du titre a une séance ce jour-là (calendrier de l'indice si la place n'est pas connue)."""
    mkt = market_of(sym)
    days = closed_days(sym.rsplit(".", 1)[-1], d.year) if mkt == "EU" and "." in sym else None
    return d.weekday() < 5 and d not in days if days is not None else is_session(d, mkt)


INDEX_MARKET = {"SP500": "US", "STOXX600": "EU", "FR1B": "EU"}
MAX_LAG = 0  # au-delà de 0 séance de retard sur la séance attendue : alerte


def market_of(sym):
    """US pour les titres nord-américains (sans suffixe, .TO, ^GSPC), EU sinon."""
    if sym.startswith("^"):
        return "EU" if sym in ("^STOXX", "^STOXX50E", "^FCHI") else "US"
    if "." not in sym or sym.endswith((".TO", ".V")):
        return "US"
    return "EU"


def is_session(d, mkt):
    return d.weekday() < 5 and d.isoformat() not in HOLIDAYS[mkt]


def expected_session(mkt, now=None, sym=None):
    """Date de la dernière séance qui devrait être disponible à l'instant `now` (UTC), sur la place de `sym` s'il est donné."""
    now = now or datetime.now(timezone.utc)
    tz, ready = MARKETS[mkt]
    loc = now.astimezone(ZoneInfo(tz))
    d = loc.date()
    if loc.time() < ready:
        d -= timedelta(days=1)
    while not (is_open(sym, d) if sym else is_session(d, mkt)):
        d -= timedelta(days=1)
    return d


def sessions_late(last, expected, mkt, sym=None):
    """Nombre de séances manquantes entre `last` (exclue) et `expected` (incluse)."""
    if isinstance(last, str):
        last = date.fromisoformat(last)
    if isinstance(expected, str):
        expected = date.fromisoformat(expected)
    n, d = 0, last + timedelta(days=1)
    while d <= expected:
        n += is_open(sym, d) if sym else is_session(d, mkt)
        d += timedelta(days=1)
    return n


def report(companies, markets, now=None):
    """Fraîcheur par indice : séance attendue (place principale), dernière séance de l'indice de
    référence et de la majorité des titres, nombre de titres en retard sur leur propre place."""
    now = now or datetime.now(timezone.utc)
    out = {}
    for idx, mkt in INDEX_MARKET.items():
        rows = [c for c in companies if idx in (c.get("ix") or [c.get("index")])]
        if not rows:
            continue
        exp = expected_session(mkt, now)
        dates = Counter(c.get("last_date") for c in rows if c.get("last_date"))
        common = dates.most_common(1)[0][0] if dates else None
        bench = (markets.get(idx) or {}).get("last_date")
        ref = bench or common
        late, missing = [], 0
        for c in rows:
            ld = c.get("last_date")
            if not ld:
                missing += 1
                continue
            m = market_of(c["id"])
            if sessions_late(ld, expected_session(m, now, c["id"]), m, c["id"]) > MAX_LAG:
                late.append(c["id"])
        lag = sessions_late(ref, exp, mkt) if ref else None
        out[idx] = {
            "market": mkt, "expected": exp.isoformat(), "last_date": ref, "common_date": common,
            "lag": lag, "n": len(rows), "n_late": len(late), "late": late[:30], "n_missing": missing,
            "by_date": dict(sorted(((k or "n.d."), v) for k, v in dates.items())),
            "alert": bool(lag is None or lag > MAX_LAG or len(late) > 0.05 * len(rows)),
        }
    return out
