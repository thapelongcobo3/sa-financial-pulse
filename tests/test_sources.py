from datetime import date

import pandas as pd
import pytest

from sources.base import PRICE_COLUMNS, validate_date_range
from sources.yfinance_source import YFinancePriceSource


class FakePriceSource:
    name = "fake"

    def fetch_prices(self, tickers: list[str], start: date, end: date) -> pd.DataFrame:
        validate_date_range(start, end)
        rows = [
            {
                "ticker": t,
                "trade_date": start,
                "open": 100.0,
                "high": 105.0,
                "low": 99.0,
                "close": 103.0,
                "volume": 1000,
                "dividends": 0.0,
                "stock_splits": 0.0,
            }
            for t in tickers
        ]
        return pd.DataFrame(rows, columns=PRICE_COLUMNS)


def test_fake_price_source_returns_expected_schema() -> None:
    source = FakePriceSource()
    df = source.fetch_prices(["NPN.JO", "FSR.JO"], date(2026, 7, 6), date(2026, 7, 10))

    assert list(df.columns) == PRICE_COLUMNS
    assert len(df) == 2
    assert set(df["ticker"]) == {"NPN.JO", "FSR.JO"}


def test_bad_date_range_raises_value_error() -> None:
    source = YFinancePriceSource()

    with pytest.raises(ValueError, match="Invalid date range"):
        source.fetch_prices(["NPN.JO"], date(2026, 9, 18), date(2026, 7, 6))