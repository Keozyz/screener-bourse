"""Chiffre d'affaires par division et par zone pour les sociétés européennes (STOXX 600).

Les sociétés cotées dans l'Union européenne déposent leur rapport annuel au format ESEF.
La note « information sectorielle » n'y est disponible que sous forme de bloc de texte (HTML).
Ce module récupère ces blocs (via filings.xbrl.org, ISIN -> LEI via GLEIF), repère les tableaux
dont une ligne ou une colonne se somme exactement au chiffre d'affaires consolidé publié, et en
tire la ventilation (divisions, zones, produits). Méthode heuristique : seuls les tableaux dont
la somme retombe sur le total publié (à 1,5 % près) sont retenus.

Cache : data/cache/esef/ (un fichier par société, recalculé quand un nouveau rapport paraît).
Usage : python esef.py [ISIN…]   -> écrit data/segments_eu.json
"""
import gzip
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import requests
import sources as SRC
from lxml import html as LH

CACHE = "data/cache/esef"
OUT = "data/segments_eu.json"
try:
    with open("sieges.json", encoding="utf-8") as _f:
        SEATS = json.load(_f)
except (OSError, ValueError):
    SEATS = {}
S = requests.Session()
NET = [0, 0]  # requêtes réussies, requêtes en échec
S.headers.update({"User-Agent": "screener-bourse research script"})

BLOCKS = {  # concept -> type de ventilation par défaut
    "DisclosureOfEntitysReportableSegmentsExplanatory": "segments",
    "DisclosureOfOperatingSegmentsExplanatory": "segments",
    "DisclosureOfSegmentInformationExplanatory": "segments",
    "DisclosureOfDisaggregationOfRevenueFromContractsWithCustomersExplanatory": "products",
    "DisclosureOfRevenueExplanatory": "products",
    "DisclosureOfRevenueFromContractsWithCustomersExplanatory": "products",
    "DisclosureOfGeographicalAreasExplanatory": "geo",
}
REV_CONCEPTS = ("Revenue", "RevenueFromContractsWithCustomers", "RevenueFromSaleOfGoods")
GEO_WORDS = re.compile(
    r"\b(europe|france|germany|allemagne|deutschland|italy|italie|italia|spain|espagne|españa|united kingdom|royaume|uk\b|"
    r"america|amérique|amerika|asia|asie|asien|china|chine|japan|japon|africa|afrique|afrika|middle east|moyen|"
    r"pacific|pacifique|oceania|océanie|latin|nordic|nordics|scandinavia|sweden|suède|norway|norvège|denmark|danemark|"
    r"finland|finlande|switzerland|suisse|schweiz|netherlands|pays-bas|belgium|belgique|austria|autriche|poland|pologne|"
    r"brazil|brésil|india|inde|canada|mexico|mexique|usa|u\.s\.|united states|états-unis|etats-unis|international|"
    r"emea|apac|americas|amériques|domestic|rest of (the )?world|reste du monde|other countries|autres pays|"
    r"north|south|east|west|nord|sud|est\b|ouest|region|région|zone|countries|pays|inland|ausland|übrige)", re.I)
SKIP_ROW = re.compile(r"^(total|totaux|gesamt|summe|sum|group|groupe|konzern|consolid|eliminat|élimin|"
                      r"intersegment|inter-segment|holding|reconcil|réconcil|unallocated|non affect|corporate|"
                      r"siège|other and elimination|autres et élimin|überleitung|konsolidierung)", re.I)
NOISE = re.compile(r"^((in|en|eur|million|millions|meur|mio|year|exercice|note)\b|€|m€|\()", re.I)


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def get(url, **kw):
    for attempt in range(4):
        try:
            r = S.get(url, timeout=90, **kw)
            if r.status_code == 200:
                NET[0] += 1
                return r
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep(3 + 4 * attempt)
                continue
            return None
        except requests.RequestException:
            time.sleep(3)
    NET[1] += 1
    return None


