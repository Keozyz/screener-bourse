"""Jeu de données FICTIF, pour lancer la suite de tests sur un clone neuf (sans aucune collecte).

    python tests/jeu_fictif.py            crée data/ et web/ si data/screener.json n'existe pas (jamais écrasé)
    python tests/jeu_fictif.py --dans D   même chose dans le dossier D (copie de travail)

Aucune requête : une fausse bibliothèque yfinance fabrique cours et comptes, puis la vraie chaîne (update_data.main, history.py,
events.py, etf.py) les traite comme une collecte complète. La structure est donc toujours celle du code.
Toutes les valeurs sont tirées au hasard, avec une graine par symbole : elles ne décrivent AUCUNE société réelle.
Seuls les symboles et les noms des listes déjà versionnées (stoxx600.json, sieges.json, france_fr1b.json, etf.json) sont réels.
"""
import functools
import json
import os
import sys
import time
import types
import zlib
from datetime import date, datetime, timedelta, timezone

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MARK = "jeu_fictif.txt"
# secteur GICS (français), sous-industrie, secteur et industrie façon Yahoo
IND = [x.split("|") for x in """Technologie|Semiconductors|Technology|Semiconductors
Technologie|Application Software|Technology|Software - Application
Technologie|Technology Hardware, Storage & Peripherals|Technology|Computer Hardware
Santé|Biotechnology|Healthcare|Biotechnology
Santé|Pharmaceuticals|Healthcare|Drug Manufacturers - General
Santé|Health Care Equipment|Healthcare|Medical Devices
Finance|Regional Banks|Financial Services|Banks - Regional
Finance|Diversified Banks|Financial Services|Banks - Diversified
Finance|Property & Casualty Insurance|Financial Services|Insurance - Property & Casualty
Industrie|Aerospace & Defense|Industrials|Aerospace & Defense
Industrie|Industrial Machinery & Supplies & Components|Industrials|Specialty Industrial Machinery
Conso. discrétionnaire|Restaurants|Consumer Cyclical|Restaurants
Conso. discrétionnaire|Apparel, Accessories & Luxury Goods|Consumer Cyclical|Luxury Goods
Conso. discrétionnaire|Automobile Manufacturers|Consumer Cyclical|Auto Manufacturers
Conso. de base|Soft Drinks & Non-alcoholic Beverages|Consumer Defensive|Beverages - Non-Alcoholic
Conso. de base|Packaged Foods & Meats|Consumer Defensive|Packaged Foods
Énergie|Integrated Oil & Gas|Energy|Oil & Gas Integrated
Énergie|Oil & Gas Exploration & Production|Energy|Oil & Gas E&P
Services publics|Electric Utilities|Utilities|Utilities - Regulated Electric
Immobilier|Retail REITs|Real Estate|REIT - Retail
Matériaux|Specialty Chemicals|Basic Materials|Specialty Chemicals
Communication|Interactive Media & Services|Communication Services|Internet Content & Information
Communication|Integrated Telecommunication Services|Communication Services|Telecom Services""".split("\n")]
KNOWN = {  # sociétés citées par les tests : nom et rang dans IND ; leurs valeurs restent fictives
    "AAPL": ("Apple Inc.", 2), "MSFT": ("Microsoft", 1), "NVDA": ("Nvidia", 0), "KO": ("Coca-Cola Company (The)", 14), "GOOG": ("Alphabet Inc. (Class C)", 21),
    "GOOGL": ("Alphabet Inc. (Class A)", 21), "META": ("Meta Platforms", 21), "MRK": ("Merck & Co.", 4), "JPM": ("JPMorgan Chase", 7), "MMM": ("3M", 10),
    "BA": ("Boeing", 9), "GE": ("GE Aerospace", 9), "MCD": ("McDonald's", 11), "MU": ("Micron Technology", 0), "KLAC": ("KLA Corporation", 0), "EOG": ("EOG Resources", 17),
    "LYB": ("LyondellBasell", 20), "SNDK": ("Sandisk", 0), "BRK-B": ("Berkshire Hathaway", 8), "AMZN": ("Amazon", 11), "AMD": ("Advanced Micro Devices", 0),
    "PEP": ("PepsiCo", 14), "XOM": ("ExxonMobil", 16), "CVX": ("Chevron Corporation", 16),
    "MC.PA": (None, 12), "OR.PA": (None, 15), "SHEL.L": (None, 16), "BP.L": (None, 16), "TTE.PA": (None, 16), "SAP.DE": (None, 1), "ASML.AS": (None, 0), "NESN.SW": (None, 15),
    "BNP.PA": (None, 7), "GLE.PA": (None, 7), "LGEN.L": (None, 8), "MRK.DE": (None, 4), "BA.L": (None, 9), "AIR.PA": (None, 9), "AI.PA": (None, 20),
    "STMPA.PA": (None, 0), "RMS.PA": (None, 12), "KER.PA": (None, 12)}
