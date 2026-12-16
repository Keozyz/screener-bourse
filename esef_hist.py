"""Exercices européens anciens (2019-2021) lus dans les premiers rapports ESEF.

Yahoo Finance ne donne que 4-5 exercices ; les rapports annuels au format ESEF existent depuis l'exercice 2020
(avec l'exercice 2019 en comparatif). Ce script télécharge, pour chaque société du STOXX 600, les rapports des
exercices 2020 et 2021 sur filings.xbrl.org et en lit les montants consolidés (sans dimension).
Ces rapports ne changent plus : chaque société n'est téléchargée qu'une fois (cache permanent).

Écrit data/cache/esef/hist.json : {ISIN: {cur, years: {"2019": {end, rev, ni, ...}}}}
Usage : python esef_hist.py [--budget MINUTES] [ISIN|ticker ...]
"""
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import esef as E

DIR = "data/cache/esef/hist"
OUT = "data/cache/esef/hist.json"
MAX_YEAR = 2021  # au-delà, Yahoo Finance couvre

IFRS = {
    "rev": ["Revenue", "RevenueFromContractsWithCustomers"],
    "cogs": ["CostOfSales"],
    "gp": ["GrossProfit"],
    "rd": ["ResearchAndDevelopmentExpense"],
    "sga": ["SellingGeneralAndAdministrativeExpense"],
    "sm": ["DistributionCosts", "SellingExpense"],
    "ga": ["AdministrativeExpense"],
    "op": ["ProfitLossFromOperatingActivities"],
    "int": ["FinanceCosts", "InterestExpense"],
    "tax": ["IncomeTaxExpenseContinuingOperations"],
    "ni": ["ProfitLossAttributableToOwnersOfParent", "ProfitLoss"],
    "da": ["DepreciationAndAmortisationExpense",
           "DepreciationAmortisationAndImpairmentLossReversalOfImpairmentLossRecognisedInProfitOrLoss"],
    "ocf": ["CashFlowsFromUsedInOperatingActivities"],
    "capex": ["PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities", "PurchaseOfPropertyPlantAndEquipment"],
    "capex_i": ["PurchaseOfIntangibleAssetsClassifiedAsInvestingActivities"],
    "buyback": ["PaymentsToAcquireOrRedeemEntitysShares"],
    "div": ["DividendsPaidToEquityHoldersOfParentClassifiedAsFinancingActivities", "DividendsPaidClassifiedAsFinancingActivities"],
    "acq": ["CashFlowsUsedInObtainingControlOfSubsidiariesOrOtherBusinessesClassifiedAsInvestingActivities"],
    "eps": ["DilutedEarningsLossPerShare", "BasicEarningsLossPerShare"],
}
STOCK = {"assets": ["Assets"], "eq": ["EquityAttributableToOwnersOfParent", "Equity"], "cash": ["CashAndCashEquivalents"],
         "gw": ["Goodwill"], "inv": ["Inventories"],
         "debt": ["Borrowings"], "debt_n": ["NoncurrentPortionOfNoncurrentBorrowings", "LongtermBorrowings", "NoncurrentBorrowings"],
         "debt_c": ["CurrentBorrowingsAndCurrentPortionOfNoncurrentBorrowings", "ShorttermBorrowings", "CurrentBorrowings"]}
POS = {"capex", "capex_i", "buyback", "div", "acq", "cogs", "rd", "sga", "sm", "ga", "int", "da"}  # dépenses en positif
PLAIN = {"concept", "entity", "period", "unit", "language"}


def year_of(end):
    d = date.fromisoformat(end)
    if d.month == 1 and d.day <= 7:  # fin exclusive au 1er janvier
        d = date(d.year - 1, 12, 31)
    return d.year


