"""Actualités financières : flux RSS publics (macro-économie, marchés) et actualités par titre.

- Flux généraux : relus à chaque passage (toutes les 30 min sur GitHub), cumulés sur 7 jours
  dans data/news.json. Seuls le titre, la source, la date, un court extrait fourni par le flux
  et le lien vers l'article sont conservés : l'article se lit sur le site de l'éditeur.
- Actualités par titre (Yahoo Finance) : relues à chaque collecte quotidienne, dans
  data/stock_news.json.

Usage : python news.py            (flux généraux seulement)
        python news.py --stocks   (flux généraux + actualités de chaque titre)
"""
import argparse
import email.utils
import html
import json
import os
import re
import time
import unicodedata
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import requests
import sources as SRC

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(ROOT, "data")
NEWS_JSON = os.path.join(DATA_DIR, "news.json")
STOCK_NEWS_JSON = os.path.join(DATA_DIR, "stock_news.json")
MAIN_JSON = os.path.join(DATA_DIR, "screener.json")
UA = {"User-Agent": "Mozilla/5.0"}
KEEP_DAYS = 7
MAX_ITEMS = 600

# (source, url, catégorie par défaut : macro | marches | mix, langue)
FEEDS = [
    ("Réserve fédérale (Fed)", "https://www.federalreserve.gov/feeds/press_all.xml", "macro", "en"),
    ("BCE", "https://www.ecb.europa.eu/rss/press.html", "macro", "en"),
    ("CNBC Economy", "https://www.cnbc.com/id/20910258/device/rss/rss.html", "macro", "en"),
    ("Investing.com Économie", "https://fr.investing.com/rss/news_14.rss", "macro", "fr"),
    ("Investing.com Economy", "https://www.investing.com/rss/news_14.rss", "macro", "en"),
    ("Le Monde Économie", "https://www.lemonde.fr/economie/rss_full.xml", "mix", "fr"),
    ("Le Figaro Économie", "https://www.lefigaro.fr/rss/figaro_economie.xml", "mix", "fr"),
    ("BFM Business", "https://www.bfmtv.com/rss/economie/", "mix", "fr"),
    ("Investing.com Actions", "https://fr.investing.com/rss/news_25.rss", "marches", "fr"),
    ("Investing.com Stocks", "https://www.investing.com/rss/news_25.rss", "marches", "en"),
    ("CNBC", "https://www.cnbc.com/id/100003114/device/rss/rss.html", "mix", "en"),
    ("CNBC Finance", "https://www.cnbc.com/id/10000664/device/rss/rss.html", "marches", "en"),
    ("MarketWatch", "https://feeds.content.dowjones.io/public/rss/mw_topstories", "mix", "en"),
    ("MarketWatch Market Pulse", "https://feeds.content.dowjones.io/public/rss/mw_marketpulse", "marches", "en"),
    ("Financial Times Markets", "https://www.ft.com/markets?format=rss", "marches", "en"),
    # Reuters ne publie plus de flux RSS : ses articles passent par la recherche Google Actualités limitée à reuters.com.
    ("Reuters Marchés", "https://news.google.com/rss/search?q=site:reuters.com+markets+when:2d&hl=en-US&gl=US&ceid=US:en", "marches", "en"),
    ("Reuters Économie", "https://news.google.com/rss/search?q=site:reuters.com+business+when:2d&hl=en-US&gl=US&ceid=US:en", "mix", "en"),
]

MACRO_WORDS = re.compile(
    r"\b(inflation|d[ée]flation|taux d'int[ée]r[êe]t|taux directeurs?|banque centrale|BCE|ECB|Fed\b|FOMC|Powell|Lagarde|"
    r"PIB|GDP|ch[ôo]mage|unemployment|emplois?|jobs report|payrolls?|CPI|PCE|r[ée]cession|recession|"
    r"dette publique|d[ée]ficit|budget|Tr[ée]sor|Treasur(y|ies)|obligataires?|bond yields?|yields?|"
    r"droits de douane|tariffs?|ISM|PMI|ventes au d[ée]tail|retail sales|confiance des m[ée]nages|consumer (confidence|sentiment)|"
    r"housing starts|mises en chantier|march[ée] du travail|labor market|economy|[ée]conomie|croissance [ée]conomique|"
    r"interest rates?|rate (cut|hike)s?|baisse des taux|hausse des taux|p[ée]trole|oil prices?|OPEP|OPEC|dollar|euro)\b",
    re.I)
