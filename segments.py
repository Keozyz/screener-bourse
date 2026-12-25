"""Chiffre d'affaires par produit, par division et par zone géographique (sociétés américaines).

Source : dépôts officiels à la SEC (EDGAR), données XBRL des derniers rapports annuel (10-K) et
trimestriel (10-Q). On lit les montants de chiffre d'affaires ventilés selon les axes
  - ProductOrServiceAxis          -> « produits »   (ex. Apple : iPhone, Mac, iPad, Services…)
  - StatementBusinessSegmentsAxis -> « divisions »  (ex. Alphabet : Google Services, Google Cloud…)
  - StatementGeographicalAxis     -> « zones »      (ex. États-Unis, Chine…)
ainsi que le résultat opérationnel par division quand il est publié.

Les sociétés européennes publient leurs comptes au format ESEF, où la note sectorielle n'est
disponible que sous forme de texte : elles ne sont pas couvertes ici.

Cache : data/cache/seg/<CIK>.json, recalculé seulement quand un nouveau rapport est déposé.
Usage : python segments.py   -> écrit data/segments.json
"""
import json
import os
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import requests
import sources as SRC
from lxml import etree

UA = {"User-Agent": "screener-bourse research script admin@example.org", "Accept-Encoding": "gzip, deflate"}
CACHE = "data/cache/seg"
OUT = "data/segments.json"
REV = {"Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax",
       "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueNet",
       "RevenuesNetOfInterestExpense", "SalesRevenueGoodsNet", "SalesRevenueServicesNet",
       "RevenueFromContractWithCustomerProductAndServiceExcludingAssessedTax", "OperatingLeasesIncomeStatementLeaseRevenue",
       "RegulatedAndUnregulatedOperatingRevenue", "ElectricUtilityRevenue", "RealEstateRevenueNet"}
OPI = {"OperatingIncomeLoss", "SegmentReportingInformationOperatingIncomeLoss"}
AXES = {"ProductOrServiceAxis": "products", "StatementBusinessSegmentsAxis": "segments",
        "StatementGeographicalAxis": "geo"}
SKIP_MEMBER = re.compile(r"Elimination|Intersegment|Reconcil|CorporateNonSegment|CorporateAndOther(?!Segment)|"
                         r"ConsolidationItems|OperatingSegmentsMember$|^SegmentsMember$|"
                         r"TotalSegment|ReportableSegmentsAggregate|ReportableSegments", re.I)
GEO_FR = {"US": "États-Unis", "CN": "Chine", "JP": "Japon", "GB": "Royaume-Uni", "DE": "Allemagne", "FR": "France",
          "CA": "Canada", "MX": "Mexique", "IN": "Inde", "BR": "Brésil", "IE": "Irlande", "NL": "Pays-Bas",
          "CH": "Suisse", "KR": "Corée du Sud", "TW": "Taïwan", "SG": "Singapour", "AU": "Australie", "IT": "Italie",
          "ES": "Espagne", "HK": "Hong Kong", "IL": "Israël", "SE": "Suède", "BE": "Belgique",
          "NonUs": "Hors États-Unis", "NonUS": "Hors États-Unis", "EuropeMember": "Europe", "AsiaPacificMember": "Asie-Pacifique",
          "AmericasMember": "Amériques", "LatinAmericaMember": "Amérique latine", "EMEAMember": "EMEA",
          "NorthAmericaMember": "Amérique du Nord", "AsiaMember": "Asie", "MiddleEastMember": "Moyen-Orient",
          "AfricaMember": "Afrique", "OtherCountriesMember": "Autres pays", "OtherMember": "Autres",
          "GreaterChinaMember": "Grande Chine", "RestOfAsiaPacificMember": "Reste Asie-Pacifique",
          "ForeignCountriesMember": "International", "NonUsMember": "Hors États-Unis", "UnitedStatesMember": "États-Unis",
          "AmericasExcludingUnitedStatesMember": "Autres Amériques", "RestOfWorldMember": "Reste du monde",
          "EuropeMiddleEastAndAfricaMember": "EMEA", "InternationalMember": "International"}
