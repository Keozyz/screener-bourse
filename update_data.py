#!/usr/bin/env python3
"""
Screener S&P 500 + STOXX Europe 600 — collecte hebdomadaire.

Étapes
  1. Univers : S&P 500 (Wikipedia) + STOXX Europe 600 (liste figée stoxx600.json,
     ISIN -> symbole Yahoo via la recherche Yahoo, mis en cache).
  2. Profil et KPI de chaque société (Yahoo Finance / yfinance).
  3. États financiers annuels (cache 28 jours) -> ROIC, Piotroski, Altman Z, CAGR,
     rachats d'actions, historiques sur 4 ans…
  4. Analyse technique calculée à partir de l'historique (les cours ne sont pas affichés).
  5. Conversion de toutes les données monétaires en USD (taux du jour).
  6. Notes 0-100 par pilier, percentiles calculés au sein de chaque indice.
  7. Thèmes (MOAT, structures de marché, exposition IA…) depuis knowledge.py.
  8. Écrit data/screener.json, un instantané hebdomadaire et screener.html.

Usage :  .venv/bin/python update_data.py              (complet, ~15-30 min la 1re fois)
         .venv/bin/python update_data.py --limit 15   (test rapide, 15 sociétés par indice)
         .venv/bin/python update_data.py --tickers EOG,MU,AZN.L   (test sur une liste de symboles Yahoo)
         SCREENER_DATA=/autre/dossier ...             (dossier de données de test, défaut : data/)
         .venv/bin/python update_data.py --html-only  (régénère le HTML)
"""
import argparse
import io
import json
import math
import re
import os
import sys
import time
import warnings
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone

warnings.filterwarnings("ignore")

import numpy as np
import pandas as pd
import requests

from data_provider import get_provider

import freshness as FR
import knowledge as KB
import quality as QA
import ratios as RT
import sector_kpi as SK
import site_build as SB
import score_perf as SPF
import snapshots as SN
import valcurve as VC
import valhist as VH
import alerts as AL
import etf as ETF
import events as EV
import fiscal as FI
import france as FRA
import funds13f as F13
import insiders as INS

P = get_provider()  # source des données de marché (data_provider/, yfinance par défaut)
from scoring import FIN_SECTORS, WEIGHTS, score
import build_check as BC
import filtres
import garde
import sources as SRC
import hist_rules as HR

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.environ.get("SCREENER_DATA") or os.path.join(ROOT, "data")
HIST_DIR = os.path.join(DATA_DIR, "history")
CACHE_DIR = os.path.join(DATA_DIR, "cache")
FIN_DIR = os.path.join(CACHE_DIR, "fin")
Q_DIR = os.path.join(CACHE_DIR, "quarterly")
A_DIR = os.path.join(CACHE_DIR, "annual")
OUTPUT_HTML = os.environ.get("SCREENER_HTML") or os.path.join(ROOT, "screener.html")
OUTPUT_SITE = os.environ.get("SCREENER_SITE") or os.path.join(ROOT, "web")  # mode site (défaut)
SINGLE_FILE = False  # --single-file : tout dans screener.html (ancien mode)
MAIN_JSON = os.path.join(DATA_DIR, "screener.json")

WIKI_URL = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"
STOXX600_FILE = os.path.join(ROOT, "stoxx600.json")  # liste figée, relue à la main (voir LISEZMOI.md)
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"}
FIN_TTL_DAYS = 28

INDICES = {
    "SP500": {"name": "S&P 500", "bench": "^GSPC"},
    "STOXX600": {"name": "STOXX 600", "bench": "^STOXX"},
    "FR1B": {"name": "France : plus de 1 Md€", "bench": "^FCHI", "bench_name": "CAC 40"},  # france.py ; repère : CAC 40
}

GICS_FR = {
    "Information Technology": "Technologie", "Health Care": "Santé", "Financials": "Finance",
    "Consumer Discretionary": "Conso. discrétionnaire", "Communication Services": "Communication",
    "Industrials": "Industrie", "Consumer Staples": "Conso. de base", "Energy": "Énergie",
    "Utilities": "Services publics", "Real Estate": "Immobilier", "Materials": "Matériaux",
}
YAHOO_FR = {
    "Technology": "Technologie", "Healthcare": "Santé", "Financial Services": "Finance",
    "Consumer Cyclical": "Conso. discrétionnaire", "Communication Services": "Communication",
    "Industrials": "Industrie", "Consumer Defensive": "Conso. de base", "Energy": "Énergie",
    "Utilities": "Services publics", "Real Estate": "Immobilier", "Basic Materials": "Matériaux",
}
COUNTRY_FR = {
    "Niederlande": "Pays-Bas", "Schweiz": "Suisse", "Großbritannien (UK)": "Royaume-Uni", "Frankreich": "France",
    "Deutschland": "Allemagne", "Dänemark": "Danemark", "Schweden": "Suède", "Spanien": "Espagne", "Italien": "Italie",
    "Belgien": "Belgique", "Finnland": "Finlande", "Norwegen": "Norvège", "Irland": "Irlande", "Österreich": "Autriche",
    "Portugal": "Portugal", "Polen": "Pologne", "Luxemburg": "Luxembourg", "Tschechische Republik": "Rép. tchèque",
    "Jersey": "Jersey", "Guernsey": "Guernesey", "Isle of Man": "Île de Man", "Bermuda": "Bermudes",
    "Vereinigte Staaten": "États-Unis", "Südafrika": "Afrique du Sud", "Griechenland": "Grèce", "Zypern": "Chypre",
    "Ungarn": "Hongrie", "Israel": "Israël", "Färöer-Inseln": "Îles Féroé", "Kaimaninseln": "Îles Caïmans",
    "Vereinigte Staaten von Amerika": "États-Unis", "Australien": "Australie", "Bermudas": "Bermudes",
    "China": "Chine", "Singapur": "Singapour", "Chile": "Chili", "Brasilien": "Brésil", "Jordanien": "Jordanie",
    "Georgien": "Géorgie", "Hongkong": "Hong Kong", "Kanada": "Canada", "Mexiko": "Mexique", "Japan": "Japon",
    "Indien": "Inde", "Russland": "Russie", "Türkei": "Turquie", "Kasachstan": "Kazakhstan", "Island": "Islande",
    "Ukraine": "Ukraine", "Litauen": "Lituanie", "Lettland": "Lettonie", "Estland": "Estonie", "Rumänien": "Roumanie", "Kroatien": "Croatie",
    "Slowenien": "Slovénie", "Slowakei": "Slovaquie", "Bulgarien": "Bulgarie", "Malta": "Malte",
    "Vereinigte Arabische Emirate": "Émirats arabes unis", "Neuseeland": "Nouvelle-Zélande", "Marokko": "Maroc",
    "Ägypten": "Égypte", "Argentinien": "Argentine", "Kolumbien": "Colombie", "Peru": "Pérou",
    "Britische Jungferninseln": "Îles Vierges britanniques", "Curaçao": "Curaçao", "Panama": "Panama",
}


def country_fr(name):
    """D6 : nom de pays du fichier iShares (allemand) -> français ; inconnu -> nom d'origine, signalé dans le journal."""
    name = str(name or "").strip()
    if name in COUNTRY_FR or name in COUNTRY_FR.values():
        return COUNTRY_FR.get(name, name)
    log(f"  pays non traduit : {name!r} (à ajouter dans COUNTRY_FR)")
    return name


def clean_place(v):
    """Lieu du siège tel que publié dans la liste des sociétés : renvois de notes « [2] » retirés, « none » -> None."""
    s = re.sub(r"\[\d+\]", "", str(v if v is not None else "")).strip()
    return None if s.lower() in ("", "none", "nan", "n/a", "null") else s


def log(*a):
    print(datetime.now().strftime("%H:%M:%S"), *a, flush=True)


def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def save_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False)


# =============================================================== 1. Univers
def get_sp500():
    r = requests.get(WIKI_URL, headers=UA, timeout=30)
    r.raise_for_status()
    t = pd.read_html(io.StringIO(r.text))[0]
    out = []
    for _, x in t.iterrows():
        sym = str(x["Symbol"]).strip()
        out.append({
            "id": sym.replace(".", "-"), "ticker": sym, "index": "SP500",
            "name": str(x["Security"]),
            "sector": GICS_FR.get(str(x["GICS Sector"]), str(x["GICS Sector"])),
            "industry": str(x["GICS Sub-Industry"]),
            "hq": clean_place(x["Headquarters Location"]), "country": "États-Unis",
            "founded": str(x["Founded"]),
        })
    return out


def get_stoxx600():
    """Liste figée dans stoxx600.json : aucune requête. Une société retirée de la cote est signalée par le contrôle qualité."""
    with open(STOXX600_FILE, encoding="utf-8") as f:
        members = json.load(f)["members"]
    return [{"id": m["id"], "ticker": m["id"].split(".")[0], "index": "STOXX600", "isin": m["isin"], "name": m["name"],
             "sector": None, "industry": None, "hq": None, "country": m["country"], "weight": None} for m in members]


# =============================================================== 2. Devises
SUB_UNITS = {"GBp": ("GBP", 0.01), "GBX": ("GBP", 0.01), "ZAc": ("ZAR", 0.01), "ILA": ("ILS", 0.01)}


def major(c):
    return SUB_UNITS.get(c, (c, 1))[0]


def get_fx(currencies):
    """{devise: USD pour 1 unité}."""
    majors = {major(c) for c in currencies if c}
    majors |= {"EUR"}
    return P.fx_to_usd(majors)


# =============================================================== 3. Profil & KPI
def num(v):
    try:
        if v is None:
            return None
        f = float(v)
        return None if (math.isnan(f) or math.isinf(f)) else f
    except (TypeError, ValueError):
        return None


