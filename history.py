"""Historique long des comptes (jusqu'à 20 exercices + 80 trimestres, selon ce qui est publié).

- Sociétés américaines : API « companyfacts » de la SEC (XBRL de tous les 10-K / 10-Q depuis ~2009).
- Sociétés européennes (et repli) : états financiers Yahoo Finance (4-5 exercices, 5-6 trimestres),
  complétés par les exercices plus anciens lus dans les rapports ESEF (voir esef.py, data/cache/esef/hist).

Écrit data/history.json : {updated, items: {id: {src, cur, A: {y:[...], <clé>:[...]}, Q: {...}}}}
Montants convertis en USD au cours de change du jour (comme le reste du site).
"""
import datetime as dt
import gzip
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import hist_rules as HR
import segments as S  # requêtes SEC (limite de débit, User-Agent générique)
import sources as SRC

CACHE = "data/cache/hist"
OUT = "data/history.json"
TTL = 6 * 86400
NY, NQ = 21, 80  # 21 exercices (20 croissances) et 20 ans de trimestres, si publiés

# clé -> concepts us-gaap, par ordre de priorité
FLOW = {
    "rev": ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "SalesRevenueNet",
            "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueGoodsNet", "SalesRevenueServicesNet",
            "RevenuesNetOfInterestExpense", "RegulatedAndUnregulatedOperatingRevenue", "ElectricUtilityRevenue"],
    "cogs": ["CostOfRevenue", "CostOfGoodsAndServicesSold", "CostOfGoodsSold", "CostOfServices",
             "CostOfGoodsAndServiceExcludingDepreciationDepletionAndAmortization"],
    "gp": ["GrossProfit"],
    "rd": ["ResearchAndDevelopmentExpense", "ResearchAndDevelopmentExpenseExcludingAcquiredInProcessCost",
           "ResearchAndDevelopmentExpenseSoftwareExcludingAcquiredInProcessCost",
           "TechnologyAndInfrastructureExpense", "TechnologyAndContentExpense"],  # intitulés d'Amazon
    "sga": ["SellingGeneralAndAdministrativeExpense"],
    "sm": ["SellingAndMarketingExpense", "SellingExpense", "MarketingExpense"],
    "ga": ["GeneralAndAdministrativeExpense"],
    "op": ["OperatingIncomeLoss"],
    "int": ["InterestExpense", "InterestExpenseNonoperating", "InterestExpenseDebt"],
    "tax": ["IncomeTaxExpenseBenefit"],
    "ni": ["NetIncomeLoss", "NetIncomeLossAvailableToCommonStockholdersBasic", "ProfitLoss"],
    "da": ["DepreciationDepletionAndAmortization", "DepreciationAmortizationAndAccretionNet",
           "DepreciationAndAmortization", "DepreciationDepletionAndAmortizationPropertyPlantAndEquipment", "Depreciation"],
    "ocf": ["NetCashProvidedByUsedInOperatingActivities", "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"],
    "capex": ["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets",
              "PaymentsForCapitalImprovements", "PaymentsToAcquireOtherPropertyPlantAndEquipment"],
    "sbc": ["ShareBasedCompensation", "AllocatedShareBasedCompensationExpense"],
    "buyback": ["PaymentsForRepurchaseOfCommonStock"],
    "div": ["PaymentsOfDividendsCommonStock", "PaymentsOfDividends"],
    "acq": ["PaymentsToAcquireBusinessesNetOfCashAcquired"],
}
PER_SHARE = {"eps": ["EarningsPerShareDiluted", "EarningsPerShareBasicAndDiluted", "EarningsPerShareBasic"],
             "dps": ["CommonStockDividendsPerShareDeclared", "CommonStockDividendsPerShareCashPaid"]}