GEO_WORDS = [(r"^Other Americas$", "Autres Amériques"), (r"^Rest [Oo]f( the)? World$", "Reste du monde"),
             (r"^US (&|and) Canada$", "États-Unis et Canada"), (r"^United States$", "États-Unis"),
             (r"^Other( countries)?$", "Autres"), (r"^Europe, Middle East (&|and) Africa$", "EMEA"),
             (r"^Asia[ -]Pacific$", "Asie-Pacifique"), (r"^Latin America$", "Amérique latine"),
             (r"^North America$", "Amérique du Nord"), (r"^International$", "International"),
             (r"^China \(including Hong Kong\)$", "Chine (avec Hong Kong)"), (r"^Other [Ff]oreign( countries)?$", "Autres pays"),
             (r"^Non-U\.?S\.?$", "Hors États-Unis"), (r"^Japan$", "Japon"), (r"^Germany$", "Allemagne"),
             (r"^United Kingdom$", "Royaume-Uni"), (r"^Canada$", "Canada"), (r"^Mexico$", "Mexique")]
LINE_ITEM = re.compile(r"revenue|income|sales (&|and) other|excise|interest", re.I)
GENERIC = {"ProductMember": "Produits", "ServiceMember": "Services", "ProductAndServiceOtherMember": "Autres",
           "LicenseMember": "Licences", "LicenseAndServiceMember": "Licences et services", "SubscriptionAndCirculationMember": "Abonnements",
           "MaintenanceMember": "Maintenance", "TechnologyServiceMember": "Services technologiques",
           "AdvertisingMember": "Publicité", "FinancialServiceMember": "Services financiers", "RoyaltyMember": "Redevances",
           "OilAndGasMember": "Pétrole et gaz", "NaturalGasProductionMember": "Gaz naturel", "CrudeOilMember": "Pétrole brut",
           "ElectricityMember": "Électricité", "NaturalGasMember": "Gaz naturel", "AllOtherSegmentsMember": "Autres activités",
           "CorporateAndOtherMember": "Siège et autres", "OtherSegmentsMember": "Autres activités"}

_lock = threading.Lock()
_last = [0.0]
NET = [0, 0]  # requêtes réussies, requêtes en échec (suivi des sources)


def get(url, **kw):
    """Requête SEC : au plus ~8 par seconde (limite SEC : 10)."""
    for attempt in range(4):
        with _lock:
            wait = _last[0] + 0.125 - time.time()
            if wait > 0:
                time.sleep(wait)
            _last[0] = time.time()
        try:
            r = requests.get(url, headers=UA, timeout=60, **kw)
            if r.status_code == 200:
                NET[0] += 1
                return r
            if r.status_code in (403, 429, 503):
                time.sleep(2 + attempt * 3)
                continue
            return None
        except requests.RequestException:
            time.sleep(2)
    NET[1] += 1
    return None


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def camel(s):
    s = re.sub(r"Member$", "", s)
    s = re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", " ", s)
    return s.replace(" And ", " & ").replace(" and ", " & ").strip()


def labels_from(lab_xml):
    """Libellés « terse » ou standard des membres de dimension."""
    out = {}
    try:
        root = etree.fromstring(lab_xml)
    except Exception:
        return out
    XL = "{http://www.w3.org/1999/xlink}"
    loc = {}
    for el in root.iter():
        if not isinstance(el.tag, str):
            continue
        t = etree.QName(el).localname
        if t == "loc":
            href = el.get(XL + "href", "")
            loc[el.get(XL + "label")] = href.split("#")[-1]
    labs = {}
    for el in root.iter():
        if isinstance(el.tag, str) and etree.QName(el).localname == "label":
            labs.setdefault(el.get(XL + "label"), []).append((el.get(XL + "role", ""), (el.text or "").strip()))
    for el in root.iter():
        if isinstance(el.tag, str) and etree.QName(el).localname == "labelArc":
            frm, to = el.get(XL + "from"), el.get(XL + "to")
            name = loc.get(frm, "")
            if not name.endswith("Member"):
                continue
            cands = labs.get(to, [])
            best = next((t for r, t in cands if r.endswith("terseLabel")), None) or \
                next((t for r, t in cands if r.endswith("/label")), None)
            if best:
                key = name.split("_", 1)[-1]
                out[key] = re.sub(r"\s*\[Member\]$", "", best).strip()
    return out