def fetch_info(sym, retries=3):
    for k in range(retries):
        try:
            info = P.info(sym)
            if info and len(info) > 20:
                return info
        except Exception:
            pass
        time.sleep(1.5 * (k + 1))
    return {}


def safe_div(a, b):
    return a / b if (a is not None and b not in (None, 0)) else None


def targets(mean, low, high, price, day):
    """Objectifs des analystes en prix, dans la devise de cotation (Londres : pence), avec la date du relevé, et potentiel
    par rapport au cours. Objectif sans rapport avec le cours (autre unité) ou bornes incohérentes : None."""
    ok = lambda v: v if (v and price and price > 0 and 0.05 < v / price < 11) else None
    mean, low, high = ok(mean), ok(low), ok(high)
    if mean is None:
        return {"tgt": None, "tgt_d": None, "upside": None, "target_low": None, "target_high": None}
    low = low if low and low <= mean * 1.0001 else None
    high = high if high and high >= mean * 0.9999 else None
    up = lambda v: v / price - 1 if v else None
    return {"tgt": [mean, low, high], "tgt_d": day.isoformat(), "upside": up(mean), "target_low": up(low), "target_high": up(high)}


def fundamentals(info, fx, fin, today=None):
    """Toutes les grandeurs monétaires sont converties en USD. Les ratios sont recalculés
    pour éviter les incohérences de devise (cotation en GBp, comptes en USD, etc.)."""
    g = lambda k: num(info.get(k))
    qc = info.get("currency") or "USD"
    fc = info.get("financialCurrency") or qc
    fxq, fxf = fx.get(major(qc)), fx.get(major(fc))
    if fxq is None or fxf is None:
        return {}
    usd_q = lambda v: v * fxq if v is not None else None
    usd_f = lambda v: v * fxf if v is not None else None
    same_ccy = major(qc) == major(fc)

    mcap = usd_q(g("marketCap"))  # marketCap est exprimée en devise "majeure" (GBP et non GBp)
    rev, ni = usd_f(g("totalRevenue")), usd_f(g("netIncomeToCommon"))
    ebitda, fcf, ocf = usd_f(g("ebitda")), usd_f(g("freeCashflow")), usd_f(g("operatingCashflow"))
    cash, debt = usd_f(g("totalCash")), usd_f(g("totalDebt"))
    equity = usd_f(fin.get("equity")) if fin.get("equity") else None
    ev = (mcap + debt - cash) if (mcap and debt is not None and cash is not None) else usd_q(g("enterpriseValue"))

    price = g("currentPrice") or g("regularMarketPrice")
    eps_t = g("trailingEps")
    pe = safe_div(mcap, ni) if (ni and ni > 0) else None
    fpe, eps_f = RT.forward_pe(info, qc, fc, fxq, fxf)
    eps_fwd_growth = (eps_f / eps_t - 1) if (eps_f and eps_t and eps_t > 0) else None
    peg = (pe / (eps_fwd_growth * 100) if pe and eps_fwd_growth > 0 else None) if eps_fwd_growth is not None else \
          (g("trailingPegRatio") if same_ccy and fpe else None)
    dy = g("dividendYield")
    de = g("debtToEquity")
    out = {
        "currency": major(qc), "fin_currency": major(fc), "px_ccy": qc,
        "mcap": mcap, "ev": ev, "revenue": rev, "net_income": ni, "ebitda": ebitda, "fcf": fcf, "ocf": ocf,
        "cash": cash, "debt": debt, "net_cash": (cash - debt) if (cash is not None and debt is not None) else None,
        "employees": g("fullTimeEmployees"),
        "pe": pe, "fpe": fpe if (fpe and fpe > 0) else None, "peg": peg,
        "ps": safe_div(mcap, rev),
        # fonds propres <= 0 : pas de P/B (le priceToBook Yahoo est alors négatif, ex. MCD -582)
        "pb": safe_div(mcap, equity) if (equity and equity > 0) else
              (g("priceToBook") if (equity is None and same_ccy and (g("priceToBook") or 0) > 0) else None),
        "equity": equity,
        "ev_ebitda": safe_div(ev, ebitda) if (ebitda and ebitda > 0) else None,
        "ev_sales": safe_div(ev, rev), "ev_fcf": safe_div(ev, fcf) if (fcf and fcf > 0) else None,
        "fcf_yield": safe_div(fcf, mcap), "earn_yield": safe_div(ni, mcap),
        "rev_growth": g("revenueGrowth"), "eps_growth": g("earningsGrowth"),
        "eps_q_growth": g("earningsQuarterlyGrowth"), "eps_fwd_growth": eps_fwd_growth,
        "gross_margin": g("grossMargins"), "op_margin": g("operatingMargins"), "ebitda_margin": g("ebitdaMargins"),
        "net_margin": g("profitMargins"), "roe": g("returnOnEquity"), "roa": g("returnOnAssets"),
        "fcf_margin": safe_div(fcf, rev), "fcf_conv": safe_div(fcf, ni) if (ni and ni > 0) else None,
        "debt_eq": de / 100 if de is not None else None,
        "net_debt_ebitda": ((debt - cash) / ebitda) if (debt is not None and cash is not None and ebitda and ebitda > 0) else None,
        "current_ratio": g("currentRatio"), "quick_ratio": g("quickRatio"),
        "div_yield": dy / 100 if dy is not None else None,  # inconnu : voir RT.div_rule
        "payout": g("payoutRatio"),
        "div_5y_avg": g("fiveYearAvgDividendYield") / 100 if g("fiveYearAvgDividendYield") else None,
        "short_float": g("shortPercentOfFloat"),
        "insiders": g("heldPercentInsiders"), "institutions": g("heldPercentInstitutions"),
        "reco": info.get("recommendationKey"), "reco_mean": g("recommendationMean"),
        "n_analysts": g("numberOfAnalystOpinions"),
        **targets(g("targetMeanPrice"), g("targetLowPrice"), g("targetHighPrice"), price, today or date.today()),
        "summary": (info.get("longBusinessSummary") or "")[:900],
        "website": info.get("website"),
        "yahoo_sector": info.get("sector"), "yahoo_industry": info.get("industry"),
        "long_name": info.get("longName") or info.get("shortName"), "city": info.get("city"),
        "next_earnings": RT.pick_next_earnings(info, today or date.today()),
        "ind": info.get("industry"), "ind_sec": info.get("sector"),  # lot 3.1 : même classification pour les deux indices
    }
    for k, v in fin.items():
        if k == "series":
            s = dict(v)
            for m in ("revenue", "net_income", "fcf", "ocf"):
                s[m] = [x * fxf if x is not None else None for x in s.get(m, [])]
            out["series"] = s
        elif k == "buyback_net":
            out["buyback_yield"] = safe_div(v * fxf if v is not None else None, mcap)
        elif k not in ("equity", "_altman_parts", "vhist"):
            out[k] = v
    by = out.get("buyback_yield")
    out["shareholder_yield"] = out["div_yield"] + (by or 0) if out["div_yield"] is not None else None
    out["rule40"] = (out["rev_growth"] + out["fcf_margin"]) if (out["rev_growth"] is not None and out["fcf_margin"] is not None) else None
    return out


# =============================================================== 4. États financiers
def _row(df, names, col=0):
    if df is None or df.empty or col >= df.shape[1]:
        return None
    for n in names:
        if n in df.index:
            return num(df.loc[n].iloc[col])
    return None


def _series(df, names, n=4):
    if df is None or df.empty:
        return []
    for nm in names:
        if nm in df.index:
            return [num(v) for v in df.loc[nm].iloc[:n].tolist()][::-1]  # ancien -> récent
    return [None] * min(n, df.shape[1])


def statements(sym):
    path = os.path.join(FIN_DIR, sym.replace("/", "_") + ".json")
    c = load_json(path, None)
    # "vhist" (multiples historiques) absent des caches antérieurs : on retélécharge une fois
    if c and (time.time() - c.get("_ts", 0)) < FIN_TTL_DAYS * 86400 and "vhist" in c.get("d", {}):
        return c["d"]
    d = None
    for k in range(3):
        try:
            inc, bs, cf = P.annual_statements(sym)
            if inc is not None and not inc.empty:
                d = compute_fin(inc, bs, cf)
                break
        except Exception:
            pass
        time.sleep(2 * (k + 1))
    if d is None:
        return (c or {}).get("d") or {}
    save_json(path, {"_ts": time.time(), "d": clean(d)})
    return d