MARKET_WORDS = re.compile(
    r"\b(Bourse|CAC ?40|S&P ?500|Nasdaq|Dow|Stoxx|DAX|FTSE|Wall Street|actions?|stocks?|shares?|r[ée]sultats|earnings|"
    r"chiffre d'affaires|revenue|IPO|introduction en Bourse|dividende|dividend|rachat|buyback|OPA|acquisition|merger|"
    r"fusion|analyst|analyste|price target|objectif de cours)\b", re.I)

# noms trop courants ou ambigus pour être reconnus seuls dans un titre
STOP_NAMES = {"Target", "Visa", "Ball", "Block", "Next", "NEXT", "Match", "Gap", "Southern", "General", "United", "American",
              "National", "First", "Global", "International", "Energy", "Capital", "Public", "Sun", "Universal",
              "Progressive", "Equity", "Realty", "Edison", "Ross", "Masco", "Fox", "News", "Prudential", "Principal",
              "Regions", "Citizens", "Air", "Delta", "Alliant", "Everest", "Pool", "Packaging", "Waters", "Avery",
              "Dover", "Quanta", "Williams", "Investment", "Investor", "Partners", "Compass", "Comet", "Cooper", "Jumbo",
              "Orion", "Reply", "Rocket", "Evolution", "Flex", "Nasdaq", "Hera", "Elis", "Elia", "Aker", "Frontline",
              "Mandatum", "Diploma", "Informa", "Fuchs", "Elisa", "Hiab", "Loomis", "Drax", "Mitie", "Cranswick",
              "Kerry", "Pearson", "Lifco", "Jabil", "Coherent", "Generac", "Insulet", "Okta", "Roper", "Equifax"}
SUFFIX = re.compile(r"[,.]?\s+(Inc|Incorporated|Corp|Corporation|Co|Company|Ltd|Limited|plc|PLC|S\.?A\.?|SE|AG|N\.?V\.?|"
                    r"Holdings?|Group|Groupe|Holding|& Co|ASA|AB|A/S|Oyj|S\.p\.A|SpA|Société Européenne|Class [A-C]|"
                    r"The|\(The\)|International|Technologies|Industries|Companies)\b.*$", re.I)


def log(*a):
    print(datetime.now().strftime("%H:%M:%S"), *a, flush=True)


def load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def save(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, path)


def clean_text(s, n=230):
    s = html.unescape(re.sub(r"<[^>]+>", " ", s or ""))
    s = re.sub(r"\s+", " ", s).strip()
    return s if len(s) <= n else s[:n].rsplit(" ", 1)[0] + "…"


def parse_date(s):
    s = (s or "").strip()
    if not s:
        return None
    try:
        d = email.utils.parsedate_to_datetime(s)
    except Exception:
        d = None
    if d is None:
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%dT%H:%M:%S.%f%z"):
            try:
                d = datetime.strptime(s, fmt)
                break
            except ValueError:
                pass
    if d is None:
        return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return int(d.timestamp())