def parse_instance(xml):
    root = etree.fromstring(xml)
    ns = "{http://www.xbrl.org/2003/instance}"
    ctx = {}
    for c in root.iter(ns + "context"):
        mem = tuple((m.get("dimension").split(":")[-1], m.text.strip().split(":")[-1])
                    for m in c.iter("{http://xbrl.org/2006/xbrldi}explicitMember"))
        if c.find(f".//{ns}segment/*[@dimension]") is not None and not mem:
            continue  # dimension typée : ignorée
        sd, ed = c.find(f".//{ns}startDate"), c.find(f".//{ns}endDate")
        if sd is None or ed is None:
            continue
        d0, d1 = date.fromisoformat(sd.text.strip()[:10]), date.fromisoformat(ed.text.strip()[:10])
        ctx[c.get("id")] = (d0, d1, mem)
    facts = []  # (concept, d0, d1, dims, value)
    for el in root:
        if not isinstance(el.tag, str) or not el.text:
            continue
        q = etree.QName(el)
        if q.localname not in REV and q.localname not in OPI:
            continue
        c = ctx.get(el.get("contextRef"))
        if not c:
            continue
        try:
            v = float(el.text)
        except ValueError:
            continue
        facts.append((q.localname, c[0], c[1], c[2], v))
    return facts


def reconcile(items, total):
    """Retire les sous-totaux (ex. Apple « Produits » = iPhone + Mac + iPad + Wearables)."""
    from itertools import combinations
    items = {k: v for k, v in items.items() if v and v > 0}
    if not total or len(items) < 2:
        return items, None
    tol = 0.015 * abs(total)
    s = sum(items.values())
    if abs(s - total) <= tol:
        return items, True
    excess = s - total
    if excess > 0:
        keys = sorted(items, key=lambda k: -items[k])[:16]
        for n in (1, 2, 3):
            best = None
            for comb in combinations(keys, n):
                if abs(sum(items[k] for k in comb) - excess) <= tol:
                    score = sum(1 for k in comb if k in GENERIC or re.search(r"Net|Total|Product|Service", k))
                    if best is None or score > best[0]:
                        best = (score, comb)
            if best:
                return {k: v for k, v in items.items() if k not in best[1]}, True
    return items, False


