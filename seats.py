"""Lot 4 : pays du siège légal (adresse statutaire) et du siège opérationnel de chaque société.

Sources officielles, jamais le préfixe de l'ISIN :
  - sociétés avec ISIN : registre mondial des LEI (GLEIF, licence CC0), recherche par ISIN ;
  - S&P 500 : pays d'immatriculation déclaré à la SEC (data.sec.gov/submissions) ;
  - liste française (france.py) : siège en France par définition de la liste du fisc ;
  - à défaut : registre des LEI par nom légal exact, retenu seulement si une seule société active porte ce nom.
Résultat : sieges.json, versionné avec le code ; une collecte ne demande que les sociétés absentes.

Usage : python seats.py [--all]
"""
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import requests

import segments as S

ROOT = os.path.dirname(os.path.abspath(__file__))
FILE = os.path.join(ROOT, "sieges.json")
GLEIF = "https://api.gleif.org/api/v1/lei-records"
UA = {"User-Agent": "screener-bourse research script admin@example.org", "Accept": "application/vnd.api+json"}

# Codes de pays de la SEC, vérifiés le 2026-12-19 sur la liste officielle :
# https://www.sec.gov/submit-filings/filer-support-resources/edgar-state-country-codes ; un État américain a un code à deux lettres (DE, NY…)
SEC_COUNTRY = {"L2": "IE", "X0": "GB", "P7": "NL", "V8": "CH", "D0": "BM", "N4": "LU", "Y9": "JE", "A0": "CA", "A1": "CA", "A6": "CA",
               "A8": "CA", "Z4": "CA", "U0": "SG", "E9": "KY", "R1": "PA", "N0": "LR", "N2": "LI", "1T": "MH", "Y7": "GG", "I0": "FR", "2M": "DE"}
US_STATES = set("AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA PR RI "
                "SC SD TN TX UT VT VA VI WA WV WI WY X1".split())


def load():
    try:
        with open(FILE, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def sec_seat(code):
    """Code EDGAR du lieu d'immatriculation -> pays ISO ; None s'il est inconnu."""
    return "US" if code in US_STATES else SEC_COUNTRY.get(code)


def gleif_one(isin, get=requests.get):
    for k in range(4):
        try:
            r = get(GLEIF, params={"filter[isin]": isin}, headers=UA, timeout=60)
            if r.status_code == 429:
                time.sleep(20 * (k + 1))
                continue
            r.raise_for_status()
            d = r.json().get("data") or []
            if len(d) != 1:
                return None
            e = d[0]["attributes"]["entity"]
            return {"c": e["legalAddress"]["country"], "hq": e["headquartersAddress"]["country"], "n": e["legalName"]["name"],
                    "lei": d[0]["id"], "src": "gleif", "d": date.today().isoformat()}
        except (requests.RequestException, KeyError, ValueError):
            time.sleep(3 * (k + 1))
    return None


def legal_key(name):
    """Nom légal comparable : casse, ponctuation et forme juridique écrite en toutes lettres."""
    s = " " + " ".join(re.sub(r"[^\w]+", " ", str(name or "").lower()).split()) + " "
    for a, b in ((" public limited company ", " plc "), (" corporation ", " corp "), (" incorporated ", " inc "), (" the ", " ")):
        s = s.replace(a, b)
    return s.strip()


def gleif_name(name, get=requests.get):
    """Siège d'après le nom légal exact ; None si aucune ou plusieurs sociétés actives correspondent."""
    try:
        r = get(GLEIF, params={"filter[entity.legalName]": name, "page[size]": 50}, headers=UA, timeout=60)
        r.raise_for_status()
        hit = [x for x in r.json().get("data") or [] if x["attributes"]["entity"].get("status") == "ACTIVE"
               and x["attributes"]["entity"].get("category") == "GENERAL" and legal_key(x["attributes"]["entity"]["legalName"]["name"]) == legal_key(name)]
    except (requests.RequestException, KeyError, ValueError):
        return None
    if len(hit) != 1:
        return None
    e = hit[0]["attributes"]["entity"]
    return {"c": e["legalAddress"]["country"], "hq": e["headquartersAddress"]["country"], "n": e["legalName"]["name"],
            "lei": hit[0]["id"], "src": "gleif-nom", "d": date.today().isoformat()}


def sec_one(cik):
    r = S.get(f"https://data.sec.gov/submissions/CIK{cik}.json")
    if not r:
        return None
    j = r.json()
    code = j.get("stateOfIncorporation") or ""
    biz = ((j.get("addresses") or {}).get("business") or {}).get("stateOrCountry") or ""
    return {"c": sec_seat(code), "hq": sec_seat(biz), "n": j.get("name"), "cik": int(cik), "code": code, "src": "sec",
            "d": date.today().isoformat()}


def collect(companies, everything=False):
    import events as EV
    out = {} if everything else load()
    todo = [c for c in companies if c["id"] not in out]
    eu = [c for c in todo if c.get("isin")]
    us = [c for c in todo if not c.get("isin") and c.get("index") == "SP500"]
    if eu:
        S.log(f"Sièges légaux (GLEIF) : {len(eu)} sociétés…")
    for i, c in enumerate(eu):  # 60 requêtes par minute au plus
        r = gleif_one(c["isin"])
        if r:
            out[c["id"]] = dict(r, isin=c["isin"])
        time.sleep(1.05)
        if i % 50 == 49:
            save(out)
    if us:
        S.log(f"Sièges légaux (SEC) : {len(us)} sociétés…")
        r = S.get("https://www.sec.gov/files/company_tickers.json")
        ciks = {v["ticker"].upper(): str(v["cik_str"]).zfill(10) for v in r.json().values()} if r else {}

        def one(c):
            k = EV.ciks_of(ciks, c["id"])
            return c["id"], sec_one(k) if k else None
        with ThreadPoolExecutor(4) as ex:
            out.update({i: r for i, r in ex.map(one, us) if r})
    for c in todo:
        if c.get("index") == "FR1B":
            out[c["id"]] = {"c": "FR", "hq": "FR", "n": c["name"], "src": "dgfip", "d": date.today().isoformat()}
        elif not (out.get(c["id"]) or {}).get("c") and c.get("name"):
            r = gleif_name(c["name"])
            time.sleep(1.05)
            if r:
                out[c["id"]] = dict(r, **({"isin": c["isin"]} if c.get("isin") else {}))
    save(out)
    return out


def save(out):
    with open(FILE, "w", encoding="utf-8") as f:
        f.write("{\n" + ",\n".join(f"{json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}" for k, v in sorted(out.items())) + "\n}\n")


if __name__ == "__main__":
    comps = json.load(open(os.path.join(ROOT, "data", "screener.json")))["companies"]
    o = collect(comps, "--all" in sys.argv)
    miss = [c["id"] for c in comps if not (o.get(c["id"]) or {}).get("c")]
    S.log(f"  {len(o)} sièges connus, {len(miss)} inconnus {miss[:20]}")