def compute_fin(inc, bs, cf):
    R = _row
    REV, NI = ["Total Revenue", "Operating Revenue"], ["Net Income Common Stockholders", "Net Income"]
    rev0, rev1 = R(inc, REV), R(inc, REV, 1)
    ni0, ni1 = R(inc, NI), R(inc, NI, 1)
    ebit0 = R(inc, ["EBIT", "Operating Income"])
    gp0, gp1 = R(inc, ["Gross Profit"]), R(inc, ["Gross Profit"], 1)
    intexp = R(inc, ["Interest Expense", "Interest Expense Non Operating"])
    pretax, tax = R(inc, ["Pretax Income"]), R(inc, ["Tax Provision"])
    rd = R(inc, ["Research And Development"])
    ta0, ta1 = R(bs, ["Total Assets"]), R(bs, ["Total Assets"], 1)
    tl0 = R(bs, ["Total Liabilities Net Minority Interest"])
    ca0, ca1 = R(bs, ["Current Assets"]), R(bs, ["Current Assets"], 1)
    cl0, cl1 = R(bs, ["Current Liabilities"]), R(bs, ["Current Liabilities"], 1)
    LTD = ["Long Term Debt", "Long Term Debt And Capital Lease Obligation"]
    ltd0, ltd1 = R(bs, LTD), R(bs, LTD, 1)
    re0 = R(bs, ["Retained Earnings"])
    eq0 = R(bs, ["Stockholders Equity", "Common Stock Equity"])
    ic0, ic1 = R(bs, ["Invested Capital"]), R(bs, ["Invested Capital"], 1)
    gw = R(bs, ["Goodwill And Other Intangible Assets", "Goodwill"])
    sh = _series(bs, ["Ordinary Shares Number", "Share Issued"], 5)
    ocf0 = R(cf, ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities"])
    capex0 = R(cf, ["Capital Expenditure"])
    sbc = R(cf, ["Stock Based Compensation"])
    rep = R(cf, ["Repurchase Of Capital Stock", "Common Stock Payments"])
    iss = R(cf, ["Issuance Of Capital Stock", "Common Stock Issuance"])

    d = {"equity": eq0}
    tr = (tax / pretax) if (tax is not None and pretax and pretax > 0) else 0.21
    tr = min(max(tr, 0), 0.35)
    ics = [v for v in (ic0, ic1) if v]
    ic = sum(ics) / len(ics) if ics else None
    d["roic"] = (ebit0 * (1 - tr) / ic) if (ebit0 is not None and ic and ic > 0) else None
    d["interest_cov"] = (ebit0 / abs(intexp)) if (ebit0 is not None and intexp) else None
    d["rd_intensity"] = (rd / rev0) if (rd and rev0) else None
    d["capex_intensity"] = (abs(capex0) / rev0) if (capex0 is not None and rev0) else None
    d["sbc_pct"] = (sbc / rev0) if (sbc is not None and rev0) else None
    d["goodwill_assets"] = (gw / ta0) if (gw is not None and ta0) else None
    d["accruals"] = ((ni0 - ocf0) / ta0) if (ni0 is not None and ocf0 is not None and ta0) else None
    d["buyback_net"] = -((rep or 0) + (iss or 0)) if (rep is not None or iss is not None) else None
    if ta0 and tl0 and ca0 is not None and cl0 is not None and re0 is not None and ebit0 is not None and rev0:
        d["_altman_parts"] = [(ca0 - cl0) / ta0, re0 / ta0, ebit0 / ta0, tl0, rev0 / ta0]

    p, n_ok = 0, 0
    def crit(cond):
        nonlocal p, n_ok
        if cond is None:
            return None
        n_ok += 1
        p += 1 if cond else 0
        return bool(cond)
    roa0 = (ni0 / ta0) if (ni0 is not None and ta0) else None
    roa1 = (ni1 / ta1) if (ni1 is not None and ta1) else None
    d["piotroski_detail"] = {
        "Bénéfice net positif": crit(ni0 > 0 if ni0 is not None else None),
        "Cash-flow opérationnel positif": crit(ocf0 > 0 if ocf0 is not None else None),
        "ROA en hausse sur 1 an": crit(roa0 > roa1 if (roa0 is not None and roa1 is not None) else None),
        "Cash-flow opérationnel > bénéfice net": crit(ocf0 > ni0 if (ocf0 is not None and ni0 is not None) else None),
        "Endettement long terme en baisse": crit((ltd0 or 0) / ta0 <= (ltd1 or 0) / ta1 if (ta0 and ta1) else None),
        "Ratio de liquidité en hausse": crit(ca0 / cl0 > ca1 / cl1 if (ca0 and cl0 and ca1 and cl1) else None),
        "Pas d'émission d'actions (dilution)": crit(sh[-1] <= sh[-2] * 1.005 if (len(sh) >= 2 and sh[-1] and sh[-2]) else None),
        "Marge brute en hausse": crit(gp0 / rev0 > gp1 / rev1 if (gp0 and rev0 and gp1 and rev1) else None),
        "Rotation des actifs en hausse": crit(rev0 / ta0 > rev1 / ta1 if (rev0 and ta0 and rev1 and ta1) else None),
    }
    d["piotroski"] = p if n_ok >= 7 else None

    revs, nis = _series(inc, REV), _series(inc, NI)
    ops = _series(inc, ["Operating Income", "EBIT"])
    fcfs, ocfs = _series(cf, ["Free Cash Flow"]), _series(cf, ["Operating Cash Flow"])

    yrs = [c.year for c in inc.columns[:4]][::-1]

    def cagr(s):  # D2 : sur les années réelles, jamais à travers un exercice manquant
        s = [None if (v is None or v == 0) else v for v in s]
        if len(s) != len(yrs) or sum(v is not None for v in s) < 3:
            return None
        return HR.cagr(s, yrs)
    d["rev_cagr3"], d["ni_cagr3"], d["fcf_cagr3"] = cagr(revs), cagr(nis), cagr(fcfs)
    opm = [(o / r) if (o is not None and r) else None for o, r in zip(ops, revs)]
    d["op_margin_trend"] = (opm[-1] - opm[0]) if (len(opm) >= 3 and opm[0] is not None and opm[-1] is not None) else None
    shs = [v for v in sh if v]
    if len(shs) >= 2:
        n = min(3, len(shs) - 1)
        d["shares_cagr3"] = (shs[-1] / shs[-1 - n]) ** (1 / n) - 1
    years = [str(c.year) for c in inc.columns[:4]][::-1]
    d["series"] = {"years": years, "revenue": revs, "net_income": nis, "fcf": fcfs, "ocf": ocfs, "op_margin": opm}
    d["vhist"] = VH.from_statements(inc, bs)
    return d


# =============================================================== 5. Technique
def rsi(c, n=14):
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn)


def adx(h, l, c, n=14):
    up, dn = h.diff(), -l.diff()
    pdm = pd.Series(np.where((up > dn) & (up > 0), up, 0.0), index=c.index)
    mdm = pd.Series(np.where((dn > up) & (dn > 0), dn, 0.0), index=c.index)
    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    atr = tr.ewm(alpha=1 / n, adjust=False).mean()
    pdi = 100 * pdm.ewm(alpha=1 / n, adjust=False).mean() / atr
    mdi = 100 * mdm.ewm(alpha=1 / n, adjust=False).mean() / atr
    dx = 100 * (pdi - mdi).abs() / (pdi + mdi)
    return dx.ewm(alpha=1 / n, adjust=False).mean(), pdi, mdi, atr


def sig4(x):
    """4 chiffres significatifs (taille des fichiers de fiche) ; NaN -> None."""
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return None
    x = float(x)
    return 0 if x == 0 else float(f"{x:.4g}")


def candles(index, idx, o, h, l, c, v):
    """Bougies des positions idx : {d0, dt (jours depuis d0), o, h, l, c, v (milliers)}.
    Une ouverture absente prend la clôture précédente ; plus haut / plus bas encadrent toujours o et c."""
    d0 = index[idx[0]]
    out = {"d0": d0.strftime("%Y-%m-%d"), "dt": [], "o": [], "h": [], "l": [], "c": [], "v": []}
    prev = None
    for i in idx:
        cc = sig4(c.iloc[i])
        oo = sig4(o.iloc[i])
        if oo is None:
            oo = prev if prev is not None else cc
        hh, ll = sig4(h.iloc[i]), sig4(l.iloc[i])
        if cc is not None:
            hh = max(x for x in (hh, oo, cc) if x is not None)
            ll = min(x for x in (ll, oo, cc) if x is not None)
        vv = v.iloc[i]
        out["dt"].append(int((index[i] - d0).days))
        for k, x in (("o", oo), ("h", hh), ("l", ll), ("c", cc)):
            out[k].append(x)
        out["v"].append(0 if vv is None or (isinstance(vv, float) and math.isnan(vv)) else int(vv / 1000))
        prev = cc if cc is not None else prev
    return out


def weekly_chart(df):
    """Bougies hebdomadaires (10 ans au plus) pour les durées longues de la fiche ; None si moins d'un an."""
    if df is None or "Close" not in df:
        return None
    df = df.dropna(subset=["Close"])
    if len(df) < 52:
        return None
    for k in ("Open", "High", "Low"):
        if k not in df:
            df = df.assign(**{k: df["Close"]})
    vol = df["Volume"].fillna(0) if "Volume" in df else pd.Series(0, index=df.index)
    return candles(df.index, list(range(len(df))), df["Open"], df["High"], df["Low"], df["Close"], vol)


def ytd(c):
    """Variation depuis la dernière clôture de l'année précédente ; None si le titre n'était pas encore coté."""
    before = c[c.index.year < c.index[-1].year]
    return float(c.iloc[-1] / before.iloc[-1] - 1) if len(before) else None


def total_returns(df, ex_div=None):
    """Performances dividendes réinvestis (colonne « Adj Close » de la source), mêmes dates que les performances hors dividendes.
    {} si la colonne manque, ou si la dernière séance est un détachement dont le montant n'est pas encore publié (ex_div)."""
    if df is None or "Adj Close" not in df or "Close" not in df:
        return {}
    df = df.dropna(subset=["Close"])
    c, a = df["Close"], df["Adj Close"]
    if len(c) < 210 or pd.isna(a.iloc[-1]):
        return {}
    if ex_div and "Dividends" in df and pd.isna(df["Dividends"].iloc[-1]) and c.index[-1].strftime("%Y-%m-%d") == ex_div:
        return {}

    # Londres : la source calcule « Adj Close » avec des dividendes en livres et des cours en pence (effet divisé par 100).
    # Le même calcul est refait avec les versements de la réponse ; on ne garde un résultat que si les deux se recoupent,
    # ou si l'écart est exactement ce facteur 100.
    dv = df["Dividends"].fillna(0) if "Dividends" in df else c * 0
    f = (1 - dv / c.shift(1)).fillna(1)
    own = c * f[::-1].cumprod()[::-1].shift(-1).fillna(1)

    def ok(perf):
        p, t, u = perf(c), perf(a), perf(own)
        if p is None or t is None or u is None or not math.isfinite(t) or not math.isfinite(u):
            return None
        ct, cu = (1 + t) / (1 + p) - 1, (1 + u) / (1 + p) - 1  # apport des dividendes, selon la source et recalculé
        if not (-0.002 <= cu <= 0.5):
            return None
        return round(t, 4) if abs(ct - cu) <= 0.002 + 0.1 * cu else round(u, 4) if 0.8 <= ct * 100 / cu <= 1.25 else None
    back = lambda d: lambda s: float(s.iloc[-1] / s.iloc[-d - 1] - 1) if len(s) > d else None
    out = {"perf_" + k: ok(back(d)) for k, d in (("1w", 5), ("1m", 21), ("3m", 63), ("6m", 126), ("1y", 252))}
    out["perf_ytd"] = ok(ytd)
    return out