PAYERS = {"AAPL", "MC.PA"}  # les tests lisent leurs dividendes
SUFFIX = {"PA": "EUR", "DE": "EUR", "AS": "EUR", "BR": "EUR", "MI": "EUR", "MC": "EUR", "HE": "EUR", "VI": "EUR", "LS": "EUR", "IR": "EUR", "AT": "EUR", "F": "EUR",
          "L": "GBp", "SW": "CHF", "ST": "SEK", "CO": "DKK", "OL": "NOK", "WA": "PLN", "IL": "USD"}
RATE = {"EUR": 1.15, "GBP": 1.33, "CHF": 1.24, "SEK": .105, "DKK": .154, "NOK": .098, "PLN": .27, "CAD": .72, "USD": 1.0}
TODAY = date.today()


def seed(*k):
    return np.random.default_rng(zlib.crc32("|".join(map(str, k)).encode()))


def ccy(s):
    return SUFFIX.get(s.rsplit(".", 1)[1], "EUR") if "." in s else "USD"


def suffix_free(s):
    return s.startswith("^") or s.endswith("=X")


_days = {}


def days_of(s):
    """Séances de la place du titre sur 20 ans, jusqu'à la séance attendue aujourd'hui."""
    import freshness as FR
    key = "FX" if s.endswith("=X") else s.rsplit(".", 1)[1] if "." in s else "US" if FR.market_of(s) == "US" else "EU"
    if key not in _days:
        end = TODAY if key == "FX" else FR.expected_session(FR.market_of(s), datetime.now(timezone.utc), s)
        L = [d.date() for d in pd.bdate_range(end - timedelta(days=20 * 365), end)]
        if key != "FX":
            L = [d for d in L if FR.is_open(s, d)]
        _days[key] = pd.DatetimeIndex(L)
    return _days[key]


_px = {}


