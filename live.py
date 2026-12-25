# -*- coding: utf-8 -*-
"""Cours en séance (cartes, listes, fiches, indices, ETF), relancé toutes les ~10 minutes pendant les séances.

Écrit data/live.json : {"at": "AAAA-MM-JJ HH:MM" (UTC), "t": {place: heure de son dernier relevé}, "q": {symbole: [cours, variation, "AAAA-MM-JJ"]}}.
La page n'utilise une cotation que si sa séance est plus récente que la dernière clôture collectée :
après la mise à jour du soir, les cartes reviennent d'elles-mêmes aux cours de clôture.
Même source que le reste du site (data_provider). Une valeur douteuse est écartée, jamais inventée.

Usage : python live.py            (ne fait rien si aucune place n'est ouverte)
"""
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time, timedelta, timezone

import freshness as FR
import sources as SRC

try:
    from zoneinfo import ZoneInfo
except ImportError:  # Python < 3.9
    from backports.zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.environ.get("SCREENER_DATA") or os.path.join(ROOT, "data")
LIVE_JSON = os.path.join(DATA_DIR, "live.json")
MAIN_JSON = os.path.join(DATA_DIR, "screener.json")

# Séance de chaque place (heure locale), plus 20 minutes pour attraper le cours de clôture
SESSIONS = {"US": ("America/New_York", time(9, 30), time(16, 20)),
            "EU": ("Europe/Paris", time(9, 0), time(17, 55))}
ETF_JSON = os.path.join(DATA_DIR, "etf.json")
BENCH = ("^GSPC", "^STOXX", "^FCHI")  # indices de l'accueil
MAX_MOVE = 0.5  # variation du jour au-delà de ±50 % : cotation douteuse, écartée


def session_day(market, now):
    """Date de la séance en cours sur la place (chaîne ISO), ou None si la place est fermée."""
    tz, t0, t1 = SESSIONS[market]
    loc = now.astimezone(ZoneInfo(tz))
    day = loc.date().isoformat()
    if loc.weekday() >= 5 or day in FR.HOLIDAYS[market] or not (t0 <= loc.time() <= t1):
        return None
    return day


def open_markets(now):
    return {m: d for m in SESSIONS if (d := session_day(m, now))}


def quote(df, day):
    """[cours, variation du jour, séance] si df contient la séance `day` et la précédente ; sinon None."""
    if df is None or "Close" not in df:
        return None
    s = df["Close"].dropna()
    if len(s) < 2 or s.index[-1].date().isoformat() != day:
        return None
    last, prev = float(s.iloc[-1]), float(s.iloc[-2])
    if not (last > 0 and prev > 0):
        return None
    chg = last / prev - 1
    if abs(chg) > MAX_MOVE:
        return None
    return [float(f"{last:.6g}"), round(chg, 5), day]


def from_last(x, day):
    """Même format à partir du dernier cours connu (historique du jour vide) ; None s'il n'est pas de la séance `day`."""
    try:
        if not x or x["day"].isoformat() != day or not (x["px"] > 0 and x["prev"] > 0) or abs(x["px"] / x["prev"] - 1) > MAX_MOVE:
            return None
        return [float(f"{x['px']:.6g}"), round(x["px"] / x["prev"] - 1, 5), day]
    except (KeyError, TypeError, AttributeError):
        return None


def merge(prev_q, new_q, today_by_market, market_of):
    """Garde les cotations précédentes des places fermées entre-temps (cours de clôture du jour), si leur
    séance est encore celle du jour ; les nouvelles remplacent les anciennes."""
    out = {}
    for sym, q in (prev_q or {}).items():
        if isinstance(q, list) and len(q) == 3 and q[2] >= today_by_market.get(market_of(sym), "9999"):
            out[sym] = q
    out.update(new_q)
    return out


def main(now=None):
    now = now or datetime.now(timezone.utc)
    markets = open_markets(now)
    if not markets:
        print("Cours en séance : aucune place ouverte")
        return 0
    try:
        rows = json.load(open(MAIN_JSON, encoding="utf-8")).get("companies") or []
    except Exception:
        print("Cours en séance : pas encore de collecte")
        return 0
    try:
        etfs = list(json.load(open(ETF_JSON, encoding="utf-8")).get("items") or {})
    except Exception:
        etfs = []
    syms = [s for s in dict.fromkeys([*BENCH, *(c["id"] for c in rows), *etfs]) if FR.market_of(s) in markets and (s.startswith("^") or FR.is_open(s, date.fromisoformat(markets[FR.market_of(s)])))]
    from data_provider import get_provider
    P = get_provider()
    new = {}
    for i in range(0, len(syms), 100):
        chunk = syms[i:i + 100]
        try:
            got = P.history(chunk, period="5d", adjusted=False)
        except Exception as e:
            print("  lot ignoré :", type(e).__name__)
            continue
        for s in chunk:
            q = quote(got.get(s), markets[FR.market_of(s)])
            if q:
                new[s] = q

    def one(s):
        try:
            return s, from_last(P.last_quote(s), markets[FR.market_of(s)])
        except Exception:
            return s, None
    with ThreadPoolExecutor(max_workers=6) as ex:
        new.update((s, q) for s, q in ex.map(one, [s for s in syms if s not in new]) if q)
    try:
        old = json.load(open(LIVE_JSON, encoding="utf-8"))
    except Exception:
        old = {}
    prev = old.get("q")
    # séance du jour de chaque place, ouverte ou non (pour garder les clôtures du jour d'une place fermée)
    today = {m: now.astimezone(ZoneInfo(SESSIONS[m][0])).date().isoformat() for m in SESSIONS}
    q = merge(prev, new, today, FR.market_of)
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp = LIVE_JSON + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        at = now.strftime("%Y-%m-%d %H:%M")
        json.dump({"at": at, "t": {**(old.get("t") or {}), **{m: at for m in markets if any(FR.market_of(s) == m for s in new)}}, "q": q}, f, separators=(",", ":"))
    os.replace(tmp, LIVE_JSON)
    if len(new) >= 0.5 * len(syms):  # selon l'heure, une ou deux places : la part compte, pas le nombre
        SRC.mark_n("seance", len(new))
    print(f"Cours en séance : {len(new)}/{len(syms)} titres ({', '.join(sorted(markets))})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