def num(t):
    """Nombre au format anglais ou européen : « 84 046 », « (1,234) », « 1.234,5 », « -12 »."""
    t = t.replace("\xa0", " ").replace(" ", " ").strip()
    t = re.sub(r"[€$£%]|\b(EUR|USD|GBP|CHF|SEK|DKK|NOK|m|bn)\b", "", t).strip()
    if not t or not re.search(r"\d", t):
        return None
    neg = t.startswith("(") and t.endswith(")") or t.startswith("-") or t.startswith("–") or t.startswith("−")
    t = t.strip("()-–− ")
    if re.search(r"[A-Za-z]", t):
        return None
    t = t.replace(" ", "").replace("'", "")
    if re.fullmatch(r"\d{1,3}(,\d{3})+(\.\d+)?", t):
        t = t.replace(",", "")
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d+)?", t):
        t = t.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"\d+,\d+", t):
        t = t.replace(",", ".")
    try:
        v = float(t)
    except ValueError:
        return None
    return -v if neg else v


def grids(block_html):
    """Tableaux HTML -> listes de lignes de cellules texte (colspan déplié)."""
    try:
        doc = LH.fromstring(block_html)
    except Exception:
        return []
    out = []
    for tb in doc.iter("table"):
        rows = []
        for tr in tb.iter("tr"):
            row = []
            for td in tr:
                if td.tag not in ("td", "th"):
                    continue
                txt = " ".join(td.text_content().split())
                try:
                    span = min(int(td.get("colspan", "1")), 12)
                except ValueError:
                    span = 1
                row.append(txt)
                row.extend([""] * (span - 1))
            if any(c.strip() for c in row):
                rows.append(row)
        if len(rows) >= 3:
            out.append(rows)
    return out


# en-têtes de colonnes repris comme libellés (TE.PA : « December 31, 2024 », « Change », « % change »)
MONTHS = (r"(january|february|march|april|may|june|july|august|september|october|november|december|"
          r"janvier|février|fevrier|mars|avril|mai|juin|juillet|août|aout|septembre|octobre|novembre|décembre|decembre)")
DATE_PREFIX = re.compile(r"^(" + MONTHS + r"\s+\d{1,2},?\s+(19|20)\d{2}|\d{1,2}\s+" + MONTHS + r"\s+(19|20)\d{2}|"
                         r"(fy|ex\.?|exercice)?\s*(19|20)\d{2})\b[\s:,-]*", re.I)
HEADER_LABEL = re.compile(r"^(%|var\.?|variation|change|chg|évolution|evolution|delta|δ|growth|croissance|"
                          r"organic|organique|reported|publié|as reported|l-f-l|like-for-like)\b|%\s*(change|var)", re.I)


def clean_label(t):
    t = re.sub(r"\(\d\)|\*+|\(\w\)$", "", t).strip(" :")
    t = DATE_PREFIX.sub("", t).strip(" :,-")
    return t[:60]


def bad_label(t):
    """Libellé qui n'est pas une activité ou une zone : vide, en-tête de date ou de variation."""
    t = (t or "").strip()
    return not t or bool(HEADER_LABEL.search(t)) or bool(re.fullmatch(r"[\d\s.,%()/-]+", t))


def sanitize_item(it):
    """Nettoie une ventilation déjà enregistrée (segments_eu.json) : préfixes de date retirés ;
    une ventilation dont un libellé est un en-tête (date, « Change »…) est retirée (n.d.)."""
    if not isinstance(it, dict):
        return it
    out = dict(it)
    for per in ("A", "Q"):  # structure enregistrée : {"A": {"geo":…, "products":…, "segments":…}, …}
        if isinstance(out.get(per), dict):
            out[per] = sanitize_item(out[per])
    for kind in ("geo", "products", "segments"):
        b = out.get(kind)
        if not isinstance(b, dict):
            continue
        names = [[clean_label(a), clean_label(z)] for a, z in (b.get("names") or [])]
        if not names or any(bad_label(a) for a, _ in names) or len({a for a, _ in names}) != len(names):
            out.pop(kind)
        else:
            out[kind] = dict(b, names=names)
    return out


SUB = re.compile(r"^(dont|of which|davon|incl|including|y compris|hvoraf|varav|hiervan|di cui|de los cuales)\b", re.I)