def build(facts, labels, annual):
    """Ventilations par axe pour une famille de périodes (annuelle ou trimestrielle)."""
    lo, hi = (350, 380) if annual else (80, 100)
    F = [f for f in facts if lo <= (f[2] - f[1]).days <= hi]
    if not F:
        return None
    # total consolidé (sans dimension), par période
    tot = {}
    for c, d0, d1, dims, v in F:
        if c in REV and not dims:
            tot.setdefault(d1, {})[c] = v
    total = {d: max(vs.values()) for d, vs in tot.items()}
    res = {"total": {}}
    for d, v in sorted(total.items()):
        res["total"][d.isoformat()] = v
    single = {}   # axe -> concept -> période -> {membre: valeur}
    combo = {}    # concept -> période -> {(division, produit): valeur}
    for c, d0, d1, dims, v in F:
        if c not in REV or not dims:
            continue
        if any(SKIP_MEMBER.search(m) for a, m in dims):
            continue
        if len(dims) == 1 and dims[0][0] in AXES:
            single.setdefault(dims[0][0], {}).setdefault(c, {}).setdefault(d1, {})[dims[0][1]] = v
        elif len(dims) == 2:
            dd = dict(dims)
            if "ProductOrServiceAxis" in dd and "StatementBusinessSegmentsAxis" in dd:
                combo.setdefault(c, {}).setdefault(d1, {})[(dd["StatementBusinessSegmentsAxis"], dd["ProductOrServiceAxis"])] = v

    def label(m, key):
        if key == "geo":
            if m in GEO_FR or m.replace("Member", "") in GEO_FR:
                return GEO_FR.get(m) or GEO_FR[m.replace("Member", "")]
            name = labels.get(m) or camel(m)
            for pat, fr in GEO_WORDS:
                if re.match(pat, name):
                    return fr
            return name
        return labels.get(m) or GENERIC.get(m) or camel(m)

    def pack(key, series, periods, kind):
        last = periods[-1]
        vals = {m: v for m, v in series[last].items() if v and v > 0}
        # sous-total dont le libellé préfixe ceux de ses composantes (ex. Tesla « Energy… » = ventes + location)
        for m in list(vals):
            lm = label(m, key).lower()
            kids = [k for k in vals if k != m and label(k, key).lower().startswith(lm) and len(label(k, key)) > len(lm)]
            if len(kids) >= 2 and abs(sum(vals[k] for k in kids) - vals[m]) <= 0.015 * vals[m]:
                vals.pop(m)
        members, ok = reconcile(vals, total.get(last))
        tl = total.get(last)
        if not ok:
            if not tl or not (0.85 <= sum(members.values()) / tl <= 1.15):
                return None
        if len(members) < 2:
            return None
        order = sorted(members, key=lambda m: -members[m])
        names = [[m, label(m, key)] for m in order]
        if key == "products" and sum(1 for _, n in names if LINE_ITEM.search(n)) >= len(names) / 2:
            return None
        return {"names": names, "additive": ok, "kind": kind,
                "data": {d.isoformat(): [series[d].get(m) for m in order] for d in periods}}

    for axis, key in AXES.items():
        by_c = single.get(axis, {})
        cand = []
        if by_c:
            c_best = max(by_c, key=lambda c: (len(by_c[c][max(by_c[c])]), max(by_c[c])))
            series = by_c[c_best]
            periods = sorted(series)[-3:] if annual else sorted(series)[-5:]
            out = pack(key, series, periods, "simple")
            if out:
                cand.append(out)
        if key == "products" and combo:
            # produits détaillés à l'intérieur de chaque division (ex. Alphabet : Search, YouTube… + Cloud)
            c2 = max(combo, key=lambda c: len(combo[c][max(combo[c])]))
            segs_c = single.get("StatementBusinessSegmentsAxis", {})
            seg_series = segs_c.get(c2) or (segs_c[max(segs_c, key=lambda c: len(segs_c[c][max(segs_c[c])]))] if segs_c else {})
            merged = {}
            for d, segvals in seg_series.items():
                row = {}
                for seg, sv in segvals.items():
                    prods = {p: v for (sg, p), v in combo.get(c2, {}).get(d, {}).items() if sg == seg}
                    prods, ok = reconcile(prods, sv)
                    if ok and len(prods) >= 2:
                        row.update(prods)
                    else:
                        row[seg] = sv
                merged[d] = row
            if merged:
                periods = sorted(merged)[-3:] if annual else sorted(merged)[-5:]
                out = pack(key, merged, periods, "combo")
                if out:
                    cand.append(out)
        if not cand:
            continue
        out = max(cand, key=lambda o: (bool(o["additive"]), len(o["names"])))
        if key == "segments":  # résultat opérationnel par division
            members = {m for m, _ in out["names"]}
            opi = {}
            for c, d0, d1, dims, v in F:
                if c in OPI and len(dims) == 1 and dims[0][0] == axis and dims[0][1] in members:
                    opi.setdefault(d1, {})[dims[0][1]] = v
            if opi:
                out["op"] = {d: [opi.get(date.fromisoformat(d), {}).get(m) for m, _ in out["names"]]
                             for d in out["data"] if date.fromisoformat(d) in opi}
        res[key] = out
    return res if len(res) > 1 else None


def filing_files(cik, acc):
    base = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{acc.replace('-', '')}/"
    r = get(base + "index.json")
    if not r:
        return None, None
    names = [x["name"] for x in r.json()["directory"]["item"]]
    inst = next((n for n in names if n.endswith("_htm.xml")), None)
    if not inst:
        inst = next((n for n in names if n.endswith(".xml") and not re.search(r"_(cal|def|lab|pre)\.xml$|FilingSummary", n)), None)
    lab = next((n for n in names if n.endswith("_lab.xml")), None) or next((n for n in names if n.endswith(".xsd")), None)
    return (base + inst if inst else None), (base + lab if lab else None)