def technicals(df, bench, weekly=None):
    """Signaux uniquement — aucun cours n'est exporté. weekly : cours hebdomadaires 10 ans (bougies longues)."""
    if df is None or "Close" not in df:
        return None
    df = df.dropna(subset=["Close"])
    if len(df) < 210:
        return None
    c, h, l, v = df["Close"], df["High"], df["Low"], df["Volume"].fillna(0)
    last = c.iloc[-1]
    sma20, sma50, sma200 = c.rolling(20).mean(), c.rolling(50).mean(), c.rolling(200).mean()
    macd = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
    sig = macd.ewm(span=9, adjust=False).mean()
    hist = macd - sig
    r = rsi(c)
    a, pdi, mdi, atr = adx(h, l, c)
    std20 = c.rolling(20).std()
    bb_up, bb_lo = sma20 + 2 * std20, sma20 - 2 * std20
    bb_w = (bb_up - bb_lo) / sma20
    low14, high14 = l.rolling(14).min(), h.rolling(14).max()
    stoch = 100 * (c - low14) / (high14 - low14)
    willr = -100 * (high14 - c) / (high14 - low14)
    tp = (h + l + c) / 3
    mf = tp * v
    pos_mf = mf.where(tp > tp.shift(), 0).rolling(14).sum()
    neg_mf = mf.where(tp < tp.shift(), 0).rolling(14).sum()
    mfi = 100 - 100 / (1 + pos_mf / neg_mf.replace(0, np.nan))
    obv = (np.sign(c.diff()).fillna(0) * v).cumsum()
    vm = v.iloc[-21:].mean()
    obv_slope = float((obv.iloc[-1] - obv.iloc[-21]) / (vm * 20)) if vm else None
    tenkan = (h.rolling(9).max() + l.rolling(9).min()) / 2
    kijun = (h.rolling(26).max() + l.rolling(26).min()) / 2
    span_a = ((tenkan + kijun) / 2).shift(26)
    span_b = ((h.rolling(52).max() + l.rolling(52).min()) / 2).shift(26)
    ctop, cbot = max(span_a.iloc[-1], span_b.iloc[-1]), min(span_a.iloc[-1], span_b.iloc[-1])
    ichi = "au-dessus" if last > ctop else "en dessous" if last < cbot else "dans le nuage"
    don_hi, don_lo = h.iloc[-56:-1].max(), l.iloc[-56:-1].min()
    breakout = "haussière" if last > don_hi else "baissière" if last < don_lo else None
    res3m, sup3m = h.iloc[-63:].max(), l.iloc[-63:].min()

    perf = lambda d: float(last / c.iloc[-d - 1] - 1) if len(c) > d else None
    hi52, lo52 = h.iloc[-252:].max(), l.iloc[-252:].min()
    r1y = c.pct_change().dropna().iloc[-252:]
    vol_ann = float(r1y.std() * math.sqrt(252))
    down = r1y[r1y < 0]
    ann_ret = float((1 + r1y).prod() ** (252 / len(r1y)) - 1)
    sharpe = (ann_ret - 0.03) / vol_ann if vol_ann else None
    sortino = (ann_ret - 0.03) / float(down.std() * math.sqrt(252)) if len(down) > 5 and down.std() else None
    w = c.iloc[-252:]
    max_dd = float((w / w.cummax() - 1).min())
    atr_pct = atr / c
    vol_regime = float(atr_pct.iloc[-1] / atr_pct.iloc[-252:].mean()) if atr_pct.iloc[-252:].mean() else None

    cross, cross_days = None, None
    sg = np.sign((sma50 - sma200).iloc[-61:].values)
    for i in range(len(sg) - 1, 0, -1):
        if sg[i] != sg[i - 1] and sg[i] != 0:
            cross, cross_days = ("golden" if sg[i] > 0 else "death"), len(sg) - 1 - i
            break
    macd_cross = None
    hs = np.sign(hist.iloc[-11:].values)
    for i in range(len(hs) - 1, 0, -1):
        if hs[i] != hs[i - 1] and hs[i] != 0:
            macd_cross = "haussier" if hs[i] > 0 else "baissier"
            break

    rs_6m = beta = corr = None
    if bench is not None:
        b = bench.reindex(c.index).ffill()
        if b.dropna().size > 200:
            rs_6m = float((last / c.iloc[-127]) / (b.iloc[-1] / b.iloc[-127]) - 1)
            m = pd.concat([r1y, b.pct_change().reindex(r1y.index)], axis=1).dropna()
            if len(m) > 100:
                cv = np.cov(m.iloc[:, 0], m.iloc[:, 1])
                beta = float(cv[0, 1] / cv[1, 1])
                corr = float(np.corrcoef(m.iloc[:, 0], m.iloc[:, 1])[0, 1])
    mom_12_1 = float(c.iloc[-22] / c.iloc[-253] - 1) if len(c) > 253 else None
    vol_ratio = float(v.iloc[-5:].mean() / v.iloc[-50:].mean()) if v.iloc[-50:].mean() else None

    above50, above200 = last > sma50.iloc[-1], last > sma200.iloc[-1]
    s50_up = sma50.iloc[-1] > sma50.iloc[-21]
    if above50 and above200 and sma50.iloc[-1] > sma200.iloc[-1] and s50_up:
        trend = "Haussière forte"
    elif above200 and (above50 or s50_up):
        trend = "Haussière"
    elif not above50 and not above200 and sma50.iloc[-1] < sma200.iloc[-1] and not s50_up:
        trend = "Baissière forte"
    elif not above200:
        trend = "Baissière"
    else:
        trend = "Neutre"
    checks = {
        "Cours au-dessus de la MM50": above50, "Cours au-dessus de la MM200": above200,
        "MM50 au-dessus de la MM200": sma50.iloc[-1] > sma200.iloc[-1], "MACD au-dessus de son signal": macd.iloc[-1] > sig.iloc[-1],
        "RSI en zone haussière saine (45-70)": 45 <= r.iloc[-1] <= 70, "+DI > -DI (pression acheteuse)": pdi.iloc[-1] > mdi.iloc[-1],
        "Surperforme son indice sur 6 mois": (rs_6m or 0) > 0, "En hausse sur 3 mois": (perf(63) or 0) > 0,
        "Au-dessus du nuage Ichimoku": ichi == "au-dessus", "OBV en hausse (volumes acheteurs)": (obv_slope or 0) > 0,
    }
    raw = sum(1 if bool(x) else -1 for x in checks.values())
    # tendance technique : libellés descriptifs (SN.SIGNALS), volontairement pas « achat / vente »
    signal = SN.SIGNALS[0 if raw >= 6 else 1 if raw >= 2 else 2 if raw > -2 else 3 if raw > -6 else 4]
    # Courbes pour la fiche : 1 an de séances en bougies (ouverture, plus haut, plus bas, clôture)
    # et indicateurs ; plus 10 ans en bougies hebdomadaires (clé "w") pour les durées longues.
    idx = list(range(max(len(c) - 252, 0), len(c)))
    o = df["Open"] if "Open" in df else c
    chart = candles(df.index, idx, o, h, l, c, v)
    chart.update({
        "s50": [sig4(sma50.iloc[i]) for i in idx], "s200": [sig4(sma200.iloc[i]) for i in idx],
        "bu": [sig4(bb_up.iloc[i]) for i in idx], "bl": [sig4(bb_lo.iloc[i]) for i in idx],
        "rsi": [None if math.isnan(r.iloc[i]) else round(float(r.iloc[i])) for i in idx],
        "macd": [sig4(macd.iloc[i]) for i in idx], "sig": [sig4(sig.iloc[i]) for i in idx],
    })
    w = weekly_chart(weekly)
    if w:
        chart["w"] = w
    older = list(range(max(len(c) - 504, 0), max(len(c) - 252, 0)))
    if len(older) > 20:  # plein graphique : l'année d'avant, pour deux ans de bougies et des moyennes longues complètes
        chart["p"] = candles(df.index, older, o, h, l, c, v)
    wk = c.iloc[-252:].iloc[::5]
    spark = [round(float(x / wk.iloc[0] * 100), 1) for x in wk]
    f = lambda x: None if x is None or (isinstance(x, float) and math.isnan(x)) else round(float(x), 4)
    return {
        "trend": trend, "signal": signal, "tech_raw": raw, "tech_checks": {k: bool(v) for k, v in checks.items()},
        "rsi": f(r.iloc[-1]), "stoch": f(stoch.iloc[-1]), "willr": f(willr.iloc[-1]), "mfi": f(mfi.iloc[-1]),
        "macd_pos": bool(macd.iloc[-1] > sig.iloc[-1]), "macd_hist_pct": f(hist.iloc[-1] / last), "macd_cross": macd_cross,
        "adx": f(a.iloc[-1]), "di_pos": bool(pdi.iloc[-1] > mdi.iloc[-1]),
        "dist_sma20": f(last / sma20.iloc[-1] - 1), "dist_sma50": f(last / sma50.iloc[-1] - 1),
        "dist_sma200": f(last / sma200.iloc[-1] - 1), "sma_cross": cross, "sma_cross_days": cross_days,
        "pct_b": f((last - bb_lo.iloc[-1]) / (bb_up.iloc[-1] - bb_lo.iloc[-1])) if (bb_up.iloc[-1] - bb_lo.iloc[-1]) else None,
        "bb_squeeze": f(bb_w.iloc[-1] / bb_w.iloc[-126:].mean()) if bb_w.iloc[-126:].mean() else None,
        "atr_pct": f(atr_pct.iloc[-1]), "vol_regime": f(vol_regime),
        "ichimoku": ichi, "obv_trend": f(obv_slope), "breakout55": breakout,
        "dist_res3m": f(last / res3m - 1), "dist_sup3m": f(last / sup3m - 1),
        "from_high": f(last / hi52 - 1), "from_low": f(last / lo52 - 1),
        "range_pos": f((last - lo52) / (hi52 - lo52)) if hi52 != lo52 else None,
        "perf_1w": f(perf(5)), "perf_1m": f(perf(21)), "perf_3m": f(perf(63)), "perf_6m": f(perf(126)),
        "perf_1y": f(perf(252)), "perf_ytd": f(ytd(c)),
        "mom_12_1": f(mom_12_1), "rs_6m": f(rs_6m), "beta": f(beta), "corr": f(corr),
        "volatility": f(vol_ann), "sharpe": f(sharpe), "sortino": f(sortino), "max_dd": f(max_dd),
        "vol_ratio": f(vol_ratio), "spark": spark, "chart": chart,
        "chg_1d": f(last / c.iloc[-2] - 1), "chg_5d": f(perf(5)), "last_px": f(last), "last_date": c.index[-1].strftime("%Y-%m-%d"),
    }


