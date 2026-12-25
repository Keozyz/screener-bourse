# -*- coding: utf-8 -*-
"""ETF (lot 6) : caractéristiques, cours, compositions et séries mensuelles du simulateur.

- liste et caractéristiques relevées à la main dans les documents des émetteurs : etf.json (valeur, source et date) ;
- cours, encours du jour, répartition par secteur : même fournisseur que les actions ;
- compositions complètes : déclarations N-PORT déposées à la SEC par les fonds américains (données publiques, parues
  environ deux mois après leur date). Un ETF européen n'a pas de composition réutilisable : s'il suit le même indice
  qu'un ETF américain de la liste (« twin »), la composition de ce dernier est montrée, signalée comme une estimation ;
- monthly.json : cours mensuels hors dividendes et dividendes, actions et ETF, pour « et si j'avais investi ».

    python etf.py [--budget minutes]     -> data/etf.json, data/etf_hold.json, data/monthly.json
"""
import argparse
import json
import os
import re
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor

from lxml import etree

import events as EV
import funds13f as F13
import segments as S
import sources as SRC

ROOT = os.path.dirname(os.path.abspath(__file__))
LIST = os.path.join(ROOT, "etf.json")
OUT, HOLD, MONTHLY = "data/etf.json", "data/etf_hold.json", "data/monthly.json"
YEARS = 20           # historique mensuel du simulateur
FULL = 0.90          # part de l'actif en actions à partir de laquelle la composition est dite complète
MONTHLY_AGE = 6      # jours avant de relire les séries mensuelles
FX = ("EUR", "GBP", "CHF", "SEK", "DKK", "NOK", "PLN")        # taux mensuels en dollars, pour le simulateur
TR_INDEX = {"S&P 500": "^SP500TR", "Russell 2000": "^RUTTR"}  # indices dividendes réinvestis publiés par le fournisseur : écart de suivi
TOPN = 25            # positions montrées sur la fiche (le reste n'est lu que pour le chevauchement)
SECT = {"technology": "Technologie", "financial_services": "Finance", "healthcare": "Santé", "consumer_cyclical": "Conso. discrétionnaire",
        "consumer_defensive": "Conso. de base", "industrials": "Industrie", "energy": "Énergie", "utilities": "Services publics",
        "basic_materials": "Matériaux", "realestate": "Immobilier", "communication_services": "Communication"}
CTRY = dict(x.split(":") for x in (
    "US:États-Unis|JP:Japon|GB:Royaume-Uni|FR:France|DE:Allemagne|CH:Suisse|NL:Pays-Bas|IE:Irlande|CA:Canada|AU:Australie|CN:Chine|TW:Taïwan|"
    "KR:Corée du Sud|IN:Inde|BR:Brésil|HK:Hong Kong|SG:Singapour|IT:Italie|ES:Espagne|SE:Suède|DK:Danemark|NO:Norvège|FI:Finlande|BE:Belgique|"
    "AT:Autriche|PT:Portugal|LU:Luxembourg|PL:Pologne|GR:Grèce|HU:Hongrie|CZ:Tchéquie|TR:Turquie|RU:Russie|ZA:Afrique du Sud|SA:Arabie saoudite|"
    "AE:Émirats arabes unis|QA:Qatar|KW:Koweït|IL:Israël|EG:Égypte|MX:Mexique|CL:Chili|CO:Colombie|PE:Pérou|AR:Argentine|UY:Uruguay|TH:Thaïlande|"
    "MY:Malaisie|ID:Indonésie|PH:Philippines|VN:Viêt Nam|PK:Pakistan|NZ:Nouvelle-Zélande|KY:Îles Caïmans|BM:Bermudes|JE:Jersey|GG:Guernesey|"
    "IM:Île de Man|MO:Macao|PR:Porto Rico|PA:Panama|LR:Liberia|MH:Îles Marshall|VG:Îles Vierges britanniques|CY:Chypre|MT:Malte|IS:Islande|"
    "RO:Roumanie|BG:Bulgarie|HR:Croatie|SI:Slovénie|SK:Slovaquie|LT:Lituanie|LV:Lettonie|EE:Estonie|KZ:Kazakhstan|UA:Ukraine|GE:Géorgie|JO:Jordanie|"
    "BH:Bahreïn|OM:Oman|MA:Maroc|TN:Tunisie|NG:Nigeria|KE:Kenya|GH:Ghana|CI:Côte d'Ivoire|SN:Sénégal|AO:Angola|DO:République dominicaine|CR:Costa Rica|"
    "GT:Guatemala|SV:Salvador|HN:Honduras|EC:Équateur|PY:Paraguay|BO:Bolivie|JM:Jamaïque|LK:Sri Lanka|MN:Mongolie|UZ:Ouzbékistan|AZ:Azerbaïdjan|"
    "RS:Serbie|LB:Liban|IQ:Irak|ZM:Zambie|CW:Curaçao|BS:Bahamas|BB:Barbade|TT:Trinité-et-Tobago|GI:Gibraltar|MU:Maurice|XX:Autres").split("|"))