def find_breakdowns(rows, totals):
    """Cherche une ligne ou une colonne dont les montants se somment au CA publié.

    totals : {année: CA consolidé}. Renvoie [(orientation, {libellé: valeur}, année, échelle, position)].
    Les lignes/colonnes « dont … » (sous-détails) sont ignorées ; une case « Total » éventuelle aussi.
    """
    found = []
    R = len(rows)
    width = max(len(r) for r in rows)
    grid = [r + [""] * (width - len(r)) for r in rows]
    vals = [[num(c) for c in r] for r in grid]

    def header(i, k):
        parts = []
        for h in range(i - 1, -1, -1):
            t = grid[h][k].strip()
            if not t:
                continue
            if num(t) is not None or re.fullmatch(r"(19|20)\d{2}", t):
                if parts:
                    break
                continue
            parts.append(t)
            if len(parts) >= 3:
                break
        return clean_label(" ".join(reversed(parts)))

    def match(total_items):
        s = sum(v for _, v in total_items)
        for yr, tot in totals.items():
            for scale in (1e6, 1e3, 1e9, 1):
                if abs(s * scale - tot) <= 0.012 * tot:
                    return yr, scale
        return None

    # (a) lignes : chaque ligne avec un libellé en 1re colonne et des montants sous des en-têtes
    for i in range(R):
        cells = []
        for k in range(1, width):
            x = vals[i][k]
            if x is None:
                continue
            h = header(i, k)
            if not h or SUB.search(h) or NOISE.search(h):
                continue
            cells.append((h, x))
        if len(cells) < 2 or len({h for h, _ in cells}) < len(cells):
            continue
        for cand in (cells, cells[:-1]):
            if len(cand) >= 2:
                m = match(cand)
                if m:
                    found.append(("row", {h: x * m[1] for h, x in cand}, m[0], m[1], (i, None)))
                    break
    def closes(k, j, items):
        """Le bloc doit être suivi d'une ligne de total (libellé « Total… » ou montant = somme)."""
        s = sum(x for _, x in items)
        for k2 in range(k + 1, min(k + 4, R)):
            x = vals[k2][j]
            lab = grid[k2][0].strip()
            if x is None:
                continue
            return abs(x - s) <= 0.012 * abs(s) or bool(re.match(r"(total|totaux|gesamt|summe|chiffre d.affaires|ventes|revenue|net sales|umsatz)", lab, re.I))
        return False

    # (b) colonnes : blocs contigus de lignes (libellé en 1re colonne)
    for j in range(1, width):
        rowsj = [(k, clean_label(grid[k][0]), vals[k][j]) for k in range(R)]
        for s0 in range(R):
            if rowsj[s0][2] is None or not rowsj[s0][1] or num(rowsj[s0][1]) is not None:
                continue
            items = []
            for k in range(s0, R):
                lab, x = rowsj[k][1], rowsj[k][2]
                if x is None:
                    if lab and items:
                        break
                    continue
                if not lab or num(lab) is not None:
                    break
                if SUB.search(lab):
                    continue
                items.append((lab, x))
                if len(items) >= 2:
                    m = match(items)
                    if m and len({l for l, _ in items}) == len(items) and closes(k, j, items):
                        found.append(("col", {l: x * m[1] for l, x in items}, m[0], m[1], (s0, j)))
                        break
    return found


def classify(labels, default):
    geo = sum(1 for l in labels if GEO_WORDS.search(l))
    if geo >= max(2, 0.5 * len(labels)):
        return "geo"
    return default


def extract(facts):
    return analyse(*raw_inputs(facts))


def raw_inputs(facts):
    """Ne garde du rapport que le CA consolidé et les blocs de texte utiles (mis en cache, compressés)."""
    totals, cur = {}, None
    blocks = []
    for f in facts.values():
        dm = f.get("dimensions", {})
        concept = dm.get("concept", "").split(":")[-1]
        if concept in REV_CONCEPTS and len(dm) <= 5 and not any(k for k in dm if k not in ("concept", "entity", "period", "unit", "language")):
            per = dm.get("period", "")
            if "/" in per:
                a, b = per.split("/")
                d0, d1 = date.fromisoformat(a[:10]), date.fromisoformat(b[:10])
                if 350 <= (d1 - d0).days <= 380:
                    try:
                        v = float(f["value"])
                    except (TypeError, ValueError):
                        continue
                    key = d1.isoformat()
                    if v > totals.get(key, 0):
                        totals[key] = v
                        cur = dm.get("unit", "").split(":")[-1]
        elif concept in BLOCKS and isinstance(f.get("value"), str):
            blocks.append((BLOCKS[concept], f["value"]))
    return totals, cur, blocks


