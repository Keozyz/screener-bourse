# -*- coding: utf-8 -*-
"""Fraîcheur des cours : quelle séance devrait être la dernière, et quel retard on constate.

La place de cotation compte, pas l'indice : QGEN, FRO (NYSE) ou EDV.TO (Toronto) font partie du
STOXX 600 mais suivent le calendrier nord-américain.
"""
from collections import Counter
from datetime import date, datetime, time, timedelta, timezone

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


def expected_session(mkt, now=None):
    """Date de la dernière séance qui devrait être disponible à l'instant `now` (UTC)."""
    now = now or datetime.now(timezone.utc)
    tz, ready = MARKETS[mkt]
    loc = now.astimezone(ZoneInfo(tz))
    d = loc.date()
    if loc.time() < ready:
        d -= timedelta(days=1)
    while not is_session(d, mkt):
        d -= timedelta(days=1)
    return d


def sessions_late(last, expected, mkt):
    """Nombre de séances manquantes entre `last` (exclue) et `expected` (incluse)."""
    if isinstance(last, str):
        last = date.fromisoformat(last)
    if isinstance(expected, str):
        expected = date.fromisoformat(expected)
    n, d = 0, last + timedelta(days=1)
    while d <= expected:
        n += is_session(d, mkt)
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
            if sessions_late(ld, expected_session(m, now), m) > MAX_LAG:
                late.append(c["id"])
        lag = sessions_late(ref, exp, mkt) if ref else None
        out[idx] = {
            "market": mkt, "expected": exp.isoformat(), "last_date": ref, "common_date": common,
            "lag": lag, "n": len(rows), "n_late": len(late), "late": late[:30], "n_missing": missing,
            "by_date": dict(sorted(((k or "n.d."), v) for k, v in dates.items())),
            "alert": bool(lag is None or lag > MAX_LAG or len(late) > 0.05 * len(rows)),
        }
    return out