def company(cik):
    path = os.path.join(CACHE, f"{cik}.json")
    old = {}
    if os.path.exists(path):
        try:
            old = json.load(open(path))
        except Exception:
            old = {}
    if old and time.time() - old.get("_ts", 0) < 86400 * 2:
        return old
    r = get(f"https://data.sec.gov/submissions/CIK{cik}.json")
    if not r:
        return old or None
    rec = r.json()["filings"]["recent"]
    k = q = None
    for i, form in enumerate(rec["form"]):
        if form == "10-K" and not k:
            k = rec["accessionNumber"][i], rec["reportDate"][i], rec["filingDate"][i]
        if form == "10-Q" and not q:
            q = rec["accessionNumber"][i], rec["reportDate"][i], rec["filingDate"][i]
        if k and q:
            break
    if q and k and q[1] < k[1]:
        q = None  # le 10-K est plus récent que le dernier 10-Q
    if old and old.get("k_acc") == (k or [None])[0] and old.get("q_acc") == (q or [None])[0]:
        old["_ts"] = time.time()
        json.dump(old, open(path, "w"))
        return old
    out = {"_ts": time.time(), "k_acc": k and k[0], "q_acc": q and q[0]}
    labels = {}
    if k:
        inst, lab = filing_files(cik, k[0])
        if lab:
            rl = get(lab)
            if rl:
                labels = labels_from(rl.content)
        if inst:
            ri = get(inst)
            if ri:
                try:
                    out["A"] = build(parse_instance(ri.content), labels, True)
                    out["A_date"], out["A_filed"] = k[1], k[2]
                except Exception as e:
                    log(cik, "10-K illisible", e)
    if q:
        inst, lab = filing_files(cik, q[0])
        if inst:
            ri = get(inst)
            if ri:
                try:
                    out["Q"] = build(parse_instance(ri.content), labels, False)
                    out["Q_date"], out["Q_filed"] = q[1], q[2]
                except Exception as e:
                    log(cik, "10-Q illisible", e)
    os.makedirs(CACHE, exist_ok=True)
    json.dump(out, open(path, "w"))
    return out


def main(tickers=None):
    os.makedirs(CACHE, exist_ok=True)
    r = get("https://www.sec.gov/files/company_tickers.json")
    if not r:
        log("Liste SEC indisponible")
        return
    cikmap = {v["ticker"].upper(): str(v["cik_str"]).zfill(10) for v in r.json().values()}
    if tickers is None:
        try:
            comps = json.load(open("data/screener.json"))["companies"]
        except Exception:
            log("data/screener.json absent")
            return
        tickers = [c["id"] for c in comps if c.get("index") == "SP500"]
    todo = [(t, cikmap.get(t.upper()) or cikmap.get(t.upper().replace("-", ".")) or cikmap.get(t.upper().replace(".", "-")))
            for t in tickers]
    log(f"Ventilation du chiffre d'affaires (SEC) : {len(todo)} sociétés…")
    res = {}

    def one(tc):
        t, cik = tc
        if not cik:
            return t, None
        try:
            d = company(cik)
        except Exception as e:
            log(t, "erreur", e)
            return t, None
        if not d:
            return t, None
        keep = {k: d[k] for k in ("A", "Q", "A_date", "Q_date", "A_filed", "Q_filed") if d.get(k)}
        return t, keep if (keep.get("A") or keep.get("Q")) else None

    with ThreadPoolExecutor(max_workers=4) as ex:
        for i, (t, d) in enumerate(ex.map(one, todo), 1):
            if d:
                res[t] = d
            if i % 100 == 0:
                log(f"  {i}/{len(todo)}")
    SRC.write_items("segments", OUT, res, NET)
    n = lambda k: sum(1 for v in res.values() if (v.get("A") or {}).get(k) or (v.get("Q") or {}).get(k))
    log(f"  {len(res)} sociétés avec une ventilation · produits {n('products')} · divisions {n('segments')} · zones {n('geo')}")


if __name__ == "__main__":
    main(sys.argv[1:] or None)