def aliases(companies):
    """Nom court de chaque société → identifiant, pour reconnaître les sociétés citées dans un titre."""
    out = {}
    for c in companies:
        nm = (c.get("name") or "").strip()
        short = SUFFIX.sub("", re.sub(r"^The\s+", "", nm)).strip(" ,.-")
        for a in {short, short.split(" - ")[0].strip()}:
            if len(a) >= 4 and a not in STOP_NAMES and not a.isdigit():
                out.setdefault(a, c["id"])
        if c.get("index") == "SP500" and len(c.get("ticker", "")) >= 3:
            out.setdefault("$" + c["ticker"], c["id"])
    # quelques noms usuels
    extra = {"Google": "GOOGL", "Alphabet": "GOOGL", "Meta": "META", "Facebook": "META", "Nvidia": "NVDA", "Tesla": "TSLA",
             "Microsoft": "MSFT", "Amazon": "AMZN", "Apple": "AAPL", "Netflix": "NFLX", "Broadcom": "AVGO", "Oracle": "ORCL",
             "JPMorgan": "JPM", "Goldman Sachs": "GS", "Morgan Stanley": "MS", "Berkshire": "BRK-B", "Walmart": "WMT",
             "Boeing": "BA", "Intel": "INTC", "AMD": "AMD", "Palantir": "PLTR", "Salesforce": "CRM", "Disney": "DIS",
             "LVMH": "MC.PA", "L'Oréal": "OR.PA", "Hermès": "RMS.PA", "TotalEnergies": "TTE.PA", "Airbus": "AIR.PA",
             "Sanofi": "SAN.PA", "BNP Paribas": "BNP.PA", "Société Générale": "GLE.PA", "ASML": "ASML.AS", "SAP": "SAP.DE",
             "Siemens": "SIE.DE", "Nestlé": "NESN.SW", "Novartis": "NOVN.SW", "Roche": "ROP.SW", "Novo Nordisk": "NOVO-B.CO",
             "Shell": "SHEL.L", "HSBC": "HSBA.L", "AstraZeneca": "AZN.L", "Unilever": "ULVR.L", "Volkswagen": "VOW3.DE",
             "Mercedes": "MBG.DE", "BMW": "BMW.DE", "Stellantis": "STLAM.MI", "Ferrari": "RACE.MI", "UBS": "UBSG.L"}
    ids = {c["id"] for c in companies}
    for k, v in extra.items():
        if v in ids:
            out[k] = v
    return out


def tag_companies(text, alias_re, amap):
    found = []
    for m in alias_re.finditer(text):
        i = amap.get(m.group(0))
        if i and i not in found:
            found.append(i)
    return found[:4]


def classify(default, title, desc, tickers):
    if default in ("macro", "marches"):
        return default
    txt = title + " " + desc
    if MACRO_WORDS.search(title):
        return "macro"
    if tickers or MARKET_WORDS.search(txt):
        return "marches"
    return "eco"   # économie générale, société


GNEWS_MAX = 40  # articles gardés par recherche Google Actualités (les plus récents), pour ne pas noyer les autres sources


def gnews_item(title, source_url, site):
    """Article d'une recherche Google Actualités : titre sans « - Reuters », None si l'article vient d'un autre site."""
    host = re.sub(r"^https?://(www\.)?", "", (source_url or "").strip()).split("/")[0].lower()
    if host != site:
        return None
    return re.sub(r"\s+[-–—]\s+Reuters\s*$", "", title).strip() or None


def fetch_feed(feed):
    src, url, cat, lang = feed
    try:
        r = requests.get(url, headers=UA, timeout=20)
        r.raise_for_status()
        root = ET.fromstring(r.content)
    except Exception as e:
        log(f"  {src} : indisponible ({type(e).__name__})")
        return []
    items = []
    ns = {"a": "http://www.w3.org/2005/Atom", "dc": "http://purl.org/dc/elements/1.1/"}
    nodes = root.findall(".//item") or root.findall(".//a:entry", ns)
    for it in nodes:
        g = lambda tag: (it.findtext(tag) or it.findtext("a:" + tag, namespaces=ns) or "").strip()
        title = clean_text(g("title"), 300)
        link = g("link")
        if not link:
            le = it.find("a:link", ns)
            link = le.get("href") if le is not None else ""
        ts = parse_date(g("pubDate") or g("updated") or g("published") or it.findtext("dc:date", namespaces=ns) or "")
        if not title or not link.startswith("http"):
            continue
        desc = clean_text(g("description") or g("summary"))
        if "news.google.com" in url:  # la description ne fait que répéter le titre
            se = it.find("source")
            title = gnews_item(title, se.get("url") if se is not None else "", "reuters.com")
            if not title:
                continue
            desc = ""
        items.append({"t": title, "u": link, "s": src, "ts": ts, "d": desc, "c": cat, "l": lang})
    if "news.google.com" in url:
        items = sorted(items, key=lambda x: -(x["ts"] or 0))[:GNEWS_MAX]
    return items