def daily(s):
    if s in _px:
        return _px[s]
    same = s == "^SP500TR" or (ETFS.get(s) or {}).get("idx") == "S&P 500"  # même indice suivi : même parcours
    ix, r = days_of(s), seed("px", "S&P" if same else s)
    n = len(ix)
    if s.endswith("USD=X"):
        x = RATE.get(s[:3], 1.0) * np.exp(np.cumsum(r.normal(0, .0009, n))[::-1] * -1 * .3)
        x = x / x[-1] * RATE.get(s[:3], 1.0)
        dv = np.zeros(n)
    else:
        idx = s.startswith("^") or same
        vol = .009 if idx else r.uniform(.009, .022)
        g = np.log1p(r.uniform(.03, .10) if idx else r.uniform(-.02, .16)) / 252
        # composante commune par jour : les corrélations avec l'indice existent
        com = seed("marché").normal(0, .008, 9000)[-n:]
        steps = np.clip(g + com + r.normal(0, vol, n), -.09, .09)
        x = np.exp(np.cumsum(steps))
        x = x / x[-1] * (5000 if idx else float(np.exp(r.uniform(np.log(12), np.log(600)))) * (100 if ccy(s) == "GBp" else 1))
        dv = np.zeros(n)
        # dividendes : 4 par an aux États-Unis, 1 ailleurs. Graine à part : le tirage de r dépend du nombre de séances, donc du jour
        rd = seed("div", s)
        if not idx and not same and (rd.random() < .75 or s in PAYERS):
            q = 4 if "." not in s else 1
            y = rd.uniform(.008, .045)
            months = {2, 5, 8, 11} if q == 4 else {5}
            seen = set()
            for i, d in enumerate(ix):
                if d.month in months and d.day >= 10 and (d.year, d.month) not in seen:
                    seen.add((d.year, d.month))
                    dv[i] = float(f"{x[i] * y / q:.3g}")
    op = np.r_[x[0], x[:-1]] * (1 + r.normal(0, .002, n))
    hi, lo = np.maximum(op, x) * (1 + abs(r.normal(0, .004, n))), np.minimum(op, x) * (1 - abs(r.normal(0, .004, n)))
    v = np.zeros(n) if suffix_free(s) else np.round(np.exp(r.normal(14, .35, n)))
    f = np.ones(n)  # cours ajusté des dividendes, calculé depuis la fin
    k = np.nonzero(dv)[0]
    for i in k[k > 0]:
        f[:i] *= 1 - dv[i] / x[i - 1]
    _px[s] = pd.DataFrame({"Open": op, "High": hi, "Low": lo, "Close": x, "Adj Close": x * f, "Volume": v, "Dividends": dv, "Stock Splits": 0.0}, index=ix)
    return _px[s]


AGG = {"Open": "first", "High": "max", "Low": "min", "Close": "last", "Adj Close": "last", "Volume": "sum", "Dividends": "sum", "Stock Splits": "sum"}


def bars(s, period=None, start=None, end=None, interval="1d", adjust=False):
    d = daily(s)
    if start:
        d = d[(d.index >= start) & (d.index < (end or "9999"))]
    elif period and period != "max":
        n = int(period[:-1]) * {"d": 1, "y": 365, "o": 30}[period[-1]] if period[-1] in "dy" else 3650
        d = d[d.index >= pd.Timestamp(TODAY - timedelta(days=n))]
    if interval in ("1wk", "1mo"):
        key = d.index.to_period("W" if interval == "1wk" else "M").start_time
        d = d.groupby(key).agg(AGG)
    if adjust:
        k = d["Adj Close"] / d["Close"]
        d = d.assign(**{c: d[c] * k for c in ("Open", "High", "Low")}, Close=d["Adj Close"]).drop(columns="Adj Close")
    return d.copy()


@functools.lru_cache(None)
def _profile(s):
    """Rang dans IND et comptes fictifs cohérents entre eux (devise majeure de cotation)."""
    r = seed("fi", "GOOG" if s == "GOOGL" else s)  # deux catégories d'actions, une seule société
    k = KNOWN.get(s, (None, None))[1]
    k = int(r.integers(len(IND))) if k is None else k
    c = ccy(s)
    px = float(daily(s)["Close"].iloc[-1]) / (100 if c == "GBp" else 1)
    cap = float(np.exp(r.uniform(np.log(4e9), np.log(4e11))))
    if s in ("AAPL", "MSFT", "NVDA"):
        cap = 3e12 + r.uniform(0, 1e12)
    pe = r.uniform(9, 45)
    ni = cap / pe * (-.4 if r.random() < .06 else 1)
    m = r.uniform(.05, .28)
    return dict(k=k, px=px, cap=cap, sh=cap / px, ni=ni, rev=abs(ni) / m, m=ni / (abs(ni) / m), g=r.uniform(-.05, .22), bank=IND[k][0] == "Finance", dil=r.uniform(-.02, .02))


def profile(s):
    return dict(_profile(s), r=seed("tirage", s))


def ends(n, step):
    """Clôtures de trimestres (step=3) ou d'exercices (12), la plus récente d'abord, publiées depuis plus de 45 jours."""
    lim = TODAY - timedelta(days=45)
    q = pd.period_range(end=pd.Period(lim, "Q"), periods=n * 4 + 8, freq="Q")
    L = [p.end_time.normalize() for p in q if p.end_time.date() <= lim]
    if step == 12:
        L = [d for d in L if d.month == 12]
    return L[::-1][:n]


