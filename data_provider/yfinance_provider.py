# -*- coding: utf-8 -*-
"""Implémentation Yahoo Finance (bibliothèque yfinance, non officielle, usage personnel)."""
import time
from datetime import datetime

import yfinance as yf

try:
    from zoneinfo import ZoneInfo
except ImportError:  # Python < 3.9
    from backports.zoneinfo import ZoneInfo

from price_clean import clean_history

from .base import MarketDataProvider


class YFinanceProvider(MarketDataProvider):
    name = "yfinance"

    def history(self, symbols, period=None, start=None, end=None, threads=True, interval="1d", adjusted=True):
        symbols = list(symbols)
        if not symbols:
            return {}
        kw = {"start": start, "end": end} if start else {"period": period or "2y"}
        df = yf.download(symbols, interval=interval, group_by="ticker", auto_adjust=adjusted,
                         threads=threads, progress=False, actions=True, **kw)  # actions : dividendes, dans la même réponse
        out = {}
        for s in symbols:
            try:
                out[s] = clean_history((df[s] if len(symbols) > 1 else df).dropna(how="all"))
            except Exception:
                pass
        return out

    def last_quote(self, symbol):
        t = yf.Ticker(symbol)
        t.history(period="5d", interval="1h")  # à l'heure : la réponse contient la clôture précédente (absente en quotidien)
        m = t.history_metadata or {}
        if not m.get("regularMarketTime") or not m.get("exchangeTimezoneName"):
            return None
        ts = m["regularMarketTime"]  # secondes, ou horodatage déjà converti selon la version de la bibliothèque
        ts = ts.timestamp() if hasattr(ts, "timestamp") else ts
        day = datetime.fromtimestamp(ts, ZoneInfo(m["exchangeTimezoneName"])).date()
        px, prev, chg = m.get("regularMarketPrice"), m.get("previousClose"), m.get("fulldayChange")
        if prev is None and px and chg is not None and m.get("fulldayPrice") == px:
            prev = px - chg  # même information, sous une autre forme
        return {"day": day, "px": px, "prev": prev, "hi": m.get("regularMarketDayHigh"),
                "lo": m.get("regularMarketDayLow"), "vol": m.get("regularMarketVolume")}

    def info(self, symbol):
        return yf.Ticker(symbol).info or {}

    def annual_statements(self, symbol):
        t = yf.Ticker(symbol)
        return t.income_stmt, t.balance_sheet, t.cashflow

    def quarterly_statements(self, symbol):
        t = yf.Ticker(symbol)
        return t.quarterly_income_stmt, t.quarterly_balance_sheet, t.quarterly_cashflow

    def calendar(self, symbol):
        return yf.Ticker(symbol).calendar or {}

    def symbol_for_isin(self, isin, session=None):
        import requests
        sess = session or requests.Session()
        if session is None:  # la recherche Yahoo refuse les UA navigateur complets (429)
            sess.headers.update({"User-Agent": "Mozilla/5.0"})
        for attempt in range(3):
            try:
                r = sess.get("https://query2.finance.yahoo.com/v1/finance/search",
                             params={"q": isin, "quotesCount": 10, "newsCount": 0}, timeout=20)
                if r.status_code == 200:
                    qs = [q for q in r.json().get("quotes", []) if q.get("quoteType") == "EQUITY"]
                    eu = [q for q in qs if "." in q.get("symbol", "")]
                    pick = (eu or qs or [None])[0]
                    return pick["symbol"] if pick else None
            except Exception:
                pass
            time.sleep(2 * (attempt + 1))
        return None