def parse(facts):
    """{année: {clé: valeur}} + devise, depuis les faits xBRL-JSON non dimensionnels."""
    want = {c: k for k, cs in IFRS.items() for c in cs}
    want_s = {c: k for k, cs in STOCK.items() for c in cs}
    flows, stocks, cur = {}, {}, None
    for f in facts.values():
        dm = f.get("dimensions", {})
        if any(k not in PLAIN for k in dm):
            continue
        c = dm.get("concept", "").split(":")[-1]
        if c not in want and c not in want_s:
            continue
        try:
            v = float(f["value"])
        except (TypeError, ValueError):
            continue
        per = dm.get("period", "")
        unit = dm.get("unit", "")
        if c in want:
            if "/" not in per:
                continue
            a, b = per.split("/")
            d0, d1 = date.fromisoformat(a[:10]), date.fromisoformat(b[:10])
            if not 350 <= (d1 - d0).days <= 380:
                continue
            k = want[c]
            y = year_of(d1.isoformat())
            rank = IFRS[k].index(c)
            slot = flows.setdefault(y, {})
            if k not in slot or rank < slot[k][1]:
                slot[k] = (v, rank)
            slot.setdefault("_end", (d1.isoformat(), 0))
            if k == "rev" and "iso4217" in unit and "/" not in unit:
                cur = unit.split(":")[-1]
        else:
            if "/" in per:
                continue
            y = year_of(per[:10]) if per[5:10] != "12-31" else int(per[:4])
            k = want_s[c]
            rank = STOCK[k].index(c)
            slot = stocks.setdefault(y, {})
            if k not in slot or rank < slot[k][1]:
                slot[k] = (v, rank)
    years = {}
    for y, slot in flows.items():
        d = {k: v for k, (v, _) in slot.items() if k != "_end"}
        d["end"] = slot["_end"][0]
        for k, (v, _) in (stocks.get(y) or {}).items():
            d[k] = v
        for k in POS:
            if d.get(k) is not None:
                d[k] = abs(d[k])
        if d.get("capex_i") is not None:
            d["capex"] = (d.get("capex") or 0) + d.pop("capex_i")
        if d.get("debt") is None and (d.get("debt_n") is not None or d.get("debt_c") is not None):
            d["debt"] = (d.get("debt_n") or 0) + (d.get("debt_c") or 0)
        d.pop("debt_n", None)
        d.pop("debt_c", None)
        if d.get("rev") or d.get("ni"):
            years[str(y)] = d
    return years, cur


def company(lei):
    path = os.path.join(DIR, f"{lei}.json")
    if os.path.exists(path):
        return json.load(open(path))
    r = E.get(f"https://filings.xbrl.org/api/entities/{lei}/filings?sort=period_end&page%5Bsize%5D=10")
    if r is None:
        return None
    fl = [x["attributes"] for x in r.json().get("data", []) if x["attributes"].get("json_url")]
    fl = [a for a in fl if int(a["period_end"][:4]) <= MAX_YEAR]
    # un rapport par exercice (le plus récent publié)
    per = {}
    for a in fl:
        y = a["period_end"][:4]
        if y not in per or (a.get("published") or "") > (per[y].get("published") or ""):
            per[y] = a
    out = {"years": {}, "cur": None}
    for y in sorted(per):
        rj = E.get("https://filings.xbrl.org" + per[y]["json_url"])
        if rj is None:
            return None  # réessayer à la prochaine collecte
        try:
            yrs, cur = parse(rj.json().get("facts", {}))
        except Exception as e:
            E.log(lei, "illisible", e)
            continue
        out["cur"] = out["cur"] or cur
        for k, v in yrs.items():
            if int(k) <= MAX_YEAR:
                out["years"][k] = {**out["years"].get(k, {}), **v}  # le rapport suivant (retraité) prime
    json.dump(out, open(path, "w"), separators=(",", ":"))
    return out


def main(argv):
    budget = 40
    if "--budget" in argv:
        i = argv.index("--budget")
        budget = float(argv[i + 1])
        argv = argv[:i] + argv[i + 2:]
    os.makedirs(DIR, exist_ok=True)
    comps = [c for c in json.load(open("data/screener.json"))["companies"] if c.get("index") == "STOXX600" and c.get("isin")]
    if argv:
        comps = [c for c in comps if c["isin"] in argv or c["id"] in argv]
    lei = E.lei_for([c["isin"] for c in comps])
    t0 = time.time()
    E.log(f"Exercices anciens (ESEF 2019-2021) : {len(comps)} sociétés, {budget:.0f} min au plus…")
    res = json.load(open(OUT)) if os.path.exists(OUT) else {}

    def one(c):
        l = lei.get(c["isin"])
        if not l or time.time() - t0 > budget * 60:
            return c["isin"], None
        try:
            return c["isin"], company(l)
        except Exception as e:
            E.log(c["id"], "erreur", e)
            return c["isin"], None

    with ThreadPoolExecutor(8) as ex:
        for isin, d in ex.map(one, comps):
            if d and d.get("years"):
                res[isin] = d
    json.dump(res, open(OUT, "w"), separators=(",", ":"))
    done = sum(1 for c in comps if lei.get(c["isin"]) and os.path.exists(os.path.join(DIR, lei[c["isin"]] + ".json")))
    E.log(f"  {len(res)} sociétés avec des exercices anciens · {done}/{len(comps)} traitées")


if __name__ == "__main__":
    main(sys.argv[1:])