def download_history(symbols):
    log(f"Historique de {len(symbols)} titres…")
    out = {}
    for i in range(0, len(symbols), 100):
        chunk = symbols[i:i + 100]
        got = None
        for _ in range(3):
            try:
                got = P.history(chunk, period="2y", adjusted=False)  # corrigés des divisions, pas des dividendes
                break
            except Exception as e:
                log("  nouvel essai", e)
                time.sleep(5)
        if got is None:
            continue
        out.update(got)
        log(f"  {min(i + 100, len(symbols))}/{len(symbols)}")
    STALE[:] = refresh_stale(out)
    # le fournisseur ne lève pas forcément d'erreur en cas de limitation : on reprend les titres vides
    for rnd in range(3):
        missing = [s for s in symbols if s not in out or out[s] is None or len(out[s].dropna(subset=["Close"]) if "Close" in out[s] else []) < 50]
        if not missing:
            break
        log(f"  reprise historique {rnd + 1} : {len(missing)} titres, pause…")
        time.sleep(20 * (rnd + 1))
        for i in range(0, len(missing), 40):
            chunk = missing[i:i + 40]
            try:
                out.update(P.history(chunk, period="2y", threads=False, adjusted=False))
            except Exception:
                continue
    return out


def fx_history(prev=None):
    """Lot 2.5 : euro en dollars (USD pour 1 EUR), clôtures quotidiennes sur 10 ans, même source que le taux du jour.
    -> {"d0": AAAA-MM-JJ, "dt": [jours depuis d0], "v": [taux]} ; en cas d'échec, la série précédente (ou None)."""
    try:
        df = P.history(["EURUSD=X", "GBPUSD=X"], period="10y").get("EURUSD=X")  # deux symboles : format de réponse habituel
        if df is None or "Close" not in df:
            raise ValueError("série vide")
        cl = df["Close"].dropna()
        cl = cl[(cl > 0.5) & (cl < 2.5)]  # cotations aberrantes écartées (jamais vues hors de cet intervalle)
        if len(cl) < 200:
            raise ValueError(f"{len(cl)} séances seulement")
        d0 = cl.index[0]
        out = {"d0": d0.strftime("%Y-%m-%d"), "dt": [int((d - d0).days) for d in cl.index], "v": [round(float(x), 5) for x in cl]}
        SRC.mark("change", len(cl))
        log(f"Taux EUR/USD : {len(cl)} séances depuis {out['d0']}")
        return out
    except Exception as e:
        log("Taux EUR/USD historiques indisponibles :", e)
        return (prev or {}).get("fx_hist")


FX_DAILY = ("GBP", "CHF", "SEK", "DKK", "NOK", "PLN", "CAD")  # devises de cotation autres que le dollar et l'euro


def fx_daily(prev=None):
    """Taux quotidiens en dollars pour 1 unité, sur 10 ans (coût des achats du portefeuille au taux de leur date).
    -> {devise: {"d0", "dt", "v"}} ; devise en échec : série précédente."""
    old = (prev or {}).get("fx_d") or {}
    try:
        got = P.history([c + "USD=X" for c in FX_DAILY], period="10y", adjusted=False)
    except Exception as e:
        log("Taux de change quotidiens indisponibles :", e)
        got = {}
    out = {}
    for c in FX_DAILY:
        df = got.get(c + "USD=X")
        cl = df["Close"].dropna() if df is not None and "Close" in df else []
        if len(cl) >= 200:
            m = float(cl.median())
            cl = cl[(cl > m / 2.5) & (cl < m * 2.5)]  # cotations aberrantes écartées
            d0 = cl.index[0]
            out[c] = {"d0": d0.strftime("%Y-%m-%d"), "dt": [int((d - d0).days) for d in cl.index], "v": [float(f"{float(x):.5g}") for x in cl]}
        elif old.get(c):
            out[c] = old[c]
    return out


def download_weekly(symbols):
    """Cours hebdomadaires sur 10 ans (corrigés des divisions, pas des dividendes) -> {symbole: DataFrame} (bougies des durées longues de la fiche).
    Facultatif : en cas d'échec, les fiches gardent leurs bougies quotidiennes d'un an."""
    log(f"Cours hebdomadaires 10 ans de {len(symbols)} titres…")
    out = {}
    for i in range(0, len(symbols), 100):
        chunk = symbols[i:i + 100]
        for k in range(3):
            try:
                out.update(P.history(chunk, period="10y", interval="1wk", adjusted=False))
                break
            except Exception as e:
                log("  nouvel essai", e)
                time.sleep(5 * (k + 1))
    return out


def split_history(syms, hist, weekly, prev=None):
    """Divisions d'actions des 10 dernières années -> {symbole: [[date, rapport]]}. Cours quotidiens (2 ans) pour les récentes ;
    les cours hebdomadaires signalent les anciennes, dont la date exacte est lue une seule fois dans les cours quotidiens sur 10 ans."""
    day = lambda d: date.fromisoformat(d)
    near = lambda L, x: any(abs((day(d) - day(x[0])).days) <= 7 and abs(v / x[1] - 1) < 0.001 for d, v in L)
    out, todo = {}, {}
    for s in syms:
        df = hist.get(s)
        new = EV.splits(df, s)
        old = [x for x in (prev or {}).get(s) or [] if not near(new, x)]
        out[s] = sorted(old + new)
        miss = [x for x in EV.splits(weekly.get(s), s) if not near(out[s], x)]
        if miss:
            todo[s] = miss
    L = sorted(todo)
    for i in range(0, len(L), 50):
        try:
            got = P.history(L[i:i + 50], period="10y", adjusted=False)
        except Exception as e:
            log("  divisions anciennes : lot ignoré", e)
            continue
        for s in L[i:i + 50]:  # jamais la date de la semaine, trop approximative : une division non datée est redemandée la fois suivante
            out[s] = sorted(out[s] + [x for x in EV.splits(got.get(s), s) if not near(out[s], x)])
    lim = (date.today() - timedelta(days=3660)).isoformat()
    out = {s: [x for x in v if x[0] >= lim] for s, v in out.items()}
    log(f"Divisions d'actions sur 10 ans : {sum(map(len, out.values()))} pour {sum(map(bool, out.values()))} titres ({len(L)} relus en quotidien)")
    return out


DIV_M = {}  # {symbole: ({"AAAA-MM": dividende}, premier mois coté)}


def download_monthly(symbols):
    """Cours mensuels non ajustés des dividendes sur 10 ans -> {symbole: {"AAAA-MM": cours}}
    (valorisation par rapport à l'historique de la société). DIV_M reçoit les dividendes mensuels de la même réponse."""
    log(f"Cours mensuels 10 ans de {len(symbols)} titres…")
    out = {}
    for i in range(0, len(symbols), 100):
        chunk = symbols[i:i + 100]
        for k in range(3):
            try:
                got = P.history(chunk, period="10y", interval="1mo", adjusted=False)
                out.update({s: VH.monthly_closes(df) for s, df in got.items()})
                DIV_M.update({s: EV.months(df) for s, df in got.items()})
                break
            except Exception as e:
                log("  nouvel essai", e)
                time.sleep(5 * (k + 1))
    missing = [s for s in symbols if not out.get(s)]
    for i in range(0, len(missing), 40):  # refus passagers du fournisseur : un nouvel essai, sans parallélisme
        try:
            got = P.history(missing[i:i + 40], period="10y", interval="1mo", adjusted=False, threads=False)
        except Exception as e:
            log("  échec du nouvel essai", e)
            continue
        out.update({s: VH.monthly_closes(df) for s, df in got.items()})
        DIV_M.update({s: EV.months(df) for s, df in got.items()})
    return {s: v for s, v in out.items() if v}


STALE = []  # titres encore sans la séance attendue après le nouvel essai (rapport qualité)


def _last_close_date(df):
    try:
        s = df["Close"].dropna()
        return s.index[-1].date() if len(s) else None
    except Exception:
        return None


