import pandas as pd
import pytest

import data_provider as DP
from data_provider.base import MarketDataProvider


class FakeProvider(MarketDataProvider):
    name = "fake"

    def history(self, symbols, period=None, start=None, end=None, threads=True):
        px = {"EURUSD=X": 1.07, "GBPUSD=X": 1.28}
        return {s: pd.DataFrame({"Close": [px[s] - 0.01, px[s]]}) for s in symbols if s in px}

    def info(self, symbol):
        return {}

    def annual_statements(self, symbol):
        return None, None, None

    def quarterly_statements(self, symbol):
        return None, None, None

    def calendar(self, symbol):
        return {}

    def symbol_for_isin(self, isin, session=None):
        return None


def test_default_fx_uses_history_and_skips_missing():
    rates = FakeProvider().fx_to_usd({"EUR", "GBP", "CHF", "USD"})
    assert rates == {"USD": 1.0, "EUR": 1.07, "GBP": 1.28}   # CHF absent : pas de taux inventé


def test_unknown_provider_is_refused():
    with pytest.raises(ValueError):
        DP.get_provider("inconnu")


def test_yfinance_is_default_and_complete():
    p = DP.get_provider()
    assert p.name == "yfinance" and isinstance(p, MarketDataProvider)


def test_interface_cannot_be_half_implemented():
    class Partial(MarketDataProvider):
        def info(self, symbol):
            return {}
    with pytest.raises(TypeError):
        Partial()