def table(rows, cols):
    return pd.DataFrame(rows, index=cols).T if cols else pd.DataFrame()


@functools.lru_cache(None)
def statements(s, freq):
    p = profile(s)
    n, step = (5, 12) if freq == "A" else (6, 3)
    cols = ends(n, step)
    r = seed("st", s, freq)
    years = np.array([(TODAY - d.date()).days / 365 for d in cols])
    rev = p["rev"] * step / 12 * (1 + p["g"]) ** -years * (1 + r.normal(0, .02, n))
    ni = rev * p["m"] * (1 + r.normal(0, .08, n))
    gm = r.uniform(.3, .7)
    gp = rev * (gm + r.normal(0, .01, n))
    op = np.where(ni > 0, ni * 1.35, ni * .9)
    da, ocf = rev * .04, np.abs(ni) * 1.1 + rev * .03
    cx = rev * -.045
    ta = p["rev"] * 1.8 * (1 + p["g"]) ** -years
    sh = p["sh"] * (1 + r.uniform(-.02, .02) * years)
    eq = ta * .42
    inc = {"Total Revenue": rev, "Cost Of Revenue": rev - gp, "Gross Profit": gp, "Operating Income": op, "EBIT": op, "EBITDA": op + da, "Pretax Income": op * .95,
           "Tax Provision": op * .95 - ni, "Net Income": ni, "Net Income Common Stockholders": ni, "Interest Expense": op * .05 + 1, "Research And Development": rev * .08,
           "Selling General And Administration": rev * .12, "Reconciled Depreciation": da, "Diluted EPS": ni / sh, "Basic EPS": ni / sh, "Diluted Average Shares": sh}
    if p["bank"]:
        for k in ("Cost Of Revenue", "Gross Profit", "Research And Development", "EBITDA", "Operating Income", "EBIT"):
            inc.pop(k)
        inc.update({"Net Interest Income": rev * .55, "Credit Losses Provision": rev * .05})
    bs = {"Total Assets": ta, "Total Liabilities Net Minority Interest": ta * .58, "Stockholders Equity": eq, "Common Stock Equity": eq, "Tangible Book Value": eq * .7,
          "Total Debt": ta * .22, "Long Term Debt": ta * .18, "Cash And Cash Equivalents": ta * .08, "Cash Cash Equivalents And Short Term Investments": ta * .1,
          "Current Assets": ta * .35, "Current Liabilities": ta * .24, "Retained Earnings": ta * .25, "Invested Capital": eq + ta * .22, "Goodwill And Other Intangible Assets": ta * .15,
          "Inventory": ta * .06, "Accounts Receivable": ta * .09, "Accounts Payable": ta * .07, "Current Deferred Revenue": ta * .03, "Ordinary Shares Number": sh, "Share Issued": sh}
    cf = {"Operating Cash Flow": ocf, "Capital Expenditure": cx, "Free Cash Flow": ocf + cx, "Cash Dividends Paid": -np.abs(ni) * .3, "Repurchase Of Capital Stock": -np.abs(ni) * .2,
          "Stock Based Compensation": rev * .02, "Depreciation And Amortization": da}
    return [table({k: pd.Series(v, index=cols) for k, v in t.items()}, cols) for t in (inc, bs, cf)]


