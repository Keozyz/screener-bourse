"""Lot 7 : faits du jour qui peuvent déclencher une alerte, sans aucune donnée personnelle.

build() est appelé à chaque construction de la page : data/alerts.json garde 14 jours de faits, lus par le centre d'alertes.
Un fait : [type, symbole, jour, valeur, vu à (secondes)].
  res  résultats publiés (dépôt 8-K à la SEC)          valeur : None
  exp  résultats attendus aujourd'hui, hors S&P 500     valeur : 1 si la date est une estimation
  mv   variation de la dernière séance, 2 % ou plus     valeur : variation
  ma   cours passé de l'autre côté de sa moyenne 200 j  valeur : 1 au-dessus, -1 au-dessous
  ins  achats de dirigeants d'un même jour              valeur : [nombre, montant en dollars]
  div  détachement dans deux séances                    valeur : date du détachement
Les règles de chacun s'appliquent ensuite dans la page et dans la fonction Supabase « alertes ».

Usage : python alerts.py send    -> transmet les faits récents à Supabase (secrets SUPABASE_URL et ALERT_SECRET, sinon rien)
"""
import json
import os
import re
import sys
import time
from datetime import date, datetime, timedelta, timezone

import filtres
import freshness as FR

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.environ.get("SCREENER_DATA") or os.path.join(ROOT, "data")
OUT = os.path.join(DATA_DIR, "alerts.json")
KEEP = 14          # jours gardés pour le centre d'alertes
FRESH = 5          # jours : un fait plus ancien à sa première apparition n'est plus une nouvelle
SEND = 3 * 86400   # secondes : faits transmis (le temps de passer les heures de silence et les week-ends)
MIN_MOVE = .02     # plus petit seuil proposé
MAX_MOVE = {"co": .6, "etf": .15}  # au-delà, cours douteux : pas d'alerte
MIN_BUY = 10000    # dollars : en dessous, souvent un réinvestissement de dividendes
MAX_CALLS = 60     # appels au plus par mise à jour


def sessions_before(day, n, sym):
    while n:
        day -= timedelta(days=1)
        if FR.is_open(sym, day):
            n -= 1
    return day


def crossings(ch, last, n=3):
    """[(jour, sens)] des passages de la moyenne 200 jours sur les n dernières séances."""
    if not ch or not ch.get("s200") or len(ch["s200"]) != len(ch["c"]):
        return []
    d0 = date.fromisoformat(ch["d0"])
    pts = [((d0 + timedelta(days=x)).isoformat(), c - s) for x, c, s in zip(ch["dt"], ch["c"], ch["s200"]) if c is not None and s is not None]
    pts = [p for p in pts if p[1]]  # cours exactement sur la moyenne : pas encore passé
    return [(b[0], 1 if b[1] > 0 else -1) for a, b in zip(pts, pts[1:]) if a[1] * b[1] < 0 and b[0] <= last][-n:]


def facts(companies, etfs, now=None):
    now = now or datetime.now(timezone.utc)
    today = now.astimezone(FR.ZoneInfo("Europe/Paris")).date()
    old, iso = (today - timedelta(days=FRESH)).isoformat(), today.isoformat()
    out = []
    for c in list(companies) + list(etfs or []):
        i, mkt, ld = c["id"], FR.market_of(c["id"]), c.get("last_date") or ""
        if c.get("stale"):
            continue
        if old <= ld <= FR.expected_session(mkt, now, i).isoformat():  # jamais une séance en cours
            v = c.get("chg_1d")
            if v is not None and MIN_MOVE <= abs(v) <= MAX_MOVE["etf" if c.get("etf") else "co"]:
                out.append(["mv", i, ld, round(v, 4)])
            out += [["ma", i, d, s] for d, s in crossings(c.get("chart"), ld) if d >= old]
        if c.get("etf"):
            continue
        rl, ne = (c.get("rl") or [None])[0], c.get("next_earnings")
        if rl and old <= rl <= iso:
            out.append(["res", i, rl, None])
        if ne == iso and c.get("index") != "SP500" and rl != iso:
            out.append(["exp", i, iso, 0 if c.get("ne_est") is False else 1])
        ex = c.get("ex_div")
        if ex and iso < ex <= (today + timedelta(days=10)).isoformat():
            d = sessions_before(date.fromisoformat(ex), 2, i)
            if d <= today:
                out.append(["div", i, d.isoformat(), ex])
        day = {}
        for o in ((c.get("ins") or {}).get("rows") or []):
            if o.get("k") == "P" and (o.get("dir") or o.get("off")) and (today - timedelta(days=10)).isoformat() <= o["d"] <= iso and o.get("m"):
                n, m = day.get(o["d"], (0, 0))
                day[o["d"]] = (n + 1, m + o["m"])
        out += [["ins", i, d, [n, m]] for d, (n, m) in day.items() if m >= MIN_BUY]
    return out


