# -*- coding: utf-8 -*-
"""Achats et ventes des dirigeants, États-Unis (lot 5.1) : formulaires 4 déposés à la SEC.

Deux sources officielles, accès automatisé autorisé (10 requêtes par seconde au plus, voir segments.get) :
- trimestres clos : jeux de données « Insider Transactions » de la SEC (un fichier par trimestre) ;
- trimestre en cours : index trimestriel d'EDGAR, puis seulement les formulaires pas encore lus.

Règles :
- seulement les codes P (achat) et S (vente) sur les actions ; attributions, options, dons et impôts sont ignorés ;
- dirigeant = administrateur ou responsable ; un détenteur de plus de 10 % sans autre fonction est compté à part ;
- une opération = une personne, un jour, un sens : les lots exécutés à des prix différents sont regroupés (prix moyen) ;
- un formulaire rectificatif (4/A) remplace les lignes de même personne, jour et sens ;
- une valeur absente reste None.

    python insiders.py [--budget 25]     -> data/insiders.json
"""
import io
import json
import os
import re
import sys
import time
import zipfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, timedelta

import pandas as pd
from lxml import etree

import events as EV
import segments as S
import sources as SRC

OUT = "data/insiders.json"
SETS = "https://www.sec.gov/data-research/sec-markets-data/insider-transactions-data-sets"
INDEX = "https://www.sec.gov/Archives/edgar/full-index/{y}/QTR{q}/master.idx"
NOT_SHARES = re.compile(r"preferred|preference|\bnotes?\b|debenture|\bbonds?\b|warrant|\brights?\b|option|convertible|\bswap", re.I)
MONTHS = {m: i + 1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}
DAYS = 365         # fenêtre affichée
RECENT = 90        # sélection « Achats récents de dirigeants »
RECENT_MIN = 1e5   # en dollars
ROWS = 40          # lignes affichées dans une fiche


