# -*- coding: utf-8 -*-
"""Garde-fou d'une collecte complète : comparée à la précédente avant d'être enregistrée.

build_check.py refuse des données mal formées et quality.py décrit les données du jour ; ni l'un ni l'autre ne les compare à la
collecte précédente. Ici, une chute anormale fait garder les données précédentes : rien n'est écrasé, le refus est signalé.
Seuils mesurés sur deux vraies collectes (16 et 19/12/2026) : moins de 1 % des sociétés y changent de plus de 50 % sur un champ stable.
"""
import json
import os

FILL = ("last_px", "mcap", "revenue", "net_income", "pe", "ev_ebitda", "pb", "roe", "roic", "op_margin", "net_margin", "rev_growth", "debt_eq", "sector", "chart")
STABLE = ("mcap", "revenue", "ebitda", "debt", "cash", "pb", "last_px")  # champs qui ne doublent pas en une semaine, sauf exception
MIN_COUNT = 0.95     # part minimale des sociétés de chaque indice
MAX_DROP = 10.0      # points de remplissage perdus
JUMP, MAX_JUMP = 0.5, 0.05   # variation « brutale » et part maximale de sociétés touchées
MAX_FAILED = 0.10    # sociétés sans profil frais (valeurs de la veille reprises)
MIN_N = 50           # en dessous, collecte d'essai : pas de comparaison
ROOT = os.path.dirname(os.path.abspath(__file__))


def refusal_path():
    return os.path.join(os.environ.get("SCREENER_DATA") or os.path.join(ROOT, "data"), "refus.json")


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _fill(rows, k):
    return 100 * sum(r.get(k) not in (None, "", [], {}) for r in rows) / len(rows)


def compare(old, new, failed=()):
    """Raisons de refuser la collecte `new` (liste de sociétés) au vu de `old` ; liste vide si tout va bien."""
    if len(old) < MIN_N:
        return []
    out = []
    if len(new) < MIN_COUNT * len(old):
        out.append(f"{len(new)} sociétés contre {len(old)}")
    ix = lambda rows, k: [r for r in rows if k in (r.get("ix") or [r.get("index")])]
    for k in sorted({i for r in old for i in (r.get("ix") or [r.get("index")]) if i}):
        a, b = ix(old, k), ix(new, k)
        if len(a) < MIN_N:
            continue
        if len(b) < MIN_COUNT * len(a):
            out.append(f"{k} : {len(b)} sociétés contre {len(a)}")
        if b:
            for f in FILL:
                x, y = _fill(a, f), _fill(b, f)
                if x - y > MAX_DROP:
                    out.append(f"{k}, champ {f} : rempli à {y:.0f} % contre {x:.0f} %")
    prev = {r["id"]: r for r in old}
    pairs = [(prev[r["id"]], r) for r in new if r["id"] in prev]
    for f in STABLE:
        both = [(a[f], b[f], b) for a, b in pairs if _num(a.get(f)) and _num(b.get(f)) and a[f]]
        if len(both) < MIN_N:
            continue
        # un cours divisé par une division d'actions récente n'est pas une anomalie
        n = sum(abs(y - x) > JUMP * abs(x) for x, y, r in both if not (f == "last_px" and r.get("spl")))
        if n > MAX_JUMP * len(both):
            out.append(f"champ {f} : {n} sociétés sur {len(both)} varient de plus de {JUMP:.0%}".replace("%", " %"))
    cur = [(a.get("currency"), b.get("currency")) for a, b in pairs if a.get("currency") and b.get("currency")]
    n = sum(x != y for x, y in cur)
    if cur and n > 0.02 * len(cur):
        out.append(f"devise différente pour {n} sociétés")
    if new and len(failed) > MAX_FAILED * len(new):
        out.append(f"{len(failed)} sociétés sans profil frais")
    return out


def refuse(why, at):
    with open(refusal_path(), "w", encoding="utf-8") as f:
        json.dump({"at": at, "why": why[:8]}, f, ensure_ascii=False)


def last_refusal():
    try:
        with open(refusal_path(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def accept():
    if os.path.exists(refusal_path()):
        os.remove(refusal_path())
