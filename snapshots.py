# -*- coding: utf-8 -*-
"""Instantanés compacts dans data/history/ (un par génération) et comparaison avec un instantané
précédent : score_prev, signal_prev, sk_new et DATA.previous.

Référence : le plus récent instantané daté d'au moins REF_DAYS jours ; à défaut, le plus ancien
instantané d'un jour antérieur (jamais un instantané du jour même, pour ne pas comparer deux
mises à jour de la même journée).
"""
import json
import os
import re
from datetime import date, timedelta

FIELDS = ("score", "s_valuation", "s_growth", "s_profitability", "s_health", "s_dividend", "s_technical",
          "signal", "sk_last_q", "index")
REF_DAYS = 7
# Libellés de la tendance technique (descriptifs, pas des recommandations) et anciens libellés
SIGNALS = ("Très positive", "Positive", "Neutre", "Négative", "Très négative")
LEGACY_SIGNAL = {"Achat fort": "Très positive", "Achat": "Positive", "Vente": "Négative", "Vente forte": "Très négative"}


def norm_signal(s):
    """Convertit un ancien libellé (« Achat fort »…) en libellé descriptif ; laisse les autres intacts."""
    return LEGACY_SIGNAL.get(s, s)
KEEP_ALL_DAYS = 14   # au-delà : un instantané par jour
SNAP_RE = re.compile(r"^snap_(\d{4}-\d{2}-\d{2})_(\d{4})\.json$")
LEGACY_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})\.json$")  # anciens instantanés hebdomadaires complets


def compact(companies, generated):
    return {"generated": generated, "fields": list(FIELDS),
            "rows": {c["id"]: [c.get(k) for k in FIELDS] for c in companies}}


def save(hist_dir, companies, generated):
    os.makedirs(hist_dir, exist_ok=True)
    name = "snap_%s_%s.json" % (generated[:10], generated[11:16].replace(":", ""))
    path = os.path.join(hist_dir, name)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(compact(companies, generated), f, ensure_ascii=False, separators=(",", ":"))
    return path


def prune(hist_dir, today, keep_days=KEEP_ALL_DAYS):
    """Au-delà de `keep_days` jours, ne garde que le dernier instantané compact de chaque journée
    (le suivi de la note n'utilise qu'un instantané par semaine). Renvoie les fichiers supprimés."""
    if isinstance(today, str):
        today = date.fromisoformat(today[:10])
    limit = (today - timedelta(days=keep_days)).isoformat()
    by_day = {}
    for day, hhmm, name in _list(hist_dir):
        if SNAP_RE.match(name) and day < limit:
            by_day.setdefault(day, []).append(name)
    gone = []
    for names in by_day.values():
        for n in names[:-1]:
            os.remove(os.path.join(hist_dir, n))
            gone.append(n)
    return gone


def _list(hist_dir):
    out = []
    for n in os.listdir(hist_dir) if os.path.isdir(hist_dir) else []:
        m = SNAP_RE.match(n)
        if m:
            out.append((m.group(1), m.group(2), n))
            continue
        m = LEGACY_RE.match(n)
        if m:
            out.append((m.group(1), "0000", n))
    return sorted(out)


def pick_reference(names, today, ref_days=REF_DAYS):
    """`names` = [(jour, hhmm, fichier)] triés ; renvoie le fichier de référence ou None."""
    if isinstance(today, str):
        today = date.fromisoformat(today)
    older = [x for x in names if x[0] < today.isoformat()]
    if not older:
        return None
    limit = (today - timedelta(days=ref_days)).isoformat()
    week = [x for x in older if x[0] <= limit]
    return (week[-1] if week else older[0])[2]


def load(path):
    """Renvoie (generated, {id: {champ: valeur}}), pour un instantané compact ou ancien format."""
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    if "rows" in d:
        flds = d["fields"]
        rows = {k: dict(zip(flds, v)) for k, v in d["rows"].items()}
    else:
        rows = {c["id"]: {k: c.get(k) for k in FIELDS} for c in d.get("companies", [])}
    for r in rows.values():
        if "signal" in r:
            r["signal"] = norm_signal(r["signal"])
    return d.get("generated"), rows


def reference(hist_dir, today):
    name = pick_reference(_list(hist_dir), today)
    if not name:
        return None, {}
    return load(os.path.join(hist_dir, name))


def apply_previous(companies, prev_rows):
    """Remplit score_prev, signal_prev et sk_new d'après l'instantané de référence."""
    for c in companies:
        p = prev_rows.get(c["id"]) or {}
        c["score_prev"] = p.get("score")
        c["signal_prev"] = p.get("signal")
        old, new = p.get("sk_last_q"), c.get("sk_last_q")
        c["sk_new"] = bool(old and new and str(new) > str(old))
    return companies