def analyse(totals, cur, blocks):
    if not totals:
        return None
    # « année » = date de clôture moins un jour (un exercice clos le 1er janv. 2025 est l'exercice 2024)
    norm = {}
    for k, v in totals.items():
        d = date.fromisoformat(k)
        if d.month == 1 and d.day <= 7:
            d = date(d.year - 1, 12, 31)
        norm[d.isoformat()] = v
    totals = dict(sorted(norm.items())[-2:])
    best = {}
    tables, seen = [], {}
    for default, html in blocks:
        for rows in grids(html):
            key = json.dumps(rows[:6])
            if key in seen:
                if default == "segments":  # même tableau repris dans la note sectorielle
                    tables[seen[key]] = ("segments", rows)
                continue
            seen[key] = len(tables)
            tables.append((default, rows))
    for default, rows in tables:
        if True:
            for orient, items, yr, scale, pos in find_breakdowns(rows, totals):
                items = {k: v for k, v in items.items() if not SKIP_ROW.search(k) and not NOISE.search(k)}
                if any(bad_label(k) for k in items):
                    continue  # une ligne d'en-tête (date, variation) : ce n'est pas une ventilation
                pos_items = {k: v for k, v in items.items() if v > 0}
                if len(pos_items) < 2 or len(pos_items) > 14:
                    continue
                if max(pos_items.values()) > 0.92 * sum(pos_items.values()):
                    continue  # une ligne écrase tout : pas une vraie ventilation
                kind = classify(list(pos_items), default)
                # préfère l'exercice le plus récent puis la ventilation la plus détaillée
                score = (yr, len(pos_items))
                prev = best.get(kind)
                if not prev or score > prev["_score"]:
                    best[kind] = {"_score": score, "yr": yr, "items": pos_items, "rows": rows, "orient": orient,
                                  "pos": pos, "scale": scale}
    if not best:
        return None
    if "products" in best and "segments" in best and set(best["products"]["items"]) == set(best["segments"]["items"]):
        best.pop("products")
    out = {"total": totals, "cur": cur}
    for kind, b in best.items():
        names = sorted(b["items"], key=lambda k: -b["items"][k])
        data = {b["yr"]: [b["items"][n] for n in names]}
        # exercice précédent : même tableau, colonne/ligne voisine
        other = [y for y in totals if y != b["yr"]]
        if other:
            for _, rows in [(None, b["rows"])] + tables:
                hit = next((it for o, it, yr, sc, pos in find_breakdowns(rows, {other[0]: totals[other[0]]}) if set(names) <= set(it)), None)
                if hit:
                    data[other[0]] = [hit[n] for n in names]
                    break
        out[kind] = {"names": [[n, n] for n in names], "additive": True, "kind": "esef",
                     "data": dict(sorted(data.items()))}
    return out


def lei_for(isins):
    p = os.path.join(CACHE, "lei.json")
    lei = json.load(open(p)) if os.path.exists(p) else {}
    todo = [i for i in isins if i not in lei]

    def g(i):
        r = get(f"https://api.gleif.org/api/v1/lei-records?filter%5Bisin%5D={i}")
        if r is None:
            return i, "?"
        d = r.json().get("data", [])
        return i, d[0]["id"] if d else None

    with ThreadPoolExecutor(6) as ex:
        for i, l in ex.map(g, todo):
            if l != "?":
                lei[i] = l
    json.dump(lei, open(p, "w"))
    return lei


def key_of(c):
    """Identifiant d'une société européenne : ISIN, ou symbole si seul son LEI est connu (sieges.json)."""
    return c.get("isin") or (c["id"] if (SEATS.get(c["id"]) or {}).get("lei") else None)


def leis(comps):
    out = {c["id"]: SEATS[c["id"]]["lei"] for c in comps if not c.get("isin")}
    out.update(lei_for([c["isin"] for c in comps if c.get("isin")]))
    return out