def info(s):
    if s in ETFS:
        r = seed("etf", s)
        return {"longName": ETFS[s]["n"], "currency": "USD" if ETFS[s]["z"] == "US" else "EUR", "totalAssets": float(np.exp(r.uniform(21, 27))),
                "netExpenseRatio": round(float(r.uniform(.03, .6)), 2), "fundInceptionDate": 1e9}
    p, c = profile(s), ccy(s)
    maj = "GBP" if c == "GBp" else c
    r, u = p["r"], 100 if c == "GBp" else 1
    q = p["px"] * u
    # montants exprimés dans la devise de cotation, comptes dans la même devise majeure
    d = daily(s)
    dy = float(d["Dividends"].iloc[-260:].sum() / d["Close"].iloc[-1])
    rev, ni = p["rev"], p["ni"]
    debt, cash, eps = rev * .4, rev * .18, ni / p["sh"]
    nxt = TODAY + timedelta(days=21 if s in ("AAPL", "MC.PA") else int(r.integers(3, 85)))
    ts = lambda x: datetime(x.year, x.month, x.day, 12, tzinfo=timezone.utc).timestamp()
    o = {"longName": NAMES.get(s) or s, "currency": c, "financialCurrency": maj, "marketCap": p["cap"], "totalRevenue": rev, "netIncomeToCommon": ni, "ebitda": abs(ni) * 1.9,
         "freeCashflow": abs(ni) * 1.1 - rev * .015, "operatingCashflow": abs(ni) * 1.1 + rev * .03, "totalCash": cash, "totalDebt": debt, "currentPrice": q,
         "regularMarketPrice": q, "trailingEps": eps, "forwardEps": abs(eps) * (1 + r.uniform(-.05, .25)), "dividendYield": round(dy * 100, 2), "payoutRatio": dy * p["cap"] / abs(ni),
         "debtToEquity": round(float(r.uniform(5, 180)), 1), "revenueGrowth": round(p["g"], 3), "earningsGrowth": round(float(r.uniform(-.3, .5)), 3),
         "earningsQuarterlyGrowth": round(float(r.uniform(-.3, .5)), 3), "operatingMargins": p["m"] * 1.35, "ebitdaMargins": abs(p["m"]) * 1.9, "profitMargins": p["m"],
         "returnOnEquity": round(float(np.sign(ni) * r.uniform(.04, .5)), 4), "returnOnAssets": round(float(np.sign(ni) * r.uniform(.01, .2)), 4),
         "currentRatio": round(float(r.uniform(.7, 3)), 2), "quickRatio": round(float(r.uniform(.4, 2)), 2), "fullTimeEmployees": int(r.integers(900, 250000)),
         "fiveYearAvgDividendYield": round(dy * 110, 2) or None, "heldPercentInsiders": .01, "heldPercentInstitutions": .6, "recommendationKey": "hold",
         "recommendationMean": 2.4, "numberOfAnalystOpinions": int(r.integers(3, 40)), "targetMeanPrice": q * 1.08, "targetLowPrice": q * .8, "targetHighPrice": q * 1.35,
         "longBusinessSummary": f"{NAMES.get(s) or s} : fictional description for automated tests. All figures are random.", "website": "https://example.org", "sector": IND[p["k"]][2],
         "industry": IND[p["k"]][3], "city": "Ville", "earningsTimestampStart": ts(nxt), "earningsTimestampEnd": ts(nxt), "isEarningsDateEstimate": bool(r.random() < .5),
         "mostRecentQuarter": ts(ends(1, 3)[0])}
    if not p["bank"]:
        o["grossMargins"] = float(max(abs(p["m"]) * 1.6, .35))
    if dy and s not in ("AAPL", "MC.PA"):
        o["exDividendDate"] = ts(TODAY + timedelta(days=int(r.integers(1, 60))))
    if r.random() < .06 and s not in KNOWN:  # quelques trous, comme dans la réalité
        for k in ("ebitda", "ebitdaMargins", "forwardEps", "targetMeanPrice"):
            o.pop(k)
    return o


class Ticker:
    def __init__(self, s, *a, **k):
        self.s = s

    def history(self, period="2y", interval="1d", **k):
        return bars(self.s, period)

    history_metadata = {}
    info = property(lambda self: info(self.s))
    calendar = property(lambda self: {})
    _st = lambda freq, i: property(lambda self: statements(self.s, freq)[i])
    income_stmt, balance_sheet, cashflow = _st("A", 0), _st("A", 1), _st("A", 2)
    quarterly_income_stmt, quarterly_balance_sheet, quarterly_cashflow = _st("Q", 0), _st("Q", 1), _st("Q", 2)

    @property
    def funds_data(self):
        if ETFS.get(self.s, {}).get("cat") != "Actions":
            raise ValueError("pas de fiche de fonds")
        return types.SimpleNamespace(sector_weightings={"technology": .3, "financial_services": .2, "healthcare": .15, "industrials": .2, "energy": .15},
                                     top_holdings=pd.DataFrame({"Name": ["Apple Inc", "Microsoft Corp"], "Holding Percent": [.07, .06]}, index=["AAPL", "MSFT"]))