def load():
    try:
        with open(OUT, encoding="utf-8") as f:
            return json.load(f).get("f") or []
    except (OSError, ValueError, AttributeError):
        return []


def merge(prev, new, now):
    """Faits gardés : le moment de la première apparition ne change pas, la valeur suit la dernière lecture."""
    t, low = int(now.timestamp()), (now.date() - timedelta(days=KEEP)).isoformat()
    by = {tuple(f[:3]): f for f in prev if isinstance(f, list) and len(f) == 5 and f[2] >= low}
    for f in new:
        k = tuple(f[:3])
        by[k] = f + [by[k][4] if k in by else t]
    return sorted(by.values(), key=lambda f: (f[2], f[4], f[0], f[1]), reverse=True)


def build(companies, etfs, now=None, save=True):
    now = now or datetime.now(timezone.utc)
    out = merge(load(), facts(companies, etfs, now), now)
    if save:
        tmp = OUT + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"at": now.isoformat(timespec="seconds"), "f": out}, f, ensure_ascii=False, separators=(",", ":"))
        os.replace(tmp, OUT)
    return {"f": out}


def tickers():
    out = {}
    for p, k in (("screener.json", "companies"),):
        try:
            with open(os.path.join(DATA_DIR, p), encoding="utf-8") as f:
                out.update({c["id"]: c.get("ticker") for c in json.load(f).get(k) or []})
        except (OSError, ValueError):
            pass
    return out


def base_url(env):
    u = re.sub(r"/(rest|auth)/v1$", "", (env.get("SUPABASE_URL") or "").strip().rstrip("/"))
    return u if re.fullmatch(r"https://[a-z0-9-]+\.supabase\.co", u) else None


def send(env=None, post=None, now=None):
    """Transmet les faits. Le dépôt est public, ses journaux aussi : seuls des codes et des nombres sont affichés."""
    env = os.environ if env is None else env
    url, secret = base_url(env), (env.get("ALERT_SECRET") or "").strip()
    if not url or not secret:
        print("Notifications : pas encore configurées")
        return None
    if post is None:
        import requests

        def post(u, body, h):
            r = requests.post(u, data=body, headers=h, timeout=160, allow_redirects=False)
            return r.status_code, r.text
    tk, t = tickers(), (now or time.time()) - SEND
    L = [f + [tk.get(f[1]) or f[1].split(".")[0]] for f in load() if f[4] >= t]
    table = filtres.recent(36 * 3600, now)
    after, users, sent = "", 0, 0
    for _ in range(MAX_CALLS):
        try:
            code, text = post(url + "/functions/v1/alertes", json.dumps({"facts": L, "after": after, "table": table}, separators=(",", ":")).encode(),
                              {"x-alert-secret": secret, "Content-Type": "application/json"})
            r = json.loads(text) if code == 200 else None
        except Exception as e:
            code, r = type(e).__name__, None
        if not isinstance(r, dict):
            print(f"::warning::Notifications : réponse inattendue de Supabase ({code})")
            break
        users, sent, after = users + int(r.get("users") or 0), sent + int(r.get("sent") or 0), r.get("next") or ""
        if not after:
            break
    print(f"Notifications : {len(L)} faits transmis, {sent} envois")
    return sent


if __name__ == "__main__" and sys.argv[1:] == ["send"]:
    send()