def add_last_session(df, q, expected):
    """La nuit, l'historique laisse parfois la dernière séance vide alors que le dernier cours est connu. Ajoute cette séance
    si le cours est bien du jour attendu, et si la clôture précédente est celle de l'historique (aucune séance sautée,
    ni division ce jour-là). Sinon None : rien n'est deviné. L'ouverture et le dividende du jour, inconnus, restent vides."""
    ok = lambda v: isinstance(v, (int, float)) and math.isfinite(v) and v > 0
    if not q or q.get("day") != expected or not ok(q.get("px")) or not ok(q.get("prev")):
        return None
    s = df["Close"].dropna()
    if not len(s) or s.index[-1].date() >= expected or abs(s.iloc[-1] / q["prev"] - 1) > 0.002:
        return None
    px, hi, lo = q["px"], q.get("hi"), q.get("lo")
    if ok(hi) and ok(lo):
        if not lo * 0.98 <= px <= hi * 1.02:
            return None
        hi, lo = max(hi, px), min(lo, px)
    else:
        hi = lo = float("nan")
    d = pd.Timestamp(expected)
    if s.index.tz is not None:
        d = d.tz_localize(s.index.tz)
    row = {"High": hi, "Low": lo, "Close": px, "Adj Close": px,
           "Volume": q["vol"] if ok(q.get("vol")) else float("nan"), "Dividends": float("nan"), "Stock Splits": 0.0}
    out = df.loc[df.index < d].copy()
    out.loc[d] = [row.get(k, float("nan")) for k in out.columns]
    return out


def refresh_stale(out, now=None):
    """Retélécharge, avec des bornes explicites (end exclusif = demain), les titres dont la dernière
    séance est antérieure à la séance attendue sur leur place. Journalise le retard restant."""
    now = now or datetime.now(timezone.utc)
    exp = {s: FR.expected_session(FR.market_of(s), now, s) for s in out}  # chaque place a son calendrier
    stale = [s for s, df in out.items() if df is not None and (_last_close_date(df) or date.min) < exp[s]]
    if not stale:
        return []
    log(f"  {len(stale)} titres sans la séance attendue ({ {d.isoformat(): n for d, n in Counter(exp[s] for s in stale).items()} }) : nouvel essai…")
    start = (now - timedelta(days=740)).strftime("%Y-%m-%d")
    end = (now + timedelta(days=1)).strftime("%Y-%m-%d")
    for i in range(0, len(stale), 50):
        chunk = stale[i:i + 50]
        try:
            got = P.history(chunk, start=start, end=end, adjusted=False)
        except Exception as e:
            log("  échec du nouvel essai", e)
            continue
        for s in chunk:
            x = got.get(s)
            if x is None:
                continue
            if (_last_close_date(x) or date.min) > (_last_close_date(out[s]) or date.min):
                out[s] = x
    late = lambda s: (_last_close_date(out[s]) or date.min) < exp[s]
    todo = [s for s in stale if late(s) and _last_close_date(out[s])]

    def one(s):
        try:
            return s, add_last_session(out[s], P.last_quote(s), exp[s])
        except Exception:
            return s, None
    if todo:
        try:  # exemple dans le journal : permet de voir ce que la source renvoie quand rien n'est complété
            log(f"  dernier cours de {todo[0]} : {P.last_quote(todo[0])} ; historique : {float(out[todo[0]]['Close'].dropna().iloc[-1]):.6g}")
        except Exception as e:
            log(f"  dernier cours de {todo[0]} : {type(e).__name__} {e}")
        with ThreadPoolExecutor(max_workers=6) as ex:
            found = {s: x for s, x in ex.map(one, todo) if x is not None}
        out.update(found)
        log(f"  dernière séance complétée par le dernier cours : {len(found)}/{len(todo)} titres")
    still = [s for s in stale if late(s)]
    if still:
        log(f"  ALERTE fraîcheur : {len(still)} titres toujours sans la séance attendue, ex. {still[:8]}")
    return still


def finalize_rows(rows, today_iso, hist=None):
    """Contrôles communs aux modes complet et --quick : ratios aberrants -> None, dates de résultats
    passées -> None, champs des cycliques, règles des séries (hist_rules : zéros, CA négatif, ruptures,
    VE des financières). Renvoie {champ: [symboles dont la valeur a été annulée]}."""
    fixed = {}
    if hist is None:
        hist = load_json(os.path.join(DATA_DIR, "history.json"), {}).get("items", {})
    # D7 : même ticker aux États-Unis et en Europe (MRK / MRK.DE, BA / BA.L) -> le titre européen garde son suffixe
    seen = {}
    for r in rows:
        seen[r.get("ticker")] = seen.get(r.get("ticker"), 0) + 1
    for r in rows:
        if seen.get(r.get("ticker"), 0) > 1 and r.get("index") != "SP500" and r.get("id"):
            r["ticker"] = r["id"]
    for r in rows:
        if r.get("country") in COUNTRY_FR:  # lignes reprises d'une collecte antérieure
            r["country"] = COUNTRY_FR[r["country"]]
        HR.row_rules(r, hist.get(r["id"]))
        RT.div_rule(r, today_iso)
        for k in RT.sanitize_row(r):
            fixed.setdefault(k, []).append(r["id"])
        for k in SK.sane_row(r):
            fixed.setdefault(k, []).append(r["id"])
        if r.get("next_earnings") and not RT.future_or_none(r["next_earnings"], today_iso):
            fixed.setdefault("next_earnings", []).append(r["id"])
            r["next_earnings"] = None
        r.update(RT.cyclical_fields(r))
    return fixed


def attach_events(rows, hist, prev, today):
    """Lot 3 : publications de résultats et réaction du cours, dividendes récents (voir events.py). Jamais bloquant."""
    try:
        EV.log_passed(prev, today)
        n = EV.build(rows, hist, load_json(os.path.join(DATA_DIR, "history.json"), {}).get("items", {}),
                     lambda r: INDICES[r["index"]]["bench"])
        EV.refresh_dividends(rows, hist, today)
        log(f"Publications de résultats : {n} sociétés, {sum(bool(r.get('ex_div')) for r in rows)} détachements à venir")
    except Exception as e:
        log("Publications de résultats indisponibles :", repr(e))


def fetch_calendar_earnings(sym, today):
    """Prochaine date de résultats via le calendrier Yahoo (si .info ne donne qu'une date passée)."""
    try:
        return RT.next_from_calendar(P.calendar(sym), today)
    except Exception:
        return None


def history_and_previous(companies, generated):
    """Instantané compact de cette génération + comparaison avec l'instantané de référence."""
    for c in companies:  # lignes reprises d'une génération précédente : anciens libellés
        if c.get("signal"):
            c["signal"] = SN.norm_signal(c["signal"])
    prev_gen, prev_rows = SN.reference(HIST_DIR, generated[:10])
    SN.apply_previous(companies, prev_rows)
    SN.save(HIST_DIR, companies, generated)
    SN.prune(HIST_DIR, generated)
    return prev_gen


def score_tracking(companies, hist):
    """Performance ultérieure des quintiles de note (instantanés de data/history/), voir score_perf.py."""
    try:
        last = max((c.get("last_date") for c in companies if c.get("last_date")), default=date.today().isoformat())
        res = SPF.from_history(HIST_DIR, hist, last, {c["id"]: c["index"] for c in companies})
        h = res["horizons"]
        log("Suivi de la note : " + ", ".join(f"{k} {v['n_starts']} date(s) de départ" + (f" (premier résultat vers le {v['next']})" if v.get("next") else "")
                                             for k, v in h.items()))
        return res
    except Exception as e:  # jamais bloquant pour la publication
        log(f"Suivi de la note indisponible : {e}")
        return None


def log_freshness(fr):
    for k, v in fr.items():
        msg = (f"Fraîcheur {k} : dernière séance {v['last_date']} (attendue {v['expected']}, retard {v['lag']}), "
               f"{v['n_late']} titres en retard, {v['n_missing']} sans cours")
        log(("ALERTE " if v["alert"] else "") + msg)


# =============================================================== 6. Notes
# Voir scoring.py (piliers, pondérations, winsorisation, cycliques, timing technique).


# =============================================================== 7. Main
def clean(o):
    if isinstance(o, dict):
        return {k: clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.floating, float)):
        f = float(o)
        return None if (math.isnan(f) or math.isinf(f)) else round(f, 5)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.bool_):
        return bool(o)
    return o


def attach_news(payload):
    """Ajoute les actualités (data/news.json, data/stock_news.json) au moment de construire la page."""
    nj = load_json(os.path.join(DATA_DIR, "news.json"), {})
    sn = load_json(os.path.join(DATA_DIR, "stock_news.json"), {})
    out = dict(payload, news={"updated": nj.get("updated"), "sources": nj.get("sources", []), "items": nj.get("items", [])})
    if sn:
        out["companies"] = [dict(c, news=sn.get(c["id"]) or []) for c in out.get("companies", [])]
    seg = load_json(os.path.join(DATA_DIR, "segments.json"), {}).get("items", {})
    import esef as ESEF  # nettoyage des libellés déjà enregistrés (en-têtes de date ou de variation)
    seg.update({k: ESEF.sanitize_item(v) for k, v in
                load_json(os.path.join(DATA_DIR, "segments_eu.json"), {}).get("items", {}).items()})  # esef.py (Europe)
    if seg:  # ventilation du chiffre d'affaires (segments.py, rapports SEC)
        out["companies"] = [dict(c, seg=seg[c["id"]]) if c["id"] in seg else c for c in out.get("companies", [])]
    ops = load_json(os.path.join(DATA_DIR, "kpi_ops.json"), {}).get("items", {})
    if ops:  # indicateurs d'activité trimestriels (kpi_ops.py)
        out["companies"] = [dict(c, ops=ops[c["id"]]["series"]) if c["id"] in ops else c for c in out.get("companies", [])]
    logos = load_json(os.path.join(DATA_DIR, "logos.json"), {}).get("items", {})
    if logos:  # U4 : logo intégré à la fiche (logos.py), plus de requête vers un site tiers
        out["companies"] = [dict(c, logo=logos[c["id"]]) if c["id"] in logos else c for c in out.get("companies", [])]
    hist = load_json(os.path.join(DATA_DIR, "history.json"), {}).get("items", {})
    if hist:  # historique long des comptes (history.py)
        out["companies"] = [dict(c, hist=hist[c["id"]]) if c["id"] in hist else c for c in out.get("companies", [])]
    rules = FI.load("retenue_source.json")  # lot 4 : siège légal, PEA indicatif, retenue à la source
    out["tax"] = FI.compact(rules)
    out["sources"] = SRC.table()
    out["companies"] = FI.attach(out.get("companies", []), FI.load("sieges.json"), {k: v["pays"] for k, v in rules["pays"].items()}, FI.overrides())
    today = datetime.now().date()  # lot 5 : transactions des dirigeants et positions des fonds suivis (SEC)
    out["companies"] = INS.attach(out["companies"], load_json(os.path.join(DATA_DIR, "insiders.json"), {}), today)
    out["companies"], out["funds"], out["fpages"], out["f13_cov"] = F13.attach(out["companies"], load_json(os.path.join(DATA_DIR, "funds13f.json"), {}))
    out["refused"] = garde.last_refusal()
    if os.path.exists(ETF.OUT):  # lot 6 : ETF, compositions (N-PORT, SEC) et séries mensuelles du simulateur
        out["companies"], out["etfs"], out["ehold"], out["fx_m"], out["ealias"] = ETF.attach(out["companies"])
    curves = {c["id"]: VC.curve(c, c.get("hist"), c.get("mo"), out.get("fx_m")) for c in out["companies"]}  # PER et VE/EBITDA dans le temps
    out["companies"] = [dict(c, vc=curves[c["id"]]) if curves[c["id"]] else c for c in out["companies"]]
    try:
        out["alerts"] = AL.build(out["companies"], out.get("etfs"))
        out["ftable"] = filtres.build(out["companies"], out.get("etfs"), out.get("fx"))
    except Exception as e:  # jamais bloquant pour la publication
        log("Alertes indisponibles :", repr(e))
    return out