def update_feeds():
    data = load(MAIN_JSON, {})
    companies = data.get("companies", [])
    amap = aliases(companies)
    alias_re = re.compile(r"(?<![\w$])(" + "|".join(sorted(map(re.escape, amap), key=len, reverse=True)) + r")(?![\w])") if amap else None
    old = load(NEWS_JSON, {}).get("items", [])
    with ThreadPoolExecutor(max_workers=6) as ex:
        res = list(ex.map(fetch_feed, FEEDS))
    now = int(time.time())
    fresh = []
    for items in res:
        fresh += items
    SRC.feeds([(f[0], len(r)) for f, r in zip(FEEDS, res)])
    SRC.mark("news", len(fresh) if sum(map(bool, res)) >= len(FEEDS) / 2 else 0)
    log(f"Flux d'actualités : {sum(1 for r in res if r)}/{len(FEEDS)} sources, {len(fresh)} articles lus")
    seen, out = set(), []
    for it in fresh + old:            # les plus récents d'abord ; une info déjà connue garde ses données
        key = re.sub(r"\W+", "", it["t"].lower())[:90]
        if it["u"] in seen or key in seen:
            continue
        seen.update({it["u"], key})
        if not it.get("ts") or it["ts"] > now + 3600:
            it["ts"] = it.get("ts") if it.get("ts") and it["ts"] <= now + 3600 else now
        if now - it["ts"] > KEEP_DAYS * 86400:
            continue
        if "k" not in it:
            it["k"] = tag_companies(it["t"] + " " + it.get("d", ""), alias_re, amap) if alias_re else []
            it["c"] = classify(it["c"], it["t"], it.get("d", ""), it["k"])
        out.append(it)
    out.sort(key=lambda x: -x["ts"])
    out = out[:MAX_ITEMS]
    save(NEWS_JSON, {"updated": now, "sources": [f[0] for f in FEEDS], "items": out})
    log(f"  {len(out)} actualités conservées (7 jours)")
    return out


def _stock_news(c):
    sess = requests.Session()
    sess.headers.update(UA)
    short = SUFFIX.sub("", re.sub(r"^The\s+", "", c.get("name") or "")).split(" - ")[0].strip(" ,.-")
    ascii_ = lambda x: unicodedata.normalize("NFKD", x).encode("ascii", "ignore").decode()
    qs = [c["id"]]
    if c.get("index") != "SP500":
        for q in (ascii_(short), ascii_(short.split(" ")[0])):
            if len(q) >= 3 and q not in qs and q not in STOP_NAMES:
                qs.append(q)
    for q in qs:
        for k in range(3):
            try:
                r = sess.get("https://query2.finance.yahoo.com/v1/finance/search",
                             params={"q": q, "quotesCount": 0, "newsCount": 6, "enableFuzzyQuery": False}, timeout=15)
                if r.status_code == 429:
                    time.sleep(3 * (k + 1))
                    continue
                news = r.json().get("news") or []
                out = [{"t": clean_text(n.get("title"), 220), "u": n.get("link"), "s": n.get("publisher"),
                        "ts": n.get("providerPublishTime")} for n in news if n.get("title") and n.get("link")]
                if out:
                    return out[:5]
                break
            except Exception:
                time.sleep(2)
    return []


def update_stocks():
    data = load(MAIN_JSON, {})
    companies = data.get("companies", [])
    if not companies:
        return
    old = load(STOCK_NEWS_JSON, {})
    log(f"Actualités par titre ({len(companies)} titres)…")
    res, got = {}, 0
    with ThreadPoolExecutor(max_workers=6) as ex:
        for k, (c, items) in enumerate(zip(companies, ex.map(_stock_news, companies)), 1):
            got += bool(items)
            res[c["id"]] = items or old.get(c["id"], [])
            if k % 200 == 0:
                log(f"  {k}/{len(companies)}")
    save(STOCK_NEWS_JSON, res)
    SRC.mark("stock_news", got)
    log(f"  {sum(1 for v in res.values() if v)} titres avec des actualités")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--stocks", action="store_true")
    a = ap.parse_args()
    os.makedirs(DATA_DIR, exist_ok=True)
    update_feeds()
    if a.stocks:
        update_stocks()
