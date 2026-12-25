# -*- coding: utf-8 -*-
"""Suivi des sources : date du dernier succès et nombre de titres obtenus (data/sources.json), page Méthodologie et alerte.

Dans le workflow, une collecte secondaire en échec n'arrête pas la publication : sans ce suivi, une source pourrait rester en
panne longtemps sans que personne le voie. Chaque script appelle mark() quand il a vraiment obtenu des données.
Un succès exige : au moins un titre, la moitié au moins du dernier compte connu, et moins d'une requête sur deux en échec.

Usage : python sources.py check   (workflow) -> affiche les retards et écrit alert=1 au plus une fois par jour
"""
import json
import os
import sys
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.abspath(__file__))


def path():
    return os.environ.get("SCREENER_SOURCES") or os.path.join(os.environ.get("SCREENER_DATA") or os.path.join(ROOT, "data"), "sources.json")


# clé : (libellé, délai toléré en jours, unité). Hors séance (fêtes, longs week-ends), les collectes du soir s'arrêtent jusqu'à 4 jours.
SOURCES = {
    "cours": ("Cours quotidiens (Yahoo Finance)", 5, "titres"),
    "comptes": ("Profils et comptes (Yahoo Finance)", 9, "titres"),
    "sp500": ("Composition du S&P 500 (Wikipedia)", 9, "titres"),
    "france": ("Liste des sociétés françaises (BOFiP)", 9, "titres"),
    "change": ("Taux de change (Yahoo Finance)", 5, "séances"),
    "seance": ("Cours en séance (Yahoo Finance)", 5, "titres"),
    "news": ("Actualités (flux RSS)", 1, "articles"),
    "stock_news": ("Actualités par société (Yahoo Finance)", 5, "titres"),
    "segments": ("Ventilation du chiffre d'affaires (SEC)", 5, "titres"),
    "esef": ("Ventilation du chiffre d'affaires (rapports ESEF)", 9, "titres"),
    "history": ("Historique des comptes (SEC, Yahoo Finance)", 5, "titres"),
    "kpi_ops": ("Indicateurs d'activité (SEC)", 5, "titres"),
    "events": ("Dates des résultats (SEC)", 5, "titres"),
    "insiders": ("Transactions des dirigeants (SEC)", 5, "titres"),
    "funds": ("Positions des grands fonds (SEC)", 5, "fonds"),
    "etf": ("Cours des ETF (Yahoo Finance)", 5, "ETF"),
    "etf_hold": ("Compositions des ETF (SEC)", 9, "ETF"),
    "logos": ("Logos", 40, "titres"),
}
FEED_DAYS = 3       # chaque flux RSS, suivi séparément : un flux supprimé par son éditeur passe sinon inaperçu
MIN_SHARE = 0.5


