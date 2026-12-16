# -*- coding: utf-8 -*-
"""Contrôle bloquant de fin de build : la page ne doit jamais embarquer des données d'une autre version du code.

Cas évité (bug C1 du 16/12/2026) : `update_data.py --html-only` relisait un data/screener.json produit par l'ancien
pipeline ; le nouveau JavaScript attendait des champs absents (cyclical, stale, score_raw, quality…) et la page
décrivait des corrections non appliquées.

Trois vérifications :
1. version des données : `data_version` du JSON == `/*__DATA_VERSION__*/N` du template ;
2. champs attendus par le JavaScript présents (au niveau global et dans les sociétés) ;
3. pour une collecte (complète ou du jour) : `generated` doit avoir changé depuis le dernier build réussi.
"""
import json
import os
import re

# À incrémenter quand le JavaScript se met à dépendre d'un nouveau champ produit par la collecte.
DATA_VERSION = 3  # 3 : phase 2 (flags d historique, rev_neg, tickers suffixés)

TOP_FIELDS = ("generated", "companies", "weights", "fx", "markets", "freshness", "quality", "score_perf", "previous")
COMPANY_FIELDS = ("id", "ticker", "index", "score", "score_raw", "rank", "signal", "cyclical", "cyc_peak",
                  "margin_avg", "stale")
SIGNALS = {"Très positive", "Positive", "Neutre", "Négative", "Très négative", None}
COVERAGE = 0.95  # part minimale des sociétés qui doivent porter chaque champ (la valeur peut être null)


class BuildError(Exception):
    pass


def template_version(template):
    m = re.search(r"/\*__DATA_VERSION__\*/(\d+)", template)
    return int(m.group(1)) if m else None


def problems(payload, template, last_generated=None, require_new=False):
    """Liste des problèmes (vide si tout va bien)."""
    out = []
    tv = template_version(template)
    if tv is None:
        out.append("le template ne déclare pas /*__DATA_VERSION__*/N")
    elif tv != DATA_VERSION:
        out.append(f"template en version {tv}, code Python en version {DATA_VERSION} : mettre à jour build_check.DATA_VERSION")
    dv = payload.get("data_version")
    if dv != DATA_VERSION:
        out.append(f"données produites par une autre version du code (version {dv}, attendue {DATA_VERSION}) : "
                   "relancer la collecte complète (python update_data.py)")
    for k in TOP_FIELDS:
        if k not in payload:
            out.append(f"champ global absent : DATA.{k}")
    comps = payload.get("companies") or []
    if not comps:
        out.append("aucune société dans les données")
    else:
        for k in COMPANY_FIELDS:
            n = sum(1 for c in comps if k in c)
            if n < COVERAGE * len(comps):
                out.append(f"champ « {k} » présent dans {n}/{len(comps)} sociétés seulement")
        old = sorted({c.get("signal") for c in comps} - SIGNALS, key=str)
        if old:
            out.append(f"libellés de tendance technique inattendus : {old}")
    if require_new and last_generated and payload.get("generated") == last_generated:
        out.append(f"la date de génération n'a pas changé ({last_generated}) : la collecte n'a rien produit de neuf")
    return out


def check(payload, template, state_path=None, require_new=False):
    """Lève BuildError avec un message clair ; mémorise la date du build réussi dans state_path."""
    last = None
    if state_path and os.path.exists(state_path):
        try:
            last = json.load(open(state_path)).get("generated")
        except (OSError, ValueError):
            last = None
    errs = problems(payload, template, last, require_new)
    if errs:
        raise BuildError("Build refusé :\n  - " + "\n  - ".join(errs))
    if state_path:
        json.dump({"generated": payload.get("generated"), "data_version": DATA_VERSION}, open(state_path, "w"))