def download(symbols, interval="1d", period=None, start=None, end=None, auto_adjust=True, **k):
    out = {s: bars(s, period, start, end, interval, auto_adjust) for s in symbols}
    return out if len(symbols) > 1 else out[symbols[0]]


ETFS, NAMES = {}, {}


def universe():
    load = lambda f: json.load(open(os.path.join(ROOT, f), encoding="utf-8"))
    st = {m["id"] for m in load("stoxx600.json")["members"]}
    fr = {v for v in load("france_fr1b.json")["societes"].values() if v}
    out = []
    for i, v in load("sieges.json").items():
        if i in st or i in fr or "." in i:
            continue
        n, k = KNOWN.get(i, (None, None))
        p = IND[profile(i)["k"]]
        NAMES[i] = n or (v["n"].title() if v["n"].isupper() else v["n"])
        out.append({"id": i, "ticker": i.replace("-", "."), "index": "SP500", "name": NAMES[i], "sector": p[0], "industry": p[1],
                    "hq": "Ville, État", "country": "États-Unis", "founded": "1950"})
    NAMES.update({m["id"]: m["name"] for m in load("stoxx600.json")["members"]})
    NAMES.update({v: k for k, v in load("france_fr1b.json")["societes"].items() if v and v not in NAMES})
    return out


def sec_accounts(sym):
    """Comptes longs au format de history.sec_company : 12 exercices et 20 trimestres."""
    p, r, out = profile(sym), seed("hist", sym), {"src": "sec"}
    for f, n, step in (("A", 12, 12), ("Q", 20, 3)):
        e = ends(n, step)[::-1]
        t = np.array([(TODAY - d.date()).days / 365 for d in e])
        rev = p["rev"] * step / 12 * (1 + max(p["g"], .01)) ** -t * (1 + r.normal(0, .02, n))
        ni = rev * p["m"] * (1 + r.normal(0, .06, n))
        L = lambda x: [float(v) for v in x]
        X = {"end": [d.strftime("%Y-%m-%d") for d in e], "rev": L(rev), "ni": L(ni), "op": L(ni * 1.35), "ocf": L(abs(ni) * 1.1 + rev * .03), "capex": L(rev * .045),
             "sbc": L(rev * .02), "buyback": L(abs(ni) * .2), "div": L(abs(ni) * .3), "sh": L(p["sh"] * (1 + (.025 if sym == "AAPL" else p["dil"]) * t)), "eps": L(ni / p["sh"])}
        if not p["bank"]:
            X.update(gp=L(rev * .45), cogs=L(rev * .55), rd=L(rev * .08), sga=L(rev * .12))
        if f == "A":
            X["y"] = [int(d.year) for d in e]
            X.update(cash=L(rev * .18), debt=L(rev * .4), eq=L(rev * .75), assets=L(rev * 1.8))
        out[f] = X
    return out


def releases(cik, today):
    r, out = seed("ev", cik), []
    h, s = [("06:35", "av"), ("16:05", "ap")][int(r.integers(2))]
    for i, e in enumerate(ends(8, 3)):
        d = e.date() + timedelta(days=int(20 + r.integers(18)))
        while d.weekday() > 4:
            d += timedelta(days=1)
        if d <= today:
            out.append({"d": d.isoformat(), "h": h, "s": s, "per": e.strftime("%Y-%m-%d"), "src": "sec", "acc": f"0000000000-26-{int(cik) % 1000:03d}{i:03d}"})
    return out


