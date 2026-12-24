# -*- coding: utf-8 -*-
"""Contrat d'un fournisseur de données de marché.

Format pivot : celui de Yahoo Finance, déjà utilisé par tous les calculs du screener.
Un autre fournisseur doit donc traduire ses champs vers ces noms (adaptateur) :
- `info` : dictionnaire avec les clés Yahoo utilisées par update_data.fundamentals()
  (marketCap, totalRevenue, netIncomeToCommon, ebitda, freeCashflow, operatingCashflow,
  totalCash, totalDebt, currency, financialCurrency, currentPrice, targetMeanPrice,
  trailingEps, forwardEps, returnOnEquity, …, earningsTimestampStart, mostRecentQuarter…).
  Une clé absente = donnée manquante (jamais une valeur inventée).
- états financiers : DataFrame pandas, index = libellés de lignes Yahoo (« Total Revenue »,
  « Net Income », « Stockholders Equity », « Operating Cash Flow »…), colonnes = dates de clôture,
  la plus récente en premier.
- cours : DataFrame par symbole, index = dates de séance (sans fuseau), colonnes
  Open, High, Low, Close (ajustés des dividendes et divisions), Volume ; Dividends (facultatif, corrigé des divisions).
"""
from abc import ABC, abstractmethod


class MarketDataProvider(ABC):
    name = "abstract"

    @abstractmethod
    def history(self, symbols, period=None, start=None, end=None, threads=True, interval="1d", adjusted=True):
        """Cours -> {symbole: DataFrame}. `end` est exclusif. interval : "1d", "1wk" ou "1mo" ;
        adjusted=False : cours non ajustés des dividendes (colonne Close), corrigés des divisions ; « Adj Close » : dividendes compris.
        Un symbole sans données peut être absent du résultat ou avoir un DataFrame vide."""

    def last_quote(self, symbol):
        """Dernier cours connu -> {day, px, prev, hi, lo, vol} (day : date de la séance sur sa place) ou None."""
        return None

    @abstractmethod
    def info(self, symbol):
        """Profil, cotation et ratios -> dict (vide si indisponible)."""

    @abstractmethod
    def annual_statements(self, symbol):
        """-> (compte de résultat, bilan, flux de trésorerie) annuels, DataFrames (ou None)."""

    @abstractmethod
    def quarterly_statements(self, symbol):
        """-> (compte de résultat, bilan, flux de trésorerie) trimestriels, DataFrames (ou None)."""

    @abstractmethod
    def calendar(self, symbol):
        """Calendrier -> dict avec au moins « Earnings Date » : liste de dates (ou {})."""

    @abstractmethod
    def symbol_for_isin(self, isin, session=None):
        """Code ISIN -> symbole du fournisseur (ou None)."""

    def fx_to_usd(self, currencies):
        """{devise: USD pour 1 unité} pour des devises « majeures » (GBP et non GBp).
        Implémentation par défaut : dernier cours de la paire XXXUSD via history()."""
        rates = {"USD": 1.0}
        majors = sorted(c for c in currencies if c and c != "USD")
        if not majors:
            return rates
        h = self.history([f"{m}USD=X" for m in majors], period="10d")
        for m in majors:
            df = h.get(f"{m}USD=X")
            if df is not None and "Close" in df and df["Close"].dropna().size:
                rates[m] = float(df["Close"].dropna().iloc[-1])
        return rates