# nature des lignes obligataires : (catégorie d'actif, émetteur) des déclarations N-PORT -> libellé
BOND = (("ABS-MBS", None, "Créances hypothécaires"), ("ABS", None, "Titres adossés à des actifs"), (None, "UST", "Trésor américain"),
        (None, "USGSE", "Agences publiques américaines"), (None, "USGA", "Agences publiques américaines"), (None, "MUN", "Collectivités américaines"),
        (None, "NUSS", "États hors États-Unis"), (None, "CORP", "Entreprises"))
LEI = re.compile(r"^(?!0{10})[A-Z0-9]{18}\d{2}$")


def listed():
    return EV.load(LIST)


# ---------------------------------------------------------------- déclarations N-PORT (SEC)
def find_filings(need, scan, fund_map, deadline):
    """Dernier dépôt NPORT-P de chaque série. scan garde ce qui a été lu : {cik: {"seen": date du dernier dépôt lu, "last": {série: [dépôt, date]}}}.
    Les dépôts d'un même gestionnaire sont nombreux (une série par dépôt) : seul l'en-tête, très court, est lu pour reconnaître la série."""
    by = defaultdict(set)
    for t in need:
        if t in fund_map:
            by[str(fund_map[t][0])].add(fund_map[t][1])
    for cik, series in sorted(by.items()):
        st = scan.setdefault(cik, {"seen": "", "last": {}})
        r = S.get(f"https://data.sec.gov/submissions/CIK{int(cik):010d}.json")
        if not r:
            continue
        f = r.json()["filings"]["recent"]
        new = [(a, d) for k, d, a in zip(f["form"], f["filingDate"], f["accessionNumber"])
               if k == "NPORT-P" and (d >= st["seen"] or series - set(st["last"]))][:600]

        def head(x):
            z = S.get(f"https://www.sec.gov/Archives/edgar/data/{cik}/{x[0].replace('-', '')}/{x[0]}-index-headers.html")
            m = re.search(r"S\d{9}", z.text) if z else None
            return x, m and m.group(0)
        known = {v[0] for v in st["last"].values()}
        new = [x for x in new if x[0] not in known]
        missing, done = set(series) - set(st["last"]), True
        for i in range(0, len(new), 48):
            if time.time() > deadline or (i and not missing and new[i][1] < st["seen"]):
                done = time.time() <= deadline
                break
            with ThreadPoolExecutor(6) as ex:
                for x, s in ex.map(head, new[i:i + 48]):
                    if s in series and (s not in st["last"] or x[1] > st["last"][s][1]):
                        st["last"][s] = list(x)
                        missing.discard(s)
            if not missing and not st["seen"]:
                break  # première lecture : les dépôts sont triés du plus récent au plus ancien
        if done and f["filingDate"]:
            st["seen"] = max(f["filingDate"])
    return scan