SHARES = {"sh": ["WeightedAverageNumberOfDilutedSharesOutstanding", "WeightedAverageNumberOfShareOutstandingBasicAndDiluted"]}
STOCK = {
    "assets": ["Assets"],
    "eq": ["StockholdersEquity", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"],
    "cash": ["CashAndCashEquivalentsAtCarryingValue", "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents", "Cash"],
    "debt": ["LongTermDebt", "LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities", "DebtLongtermAndShorttermCombinedAmount"],
    "ltd": ["LongTermDebtNoncurrent", "LongTermDebtAndCapitalLeaseObligations"],
    "std": ["LongTermDebtCurrent", "DebtCurrent", "ShortTermBorrowings"],
    "gw": ["Goodwill"],
    "inv": ["InventoryNet"],
}
Q_KEYS = ["rev", "gp", "op", "ni", "rd", "sga", "sm", "ga", "cogs", "ocf", "capex", "eps", "sbc", "buyback", "div"]


def days(a, b):
    return (dt.date.fromisoformat(b) - dt.date.fromisoformat(a)).days


def label(end):
    """Exercice nommé d'après sa date de clôture (un exercice clos début janvier compte pour l'année d'avant)."""
    d = dt.date.fromisoformat(end) - dt.timedelta(days=20)
    return d.year


def entries(facts, concept, unit):
    for tax in ("us-gaap", "ifrs-full"):
        u = ((facts.get(tax) or {}).get(concept) or {}).get("units") or {}
        if unit in u:
            # comptes seulement : le document d'assemblée générale (DEF 14A) reprend le bénéfice en millions et, déposé après, l'emporterait
            return [e for e in u[unit] if not str(e.get("form", "")).startswith(("DEF", "PRE"))]
    return []


def annual_flows(facts, concepts, unit="USD"):
    """{end: (start, val)} pour les durées d'environ 1 an tirées des rapports annuels, valeur la plus récente."""
    out = {}
    for c in concepts:
        best = {}
        for e in entries(facts, c, unit):
            if not e.get("start") or not str(e.get("form", "")).startswith(("10-K", "20-F", "40-F")):
                continue
            if not 340 <= days(e["start"], e["end"]) <= 380:
                continue
            k = e["end"]
            if k not in best or e["filed"] > best[k][2]:
                best[k] = (e["start"], e["val"], e["filed"])
        for k, v in best.items():
            # priorité au premier concept, mais un concept plus bas complète les exercices manquants
            if not any(abs(days(k, o)) <= 10 for o in out):
                out[k] = v[:2]
    return out


def all_durations(facts, concepts, unit="USD"):
    """Toutes les durées (start, end) -> val, valeur déposée la plus récente, premier concept prioritaire."""
    out = {}
    for c in concepts:
        cur = {}
        for e in entries(facts, c, unit):
            if not e.get("start"):
                continue
            k = (e["start"], e["end"])
            if k not in cur or e["filed"] > cur[k][1]:
                cur[k] = (e["val"], e["filed"])
        for k, v in cur.items():
            out.setdefault(k, v[0])
    return out


def instants(facts, concepts, unit="USD"):
    out = {}
    for c in concepts:
        cur = {}
        for e in entries(facts, c, unit):
            if e.get("start"):
                continue
            k = e["end"]
            if k not in cur or e["filed"] > cur[k][1]:
                cur[k] = (e["val"], e["filed"])
        for k, v in cur.items():
            out.setdefault(k, v[0])
    return out


def near(d, end, tol=10):
    if end in d:
        return d[end]
    for k, v in d.items():
        if abs(days(k, end)) <= tol:
            return v
    return None


def quarterly(durs, fys):
    """Trimestres : valeurs de 3 mois publiées, sinon différences de cumuls depuis le début de l'exercice."""
    q = {}
    for (s, e), v in durs.items():
        if 80 <= days(s, e) <= 100:
            q[e] = v
    for fs, fe in fys:
        cum = sorted(((e, v) for (s, e), v in durs.items() if abs(days(s, fs)) <= 6 and days(fs, e) <= days(fs, fe) + 6
                      and days(s, e) >= 80), key=lambda x: x[0])
        prev_e, prev_v = None, 0.0
        for e, v in cum:
            if prev_e is not None and not 80 <= days(prev_e, e) <= 100:
                prev_e, prev_v = e, v
                continue
            if not any(abs(days(e, k)) <= 6 for k in q):
                q[e] = v - prev_v
            prev_e, prev_v = e, v
    return q


SPLIT_F = [2, 3, 4, 5, 6, 7, 8, 10, 15, 20, 25, 30, 40, 50]


def split_events(facts):
    """[(date de dépôt, facteur)] : même période publiée deux fois avec un BPA divisé par un facteur de division."""
    ev, rev = {}, {}
    for c in PER_SHARE["eps"][:1] + SHARES["sh"][:1]:
        unit = "USD/shares" if c.startswith("Earnings") else "shares"
        per = {}
        for e in entries(facts, c, unit):
            if e.get("start") and e.get("val"):
                per.setdefault((e["start"], e["end"]), []).append((e["filed"], e["val"]))
        for vals in per.values():
            vals.sort()
            for (f0, v0), (f1, v1) in zip(vals, vals[1:]):
                if v0 == 0 or v1 == 0 or (v0 > 0) != (v1 > 0):
                    continue
                r = v0 / v1 if unit != "shares" else v1 / v0
                for f in SPLIT_F:
                    if abs(r / f - 1) < 0.04:
                        ev.setdefault((f1, f), (f1, f))
                    elif f >= 3 and abs(r * f - 1) < 0.04:  # regroupement d'actions (ex. GE 1 pour 8 en 2021)
                        rev.setdefault(unit, []).append((f1, 1 / f))
    # un regroupement n'est retenu que s'il apparaît à la fois sur le BPA et sur le nombre d'actions
    for f1, k in rev.get("USD/shares", []):
        if any(abs(k2 - k) < 1e-9 and abs(days(f2, f1)) < 400 for f2, k2 in rev.get("shares", [])):
            ev.setdefault((f1, k), (f1, k))
    # une même division apparaît dans plusieurs dépôts : garder le plus ancien, à 400 jours près
    merged = []
    for f, k in sorted(ev.values()):
        if any(k == k2 and abs(days(f2, f)) < 400 for f2, k2 in merged):
            continue
        merged.append((f, k))
    return merged


def annual_filed(facts, concepts, unit):
    out = {}
    for c in concepts:
        for e in entries(facts, c, unit):
            if e.get("start") and str(e.get("form", "")).startswith(("10-K", "20-F", "40-F")) and 340 <= days(e["start"], e["end"]) <= 380:
                if e["end"] not in out or e["filed"] > out[e["end"]]:
                    out[e["end"]] = e["filed"]
        if out:
            return out
    return out


def adj(v, filed, splits, op):
    if v is None or not filed:
        return v
    f = 1
    for d, k in splits:
        if d > filed:
            f *= k
    return v / f if op == "div" else v * f


def revenue(facts, ends, A):
    """CA total : par exercice, la plus grande valeur parmi les étiquettes de chiffre d'affaires (certaines sociétés
    publient aussi des sous-totaux sous « Revenues »), puis contrôles de cohérence."""
    per = []
    for c in FLOW["rev"]:
        af = annual_flows(facts, [c])
        per.append((c, {k: v[1] for k, v in af.items()}))
    out, tags = [], []
    for e in ends:
        best = max(((near(d, e), c) for c, d in per if near(d, e) is not None), default=(None, None))
        out.append(best[0])
        tags.append(best[1])
    for i, v in enumerate(out):
        if v is None:
            continue
        floor = max([x for x in (A["op"][i], A["ni"][i], A["gp"][i]) if x is not None] or [0])
        if v < floor * 0.999:
            out[i] = None  # CA inférieur au résultat : sous-total
        elif i and out[i - 1] and tags[i] != tags[i - 1] and v < 0.4 * out[i - 1]:
            out[i] = None  # changement d'étiquette avec chute brutale
    return out


def rev_breaks(facts, ends, rev):
    """Ruptures de périmètre (scission, fusion) : exercice retraité dans un rapport ultérieur (voir hist_rules)."""
    ents = []
    for c in FLOW["rev"]:
        ents += [e for e in entries(facts, c, "USD") if e.get("start") and e.get("accn")
                 and str(e.get("form", "")).startswith(("10-K", "20-F", "40-F")) and 340 <= days(e["start"], e["end"]) <= 380]

    def of_year(i):
        return [e for e in ents if abs(days(e["end"], ends[i])) <= 10]

    def latest_filing_of(i):
        es = of_year(i)
        return max(es, key=lambda e: e["filed"])["accn"] if es else None

    def value_in_filing(f, i):
        vs = [e["val"] for e in of_year(i) if e["accn"] == f]
        return max(vs) if vs else None

    return HR.restated_breaks([label(e) for e in ends], rev, latest_filing_of, value_in_filing)


SEC_V = 5  # version du cache SEC (5 : sans les documents d'assemblée générale ; 2 : ruptures de périmètre ; 3 : 20 ans, trimestres longs ; 4 : regroupements)


def sec_company(cik):
    path = os.path.join(CACHE, f"sec_{cik}.json")
    if os.path.exists(path) and time.time() - os.path.getmtime(path) < TTL:
        d = json.load(open(path))
        if d is None or d.get("v") == SEC_V:
            return d
    r = S.get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json")
    if not r:
        return None
    facts = r.json().get("facts") or {}
    d = from_facts(facts)
    json.dump(d, open(path, "w"), separators=(",", ":"))
    return d


def from_facts(facts):
    # exercices : dates de clôture des chiffres d'affaires / résultats annuels
    base = {}
    for key in ("rev", "ni", "op", "ocf"):
        for e, (s, v) in annual_flows(facts, FLOW[key]).items():
            if not any(abs(days(e, k)) <= 10 for k in base):
                base[e] = s
    ends = sorted(base)[-NY:]
    if len(ends) < 2:
        return None
    A = {"y": [label(e) for e in ends], "end": ends}
    for key, cs in FLOW.items():
        if key == "rev":
            continue
        af = annual_flows(facts, cs)
        A[key] = [(near({k: v[1] for k, v in af.items()}, e)) for e in ends]
    A["rev"] = revenue(facts, ends, A)
    for key, cs in PER_SHARE.items():
        af = annual_flows(facts, cs, "USD/shares")
        A[key] = [near({k: v[1] for k, v in af.items()}, e) for e in ends]
    for key, cs in SHARES.items():
        af = annual_flows(facts, cs, "shares")
        A[key] = [near({k: v[1] for k, v in af.items()}, e) for e in ends]
    for key, cs in STOCK.items():
        ins = instants(facts, cs)
        A[key] = [near(ins, e) for e in ends]
    # dette totale = dette LT (y.c. part courante) sinon LT non courante + courte
    A["debt"] = [d if d is not None else ((l or 0) + (s or 0) if (l is not None or s is not None) else None)
                 for d, l, s in zip(A["debt"], A.pop("ltd"), A.pop("std"))]
    # divisions d'actions : un même exercice republié avec un BPA divisé par ~2, 3, 4, 10, 20…
    splits = split_events(facts)
    if splits:
        for key, cs, unit, op in (("eps", PER_SHARE["eps"], "USD/shares", "div"), ("dps", PER_SHARE["dps"], "USD/shares", "div"),
                                  ("sh", SHARES["sh"], "shares", "mul")):
            filed = annual_filed(facts, cs, unit)
            A[key] = [adj(v, near(filed, e), splits, op) for v, e in zip(A[key], ends)]
    # trimestres (exercice en cours compris)
    last = sorted(base)[-1]
    nxt = (dt.date.fromisoformat(last) + dt.timedelta(days=1)).isoformat()
    fys = [(base[e], e) for e in sorted(base)] + [(nxt, (dt.date.fromisoformat(last) + dt.timedelta(days=365)).isoformat())]
    Q = {}
    for key in Q_KEYS:
        if key == "eps":
            durs = all_durations(facts, PER_SHARE["eps"], "USD/shares")
            qd = {e: v for (s, e), v in durs.items() if 80 <= days(s, e) <= 100}
        else:
            qd = quarterly(all_durations(facts, FLOW[key]), fys)
        Q[key] = qd
    qends = sorted({e for e in Q["rev"]} | {e for e in Q["ni"]})
    # regrouper les dates proches (52/53 semaines)
    uniq = []
    for e in qends:
        if not uniq or days(uniq[-1], e) > 20:
            uniq.append(e)
    uniq = uniq[-NQ:]
    QQ = {"end": uniq}
    for key, qd in Q.items():
        QQ[key] = [near(qd, e, 6) for e in uniq]
    QQ["eps"] = HR.q_eps_after_splits(uniq, QQ["eps"], splits)
    brk = rev_breaks(facts, ends, A["rev"])
    return {"src": "sec", "cur": "USD", "A": A, "Q": QQ, "v": SEC_V, "flags": {"breaks": brk} if brk else {}}


# ---------------------------------------------------------------- Yahoo Finance (Europe, repli)
YF = {
    "rev": ["Total Revenue", "Operating Revenue"], "cogs": ["Cost Of Revenue", "Reconciled Cost Of Revenue"],
    "gp": ["Gross Profit"], "rd": ["Research And Development"], "sga": ["Selling General And Administration"],
    "sm": ["Selling And Marketing Expense"], "ga": ["General And Administrative Expense"],
    "op": ["Operating Income", "Total Operating Income As Reported"], "int": ["Interest Expense", "Interest Expense Non Operating"],
    "tax": ["Tax Provision"], "ni": ["Net Income Common Stockholders", "Net Income"],
    "eps": ["Diluted EPS", "Basic EPS"], "sh": ["Diluted Average Shares", "Basic Average Shares"],
    "da": ["Reconciled Depreciation", "Depreciation And Amortization"],
}
YF_CF = {"ocf": ["Operating Cash Flow"], "capex": ["Capital Expenditure"], "sbc": ["Stock Based Compensation"],
         "buyback": ["Repurchase Of Capital Stock", "Common Stock Payments"], "div": ["Cash Dividends Paid", "Common Stock Dividend Paid"],
         "acq": ["Purchase Of Business", "Net Business Purchase And Sale"]}
YF_BS = {"assets": ["Total Assets"], "eq": ["Stockholders Equity", "Common Stock Equity"],
         "cash": ["Cash And Cash Equivalents", "Cash Cash Equivalents And Short Term Investments"],
         "debt": ["Total Debt"], "gw": ["Goodwill"], "inv": ["Inventory"], "shout": ["Ordinary Shares Number", "Share Issued"]}
NEG = {"capex", "buyback", "div", "acq"}  # sorties de trésorerie stockées en positif


def _num(v):
    try:
        f = float(v)
        return None if f != f else f
    except (TypeError, ValueError):
        return None


def yf_frames(df, names, cols):
    for nm in names:
        if df is not None and not df.empty and nm in df.index:
            row = df.loc[nm]
            return [_num(row.get(c)) for c in cols]
    return [None] * len(cols)


def yf_company(sym):
    path = os.path.join(CACHE, "yf_" + sym.replace("/", "_") + ".json")
    if os.path.exists(path) and time.time() - os.path.getmtime(path) < TTL:
        return json.load(open(path))
    import yfinance as yf
    t = yf.Ticker(sym)
    out = {"src": "yf"}
    for freq, (inc, cf, bs) in (("A", (t.income_stmt, t.cashflow, t.balance_sheet)),
                                ("Q", (t.quarterly_income_stmt, t.quarterly_cashflow, t.quarterly_balance_sheet))):
        if inc is None or inc.empty:
            continue
        cols = sorted(inc.columns)
        X = {"end": [c.strftime("%Y-%m-%d") for c in cols]}
        if freq == "A":
            X["y"] = [label(e) for e in X["end"]]
        for k, nm in YF.items():
            X[k] = yf_frames(inc, nm, cols)
        for src, table in ((cf, YF_CF), (bs, YF_BS)):
            for k, nm in table.items():
                v = yf_frames(src, nm, cols)
                X[k] = [abs(x) if (x is not None and k in NEG) else x for x in v]
        # nombre d'actions et BPA absents chez certaines sociétés européennes : actions en circulation à la clôture
        shout = X.pop("shout")
        if all(v is None for v in X["sh"]):
            X["sh"] = shout
        if all(v is None for v in X["eps"]):
            X["eps"] = [n / s if (n is not None and s) else None for n, s in zip(X["ni"], X["sh"])]
        # lignes vides en début de tableau (Yahoo complète parfois un exercice ancien sans données)
        while X["end"] and X["rev"][0] is None and X["ni"][0] is None:
            for k in X:
                X[k] = X[k][1:]
        out[freq] = X
    if "A" not in out:
        return None
    json.dump(out, open(path, "w"), separators=(",", ":"))
    return out


def merge_older(A, older):
    """Ajoute devant A des exercices plus anciens (rapports ESEF) absents de Yahoo."""
    if not older:
        return A
    known = set(A["y"])
    add = sorted(y for y in older if int(y) not in known and int(y) < min(A["y"]))
    if not add:
        return A
    for y in reversed(add):
        A["y"].insert(0, int(y))
        A["end"].insert(0, older[y].get("end"))
        for k in list(A):
            if k in ("y", "end"):
                continue
            A[k].insert(0, older[y].get(k))
    return A


# ---------------------------------------------------------------- sortie
def r4(x):
    if x is None:
        return None
    if abs(x) >= 1000:
        return round(x / 10 ** (len(str(int(abs(x)))) - 4)) * 10 ** (len(str(int(abs(x)))) - 4)
    return round(x, 4)


def finish(d, fx):
    flags = dict(d.pop("flags", None) or {})
    d.pop("v", None)
    for f in ("A", "Q"):
        X = d.get(f)
        if not X:
            continue
        fl = HR.clean_frame(X)  # D1 / D4 : zéros et CA négatifs -> None
        if f == "A":
            flags.update(fl)
        n = len(X["end"])
        # dérivés
        if any(v is None for v in X.get("gp", [])):
            X["gp"] = [g if g is not None else (r - c if (r is not None and c is not None) else None)
                       for g, r, c in zip(X.get("gp", [None] * n), X.get("rev", [None] * n), X.get("cogs", [None] * n))]
        if "ocf" in X and "capex" in X:
            X["fcf"] = [o - abs(c) if (o is not None and c is not None) else None for o, c in zip(X["ocf"], X["capex"])]
        for k in list(X):
            if k in ("y", "end"):
                continue
            mult = 1 if k == "sh" else fx
            X[k] = [r4(v * mult) if v is not None else None for v in X[k]]
            if all(v is None for v in X[k]):
                del X[k]
    g = HR.gaps(d["A"]["y"]) if d.get("A") else []
    if g:
        flags["gaps"] = g  # D2
    if flags:
        d["flags"] = flags
    return d


def main(only=None):
    os.makedirs(CACHE, exist_ok=True)
    comps = json.load(open("data/screener.json"))["companies"]
    fx = json.load(open("data/screener.json")).get("fx") or {}
    if only:
        comps = [c for c in comps if c["id"] in only]
    r = S.get("https://www.sec.gov/files/company_tickers.json")
    cikmap = {v["ticker"].upper(): str(v["cik_str"]).zfill(10) for v in r.json().values()} if r else {}
    older = {}
    p = "data/cache/esef/hist.json"
    if os.path.exists(p):
        older = json.load(open(p))
    S.log(f"Historique long des comptes : {len(comps)} sociétés…")

    def one(c):
        t = c["id"]
        d = None
        if c.get("index") == "SP500":
            cik = cikmap.get(t.upper()) or cikmap.get(t.upper().replace("-", ".")) or cikmap.get(t.upper().replace(".", "-"))
            if cik:
                try:
                    d = sec_company(cik)
                except Exception as e:
                    S.log(t, "SEC", e)
        if d and d.get("src") == "sec" and all(v is None for v in d["A"].get("rd", [None])):
            # R&D publiée sous un intitulé propre à la société (ex. Amazon « Technology and infrastructure ») :
            # absente des données SEC normalisées, reprise de Yahoo Finance pour les exercices récents
            try:
                y = yf_company(t)
                if y and any(v is not None for v in y["A"].get("rd", [])):
                    d = json.loads(json.dumps(d))
                    by = {e[:7]: v for e, v in zip(y["A"]["end"], y["A"]["rd"])}
                    d["A"]["rd"] = [by.get(e[:7]) for e in d["A"]["end"]]
            except Exception:
                pass
        if not d or len(d.get("A", {}).get("y", [])) < 4:
            try:
                y = yf_company(t)
                if y and (not d or len(y["A"]["y"]) > len(d["A"]["y"])):
                    d = y
            except Exception as e:
                S.log(t, "Yahoo", e)
        if not d:
            return t, None
        d = json.loads(json.dumps(d))
        cur = "USD" if d["src"] == "sec" else (c.get("fin_currency") or c.get("currency") or "USD")
        if cur == "GBp":
            cur = "GBP"
        if d["src"] != "sec":
            hist = older.get(c.get("isin") or "") or older.get(t)
            if hist and hist.get("cur") == cur:
                d["A"] = merge_older(d["A"], hist["years"])
                d["src"] = "yf+esef"
        rate = 1.0 if cur == "USD" else fx.get(cur)
        if rate is None:
            return t, None
        d["cur"] = cur
        return t, finish(d, rate)

    res = {}
    with ThreadPoolExecutor(max_workers=6) as ex:
        for i, (t, d) in enumerate(ex.map(one, comps), 1):
            if d:
                res[t] = d
            if i % 100 == 0:
                S.log(f"  {i}/{len(comps)}")
    SRC.write_items("history", OUT, res, S.NET)
    ny = [len(v["A"]["y"]) for v in res.values()]
    S.log(f"  {len(res)} sociétés · exercices : ≥10 ans {sum(n >= 10 for n in ny)}, ≥5 ans {sum(n >= 5 for n in ny)}")


if __name__ == "__main__":
    main(set(sys.argv[1:]) or None)
