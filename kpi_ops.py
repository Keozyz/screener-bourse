"""Indicateurs d'activité trimestriels (utilisateurs, abonnés, livraisons, commandes…) des sociétés du S&P 500.

Source : les communiqués de résultats trimestriels (formulaire 8-K, rubrique 2.02, pièce 99) déposés à la SEC.
Ces indicateurs ne sont pas dans les données XBRL : on lit les tableaux du communiqué et on garde les lignes
dont le libellé ressemble à un indicateur opérationnel (« DAUq », « Paid memberships », « Deliveries »…).
Chaque communiqué donne le trimestre publié et souvent le même trimestre un an plus tôt : 8 communiqués
couvrent donc environ 3 ans. Les communiqués déjà lus sont gardés en cache (ils ne changent plus).

Écrit data/kpi_ops.json : {updated, items: {ticker: {"series": [{label, unit, money, pct, data: {date: val}}]}}}
"""
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

import esef as E
import segments as S

CACHE = "data/cache/kpi"
OUT = "data/kpi_ops.json"
N_RELEASES = 8

KPI = re.compile(
    r"\b(users?|DAU\w*|MAU\w*|DAP|MAP|WAU\w*|uniques?|subscri\w+|members(hips)?|paid (net )?(adds|memberships)|"
    r"customers?|accounts|households|clients|deliver(ies|ed)|units? (sold|shipped|delivered)|shipments|vehicles|"
    r"stores|restaurants|locations|units|rooms|RevPAR|ADR|occupancy|room nights|nights|bookings|"
    r"GMV|gross merchandise|TPV|payment volume|ARPU|ARPA|ARPAC|ARR|net (revenue|dollar) retention|NRR|"
    r"backlog|book-to-bill|orders?|trips|rides|passengers|load factor|ASMs?|RASM|CASM|available seat|revenue passenger|"
    r"boe|barrels|bbls?|Mcf|Bcf|MMcf|production|same[- ]store|comparable (store )?sales|comp(arable)? sales|traffic|transactions|"
    r"average (ticket|check)|engagement|downloads|AUM|assets under management|client assets|net new assets|"
    r"net interest margin|efficiency ratio|combined ratio|loss ratio|policies|policies in force|"
    r"headcount|employees|installed base|procedures|tons|volumes?|shipments|capacity|utilization|"
    r"members?hip|cardholders|cards|active|streams|hours|premium|attach rate|net adds|churn)\b", re.I)
NOT_KPI = re.compile(
    r"^(total )?(net )?(revenues?|sales)\b(?!.*per)|income|expenses?|EBITDA|earnings|EPS|cash|assets$|liabilit|equity|"
    r"tax|interest (expense|income)|depreciation|amortization|stock-based|share-based|gross (profit|margin)|"
    r"operating (margin|profit)|free cash|capital expenditures|dividend|diluted|basic|weighted|shares|debt|"
    r"provision for|net loss|adjusted|non-gaap|gaap|reconciliation|cost of|accounts (payable|receivable)|"
    r"foreign currency|unrealized|receivables?|payables?|deferred|accrued|prepaid|inventor|goodwill|intangible|"
    r"costs?\b|fees\b|(?<!interest )margin|"
    r"property|lease|borrowings|notes|investments? in|purchases? of|proceeds|repayments?|change in|increase|decrease", re.I)
PERIOD = re.compile(r"months|ended|quarter|weeks|\b20\d\d\b|\bQ[1-4]\b|fiscal|year", re.I)
BAD = re.compile(r"^(add|less|plus|minus)\b|dilutive|subscription( and support| revenue)?$|subscription revenue|"
                 r"^subscription\b(?!.*(subscribers|members))|revenue$", re.I)
COUNT = re.compile(r"users?|DAU|MAU|WAU|DAP|MAP|uniques?|members|subscri|customers|accounts|households|deliveries|passengers|"
                   r"trips|nights|vehicles|units|headcount|employees|cardholders|policies|orders", re.I)