def side_files(ids, sp):
    """Fichiers des collectes secondaires, au même format que les vrais (news, segments, dirigeants, fonds, compositions…)."""
    now, W = time.time(), lambda n, o: json.dump(o, open(f"data/{n}.json", "w", encoding="utf-8"), ensure_ascii=False)
    iso = lambda n: (TODAY - timedelta(days=n)).isoformat()
    item = lambda i, k, n=0: {"t": f"Titre d'essai {i} sur {NAMES.get(k, 'les marchés')}", "u": f"https://example.org/{i}", "s": "Source d'essai", "ts": int(now - 3600 * i), "d": "Texte fictif.",
                              "c": ["macro", "marches", "entreprises"][i % 3], "l": "fr" if i % 2 else "en", "k": [k] if k else []}
    big = ["AAPL", "MSFT", "NVDA", "KO", "JPM", "MC.PA", "SAP.DE", "SHEL.L"]
    W("news", {"updated": int(now), "sources": ["Source d'essai"], "items": [item(i, big[i % 8] if i % 3 else None) for i in range(60)]})
    W("stock_news", {k: [{x: y for x, y in item(j, k).items() if x in "tus" or x == "ts"} for j in range(1, 4)] for k in ids})
    ye, qe = ends(3, 12)[::-1], ends(5, 3)
    seg = {}
    for k in sp[:380]:
        t = profile(k)["rev"]
        G = lambda c, a: {"total": {d.strftime("%Y-%m-%d"): t * a for d in c}, "geo": {"names": [["us", "États-Unis"], ["int", "International"]], "additive": True, "kind": "simple",
                          "data": {d.strftime("%Y-%m-%d"): [t * a * .6, t * a * .4] for d in c}}}
        seg[k] = {"A": G(ye, 1), "Q": G([qe[4], qe[0]], .25), "A_date": ye[-1].strftime("%Y-%m-%d"), "Q_date": qe[0].strftime("%Y-%m-%d"), "A_filed": iso(300), "Q_filed": iso(30)}
    W("segments", {"updated": now, "items": seg})
    W("segments_eu", {"updated": now, "items": {}})
    W("kpi_ops", {"updated": now, "items": {k: {"series": [{"label": "Orders", "unit": "", "money": True, "pct": False,
                                                            "data": {d.strftime("%Y-%m-%d"): 1e9 * (1 + i / 10) for i, d in enumerate(ends(7, 3)[::-1])}}]} for k in sp[:190]}})
    px1 = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
    W("logos", {"updated": now, "items": {k: px1 for k in ids}})
    ciks = {k: 1000 + i for i, k in enumerate(sp)}
    rows = []
    for k in sp:
        r, px = seed("ins", k), float(daily(k)["Close"].iloc[-1])
        for j in range(int(r.integers(0, 7))):
            n = int(r.integers(3, 300))
            rows.append({"a": f"0001000{ciks[k]:03d}-26-{j:06d}", "c": ciks[k], "f": iso(n), "am": False, "o": f"Personne Fictive {j}", "no": 1, "dir": j % 2 == 0, "off": j % 2 == 1, "ten": False,
                         "t": "CFO" if j % 2 else None, "d": iso(n + 2), "k": "P" if r.random() < .3 else "S", "n": float(r.integers(100, 9000)), "p": round(px, 2), "i": False, "pl": bool(j % 3 == 0)})
    W("insiders", {"ciks": ciks, "q": {"2026q4": {"rows": rows, "seen": [], "done": True, "ciks": sorted(ciks.values())}}, "updated": now, "to": TODAY.isoformat()})
    import funds13f as F
    cus = {k: f"{i:08d}{i % 10}" for i, k in enumerate(sp)}
    per = [d.strftime("%Y-%m-%d") for d in ends(2, 3)]
    meta, raw = {}, {}
    for f in F.funds():
        r = seed("f13", f["k"])
        L = sorted(r.choice(sp, 45, replace=False))
        acc = {p: [f"{f['cik']:010d}-26-{i:06d}"] for i, p in enumerate(per)}
        meta[f["k"]] = {"per": per, "acc": acc, "filed": {p: (date.fromisoformat(p) + timedelta(days=44)).isoformat() for p in per}}
        base = {k: float(r.integers(2e5, 2e7)) for k in L}
        for i, p in enumerate(per):
            raw[acc[p][0]] = {"per": p, "am": None, "rows": {cus[k]: [NAMES[k].upper(), round(n * (1 if i else [1, 1.2, .8, 1][j % 4])), n * float(daily(k)["Close"].iloc[-1])]
                                                            for j, (k, n) in enumerate(base.items()) if (j + i) % 9}}
    W("funds13f", {"updated": now, "meta": meta, "raw": raw, "ftd": [], "cusips": {v: [iso(20).replace("-", ""), F.sym(k), NAMES[k].upper()] for k, v in cus.items()}})
    hold = {}
    cap = {k: profile(k)["cap"] for k in sp}
    tot = sum(cap.values())
    eq = [[NAMES[k], "", cus[k], "", round(v / tot * 99.5, 6), "US", "USD"] for k, v in cap.items()]
    for t, v in ETFS.items():
        if v["z"] == "US" and v["cat"] == "Actions":
            hold[t] = {"per": iso(70)[:8] + "28", "n": len(eq), "eq": eq, "bd": {}, "bc": {}, "cash": .3, "oth": 0.0, "acc": "0000000000-26-000001", "filed": iso(25)}
    W("etf_hold", {"scan": {}, "map": {t: [1, "S000000001"] for t in hold}, "items": hold})