def _f(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def parse_nport(xml):
    """Déclaration -> {per, n, eq: [[nom, isin, cusip, lei, poids %, pays, devise]], bd: {nature: poids}, bc: {pays: poids}, cash, oth}.
    Les poids sont ceux du dépôt (en % de l'actif net). Placements de trésorerie et garanties de prêts de titres à part."""
    root = etree.fromstring(xml)
    ln = lambda e: etree.QName(e).localname if isinstance(e.tag, str) else ""
    per = next((e.text for e in root.iter() if ln(e) == "repPdDate"), None)
    eq, bd, bc, cash, oth = [], Counter(), Counter(), 0.0, 0.0
    n = 0
    for h in root.iter():
        if ln(h) != "invstOrSec":
            continue
        n += 1
        o, isin = {}, None
        for e in h.iter():
            k = ln(e)
            if k == "isin":
                isin = e.get("value")
            elif k in ("assetConditional", "issuerConditional", "currencyConditional"):
                o.setdefault({"assetConditional": "assetCat", "issuerConditional": "issuerCat", "currencyConditional": "curCd"}[k],
                             e.get("assetCat") or e.get("issuerCat") or e.get("curCd"))
            elif k and k not in o:
                o[k] = (e.text or "").strip()
        w, cat, iss = _f(o.get("pctVal")), o.get("assetCat") or "", o.get("issuerCat") or ""
        if cat in ("EC", "EP") and o.get("payoffProfile") != "Short":
            if w > 0:
                nm = o.get("name") if o.get("name") not in (None, "", "N/A") else o.get("title")
                eq.append([nm or "", isin or "", o.get("cusip") or "", o.get("lei") or "", round(w, 6), o.get("invCountry") or "", o.get("curCd") or ""])
        elif cat in ("DBT", "LON") or cat.startswith("ABS") or (cat == "STIV" and iss in ("UST", "USGA", "USGSE", "MUN", "NUSS", "CORP")):
            lab = next((l for a, b, l in BOND if (a is None or cat.startswith(a)) and (b is None or b == iss)), "Autres obligations")
            bd[lab] += w
            bc[o.get("invCountry") or "XX"] += w
        elif cat == "STIV":
            cash += w
        else:
            oth += w
    return {"per": per, "n": n, "eq": eq, "bd": {k: round(v, 4) for k, v in bd.items()}, "bc": {k: round(v, 4) for k, v in bc.items()},
            "cash": round(cash, 4), "oth": round(oth, 4)}


def collect_holdings(L, prev, deadline):
    r = S.get("https://www.sec.gov/files/company_tickers_mf.json")
    fund_map = {x[3]: (x[0], x[1]) for x in r.json()["data"]} if r else {k: tuple(v) for k, v in (prev.get("map") or {}).items()}
    need = [t for t, v in L.items() if v["z"] == "US" and t in fund_map]
    scan = find_filings(need, prev.get("scan") or {}, fund_map, deadline)
    items = dict(prev.get("items") or {})
    for t in need:
        cik, ser = fund_map[t]
        last = (scan.get(str(cik)) or {}).get("last", {}).get(ser)
        if not last or (items.get(t) or {}).get("acc") == last[0]:
            continue
        if time.time() > deadline:
            S.log("Compositions : temps imparti écoulé, suite à la prochaine mise à jour")
            break
        d = S.get(f"https://www.sec.gov/Archives/edgar/data/{cik}/{last[0].replace('-', '')}/primary_doc.xml")
        if d:
            try:
                items[t] = dict(parse_nport(d.content), acc=last[0], filed=last[1])
            except etree.XMLSyntaxError:
                S.log(f"  {t} : déclaration illisible")
    return {"scan": scan, "map": {t: list(fund_map[t]) for t in need}, "items": {t: v for t, v in items.items() if t in L}}


# ---------------------------------------------------------------- cours et fiche
def fund_info(t):
    import yfinance as yf
    for k in range(3):
        try:
            y = yf.Ticker(t)
            i = y.info or {}
            if not (i.get("longName") or i.get("shortName")):
                raise ValueError("vide")
            out = {"ccy": i.get("currency"), "aum": i.get("totalAssets"), "fee": i.get("netExpenseRatio"), "inc": i.get("fundInceptionDate")}
            try:
                f = y.funds_data
                out["sec"] = {SECT[a]: round(float(b), 4) for a, b in (f.sector_weightings or {}).items() if a in SECT and b}
                h = f.top_holdings
                out["top"] = [[str(s), str(r["Name"]), round(float(r["Holding Percent"]), 6)] for s, r in h.iterrows()] if h is not None else []
            except Exception:  # pas de fiche de fonds (ETC, trusts)
                pass
            return t, out
        except Exception:
            time.sleep(2 * (k + 1))
    return t, None


def month_series(df):
    """Cours mensuels non ajustés des dividendes -> {"m0": "AAAA-MM", "c": [cours ou None], "d": [[rang, dividende]]} ; None sous 13 mois."""
    import valhist as VH
    cl, (dv, _) = VH.monthly_closes(df), EV.months(df)
    if len(cl) < 13:
        return None
    k = lambda m: int(m[:4]) * 12 + int(m[5:]) - 1
    last = max(cl, key=k)
    first = max(k(min(cl, key=k)), k(last) - YEARS * 12)
    c = [None] * (k(last) - first + 1)
    for m, v in cl.items():
        if k(m) >= first:
            c[k(m) - first] = float(f"{v:.5g}")
    return {"m0": f"{first // 12}-{first % 12 + 1:02d}", "c": c,
            "d": [[k(m) - first, v] for m, v in sorted((dv or {}).items()) if first <= k(m) <= k(last)]}


def collect_prices(L, prev, companies):
    import update_data as U
    syms = list(L)
    hist = U.download_history(syms + [v["bench"] for v in U.INDICES.values()])
    weekly = U.download_weekly(syms)
    spl = U.split_history(syms, hist, weekly, {k: v.get("spl") for k, v in (prev.get("items") or {}).items()})
    out = {}
    with ThreadPoolExecutor(4) as ex:
        infos = dict(ex.map(fund_info, syms))
    got = 0
    for t in syms:
        old = (prev.get("items") or {}).get(t) or {}
        b = hist.get(U.INDICES["SP500" if L[t]["z"] == "US" else "STOXX600"]["bench"])
        tc = U.technicals(hist.get(t), b["Close"] if b is not None and "Close" in b else None, weekly.get(t))
        o = {"info": infos.get(t) or old.get("info"), "dvr": EV.recent(hist.get(t)) or old.get("dvr") or [], "spl": spl.get(t) or None}
        if tc:  # cours et graphique hors dividendes ; performances dividendes réinvestis, comme annoncé sur la fiche
            tr = U.total_returns(hist.get(t))
            tc.update({k: tr.get(k) for k in PX if k.startswith("perf_")})
        got += bool(tc)
        o["px"] = {k: tc[k] for k in PX if k in tc} if tc else old.get("px")
        out[t] = o
    mo = EV.load(MONTHLY)
    if time.time() - (mo.get("updated") or 0) > MONTHLY_AGE * 86400 or set(syms) - set(mo.get("items") or {}):
        old = mo.get("items") or {}
        ref = [c + "USD=X" for c in FX] + sorted(TR_INDEX.values())
        mo = {"updated": time.time(), "day": time.strftime("%Y-%m-%d"), "items": collect_monthly(syms + companies + ref, old)}
        U.save_json(MONTHLY, mo)
    SRC.mark("etf", got)
    return {"items": out}


PX = ("last_px", "last_date", "chg_1d", "perf_1w", "perf_1m", "perf_3m", "perf_6m", "perf_ytd", "perf_1y", "volatility", "max_dd", "from_high",
      "spark", "chart")


def collect_monthly(syms, old):
    import update_data as U
    U.log(f"Cours mensuels de {len(syms)} titres (simulateur)…")
    out = {s: old[s] for s in syms if s in old}
    for i in range(0, len(syms), 100):
        for k in range(3):
            try:
                got = U.P.history(syms[i:i + 100], period="max", interval="1mo", adjusted=False)
                out.update({s: m for s, m in ((s, month_series(df)) for s, df in got.items()) if m})
                break
            except Exception as e:
                U.log("  nouvel essai", e)
                time.sleep(5 * (k + 1))
    return out


def collect(budget=15):
    import update_data as U
    deadline = time.time() + budget * 60
    L, prev = listed(), EV.load(OUT)
    comp = [c["id"] for c in EV.load(U.MAIN_JSON).get("companies", [])]
    d = collect_prices(L, prev, comp)
    d["updated"] = time.time()
    U.save_json(OUT, d)
    U.log(f"ETF : {sum(1 for v in d['items'].values() if v.get('px'))}/{len(L)} avec des cours")
    h = collect_holdings(L, EV.load(HOLD), deadline)
    U.save_json(HOLD, h)
    SRC.mark("etf_hold", len(h["items"]) if S.NET[0] else 0, S.NET)
    U.log(f"ETF : {len(h['items'])} compositions (SEC, N-PORT)")


# ---------------------------------------------------------------- mise en forme pour le site
def rank_of(m, ym):
    """Rang du mois « AAAA-MM » dans la série."""
    return (int(ym[:4]) - int(m["m0"][:4])) * 12 + int(ym[5:7]) - int(m["m0"][5:7])


def fresh(m, px, day, upto):
    """Série mensuelle dont le dernier point est la dernière clôture connue. Un écart de plus de 35 % avec le dernier point
    lu trahit une division d'action : la série est alors laissée telle quelle, arrêtée à sa date de lecture."""
    i, c = rank_of(m, day), list(m["c"])
    if px and len(c) - 1 <= i <= len(c) and c[-1] and abs(px / c[-1] - 1) < .35:
        c[i:] = [px]
        return dict(m, c=c, e=day)
    return dict(m, e=upto)


def usd_at(fx, cur, ym):
    s = fx.get(cur)
    if not s:
        return None
    i = min(rank_of(s, ym), len(s["c"]) - 1)
    return s["c"][i] if i >= 0 else None


def mixed(vals, yms, fx, gap):
    """Rangs des cours donnés par la source dans une autre devise (Londres, Francfort). Deux cas seulement, pour ne pas écarter
    un vrai mouvement :
    - « gap » points au plus, encadrés par deux sauts opposés égaux au taux livre/dollar ou euro/dollar (à 5 % près, 8 % pour un saut de plus de 30 %, impossible à confondre avec
      une secousse de marché ordinaire), le cours
      retrouvant ensuite son niveau (15 %) : ces points sont écartés ;
    - un saut jamais annulé, supérieur à 1,4 et égal au taux à 4 % près : tout ce qui précède est écarté."""
    k = [i for i, v in enumerate(vals) if v]

    def near(a, b, tol, least):  # sens du saut s'il vaut le taux de change, sinon 0
        x = vals[b] / vals[a]
        for cur in ("GBP", "EUR"):
            g = usd_at(fx, cur, yms[b])
            y = max(x, 1 / x)
            if g and g > least and abs(y / g - 1) < (tol if tol < .05 or y > 1.3 else .05):
                return 1 if x > 1 else -1
        return 0
    bad, n = set(), 0
    while n < len(k) - 2:
        s = near(k[n], k[n + 1], .08, 1.2)
        hit = s and next((m for m in range(n + 2, min(n + 2 + gap, len(k)))
                          if near(k[m - 1], k[m], .08, 1.2) == -s and abs(vals[k[m]] / vals[k[n]] - 1) < .15), None)
        if hit:
            bad.update(k[n + 1:hit])
            n = hit
        else:
            n += 1
    k = [i for i in k if i not in bad]
    cut = max((b for a, b in zip(k, k[1:]) if near(a, b, .04, 1.35) and max(vals[b] / vals[a], vals[a] / vals[b]) > 1.4), default=0)
    return bad | set(range(cut))


def clean_month(m, fx):
    """Série mensuelle sans les mois donnés dans une autre devise ; le début de la série est coupé s'il est écarté."""
    k0 = int(m["m0"][:4]) * 12 + int(m["m0"][5:]) - 1
    yms = [f"{(k0 + i) // 12}-{(k0 + i) % 12 + 1:02d}" for i in range(len(m["c"]))]
    bad = mixed(m["c"], yms, fx, 1)
    if not bad:
        return m
    c = [None if i in bad else v for i, v in enumerate(m["c"])]
    s = next((i for i, v in enumerate(c) if v), None)
    return None if s is None else {"m0": yms[s], "c": c[s:], "d": [[i - s, v] for i, v in m["d"] if i >= s]}


def clean_chart(ch, fx, floor, mult):
    """Bougies d'un ETF européen : séances dans une autre devise retirées, mèches aberrantes ramenées au corps de la bougie
    (écart au corps supérieur à « floor » et à « mult » fois l'écart médian)."""
    from datetime import date, timedelta
    d0 = date.fromisoformat(ch["d0"])
    bad = mixed(ch["c"], [(d0 + timedelta(days=x)).isoformat()[:7] for x in ch["dt"]], fx, 3)
    n = len(ch["c"])
    out = {k: [x for i, x in enumerate(v) if i not in bad] if isinstance(v, list) and len(v) == n else v for k, v in ch.items()}
    up = [h / max(o, c) - 1 if h and o and c else 0 for h, o, c in zip(out["h"], out["o"], out["c"])]
    dn = [min(o, c) / l - 1 if l and o and c else 0 for l, o, c in zip(out["l"], out["o"], out["c"])]
    med = lambda a: sorted(a)[len(a) // 2] if a else 0
    lu, ld = max(floor, mult * med(up)), max(floor, mult * med(dn))
    out["h"] = [max(o, c) if x > lu else h for h, o, c, x in zip(out["h"], out["o"], out["c"], up)]
    out["l"] = [min(o, c) if x > ld else l for l, o, c, x in zip(out["l"], out["o"], out["c"], dn)]
    return out


def total_return(m, months, end=None):
    """Performance annualisée, dividendes réinvestis, sur « months » mois pleins jusqu'au rang « end » compris (dernier mois
    terminé) ; None si l'historique est trop court."""
    c, end = m["c"], len(m["c"]) - 1 if end is None else end
    if end >= len(c) or end - months < 0 or c[end] is None or c[end - months] is None:
        return None
    c = list(c)
    for i in range(end - months, end):  # mois sans cours : dernier cours connu
        if c[i] is None:
            c[i] = c[i - 1]
    dv, v = dict(m["d"]), 1.0
    for i in range(end - months + 1, end + 1):
        v *= (c[i] + dv.get(i, 0)) / c[i - 1]
    return round(v ** (12 / months) - 1, 5)


def lei_of(items):
    """{isin: LEI} d'après l'ensemble des déclarations : réunit un titre et son certificat américain (TSMC, ASML…) et les classes d'actions.
    Un LEI porté par des pays différents à tort (celui d'un dépositaire) est écarté : plus de six titres distincts."""
    votes, by = defaultdict(Counter), defaultdict(set)
    for v in items.values():
        for nm, isin, cu, lei, *_ in v["eq"]:
            if isin and LEI.match(lei):
                votes[isin][lei] += 1
                by[lei].add(isin)
    return {i: c.most_common(1)[0][0] for i, c in votes.items() if len(by[c.most_common(1)[0][0]]) <= 6}


def holdings(hold, companies, cusips):
    """Compositions -> ({etf: {per, filed, n, cov, r: [[clé, nom, id du screener ou 0, poids, pays]], ccy, ctry, bd}} ; une ligne par société."""
    items = hold.get("items") or {}
    by_isin = {c["isin"]: c["id"] for c in companies if c.get("isin")}
    by_sym = {F13.sym(c["id"]): c["id"] for c in companies if c.get("index") == "SP500"}
    lei = lei_of(items)
    sid = {}
    for v in items.values():
        for nm, isin, cu, *_ in v["eq"]:
            k = lei.get(isin) or isin or cu or nm
            s = by_isin.get(isin) or by_sym.get((cusips.get(cu) or ("", ""))[1])
            if s:
                sid.setdefault(k, Counter())[s] += 1
    main = {k: sorted(s.items(), key=lambda z: (-z[1], z[0]))[0][0] for k, s in sid.items()}
    alias = {i: main[k] for k, s in sid.items() for i in s if i != main[k]}
    keys, out = {}, {}
    for t, v in items.items():
        g, ccy, ctry = {}, Counter(), Counter()
        for nm, isin, cu, _, w, cc, cur in v["eq"]:
            k = lei.get(isin) or isin or cu or nm
            x = g.setdefault(k, [nm, 0.0, cc, 0.0])
            if w > x[3]:
                x[0], x[2], x[3] = nm, cc, w
            x[1] += w
            ccy[cur or "XX"] += w
            ctry[cc or "XX"] += w
        ctry.update(v["bc"])
        rows = []
        for k, (nm, w, cc, _) in sorted(g.items(), key=lambda z: -z[1][1]):
            rows.append([keys.setdefault(k, len(keys)), nm.strip(), main.get(k, 0), round(w, 4), cc])
        share = sum(r[3] for r in rows) / 100
        pc = lambda c: [[k, round(x, 2)] for k, x in c.most_common() if x >= 0.005]
        cn = Counter()
        for k, x in ctry.items():
            cn[CTRY.get(k, CTRY["XX"])] += x
        out[t] = {"per": v["per"], "filed": v["filed"], "n": len(rows), "cov": round(share, 4), "r": rows, "ctry": pc(cn)}
        if rows:
            out[t]["ccy"] = pc(ccy)
        if v["bd"] and sum(v["bd"].values()) > 5:
            out[t]["bd"] = pc(Counter(v["bd"]))
    return out, alias


def attach(companies, data=None, hold=None, monthly=None, chars=None, f13=None):
    """-> (sociétés avec « mo », liste des ETF, compositions complètes {ETF: {per, r}}, taux de change mensuels, classes d'actions réunies {GOOGL: GOOG})."""
    data = EV.load(OUT) if data is None else data
    hold = EV.load(HOLD) if hold is None else hold
    mfile = EV.load(MONTHLY) if monthly is None else monthly
    monthly, upto = mfile.get("items") or {}, mfile.get("day") or ""
    fx = {c: {"m0": monthly[c + "USD=X"]["m0"], "c": monthly[c + "USD=X"]["c"]} for c in FX if c + "USD=X" in monthly}
    L = listed() if chars is None else chars
    monthly = {k: (clean_month(m, fx) if (L.get(k) or {}).get("z") == "EU" else m) for k, m in monthly.items()}
    monthly = {k: m for k, m in monthly.items() if m}
    f13 = EV.load(F13.OUT) if f13 is None else f13
    H, alias = holdings(hold, companies, f13.get("cusips") or {})
    out = []
    ids = {c["id"] for c in companies}
    for t, v in L.items():
        it = (data.get("items") or {}).get(t) or {}
        px, info = it.get("px"), it.get("info") or {}
        if not px or t in ids:
            continue
        twin = v.get("twin") if v.get("twin") in H else None
        h = H.get(t)
        own = h if h and (h["r"] or h.get("bd")) else None
        e = {"id": t, "ticker": re.sub(r"\.\w+$", "", t), "name": v["n"], "etf": 1, "z": v["z"], "index": "SP500" if v["z"] == "US" else "STOXX600",
             "cat": v["cat"], "px_ccy": info.get("ccy"), "currency": info.get("ccy")}
        for k in ("reg", "idx", "dom", "dis", "pea", "isin", "etc", "src"):
            if v.get(k):
                e[k] = v[k]
        if v.get("d") and v.get("src"):
            e["src_d"] = v["d"]
        # réplication : document de l'émetteur, sinon la déclaration SEC (le fonds détient bien les titres)
        e["rep"] = v.get("rep") or ("P" if own and own["cov"] + sum(x for _, x in own.get("bd") or []) / 100 >= FULL else None)
        if not v.get("dis") and v["z"] == "US" and it.get("dvr"):
            e["dis"] = "D"
        fee = v.get("fee") if v.get("fee") is not None else info.get("fee")
        e["fee"] = round(fee / 100, 6) if fee else None
        # encours : valeur du jour du fournisseur ; si elle contredit le document officiel (unité ou part différente), le document
        a, off, cc = info.get("aum"), v.get("aum"), v.get("aum_c") or ("USD" if v["z"] == "US" else None)
        if off and not (a and abs(a / (off * 1e6) - 1) < .2):
            e["aum"], e["aum_c"], e["aum_d"] = off * 1e6, cc, v.get("d")
        elif a and cc:
            e["aum"], e["aum_c"] = float(a), cc
        e.update(px)
        if v["z"] == "EU" and px.get("chart"):
            ch = clean_chart(px["chart"], fx, .03, 4)
            if ch.get("w"):
                ch["w"] = clean_chart(ch["w"], fx, .10, 6)
            if ch.get("p"):
                ch["p"] = clean_chart(ch["p"], fx, .03, 4)
            e["chart"] = ch
        m = monthly.get(t)
        if m:
            e["mo"] = m = fresh(m, px["last_px"], px["last_date"], upto)
            end = rank_of(m, px["last_date"]) - 1  # dernier mois terminé
            for n in (3, 5, 10):
                e[f"perf_{n}y"] = total_return(m, n * 12, end)
            tr = monthly.get(TR_INDEX.get(v.get("idx")))
            if tr and v["z"] == "US" and e["perf_5y"] is not None:
                b = total_return(tr, 60, rank_of(tr, px["last_date"]) - 1)
                e["td5"] = round(e["perf_5y"] - b, 5) if b is not None else None
        dv = it.get("dvr") or []
        lim = f"{int(px['last_date'][:4]) - 1}{px['last_date'][4:]}"
        s12 = sum(x for d, x in dv if d > lim)
        if dv and px.get("last_px"):
            e["div_yield"] = round(s12 / px["last_px"], 5)
            e["dvr"] = dv[:12]
        if it.get("spl"):
            e["spl"] = it["spl"]
        if twin:
            e["twin"] = twin
        elif own:
            e["own"] = 1
        ref = (data["items"].get(twin) or {}).get("info") or {} if twin and v.get("rep") == "S" else info
        if v.get("rep") != "S" or twin:  # réplication synthétique sans référence : le panier détenu n'est pas l'indice
            if ref.get("sec") and v["cat"] not in ("Obligations", "Monétaire"):
                e["sec"] = sorted(([k, round(x * 100, 2)] for k, x in ref["sec"].items()), key=lambda z: -z[1])
            if not twin and not own and info.get("top"):
                e["top"] = [[n, s if s in ids else 0, round(w * 100, 2)] for s, n, w in info["top"]]
        src = own or (H.get(twin) if twin else None)
        if src:  # résumé affiché sur la fiche
            e["hs"] = dict({k: src[k] for k in ("per", "filed", "n", "cov", "ctry", "ccy", "bd") if k in src}, r=[r[1:] for r in src["r"][:TOPN]])
        e["full"] = 1 if src and src["r"] and src["cov"] >= FULL else 0
        out.append(e)
    full = {e["id"] for e in out if e.get("own") and e["full"]} | {e["twin"] for e in out if e.get("twin") and e["full"]}
    companies = [dict(c, mo=fresh(monthly[c["id"]], c.get("last_px"), c.get("last_date") or upto, upto)) if c["id"] in monthly else c for c in companies]
    return companies, out, {t: {"per": H[t]["per"], "r": [r[:4] for r in H[t]["r"]]} for t in full}, fx, alias


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget", type=float, default=15, help="minutes pour les compositions")
    collect(ap.parse_args().budget)