YEARS = re.compile(r"\b(20\d\d)\b|'(\d\d)\b|\bQ[1-4][ ']?(\d\d)\b|\bF?Y?(\d\d)\b(?=\s*$)")


def num_cells(row):
    """Valeurs numériques d'une ligne, hors colonnes de variation en %."""
    vals, money = [], False
    cells = [c.strip() for c in row]
    for i, c in enumerate(cells[1:], 1):
        if not c:
            continue
        if c in ("$", "€"):
            money = True
            continue
        if "%" in c and c.strip("%() ") == "":
            continue
        nxt = next((x for x in cells[i + 1:] if x), "")
        is_pct = "%" in c or nxt.startswith("%")
        v = E.num(c.replace("%", "")) if re.search(r"\d", c) else None
        if v is None:
            continue
        if "$" in c:
            money = True
        vals.append((v, is_pct, i))
    return vals, money


def header_order(rows):
    """True si les colonnes vont du plus ancien au plus récent (tableaux sur 5 trimestres)."""
    for r in rows[:4]:
        ys = []
        for c in r[1:]:
            m = re.search(r"\b20(\d\d)\b|'(\d\d)\b|Q[1-4]\s*'?(\d\d)\b", c)
            if m:
                ys.append(int(next(g for g in m.groups() if g)))
        if len(ys) >= 2:
            return ys[0] < ys[-1]
    return False


def scale_of(text):
    t = text.lower()
    if "in billions" in t:
        return "Md"
    if "in millions" in t:
        return "M"
    if "in thousands" in t:
        return "k"
    return ""


def parse_release(html):
    """[(libellé, valeur actuelle, valeur un an avant ou None, unité, monétaire, %)]"""
    out = []
    tables = []
    for m in re.finditer(r"<table.*?</table>", html, re.S | re.I):
        ctx = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html[max(0, m.start() - 2500):m.start()]))[-300:]
        tables += [(g, ctx) for g in E.grids(m.group(0))]
    for rows, ctx in tables:
        text = " ".join(" ".join(r) for r in rows[:4])
        scale = scale_of(text) or scale_of(ctx)
        asc = header_order(rows)
        three = "three months" in (text + ctx).lower() or "quarter" in (text + ctx).lower() or asc
        if not three:
            continue
        prefix, prev_money = "", False
        for r in rows:
            lab = E.clean_label(r[0] if r and r[0].strip() else "")
            lab = re.sub(r"(?<=[a-z])\d$", "", lab).strip()
            vals, money = num_cells(r)
            if vals:
                # « $ » souvent écrit sur la première ligne seulement d'un bloc de montants
                inherit = prev_money and not money and not COUNT.search(lab)
                prev_money = money or inherit
                money = money or inherit
            if not lab:
                continue
            if not vals:
                if not PERIOD.search(lab):
                    prefix = lab if len(lab) < 60 else ""
                continue
            if all(float(v).is_integer() and 1990 <= v <= 2100 for v, _, _ in vals):
                continue  # ligne d'en-tête (années)
            full = f"{prefix} · {lab}" if (prefix and not KPI.search(lab)) else lab
            if not KPI.search(full) or NOT_KPI.search(lab) and not re.search(r"\bper\b|ARPU|ARPA", lab, re.I):
                continue
            if money and not re.search(r"\bper\b|ARPU|ARPA|ARR|average|price|ADR|RevPAR|bookings|GMV|merchandise|volume|TPV|"
                                       r"backlog|assets|deposits|loans|ticket|check|orders", full, re.I):
                continue  # ligne de chiffre d'affaires en dollars, pas un indicateur d'activité
            vs = [v for v, p, _ in vals if not p]
            is_pct = not vs
            if is_pct:
                vs = [v for v, p, _ in vals]
            if not vs:
                continue
            if asc:
                cur, prev = vs[-1], (vs[-5] if len(vs) >= 5 else None)
            else:
                cur, prev = vs[0], (vs[1] if len(vs) >= 2 else None)
            row_scale = "" if (money and re.search(r"\bper\b|ARPU|ARPA|average", full, re.I)) or is_pct else scale
            out.append((full[:80], cur, prev, row_scale, money, is_pct))
    out += sentences(html)
    # un libellé = une valeur (premier tableau rencontré)
    seen, res = set(), []
    for x in out:
        if x[0].lower() not in seen:
            seen.add(x[0].lower())
            res.append(x)
    return res