def company(lei):
    path = os.path.join(CACHE, f"{lei}.json")
    old = json.load(open(path)) if os.path.exists(path) else {}
    rawp = os.path.join(CACHE, f"{lei}.raw.json.gz")
    if old and time.time() - old.get("_ts", 0) < 86400 * 6:
        if REANALYSE and os.path.exists(rawp):  # nouvelle version de l'analyse : pas de retéléchargement
            with gzip.open(rawp, "rt", encoding="utf-8") as fh:
                old["A"] = analyse(*json.load(fh)["raw"])
        return old
    r = get(f"https://filings.xbrl.org/api/entities/{lei}/filings?sort=-period_end&page%5Bsize%5D=4")
    if r is None:
        return old or None
    fl = [x["attributes"] for x in r.json().get("data", []) if x["attributes"].get("json_url")]
    if not fl:
        out = {"_ts": time.time(), "none": True}
        json.dump(out, open(path, "w"))
        return out
    fl.sort(key=lambda a: (a["period_end"], a.get("published") or ""), reverse=True)
    f0 = fl[0]
    if old.get("json_url") == f0["json_url"]:
        old["_ts"] = time.time()
        json.dump(old, open(path, "w"))
        return old
    rj = get("https://filings.xbrl.org" + f0["json_url"])
    out = {"_ts": time.time(), "json_url": f0["json_url"], "period_end": f0["period_end"]}
    if rj is not None:
        try:
            raw = raw_inputs(rj.json().get("facts", {}))
            with gzip.open(os.path.join(CACHE, f"{lei}.raw.json.gz"), "wt", encoding="utf-8") as fh:
                json.dump({"json_url": f0["json_url"], "raw": raw}, fh)
            out["A"] = analyse(*raw)
        except Exception as e:
            log(lei, "illisible", e)
    json.dump(out, open(path, "w"))
    return out


REANALYSE = True


def main(only=None):
    os.makedirs(CACHE, exist_ok=True)
    comps = [c for c in json.load(open("data/screener.json"))["companies"] if c.get("index") != "SP500" and key_of(c)]
    if only:
        comps = [c for c in comps if key_of(c) in only or c["id"] in only]
    fx = json.load(open("data/screener.json")).get("fx", {})
    lei = leis(comps)
    log(f"Ventilation du CA (rapports ESEF) : {len(comps)} sociétés…")
    res = {}

    t0 = time.time()

    def one(c):
        l = lei.get(key_of(c))
        if not l:
            return c["id"], None
        if time.time() - t0 > BUDGET * 60:  # temps écoulé : on garde le dernier résultat connu, sans réseau
            path = os.path.join(CACHE, f"{l}.json")
            return c["id"], (json.load(open(path)) if os.path.exists(path) else None)
        try:
            return c["id"], company(l)
        except Exception as e:
            log(c["id"], "erreur", e)
            return c["id"], None

    with ThreadPoolExecutor(10) as ex:
        for k, (cid, d) in enumerate(ex.map(one, comps), 1):
            if d and d.get("A"):
                A = dict(d["A"])
                cur = A.pop("cur", None) or "EUR"
                rate = fx.get(cur)  # devise -> USD (même convention que le reste des données)
                if cur != "USD" and not rate:
                    continue
                k_ = 1.0 if cur == "USD" else rate
                conv = lambda v: None if v is None else v * k_
                A["total"] = {d_: conv(v) for d_, v in A["total"].items()}
                for kind in ("segments", "geo", "products"):
                    if kind in A:
                        A[kind] = dict(A[kind], data={d_: [conv(v) for v in row] for d_, row in A[kind]["data"].items()})
                res[cid] = {"A": A, "A_date": max(A["total"]), "src": "esef", "cur": cur}
            if k % 100 == 0:
                log(f"  {k}/{len(comps)}")
    SRC.write_items("esef", OUT, res, NET)
    n = lambda k: sum(1 for v in res.values() if v["A"].get(k))
    log(f"  {len(res)} sociétés avec une ventilation · divisions {n('segments')} · zones {n('geo')} · produits {n('products')}")


BUDGET = 10 ** 6  # minutes ; --budget N pour la collecte sur GitHub (reprise au passage suivant)

if __name__ == "__main__":
    args = sys.argv[1:]
    if "--budget" in args:
        i = args.index("--budget")
        BUDGET = float(args[i + 1])
        args = args[:i] + args[i + 2:]
    main(set(args) or None)
