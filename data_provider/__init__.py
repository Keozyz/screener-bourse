# -*- coding: utf-8 -*-
"""Accès aux données de marché derrière une interface unique.

    from data_provider import get_provider
    P = get_provider()          # SCREENER_PROVIDER=yfinance (défaut)
    P.history(["AAPL", "MC.PA"], period="2y")

Pour brancher une autre source (sous licence commerciale par exemple) : écrire une classe qui
hérite de MarketDataProvider (base.py), respecter le format décrit dans chaque méthode, puis
l'enregistrer dans PROVIDERS. Le reste du screener ne change pas.
"""
import os

from .base import MarketDataProvider

PROVIDERS = {
    "yfinance": ("data_provider.yfinance_provider", "YFinanceProvider"),
}
_instance = None


def get_provider(name=None):
    global _instance
    name = name or os.environ.get("SCREENER_PROVIDER", "yfinance")
    if _instance is not None and _instance.name == name:
        return _instance
    if name not in PROVIDERS:
        raise ValueError(f"Fournisseur de données inconnu : {name} (disponibles : {sorted(PROVIDERS)})")
    import importlib
    mod, cls = PROVIDERS[name]
    _instance = getattr(importlib.import_module(mod), cls)()
    return _instance


__all__ = ["MarketDataProvider", "get_provider", "PROVIDERS"]