SENT = re.compile(r"(?P<pre>[^.;]{0,140}?)\b(?:was|were|totaled|reached|grew to|increased to|ended the quarter at)\s+"
                  r"(?:approximately\s+|about\s+|nearly\s+|over\s+)?(?P<cur>\$)?(?P<num>\d[\d,]*(?:\.\d+)?)\s*(?P<unit>million|billion|thousand)?(?!\s*%|\d)")


def sentences(html):
    """Indicateurs écrits en toutes lettres : « DAP was 3.64 billion on average for September 2026 »."""
    import html as H
    t = H.unescape(re.sub(r"<[^>]+>", " ", html))
    t = re.sub(r"\s+", " ", t)
    out = []
    for seg in re.split(r"[•\u2022]|(?<=[a-z0-9)]\.)\s+(?=[A-Z])", t):
        seg = seg.strip()
        m = SENT.search(seg[:400])
        if not m:
            continue
        head = re.split(r"\s[–—-]\s", seg[:90])
        lab = head[0] if len(head) > 1 and len(head[0]) <= 70 else " ".join(m.group("pre").split()[-7:])
        lab = E.clean_label(lab.strip(" ,:"))
        if not lab or not KPI.search(lab) or NOT_KPI.search(lab) or re.search(r"\b(19|20)\d\d\b", lab):
            continue
        v = E.num(m.group("num"))
        if v is None or (float(v).is_integer() and 1990 <= v <= 2100):
            continue
        unit = {"million": "M", "billion": "Md", "thousand": "k"}.get((m.group("unit") or "").lower(), "")
        out.append((lab[:80], v, None, unit, bool(m.group("cur")), False))
    return out


def releases(cik):
    r = S.get(f"https://data.sec.gov/submissions/CIK{cik}.json")
    if not r:
        return []
    rec = r.json()["filings"]["recent"]
    rows = list(zip(rec["form"], rec["filingDate"], rec["accessionNumber"], rec["primaryDocument"], rec.get("items", [""] * len(rec["form"])), rec["reportDate"]))
    periodic = sorted((f, rd) for fm, f, a, p, it, rd in rows if fm in ("10-Q", "10-K") and rd)
    out = []
    for fm, f, acc, prim, items, _ in rows:
        if fm != "8-K" or "2.02" not in (items or ""):
            continue
        # trimestre publié : le 10-Q / 10-K déposé dans les 60 jours qui suivent (ou le même jour)
        per = next((rd for ff, rd in periodic if 0 <= (date.fromisoformat(ff) - date.fromisoformat(f)).days <= 60), None)
        if not per:
            later = [rd for ff, rd in periodic if ff <= f]
            per = later[-1] if later and (date.fromisoformat(f) - date.fromisoformat(later[-1])).days < 75 else None
        if per:
            out.append((f, acc, prim, per))
        if len(out) >= N_RELEASES:
            break
    return out


def release(cik, acc, prim):
    d = os.path.join(CACHE, cik)
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, acc + ".json")
    if os.path.exists(path):
        return json.load(open(path))
    base = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{acc.replace('-', '')}/"
    r = S.get(base + "index.json")
    if not r:
        return None
    items = [x for x in r.json()["directory"]["item"] if x["name"].lower().endswith((".htm", ".html"))
             and x["name"] != prim and not re.match(r"R\d+\.htm", x["name"]) and "index" not in x["name"]]
    items.sort(key=lambda x: (not re.search(r"99|press|earn|release|result", x["name"], re.I), -int(x.get("size") or 0)))
    rows = []
    for it in items[:3]:
        rd = S.get(base + it["name"])
        if rd:
            try:
                rows += parse_release(rd.text)
            except Exception as e:
                S.log(cik, acc, "illisible", e)
    json.dump(rows, open(path, "w"))
    return rows