def build_html(payload, collected=False):
    """collected=True : la page suit une collecte (complète ou du jour), la date de génération doit être neuve."""
    if payload.get("companies"):  # thèmes toujours conformes à knowledge.py, même quand seules les actualités changent
        payload["themes"] = KB.apply_themes(payload["companies"])
    payload = attach_news(payload)
    tpl = SB.template()
    try:
        BC.check(payload, tpl, os.path.join(DATA_DIR, "last_build.json"), require_new=collected)
    except BC.BuildError as e:
        log(str(e))
        sys.exit(2)
    if not SINGLE_FILE:
        sizes = SB.write_site(payload, tpl, OUTPUT_SITE, live=load_json(os.path.join(DATA_DIR, "live.json"), None))
        charts = [v for k, v in sizes.items() if k.startswith("data/charts/")]
        log(f"Site écrit : {OUTPUT_SITE} (index.html {sizes['index.html'] / 1e3:.0f} Ko, data/main.json "
            f"{sizes['data/main.json'] / 1e6:.2f} Mo, {len(charts)} fiches {sum(charts) / 1e6:.1f} Mo)")
        return
    data = json.dumps({k: v for k, v in payload.items() if k != "base"}, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    with open(OUTPUT_HTML, "w", encoding="utf-8") as f:
        f.write(tpl.replace("/*__DATA__*/null", data).replace("/*__I18N_EN__*/{}", SB.dumps(SB.i18n_en()).replace("</", "<\\/"), 1))
    log(f"Tableau de bord écrit : {OUTPUT_HTML}")


REFUSED = 3  # code de sortie : collecte complète refusée, page construite avec les données précédentes

COMPACT_DROP = ("long_name", "yahoo_sector", "yahoo_industry", "city", "equity")

MARKET_KEYS = ["trend", "signal", "rsi", "perf_1w", "perf_1m", "perf_3m", "perf_6m", "perf_ytd", "perf_1y", "dist_sma200", "from_high",
               "volatility", "spark", "tech_checks", "tech_raw", "chg_1d", "last_px", "last_date", "chart"]


def to_companies(df):
    companies = clean(df.astype(object).where(df.notna(), None).to_dict(orient="records"))
    for c in companies:
        for k in COMPACT_DROP:
            c.pop(k, None)
        for k in ("rank", "n_index", "sector_rank"):
            if c.get(k) is not None:
                c[k] = int(c[k])
    return companies


def tr_fields(df, row):
    t = total_returns(df, row.get("ex_div"))
    return {"tr_ytd": t.get("perf_ytd"), "tr_1y": t.get("perf_1y")}


def quick_update():
    """Mise à jour quotidienne : cours, variation du jour, signaux techniques et notes.
    Les données financières (comptes, KPI) restent celles de la dernière collecte complète."""
    t0 = time.time()
    prev = load_json(MAIN_JSON, {})
    rows = prev.get("companies") or []
    if not rows:
        log("Pas de collecte complète disponible : lancement d'une collecte complète.")
        return False
    syms = [c["id"] for c in rows]
    hist = download_history(syms + [v["bench"] for v in INDICES.values()])
    SRC.mark("cours", sum(1 for s in syms if _last_close_date(hist.get(s)) and s not in STALE))
    weekly = download_weekly(syms + [v["bench"] for v in INDICES.values()])
    ok = repriced = 0
    spl = split_history(syms, hist, weekly, {r["id"]: r.get("spl") for r in rows})
    base = prev.get("base") or {}  # absent tant qu'aucune collecte complète n'a eu lieu avec cette version : valeurs laissées telles quelles
    for row in rows:
        row.setdefault("stale", False)
        bench = hist.get(INDICES[row["index"]]["bench"])
        t = technicals(hist.get(row["id"]), bench["Close"] if bench is not None and "Close" in bench else None, weekly.get(row["id"]))
        row["spl"] = spl.get(row["id"]) or None
        if t:
            row.update(t)
            row.update(tr_fields(hist.get(row["id"]), row))
            repriced += RT.reprice(row, base.get(row["id"]), row["spl"])
            ok += 1
    now = datetime.now()
    attach_events(rows, hist, {r["id"]: dict(r) for r in rows}, now.date())
    fixed = finalize_rows(rows, now.strftime("%Y-%m-%d"))
    for r in rows:
        if r.get("val_hist"):
            r.update(VH.summary(r["val_hist"], r.get("pe"), r.get("ev_ebitda")))
    log(f"Capitalisations et multiples recalculés au dernier cours : {repriced}/{len(rows)} sociétés")
    companies = to_companies(score(pd.DataFrame(rows)))
    markets = dict(prev.get("markets") or {})
    for k, v in INDICES.items():
        t = technicals(hist.get(v["bench"]), None, weekly.get(v["bench"]))
        if t:
            markets[k] = {kk: t.get(kk) for kk in MARKET_KEYS}
    generated = now.strftime("%Y-%m-%d %H:%M")
    themes = KB.apply_themes(companies)
    previous = history_and_previous(companies, generated)
    sperf = score_tracking(companies, hist)
    fr = FR.report(companies, markets)
    log_freshness(fr)
    qa = QA.build(companies, generated, fr, prev.get("failed"), fixed, STALE)
    QA.log_report(qa, log)
    payload = clean(dict(prev, generated=generated, previous=previous, markets=markets, weights=WEIGHTS, fx_hist=fx_history(prev), fx_d=fx_daily(prev),
                         data_version=BC.DATA_VERSION,
                         themes=themes, companies=companies, freshness=fr, quality=qa, score_perf=sperf,
                         fundamentals_date=prev.get("fundamentals_date") or prev.get("generated")))
    save_json(MAIN_JSON, payload)
    build_html(payload, collected=True)
    log(f"Mise à jour quotidienne en {time.time() - t0:.0f}s — {ok}/{len(rows)} titres avec des cours à jour")
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="nb de sociétés par indice (test)")
    ap.add_argument("--tickers", default="", help="liste de symboles Yahoo séparés par des virgules (test)")
    ap.add_argument("--workers", type=int, default=5)
    ap.add_argument("--html-only", action="store_true")
    ap.add_argument("--quick", action="store_true", help="cours et signaux du jour seulement")
    ap.add_argument("--accepter", action="store_true", help="publier la collecte complète même si le garde-fou la refuse (changement voulu)")
    ap.add_argument("--single-file", action="store_true",
                    help="un seul fichier screener.html (sinon : site web/ avec données chargées à la demande)")
    args = ap.parse_args()
    global SINGLE_FILE
    SINGLE_FILE = args.single_file
    for d in (HIST_DIR, FIN_DIR, Q_DIR, A_DIR):
        os.makedirs(d, exist_ok=True)
    if args.html_only:
        build_html(load_json(MAIN_JSON, {}))
        return
    if args.quick and quick_update():
        return

    t0 = time.time()
    sp, st = get_sp500(), get_stoxx600()
    SRC.mark("sp500", len(sp))
    if args.limit:
        sp, st = sp[: args.limit], st[: args.limit]
    if args.tickers:
        want = {t.strip() for t in args.tickers.split(",") if t.strip()}
        sp, st = [u for u in sp if u["id"] in want], [u for u in st if u["id"] in want]
        unknown = want - {u["id"] for u in sp + st}
        if unknown:
            log(f"Symboles absents de l'univers ignorés : {sorted(unknown)}")
    fr = FRA.members(log=log)
    universe = FRA.merge(sp + st, {k: v for k, v in fr.items() if not args.tickers or k in want})
    log(f"Univers : {len(sp)} S&P 500 + {len(st)} STOXX 600 + {len(universe) - len(sp) - len(st)} sociétés françaises de plus ({len(fr)} dans la liste)")
    syms = [u["id"] for u in universe]

    hist = download_history(syms + [v["bench"] for v in INDICES.values()])
    SRC.mark("cours", sum(1 for s in syms if _last_close_date(hist.get(s)) and s not in STALE))
    monthly = download_monthly(syms)
    weekly = download_weekly(syms + [v["bench"] for v in INDICES.values()])

    log("Profils & KPI…")
    infos = {}
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        for k, (s, res) in enumerate(zip(syms, ex.map(fetch_info, syms)), 1):
            infos[s] = res
            if k % 100 == 0:
                log(f"  {k}/{len(syms)}")
    for rnd in range(3):
        missing = [s for s in syms if not infos.get(s)]
        if not missing:
            break
        log(f"  reprise {rnd + 1} : {len(missing)} titres, pause…")
        time.sleep(30 * (rnd + 1))
        with ThreadPoolExecutor(max_workers=2) as ex:
            for s, res in zip(missing, ex.map(fetch_info, missing)):
                infos[s] = res

    SRC.mark("comptes", sum(map(bool, infos.values())))
    today = date.today()
    no_date = [s for s in syms if infos.get(s) and not RT.pick_next_earnings(infos[s], today)]
    if no_date:
        log(f"Prochains résultats : calendrier Yahoo pour {len(no_date)} sociétés sans date future…")
        with ThreadPoolExecutor(max_workers=args.workers) as ex:
            cal_dates = dict(zip(no_date, ex.map(lambda x: fetch_calendar_earnings(x, today), no_date)))
    else:
        cal_dates = {}

    log("États financiers (cache 28 j)…")
    fins = {}
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        for k, (s, res) in enumerate(zip(syms, ex.map(statements, syms)), 1):
            fins[s] = res
            if k % 100 == 0:
                log(f"  {k}/{len(syms)}")

    log("Comptes trimestriels (retéléchargés seulement après une nouvelle publication)…")
    quarters = {}
    qmrq = lambda s: SK.fetch_quarterly(s, (infos.get(s) or {}).get("mostRecentQuarter"), Q_DIR)
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        for k, (s, res) in enumerate(zip(syms, ex.map(qmrq, syms)), 1):
            quarters[s] = res
            if k % 100 == 0:
                log(f"  {k}/{len(syms)}")

    no_q = [s for s in syms if not SK.has_quarters(quarters.get(s))]
    log(f"Comptes annuels pour {len(no_q)} sociétés sans comptes trimestriels…")
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        for s, res in zip(no_q, ex.map(lambda x: SK.fetch_annual(x, A_DIR), no_q)):
            if res:
                quarters[s] = res

    currencies = set()
    for i in infos.values():
        if i:
            currencies |= {i.get("currency"), i.get("financialCurrency")}
    fx = get_fx({c for c in currencies if c})
    log(f"Taux de change (USD pour 1) : { {k: round(v, 4) for k, v in fx.items()} }")

    prev_payload = load_json(MAIN_JSON, {})
    prev = {r["id"]: r for r in prev_payload.get("companies", [])}

    spl = split_history(syms, hist, weekly, {k: r.get("spl") for k, r in prev.items()})
    rows, failed, az = [], [], {}
    for u in universe:
        s = u["id"]
        info, fin = infos.get(s) or {}, dict(fins.get(s) or {})
        row = dict(u, stale=False)  # True : comptes repris de la collecte précédente (Yahoo en échec)
        if info:
            row.update(fundamentals(info, fx, fin, today))
            if not row.get("next_earnings"):
                row["next_earnings"] = cal_dates.get(s)
        elif s in prev:
            row.update({k: v for k, v in prev[s].items() if k not in u and not k.startswith(("s_", "score", "rank", "theme"))})
            row["stale"] = True
            failed.append(s)
        else:
            failed.append(s)
        if info and fin.get("vhist") and row.get("mcap"):
            cl = monthly.get(s) or {}
            ys = VH.years(fin["vhist"], cl, row["mcap"], VH.last_close(cl),
                          fx.get(major(info.get("financialCurrency") or info.get("currency") or "USD")))
            if any(y["pe"] or y["ev_ebitda"] for y in ys):
                row["val_hist"] = ys
        elif s in prev and prev[s].get("val_hist"):
            row["val_hist"] = prev[s]["val_hist"]
        if u["index"] != "SP500":
            row["sector"] = YAHOO_FR.get(row.get("yahoo_sector"), row.get("yahoo_sector") or "Autre")
            row["industry"] = row.get("yahoo_industry") or ""
            if row.get("long_name"):
                row["name"] = row["long_name"]
            row["hq"] = ", ".join(x for x in [row.get("city"), row.get("country")] if x)
        parts = fin.get("_altman_parts")
        if parts and row.get("mcap") and row["sector"] not in FIN_SECTORS and info:
            fxf = fx.get(major(info.get("financialCurrency") or info.get("currency") or "USD"), 1)
            if parts[3]:
                az[s] = 0.6 * (row["mcap"] / fxf) / parts[3]
                row["altman_z"] = 1.2 * parts[0] + 1.4 * parts[1] + 3.3 * parts[2] + 0.6 * (row["mcap"] / fxf) / parts[3] + 1.0 * parts[4]
        if quarters.get(s) and row.get("mcap"):
            fxq = fx.get(major((info or {}).get("financialCurrency") or (info or {}).get("currency") or "USD"), 1)
            sk = SK.compute(quarters[s], row.get("sector"), row.get("industry"), row["mcap"] / fxq)
            qs = sk.get("qseries")
            if qs:
                for m in ("rev", "ni"):
                    qs[m] = [x * fxq if x is not None else None for x in qs[m]]
            row.update(sk)  # sk_new : recalculé d'après l'instantané de référence (snapshots.py)
        elif s in prev:
            row.update({k: v for k, v in prev[s].items() if k.startswith(("k_", "sk_", "qseries"))})
        bench = hist.get(INDICES[u["index"]]["bench"])
        t = technicals(hist.get(s), bench["Close"] if bench is not None and "Close" in bench else None, weekly.get(s))
        if t:
            row.update(t)
        if info:
            row.update(EV.info_dates(info, today, EV.recent(hist.get(s))))
        dm = DIV_M.get(s)
        dv = EV.dividends(*dm, today.year) if dm else None
        row["spl"] = spl.get(s) or None
        if dv:
            row["dvh"] = dv
        elif not dm and s in prev and prev[s].get("dvh"):
            row["dvh"] = prev[s]["dvh"]
        if u["index"] != "SP500":  # comptes SEC sur 10 ans ailleurs ; ici, nombre d'actions des exercices connus (Yahoo)
            sy = [[v["end"], v["shares"]] for v in fin.get("vhist") or [] if v.get("shares")]
            if sy:
                row["shy"] = sy
        if t:
            row.update(tr_fields(hist.get(s), row))
        row["res"] = (prev.get(s) or {}).get("res")
        rows.append(row)

    attach_events(rows, hist, prev, today)
    raw = {r["id"]: {k: r.get(k) for k in RT.BOUNDS} for r in rows}
    fixed = finalize_rows(rows, today.isoformat())
    base = {}
    for r in rows:
        i = infos.get(r["id"]) or {}
        b = RT.price_base(r, raw[r["id"]], fixed, num(i.get("currentPrice")) or num(i.get("regularMarketPrice")), r.get("last_date"), az.get(r["id"])) \
            if i else (prev_payload.get("base") or {}).get(r["id"])
        if b:
            base[r["id"]] = b
    for r in rows:  # après les contrôles : PER / VE-EBITDA actuels déjà nettoyés
        r.update(VH.summary(r.get("val_hist") or [], r.get("pe"), r.get("ev_ebitda")))
    companies = to_companies(score(pd.DataFrame(rows)))
    themes = KB.apply_themes(companies)

    markets = {}
    for k, v in INDICES.items():
        t = technicals(hist.get(v["bench"]), None, weekly.get(v["bench"]))
        if t:
            markets[k] = {kk: t.get(kk) for kk in MARKET_KEYS}
    now = datetime.now()
    generated = now.strftime("%Y-%m-%d %H:%M")
    why = garde.compare(prev_payload.get("companies") or [], companies, failed) if not (args.limit or args.tickers) else []
    if why and not args.accepter:  # chute anormale : rien n'est écrasé, la page repart des données précédentes
        for w in why:
            log("ALERTE collecte refusée :", w)
        print("::warning::Collecte complète refusée par le garde-fou, données précédentes conservées", flush=True)
        garde.refuse(why, generated)
        build_html(prev_payload)
        sys.exit(REFUSED)
    garde.accept()
    previous = history_and_previous(companies, generated)
    sperf = score_tracking(companies, hist)
    fr = FR.report(companies, markets)
    log_freshness(fr)
    qa = QA.build(companies, generated, fr, failed, fixed, STALE)
    QA.log_report(qa, log)
    payload = clean({
        "generated": generated, "previous": previous, "freshness": fr, "quality": qa, "score_perf": sperf,
        "data_version": BC.DATA_VERSION,
        "fundamentals_date": now.strftime("%Y-%m-%d %H:%M"),
        "count": len(companies), "failed": failed, "weights": WEIGHTS, "fx": fx, "fx_hist": fx_history(prev_payload), "fx_d": fx_daily(prev_payload),
        "indices": {k: v["name"] for k, v in INDICES.items()}, "bench": {k: v.get("bench_name") or v["name"] for k, v in INDICES.items()}, "markets": markets,
        "sector_kpi": {"defs": SK.KPI, "groups": {k: {"name": v[0], "kpis": v[1]} for k, v in SK.GROUPS.items()}},
        "themes": themes, "companies": companies, "base": base,
    })
    save_json(MAIN_JSON, payload)
    light = dict(payload, markets={k: {kk: vv for kk, vv in m.items() if kk != "chart"} for k, m in markets.items()},
                 companies=[{k: v for k, v in c.items() if k != "chart"} for c in payload["companies"]])
    save_json(os.path.join(HIST_DIR, now.strftime("%Y-%m-%d") + ".json"), light)  # instantané sans les courbes
    build_html(payload, collected=True)
    log(f"Terminé en {time.time() - t0:.0f}s — {len(companies)} sociétés, {len(failed)} sans données fraîches {failed[:10]}")


if __name__ == "__main__":
    main()