def load():
    try:
        with open(path(), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def save(d):
    p = path()
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(tmp, p)


def _now(now):
    return (now or datetime.now(timezone.utc)).astimezone(timezone.utc)


def good(old, n, net=None):
    """Le résultat compte-t-il comme un succès ? net : (requêtes réussies, requêtes en échec)."""
    if not n or n < MIN_SHARE * ((old or {}).get("n") or 0):
        return False
    return not (net and net[1] > net[0])


def mark(key, n, net=None, now=None):
    """À appeler en fin de collecte. Renvoie True si c'est un succès. Ne lève jamais d'erreur : le suivi ne doit rien bloquer."""
    try:
        d, t = load(), _now(now).isoformat(timespec="seconds")
        e = d.setdefault("s", {}).setdefault(key, {})
        e.setdefault("since", t)
        ok = good(e, n, net)
        if ok:
            e.update(ok=t, n=int(n), fail=0)
        else:
            e["fail"] = e.get("fail", 0) + 1
        save(d)
        return ok
    except Exception as x:
        print("Suivi des sources :", type(x).__name__)
        return False


def mark_n(key, n, now=None):
    """Succès déjà vérifié par l'appelant : le nombre peut varier fortement d'une fois à l'autre (une ou deux places ouvertes)."""
    try:
        d, t = load(), _now(now).isoformat(timespec="seconds")
        d.setdefault("s", {})[key] = {"since": d["s"].get(key, {}).get("since", t), "ok": t, "n": int(n), "fail": 0}
        save(d)
    except Exception as x:
        print("Suivi des sources :", type(x).__name__)


def feeds(res, now=None):
    """res : [(nom du flux, nombre d'articles lus)]."""
    for name, n in res:
        try:
            d, t = load(), _now(now).isoformat(timespec="seconds")
            e = d.setdefault("f", {}).setdefault(name, {"since": t})
            if n:
                e.update(ok=t, n=int(n), fail=0)
            else:
                e["fail"] = e.get("fail", 0) + 1
            d["f"] = {k: v for k, v in d["f"].items() if k in {r[0] for r in res}}  # flux retiré de la liste : plus suivi
            save(d)
        except Exception as x:
            print("Suivi des flux :", type(x).__name__)


def keep(old, new):
    """Collecte dont le résultat a fondu de plus de moitié : l'ancien résultat est gardé (panne probable de la source)."""
    return bool(old) and len(new) < MIN_SHARE * len(old)


def write_items(key, out, items, net=None, now=None):
    """Écrit {"updated", "items"} dans out, sauf si le résultat a fondu (ancien fichier conservé). Note le succès ou l'échec."""
    try:
        with open(out, encoding="utf-8") as f:
            old = json.load(f).get("items") or {}
    except (OSError, ValueError, AttributeError):
        old = {}
    if keep(old, items):
        print(f"::warning::{key} : {len(items)} titres obtenus contre {len(old)} auparavant, données précédentes conservées")
        mark(key, 0, now=now)
        return False
    tmp = out + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"updated": _now(now).timestamp(), "items": items}, f, separators=(",", ":"))
    os.replace(tmp, out)
    mark(key, len(items), net, now)
    return True


def table(now=None, d=None):
    """Lignes de la page Méthodologie : [{l, u, n, ok, since, max, late}] ; sources puis flux RSS."""
    d, now = load() if d is None else d, _now(now)
    out = []

    def row(e, label, unit, days, **k):
        ref = e.get("ok") or e.get("since")
        late = bool(ref) and now - datetime.fromisoformat(ref) > timedelta(days=days)
        out.append(dict(l=label, u=unit, n=e.get("n"), ok=(e.get("ok") or "")[:16] or None, since=(e.get("since") or "")[:10] or None, max=days, late=late, **k))
    for k, (label, days, unit) in SOURCES.items():
        if k in d.get("s", {}):
            row(d["s"][k], label, unit, days)
    for k, e in sorted(d.get("f", {}).items()):
        row(e, k, "articles", FEED_DAYS, f=1)
    return out


def check(now=None, scheduled=None, refused=None):
    """-> (messages, alerter maintenant ?). Une alerte au plus par jour, et seulement lors d'une exécution programmée : GitHub
    n'envoie d'e-mail d'échec à une personne que pour celles-ci, pas pour les relances faites par le robot."""
    now = _now(now)
    d = load()
    for k in SOURCES:  # source jamais vue : le délai court à partir d'aujourd'hui
        d.setdefault("s", {}).setdefault(k, {"since": now.isoformat(timespec="seconds")})
    msgs = [f"{r['l']} : dernier succès {r['ok'] or 'inconnu'}, délai toléré {r['max']} j" for r in table(now, d) if r["late"]]
    if refused:
        msgs.append(f"Collecte complète du {refused.get('at')} refusée : " + " ; ".join(refused.get("why") or []))
    scheduled = os.environ.get("GITHUB_EVENT_NAME") == "schedule" if scheduled is None else scheduled
    go = bool(msgs) and scheduled and d.get("told") != now.date().isoformat()
    if go:
        d["told"] = now.date().isoformat()
    save(d)
    return msgs, go


if __name__ == "__main__":
    if sys.argv[1:] == ["check"]:
        import garde
        L, go = check(refused=garde.last_refusal())
        for m in L:
            print("::warning::Source en retard :", m)
        if not L:
            print("Toutes les sources sont dans les délais")
        if os.environ.get("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a") as f:
                f.write(f"alert={int(go)}\n")