def put(data, d, v, real):
    """Une valeur par trimestre : une date publiée remplace une date reconstituée (à 20 jours près)."""
    for k in list(data):
        if abs((date.fromisoformat(k) - date.fromisoformat(d)).days) < 20:
            if real and k != d and data[k][1] is False:
                del data[k]
                break
            return
    data[d] = (v, real)


def company(cik):
    rel = releases(cik)
    series = {}
    for f, acc, prim, per in rel:
        rows = release(cik, acc, prim) or []
        for lab, cur, prev, unit, money, is_pct in rows:
            if BAD.search(lab) or NOT_KPI.search(lab.split(" · ")[-1]) and not re.search(r"\bper\b|ARPU|ARPA", lab, re.I):
                continue
            m = {"M": 1e6, "Md": 1e9, "k": 1e3}.get(unit, 1)  # montants absolus : les échelles varient d'un communiqué à l'autre
            cur, prev, unit = cur * m, (prev * m if prev is not None else None), ""
            k = lab.lower()
            s = series.setdefault(k, {"label": lab, "unit": unit, "money": money, "pct": is_pct, "data": {}, "n": 0})
            s["n"] += 1
            put(s["data"], per, cur, True)
            if prev is not None:
                pd = date.fromisoformat(per)
                try:
                    py = pd.replace(year=pd.year - 1).isoformat()
                except ValueError:
                    py = (pd - timedelta(days=365)).isoformat()
                put(s["data"], py, prev, False)
    keep = [s for s in series.values() if s["n"] >= max(2, len(rel) // 2) and len(s["data"]) >= 3
            and len({round(v, 6) for v, _ in s["data"].values()}) > 1]
    keep.sort(key=lambda s: (-s["n"], -len(s["data"])))
    for s in keep:
        s["data"] = {k: v for k, (v, _) in sorted(s["data"].items())[-12:]}
        del s["n"]
    return keep[:14]


def main(only=None):
    os.makedirs(CACHE, exist_ok=True)
    r = S.get("https://www.sec.gov/files/company_tickers.json")
    cikmap = {v["ticker"].upper(): str(v["cik_str"]).zfill(10) for v in r.json().values()}
    comps = [c["id"] for c in json.load(open("data/screener.json"))["companies"] if c.get("index") == "SP500"]
    if only:
        comps = [c for c in comps if c in only]
    S.log(f"Indicateurs d'activité (communiqués de résultats) : {len(comps)} sociétés…")
    res = {}
    prev = (json.load(open(OUT)).get("items", {}) if os.path.exists(OUT) else {})
    t0 = time.time()

    def one(t):
        if time.time() - t0 > BUDGET * 60:  # temps écoulé : dernier résultat connu, repris au passage suivant
            return t, (prev.get(t) or {}).get("series")
        cik = cikmap.get(t.upper()) or cikmap.get(t.upper().replace("-", ".")) or cikmap.get(t.upper().replace(".", "-"))
        if not cik:
            return t, None
        try:
            return t, company(cik)
        except Exception as e:
            S.log(t, "erreur", e)
            return t, None

    with ThreadPoolExecutor(6) as ex:
        for i, (t, d) in enumerate(ex.map(one, comps), 1):
            if d:
                res[t] = {"series": d}
            if i % 100 == 0:
                S.log(f"  {i}/{len(comps)}")
    json.dump({"updated": time.time(), "items": res}, open(OUT, "w"), separators=(",", ":"))
    S.log(f"  {len(res)} sociétés avec des indicateurs d'activité")


BUDGET = 10 ** 6  # minutes ; --budget N pour la collecte sur GitHub

if __name__ == "__main__":
    args = sys.argv[1:]
    if "--budget" in args:
        i = args.index("--budget")
        BUDGET = float(args[i + 1])
        args = args[:i] + args[i + 2:]
    main(set(args) or None)
