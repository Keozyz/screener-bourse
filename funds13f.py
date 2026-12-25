# -*- coding: utf-8 -*-
"""Positions des grands fonds (lot 5.2) : déclarations trimestrielles 13F déposées à la SEC.

- fonds suivis : fonds_13f.json ; deux derniers trimestres de chacun (dépôts 13F-HR et rectificatifs 13F-HR/A) ;
- code du titre (CUSIP) -> symbole : fichiers « Fails-to-Deliver » de la SEC, qui donnent les deux. Les codes CUSIP
  servent au rapprochement et ne sont ni affichés ni publiés ;
- options (put, call) et obligations exclues : seulement les actions détenues ;
- division d'actions entre deux trimestres : neutralisée avant de comparer, d'après les divisions fournies avec les cours
  (sociétés du S&P 500 seulement ; pour les autres titres, le mouvement est masqué si le prix a trop bougé) ;
- la SEC ne demande que les titres cotés aux États-Unis, avec jusqu'à 45 jours de décalage.

    python funds13f.py     -> data/funds13f.json
"""
import io
import json
import os
import re
import time
import zipfile
from collections import Counter, defaultdict
from statistics import median

from lxml import etree

import events as EV
import segments as S
import sources as SRC

ROOT = os.path.dirname(os.path.abspath(__file__))
LIST = os.path.join(ROOT, "fonds_13f.json")
OUT = "data/funds13f.json"
FTD = "https://www.sec.gov/data-research/sec-markets-data/fails-deliver-data"
FTD_FILES = 14     # environ sept mois : les deux trimestres comparés
SAME = 0.01        # variation du nombre d'actions en dessous de laquelle la position est dite stable
TOP = 25           # positions affichées par fonds
MOVES = 12         # mouvements affichés par catégorie


def funds():
    return EV.load(LIST)["fonds"]


def sym(t):
    """Symbole comparable d'une source à l'autre. « XXXX » à la fin : ancien code d'un titre renuméroté, dans les fichiers de la SEC."""
    return re.sub(r"X{4}$", "", re.sub(r"[^A-Z0-9]", "", str(t or "").upper()))


# ---------------------------------------------------------------- CUSIP -> symbole
def read_ftd(text, out):
    for ln in text.splitlines()[1:]:
        f = ln.split("|")
        if len(f) > 4 and len(f[1]) == 9 and f[2].strip() and f[0] >= out.get(f[1], ("",))[0]:
            out[f[1]] = (f[0], sym(f[2]), f[4].strip())
    return out


def cusips(prev):
    """{CUSIP: (date, symbole, libellé)} ; l'ancien tableau sert si la SEC ne répond pas."""
    r = S.get(FTD)
    files = re.findall(r'href="([^"]+/cnsfails\w+\.zip)"', r.text)[:FTD_FILES] if r else []
    out = {k: tuple(v) for k, v in (prev.get("cusips") or {}).items()}
    done = set(prev.get("ftd") or [])
    for p in files:
        if p in done:
            continue
        d = S.get("https://www.sec.gov" + p if p.startswith("/") else p)
        if d:
            z = zipfile.ZipFile(io.BytesIO(d.content))
            read_ftd(z.read(z.namelist()[0]).decode("latin1"), out)
            done.add(p)
    return out, sorted(done & set(files)) if files else sorted(done)


# ---------------------------------------------------------------- déclarations
def local(x, name):
    return next((e for e in x.iter() if isinstance(e.tag, str) and etree.QName(e).localname == name), None)


def text_of(x, name):
    e = local(x, name)
    return (e.text or "").strip() if e is not None else ""


def read_13f(text):
    """Dépôt complet -> {per, am, at, total, rows {cusip: [nom, actions, valeur]}} ; None s'il est illisible.
    am : None (déclaration d'origine), "RESTATEMENT" (remplace tout) ou "NEW HOLDINGS" (complète)."""
    docs = re.findall(r"<XML>\s*(.*?)\s*</XML>", text, re.S)
    parser = etree.XMLParser(resolve_entities=False, no_network=True, recover=True, huge_tree=True)
    head = table = None
    for d in docs:
        x = etree.fromstring(d.encode(), parser)
        if x is None:
            continue
        if etree.QName(x).localname == "informationTable":
            table = x
        elif etree.QName(x).localname == "edgarSubmission":
            head = x
    if head is None or table is None:
        return None
    m = re.match(r"(\d\d)-(\d\d)-(\d{4})", text_of(head, "periodOfReport"))
    if not m:
        return None
    rows = {}
    for t in table:
        if text_of(t, "putCall") or text_of(t, "sshPrnamtType") != "SH":
            continue
        c = text_of(t, "cusip").upper().zfill(9)
        try:
            n, v = float(text_of(t, "sshPrnamt")), float(text_of(t, "value"))
        except ValueError:
            continue
        r = rows.setdefault(c, [text_of(t, "nameOfIssuer"), 0, 0])
        r[1] += n
        r[2] += v
    return {"per": f"{m.group(3)}-{m.group(1)}-{m.group(2)}", "am": text_of(head, "amendmentType").upper() or None, "rows": rows}