def quarters(today):
    """Trimestres civils couvrant les 12 derniers mois, du plus ancien au plus récent."""
    d, out = today - timedelta(days=DAYS), []
    y, q = d.year, (d.month - 1) // 3 + 1
    while (y, q) <= (today.year, (today.month - 1) // 3 + 1):
        out.append((y, q))
        y, q = (y, q + 1) if q < 4 else (y + 1, 1)
    return out


def iso(s):
    """'30-SEP-2026' ou '2026-09-30' -> '2026-09-30'."""
    s = str(s or "").strip()
    m = re.match(r"(\d{1,2})-([A-Z]{3})-(\d{4})$", s.upper())
    if m and m.group(2) in MONTHS:
        return f"{m.group(3)}-{MONTHS[m.group(2)]:02d}-{int(m.group(1)):02d}"
    return s[:10] if re.match(r"\d{4}-\d{2}-\d{2}", s) else None


def num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if v == v and abs(v) != float("inf") else None


def yes(x):
    return str(x or "").strip().lower() in ("1", "true", "1.0")


def line(acc, cik, filed, form, owners, day, code, title, shares, price, own, plan):
    """Une ligne de formulaire, au format commun aux deux sources ; None si elle n'est pas retenue.
    owners : [(nom, administrateur, responsable, plus de 10 %, titre)]."""
    n, p = num(shares), num(price)
    day = iso(day)
    if code not in ("P", "S") or not day or not n or n <= 0 or NOT_SHARES.search(title or "") or not owners:
        return None
    lead = next((o for o in owners if o[1] or o[2]), owners[0])
    return {"a": acc, "c": int(cik), "f": iso(filed), "am": form.endswith("/A"), "o": lead[0], "no": len(owners),
            "dir": any(o[1] for o in owners), "off": any(o[2] for o in owners), "ten": any(o[3] for o in owners), "t": lead[4] or None,
            "d": day, "k": code, "n": n, "p": p if p and p > 0 else None, "i": str(own or "").strip().upper() == "I", "pl": bool(plan)}


# ---------------------------------------------------------------- trimestres clos
def read_set(blob, ciks):
    z = zipfile.ZipFile(io.BytesIO(blob))

    def rd(name):
        return pd.read_csv(z.open(name), sep="\t", dtype=str, low_memory=False).fillna("")
    sub = rd("SUBMISSION.tsv")
    sub = sub[pd.to_numeric(sub["ISSUERCIK"], errors="coerce").isin(ciks) & sub["DOCUMENT_TYPE"].isin(["4", "4/A"])]
    sub = {r["ACCESSION_NUMBER"]: r for r in sub.to_dict("records")}
    who = defaultdict(list)
    for r in rd("REPORTINGOWNER.tsv").to_dict("records"):
        if r["ACCESSION_NUMBER"] in sub:
            rel = r["RPTOWNER_RELATIONSHIP"]
            who[r["ACCESSION_NUMBER"]].append((r["RPTOWNERNAME"], "Director" in rel, "Officer" in rel, "TenPercent" in rel, r["RPTOWNER_TITLE"]))
    out = []
    for r in rd("NONDERIV_TRANS.tsv").to_dict("records"):
        s = sub.get(r["ACCESSION_NUMBER"])
        if s and r["TRANS_CODE"] in ("P", "S") and not yes(r["EQUITY_SWAP_INVOLVED"]):
            out.append(line(s["ACCESSION_NUMBER"], s["ISSUERCIK"], s["FILING_DATE"], s["DOCUMENT_TYPE"], who[s["ACCESSION_NUMBER"]], r["TRANS_DATE"],
                            r["TRANS_CODE"], r["SECURITY_TITLE"], r["TRANS_SHARES"], r["TRANS_PRICEPERSHARE"], r["DIRECT_INDIRECT_OWNERSHIP"],
                            yes(s.get("AFF10B5ONE"))))
    return [x for x in out if x]


# ---------------------------------------------------------------- trimestre en cours
def read_index(text, ciks):
    """master.idx -> {numéro de dépôt: (chemin, date)} des formulaires 4 où figure une de nos sociétés."""
    out = {}
    for ln in text.splitlines():
        f = ln.split("|")
        if len(f) == 5 and f[2] in ("4", "4/A") and f[0].isdigit() and int(f[0]) in ciks:
            out[f[4].rsplit("/", 1)[-1][:-4]] = (f[4], f[3])
    return out


def read_form(text, acc, filed, ciks):
    """Texte complet d'un dépôt -> lignes retenues ; None si le document est illisible."""
    m = re.search(r"<ownershipDocument.*?</ownershipDocument>", text, re.S)
    if not m:
        return None
    try:
        x = etree.fromstring(m.group(0).encode(), etree.XMLParser(resolve_entities=False, no_network=True, recover=True))
    except etree.XMLSyntaxError:
        return None

    def g(n, path):
        return (n.findtext(path) or "").strip()
    cik = g(x, "issuer/issuerCik")
    if not cik.isdigit() or int(cik) not in ciks:  # notre société est ici le déclarant, pas l'émetteur
        return []
    rel = "reportingOwnerRelationship/"
    owners = [(g(o, "reportingOwnerId/rptOwnerName"), yes(g(o, rel + "isDirector")), yes(g(o, rel + "isOfficer")),
               yes(g(o, rel + "isTenPercentOwner")), g(o, rel + "officerTitle")) for o in x.findall("reportingOwner")]
    out = []
    for t in x.findall("nonDerivativeTable/nonDerivativeTransaction"):
        if yes(g(t, "transactionCoding/equitySwapInvolved")):
            continue
        out.append(line(acc, cik, filed, g(x, "documentType"), owners, g(t, "transactionDate/value"), g(t, "transactionCoding/transactionCode"),
                        g(t, "securityTitle/value"), g(t, "transactionAmounts/transactionShares/value"),
                        g(t, "transactionAmounts/transactionPricePerShare/value"),
                        g(t, "ownershipNature/directOrIndirectOwnership/value"), yes(g(x, "aff10b5One"))))
    return [r for r in out if r]


# ---------------------------------------------------------------- regroupement et affichage
def operations(rows):
    """Lignes d'une société -> opérations (une personne, un jour, un sens), la plus récente d'abord."""
    fixed = {}
    for r in rows:  # un rectificatif remplace les lignes déposées avant lui
        if r["am"]:
            k = (r["o"], r["d"], r["k"])
            fixed[k] = max(fixed.get(k, ("", "")), (r["f"] or "", r["a"]))
    rows = [r for r in rows if (r["o"], r["d"], r["k"]) not in fixed or (r["f"] or "", r["a"]) >= fixed[(r["o"], r["d"], r["k"])]]
    seen, keep = {}, []
    for r in rows:  # même opération déclarée par plusieurs détenteurs indirects (associés d'un même fonds) : comptée une fois
        k = (r["d"], r["k"], r["n"], r["p"])
        if r["i"] and seen.get(k, r["a"]) != r["a"]:
            continue
        if r["i"]:
            seen[k] = r["a"]
        keep.append(r)
    by = defaultdict(list)
    for r in keep:
        by[(r["o"], r["d"], r["k"])].append(r)
    out = []
    for (o, d, k), g in by.items():
        n = sum(r["n"] for r in g)
        amt = sum(r["n"] * r["p"] for r in g) if all(r["p"] for r in g) else None
        last = max(g, key=lambda r: (r["f"] or "", r["a"]))
        out.append({"d": d, "o": o, "no": max(r["no"] for r in g), "k": k, "n": round(n), "p": round(amt / n, 4) if amt else None,
                    "m": round(amt) if amt else None, "pl": all(r["pl"] for r in g), "a": last["a"], "c": last["c"], "t": last["t"],
                    "dir": last["dir"], "off": last["off"], "ten": last["ten"]})
    return sorted(out, key=lambda r: (r["d"], r["a"], r["k"]), reverse=True)


def check_price(op, px, spl=None):
    """Prix déclaré sans rapport avec le cours (total saisi à la place du prix, virgule oubliée) : prix et montant à None.
    La comparaison tient compte des divisions d'actions depuis l'opération ; prix et nombre restent ceux de la déclaration."""
    if op["p"] and px and not 0.1 <= op["p"] / EV.split_factor(spl, op["d"]) / px <= 10:
        op = dict(op, p=None, m=None)
    return op


def summary(ops, today):
    """Opérations d'une société -> bloc de la fiche, sur 12 mois glissants ; None s'il n'y en a aucune."""
    a, b = (today - timedelta(days=DAYS)).isoformat(), today.isoformat()
    ops = [o for o in ops if a <= o["d"] <= b]
    if not ops:
        return None
    head = [o for o in ops if o["dir"] or o["off"]]
    big = [o for o in ops if not (o["dir"] or o["off"])]

    def tot(g, k):
        g = [o for o in g if o["k"] == k]
        return [len(g), sum(o["m"] or 0 for o in g), sum(o["m"] is None for o in g), sum(o["pl"] for o in g)] if g else None
    keys = ("d", "o", "no", "k", "n", "p", "m", "pl", "a", "c", "t", "dir", "off", "ten")
    buys = [o for o in head if o["k"] == "P"]
    show = buys[:ROWS // 2]  # les achats sont rares : jamais cachés par les ventes
    show += [o for o in head if o["k"] == "S"][:ROWS - len(show)]
    show.sort(key=lambda o: (o["d"], o["a"]), reverse=True)
    out = {"P": tot(head, "P"), "S": tot(head, "S"), "bP": tot(big, "P"), "bS": tot(big, "S"), "n": len(head),
           "rows": [{k: o[k] for k in keys if o[k] not in (None, False)} for o in show],
           "big": [{k: o[k] for k in keys if o[k] not in (None, False)} for o in big[:10]]}
    return {k: v for k, v in out.items() if v not in (None, [])}


def recent(ops, today):
    """[nombre, montant, dernière date] des achats de dirigeants sur 3 mois ; None sous le seuil."""
    a = (today - timedelta(days=RECENT)).isoformat()
    g = [o for o in ops if o["k"] == "P" and (o["dir"] or o["off"]) and a <= o["d"] <= today.isoformat()]
    m = sum(o["m"] or 0 for o in g)
    return [len(g), round(m), g[0]["d"]] if g and m >= RECENT_MIN else None


def attach(companies, store, today):
    """Ajoute « ins » (fiche) et « insb » (liste) aux sociétés du S&P 500."""
    by = defaultdict(list)
    for q in (store.get("q") or {}).values():
        for r in q["rows"]:
            by[r["c"]].append(r)
    ops = {k: operations(v) for k, v in by.items()}
    out = []
    for c in companies:
        cik = (store.get("ciks") or {}).get(c["id"])
        if cik in ops:
            mine = [check_price(o, c.get("last_px"), c.get("spl")) for o in ops[cik]]
            c = dict(c, ins=summary(mine, today), insb=recent(mine, today))
            c = {k: v for k, v in c.items() if k not in ("ins", "insb") or v}
        out.append(c)
    return out


# ---------------------------------------------------------------- collecte
def save(store):
    tmp = OUT + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(store, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, OUT)


def collect(budget=25):
    today, t0 = date.today(), time.time()
    store = EV.load(OUT)
    r = S.get("https://www.sec.gov/files/company_tickers.json")
    if not r:
        S.log("Transactions des dirigeants : SEC injoignable, données précédentes conservées")
        return
    tick = {v["ticker"].upper(): str(v["cik_str"]) for v in r.json().values()}
    ids = [c["id"] for c in EV.load("data/screener.json").get("companies", []) if c.get("index") == "SP500"]
    store["ciks"] = {i: int(EV.ciks_of(tick, i)) for i in ids if EV.ciks_of(tick, i)}
    ciks = set(store["ciks"].values())
    old = store.get("q") or {}
    page = None
    store["q"] = {}
    for y, q in quarters(today):
        name = f"{y}q{q}"
        Q = old.get(name) or {"rows": [], "seen": [], "done": False}
        store["q"][name] = Q
        # une société entrée dans l'indice depuis la lecture d'un trimestre n'y figure pas : le trimestre est relu
        if Q["done"] and ciks <= set(Q.get("ciks") or []):
            continue
        if page is None:
            r = S.get(SETS)
            page = r.text if r else ""
        m = re.search(r'href="([^"]*/%s_form345\.zip)"' % name, page)
        if m:
            r = S.get("https://www.sec.gov" + m.group(1) if m.group(1).startswith("/") else m.group(1))
            if r:
                Q.update(rows=read_set(r.content, ciks), seen=[], done=True, ciks=sorted(ciks))
                S.log(f"  {name} : {len(Q['rows'])} lignes (jeu de données)")
                save(store)
                continue
        r = S.get(INDEX.format(y=y, q=q))
        if not r:
            continue
        todo = {a: v for a, v in read_index(r.text, ciks).items() if a not in set(Q["seen"])}
        S.log(f"  {name} : {len(todo)} formulaires à lire…")

        def one(a):
            if time.time() - t0 > budget * 60:
                return a, None
            path, filed = todo[a]
            d = S.get("https://www.sec.gov/Archives/" + path)
            return a, read_form(d.text, a, filed, ciks) if d else None
        left = 0
        with ThreadPoolExecutor(6) as ex:
            for i, f in enumerate(as_completed([ex.submit(one, a) for a in todo])):
                a, rows = f.result()
                if rows is None:
                    left += 1
                    continue
                Q["rows"] += rows
                Q["seen"].append(a)
                if i % 1000 == 999:
                    save(store)
                    S.log(f"    {i + 1}/{len(todo)}")
        if left:
            S.log(f"  {name} : {left} formulaires pas encore lus")
    store["updated"] = time.time()
    store["to"] = today.isoformat()
    save(store)
    SRC.mark("insiders", len({r["c"] for q in store["q"].values() for r in q["rows"]}), S.NET)
    S.log(f"  {sum(len(q['rows']) for q in store['q'].values())} lignes P et S, {len(ciks)} sociétés")


if __name__ == "__main__":
    b = int(sys.argv[sys.argv.index("--budget") + 1]) if "--budget" in sys.argv else 25
    S.log("Transactions des dirigeants (SEC, formulaires 4)…")
    collect(b)
