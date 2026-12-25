"""Lot 4.3 : univers « France : plus de 1 Md€ ».

Source : liste officielle des sociétés dont le siège social est en France et dont la capitalisation dépasse un milliard
d'euros (BOFiP, BOI-ANNX-000467, mise à jour chaque année en décembre, Licence ouverte Etalab 2.0).
La liste ne donne que des noms : france_fr1b.json les relie aux symboles de cotation, vérifiés à la main.
"""
import html
import json
import os
import re
import unicodedata

import requests
import sources as SRC

ROOT = os.path.dirname(os.path.abspath(__file__))
FILE = os.path.join(ROOT, "france_fr1b.json")
URL = "https://bofip.impots.gouv.fr/bofip/9789-PGP.html"
KEY = "FR1B"


def norm(s):
    s = unicodedata.normalize("NFKD", str(s).replace("’", "'")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def parse(page):
    """Noms de la liste publiée ; [] si la page n'a plus la structure attendue."""
    m = re.search(r"dépasse un milliard d.euros mentionnées.*?les suivantes\s*:?(.*)", html.unescape(page), re.S)
    if not m:
        return []
    out = []
    for x in re.split(r"<[^>]+>", re.sub(r"(?s)<(script|style).*?</\1>", "", m.group(1))):
        x = re.sub(r"\s+", " ", x).strip()
        if x:
            if out and (len(x) > 70 or norm(x) in ("haut de page", "document precedent", "document suivant", "imprimer", "pied de page")
                        or x.startswith(("Commentaire", "République", "Le site", "Permalien", "Télécharger"))):
                break
            out.append(x)
    return out


def members(get=requests.get, log=print):
    """{symbole: nom officiel}. Liste en ligne si elle est lisible, sinon la dernière version enregistrée ; un nom nouveau est signalé."""
    with open(FILE, encoding="utf-8") as f:
        ref = json.load(f)["societes"]
    by = {norm(k): (k, v) for k, v in ref.items()}
    names = []
    try:
        r = get(URL, headers={"User-Agent": "screener-bourse research script admin@example.org"}, timeout=40)
        r.raise_for_status()
        names = parse(r.text)
    except requests.RequestException as e:
        log("  liste BOFiP injoignable :", type(e).__name__)
    known = [n for n in names if norm(n) in by]
    SRC.mark("france", len(known))
    if len(known) < 80:  # page changée ou injoignable
        if names:
            log(f"  ALERTE liste BOFiP : {len(known)} noms reconnus sur {len(names)}, version enregistrée conservée")
        known = list(ref)
    else:
        new = [n for n in names if norm(n) not in by]
        if new:
            log(f"  ALERTE liste BOFiP : noms à relier à un symbole dans france_fr1b.json : {new[:15]}")
    out = {}
    for n in known:
        k, sym = by[norm(n)]
        if sym:
            out[sym] = k
        else:
            log(f"  {k} : pas de cotation exploitable, société laissée de côté")
    return out


def merge(universe, fr):
    """Une seule fiche par société : les membres déjà présents gagnent une appartenance, les autres sont ajoutés."""
    ids = {u["id"]: u for u in universe}
    for u in universe:
        u["ix"] = [u["index"]] + ([KEY] if u["id"] in fr else [])
    for sym, name in fr.items():
        if sym not in ids:
            universe.append({"id": sym, "ticker": sym.split(".")[0], "index": KEY, "ix": [KEY], "name": name, "sector": None,
                             "industry": None, "hq": None, "country": "France"})
    return universe