def merge(filings):
    """Dépôts d'un même trimestre, du plus ancien au plus récent -> positions."""
    out = {}
    for f in filings:
        if f["am"] == "NEW HOLDINGS":
            for c, r in f["rows"].items():
                o = out.setdefault(c, [r[0], 0, 0])
                o[1] += r[1]
                o[2] += r[2]
        else:
            out = {c: list(r) for c, r in f["rows"].items()}
    return out


def collect():
    prev = EV.load(OUT)
    raw, meta, got = prev.get("raw") or {}, {}, 0
    cu, ftd = cusips(prev)
    for f in funds():
        r = S.get(f"https://data.sec.gov/submissions/CIK{f['cik']:010d}.json")
        if not r:
            S.log(f"  {f['n']} : SEC injoignable, données précédentes conservées")
            if f["k"] in (prev.get("meta") or {}):
                meta[f["k"]] = prev["meta"][f["k"]]
            continue
        got += 1
        x = r.json()["filings"]["recent"]
        rows = [(p, d, a) for t, p, d, a in zip(x["form"], x["reportDate"], x["filingDate"], x["accessionNumber"]) if t in ("13F-HR", "13F-HR/A")]
        pers = sorted({p for p, _, _ in rows}, reverse=True)[:2]
        meta[f["k"]] = {"per": pers, "acc": {p: [a for pp, d, a in sorted(rows, key=lambda r: (r[1], r[2])) if pp == p] for p in pers},
                        "filed": {p: min(d for pp, d, _ in rows if pp == p) for p in pers}}
        for p in pers:
            for a in meta[f["k"]]["acc"][p]:
                if a not in raw:
                    d = S.get(f"https://www.sec.gov/Archives/edgar/data/{f['cik']}/{a}.txt")
                    v = read_13f(d.text) if d else None
                    if v:
                        raw[a] = v
                    else:
                        S.log(f"  {f['n']} : dépôt {a} illisible")
    used = {a for m in meta.values() for v in m["acc"].values() for a in v}
    have = {c for a in used for c in (raw.get(a) or {"rows": {}})["rows"]}
    # tout le tableau de correspondance est gardé : un titre absent des fonds aujourd'hui peut y entrer demain
    out = {"updated": time.time(), "meta": meta, "raw": {a: raw[a] for a in used if a in raw}, "ftd": ftd, "cusips": cu}
    tmp = OUT + ".tmp"
    with open(tmp, "w", encoding="utf-8") as g:
        json.dump(out, g, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, OUT)
    SRC.mark("funds", got, S.NET)
    S.log(f"  {len(meta)} fonds, {len(used)} dépôts, {len(have)} titres, dont {len(have & set(cu))} avec un symbole")


# ---------------------------------------------------------------- calculs
def units(rows, cu, px):
    """1 ou 1000 : quelques fonds déclarent encore leurs montants en milliers de dollars."""
    q = [r[2] / r[1] / px[cu[c][1]] for c, r in rows.items() if r[1] and r[2] and c in cu and cu[c][1] in px]
    return 1000 if len(q) >= 3 and median(q) < 0.02 else 1


def maybe_split(a, b):
    """Titre hors S&P 500, sans liste des divisions : le prix a été divisé ou multiplié par 1,4 au moins et le nombre
    d'actions a varié dans l'autre sens : division possible, le mouvement n'est pas affirmé."""
    p = (a[2] / a[1]) / (b[2] / b[1]) if a[1] and a[2] and b[1] and b[2] else 1
    n = b[1] / a[1] if a[1] else 1
    return (p > 1.4 and n > 1.3) or (p < 1 / 1.4 and n < 1 / 1.3)


def move(n0, n1):
    """(mouvement, variation) : new, up, dn, eq ou out."""
    if not n0:
        return "new", None
    if not n1:
        return "out", None
    d = n1 / n0 - 1
    return ("eq" if abs(d) < SAME else "up" if d > 0 else "dn"), round(d, 4)