def build(root):
    os.chdir(root)
    if os.path.exists("data/screener.json"):
        return False
    sys.path.insert(0, root)
    os.makedirs("data", exist_ok=True)
    sys.modules["yfinance"] = types.SimpleNamespace(download=download, Ticker=Ticker)
    import events as EV
    import segments as S
    fake_ticks = {}

    class Resp:
        def json(self):
            return fake_ticks

    def no_network(url, **k):
        return Resp() if url.endswith("company_tickers.json") else None
    S.get = no_network
    import requests

    def refuse(*a, **k):
        raise requests.ConnectionError("jeu fictif : aucune requête")
    requests.get = requests.post = requests.Session.get = refuse
    import etf as ETF
    import history as HI
    import update_data as U
    ETFS.update(ETF.listed())
    sp = universe()
    ids_sp = [u["id"] for u in sp]
    fake_ticks.update({str(i): {"ticker": k, "cik_str": 1000 + i} for i, k in enumerate(ids_sp)})
    by_cik = {str(1000 + i).zfill(10): k for i, k in enumerate(ids_sp)}
    U.get_sp500 = lambda: sp
    HI.sec_company = lambda cik: sec_accounts(by_cik[cik])
    EV.sec_company = releases
    # les collectes secondaires lisent la liste des sociétés de la veille : une liste nue suffit, puis la collecte complète la remplace
    import france as FRA
    names = FRA.members(log=lambda *a: None)
    comps = FRA.merge([dict(u) for u in sp + U.get_stoxx600()], names)
    ids = [c["id"] for c in comps]
    U.save_json(U.MAIN_JSON, {"companies": [dict(c, currency=ccy(c["id"])) for c in comps], "fx": RATE})
    HI.main()
    EV.collect()
    side_files(ids, ids_sp)
    ETF.collect(0)
    os.remove(U.MAIN_JSON)
    argv, sys.argv = sys.argv, ["update_data.py"]
    U.main()
    sys.argv = argv
    with open(os.path.join("data", MARK), "w", encoding="utf-8") as f:
        f.write("Données fictives fabriquées par tests/jeu_fictif.py : aucune valeur réelle.\n")
    return True


if __name__ == "__main__":
    where = os.path.abspath(sys.argv[sys.argv.index("--dans") + 1]) if "--dans" in sys.argv else ROOT
    t0 = time.time()
    print("Jeu fictif créé" if build(where) else "Données déjà présentes : rien n'est touché", f"({time.time() - t0:.0f} s)")
