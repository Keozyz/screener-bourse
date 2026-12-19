"""Lot 4.1 et 4.2 : éligibilité indicative au PEA et rendement du dividende net, pour un résident fiscal français.

Données tenues à la main et sourcées : sieges.json (siège légal, voir seats.py), pea_overrides.csv (cas particuliers,
une source par ligne), retenue_source.json (retenues à la source et prélèvement forfaitaire). Aucun taux dans le code.
"""
import csv
import json
import os

ROOT = os.path.dirname(os.path.abspath(__file__))
# Union européenne, Islande, Norvège, Liechtenstein (BOI-RPPM-RCM-40-50-20-20)
PEA_STATES = set("AT BE BG CY CZ DE DK EE ES FI FR GR HR HU IE IT LT LU LV MT NL PL PT RO SE SI SK IS LI NO".split())


def load(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
        return json.load(f)


def overrides(path=None):
    """{symbole: {pea, raison, source}} ; une ligne sans source est une erreur."""
    out = {}
    with open(path or os.path.join(ROOT, "pea_overrides.csv"), encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if not (r.get("source") or "").startswith("https://"):
                raise ValueError(f"pea_overrides.csv : source manquante pour {r.get('id')}")
            out[r["id"]] = {"pea": {"oui": True, "non": False, "inconnu": None}[r["pea"]], "raison": r["raison"], "source": r["source"]}
    return out


def pea(cid, seat, sector, ov):
    """(True / False / None, raison). Jamais déduit de l'ISIN ni du pays affiché."""
    if cid in ov:
        return ov[cid]["pea"], ov[cid]["raison"]
    if not seat:
        return None, "Siège légal non confirmé"
    if seat not in PEA_STATES:
        return False, "Siège hors UE, Islande, Norvège et Liechtenstein"
    if sector == "Immobilier":
        return None, "Société immobilière : statut fiscal à confirmer"
    return True, "Siège dans l'UE, en Islande, en Norvège ou au Liechtenstein"


def compact(rules):
    """Version livrée à la page : taux seulement (les sources restent dans retenue_source.json)."""
    return {"pfu": {"ir": rules["pfu"]["impot_revenu"], "ps": rules["pfu"]["prelevements_sociaux"]},
            "pays": {k: {"w": v["retenue"], "cap": v["convention"], "r": v["remboursement"]}
                     for k, v in rules["pays"].items() if v["retenue"] is not None}}


def tax_country(seat, hq, industry):
    """Pays dont la retenue s'applique ; None si le siège légal et le siège opérationnel diffèrent (résidence fiscale
    incertaine) ou pour une foncière européenne hors de France (dividendes souvent soumis à un taux propre)."""
    if not seat or (hq and hq != seat) or (seat not in ("US", "FR") and "REIT" in (industry or "")):
        return None
    return seat


HQ_COUNTRY = {"Ireland": "Irlande", "United Kingdom": "Royaume-Uni", "Switzerland": "Suisse", "Netherlands": "Pays-Bas",
              "Bermuda": "Bermudes", "Canada": "Canada", "Singapore": "Singapour"}


def country(c, seat, names):
    """Pays affiché : celui du siège. Le fichier de l'indice donne parfois le pays d'activité (Rio Tinto : Australie) ;
    il n'est gardé que s'il correspond au registre, ou pour une société de Jersey, Guernesey ou Man dirigée du Royaume-Uni."""
    shown = c.get("country")
    if c.get("index") == "SP500":
        return HQ_COUNTRY.get(str(c.get("hq") or "").split(", ")[-1], shown)
    known = [names.get(seat.get(k)) for k in ("hq", "c")]
    if not known[0] or shown in known or (shown == "Royaume-Uni" and seat.get("c") in ("JE", "GG", "IM")):
        return shown
    return known[0]


def attach(companies, seats, names, ov):
    """Ajoute pea, pea_reason, txc et corrige le pays affiché (pays du siège opérationnel déclaré au registre)."""
    out = []
    for c in companies:
        s = seats.get(c["id"]) or {}
        c = dict(c)
        c["pea"], c["pea_reason"] = pea(c["id"], s.get("c"), c.get("sector"), ov)
        t = tax_country(s.get("c"), s.get("hq"), c.get("industry"))
        if t:
            c["txc"] = t
        c["country"] = country(c, s, names)
        if c.get("ix") == [c.get("index")]:
            del c["ix"]
        out.append(c)
    return out