def build(store, companies):
    """-> (fonds pour la liste, pages des fonds, {id: [positions]}, couverture)."""
    cu, raw = store.get("cusips") or {}, store.get("raw") or {}
    ids = {sym(c["id"]): c["id"] for c in companies if c.get("index") == "SP500"}
    px = {sym(c["id"]): c["last_px"] for c in companies if c.get("index") == "SP500" and c.get("last_px")}
    ref = Counter(m["per"][0] for m in store.get("meta", {}).values() if m["per"]).most_common(1)
    if not ref:
        return [], {}, {}, None
    ref = ref[0][0]
    held = {}
    for k, m in store["meta"].items():
        q = []
        for p in (m["per"] + [None])[:2]:
            rows = merge([raw[a] for a in m["acc"].get(p, []) if a in raw]) if p else {}
            u = units(rows, cu, px)
            pos = {}
            for c, r in rows.items():  # un titre = un symbole : un changement de code CUSIP n'est ni une vente ni un achat
                t = cu[c][1] if c in cu else c
                o = pos.setdefault(t, [r[0], 0, 0])
                o[1] += r[1]
                o[2] += r[2] * u
            q.append(pos)
        held[k] = q
    spl = {sym(c["id"]): c["spl"] for c in companies if c.get("index") == "SP500" and c.get("spl")}
    lst, pages, by = [], {}, defaultdict(list)
    tv = mv = 0
    seen, hit = set(), set()
    for f in funds():
        if f["k"] not in held or not held[f["k"]][0]:
            continue
        now, old = held[f["k"]]
        m = store["meta"][f["k"]]
        tot = sum(r[2] for r in now.values())
        first = not old  # un seul trimestre connu : aucun mouvement à afficher
        rows = []
        for t in now.keys() | old.keys():
            r = now.get(t) or [old[t][0], 0, 0]
            n0 = old[t][1] * EV.split_factor(spl.get(t), m["per"][1], m["per"][0]) if t in old else 0
            mvt, d = (None, None) if first else move(n0, r[1])
            if mvt in ("up", "dn") and t not in ids and maybe_split(old[t], r):
                mvt = d = None
            rows.append({"t": ids.get(t), "s": t if t not in ids and len(t) < 9 else None, "n": title(r[0]), "q": round(r[1]), "v": round(r[2]), "w": round(r[2] / tot, 5) if tot else None, "m": mvt, "d": d, "q0": n0,
                         "v0": round(old[t][2]) if mvt == "out" else None})
            if t in now:
                tv += r[2]
                seen.add(t)
                if t in ids:
                    mv += r[2]
                    hit.add(t)
        live = sorted((r for r in rows if r["q"]), key=lambda r: -r["v"])
        for i, r in enumerate(live):
            r["r"] = i + 1
        pick = lambda k, key: [slim(r) for r in sorted((r for r in rows if r["m"] == k), key=key)[:MOVES]]
        size = lambda r: -abs(r["q"] - r["q0"]) * r["v"] / r["q"]  # ampleur du mouvement, au prix de fin de trimestre
        meta = {"k": f["k"], "n": f["n"], "s": f["s"], "per": m["per"][0], "v": round(tot), "np": len(live), "late": m["per"][0] != ref,
                "top": live[0]["t"] or live[0]["s"] or live[0]["n"], "c": Counter(r["m"] for r in rows if r["m"])}
        lst.append(meta)
        pages[f["k"]] = {"filed": m["filed"].get(m["per"][0]), "cik": f["cik"], "acc": m["acc"][m["per"][0]][-1], "pos": [slim(r) for r in live[:TOP]],
                         "top10": round(sum(r["w"] for r in live[:10]), 4) if tot else None,
                         "new": pick("new", lambda r: -r["v"]), "up": pick("up", size), "dn": pick("dn", size), "out": pick("out", lambda r: -(r["v0"] or 0))}
        if meta["late"]:
            continue  # trimestre plus ancien que les autres : page du fonds seulement, pas de décompte par société
        for r in rows:
            if r["t"]:
                by[r["t"]].append(dict({k: r[k] for k in ("q", "v", "w", "m", "d", "r") if r.get(k) is not None}, f=f["k"]))
    for v in by.values():
        v.sort(key=lambda r: -r["v"])
    cov = {"sp": len(set(ids) & {v[1] for v in cu.values()}), "nsp": len(ids), "val": round(mv / tv, 4) if tv else None, "n": len(seen), "hit": len(hit),
           "named": len([t for t in seen if len(t) < 9]), "per": ref}
    return lst, pages, dict(by), cov


def slim(r):
    return {k: v for k, v in r.items() if v is not None and k not in ("r", "q0")}


SMALL = {"INC": "Inc", "CORP": "Corp", "CO": "Co", "LTD": "Ltd", "PLC": "plc", "LLC": "LLC", "LP": "LP", "L": "L", "P": "P", "NV": "NV", "SA": "SA", "AG": "AG",
         "ADR": "ADR", "ETF": "ETF", "TR": "Trust", "HLDGS": "Holdings", "HLDG": "Holding", "GROUP": "Group", "INTL": "International", "USA": "USA", "US": "US"}


def title(s):
    """Nom en capitales du dépôt -> lisible ; un nom déjà en minuscules est gardé tel quel."""
    s = " ".join(str(s or "").split())
    return " ".join(SMALL.get(w, w.capitalize()) for w in s.split(" ")) if s.upper() == s else s


def attach(companies, store):
    """Ajoute « f13 » (fiche) et « nf » (liste : nombre de fonds suivis détenteurs, au dernier trimestre commun)."""
    lst, pages, by, cov = build(store, companies)
    out = []
    for c in companies:
        v = by.get(c["id"])
        if v:
            c = dict(c, f13=v, nf=sum(1 for r in v if r["q"]))
        elif lst and c.get("index") == "SP500":
            c = dict(c, nf=0)
        out.append(c)
    return out, lst, pages, cov


if __name__ == "__main__":
    S.log("Positions des grands fonds (SEC, 13F)…")
    collect()
