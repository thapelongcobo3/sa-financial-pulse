from __future__ import annotations

from datetime import date
from typing import Protocol

import pandas as pd

PRICE_COLUMNS = [
    "ticker",
    "trade_date",
    "open",
    "high",
    "low",
    "close",
    "volume",
    "dividends",
    "stock_splits",
]

MACRO_COLUMNS = [
    "series_id",
    "obs_date",
    "value",
]


def validate_date_range(start: date, end: date) -> None:
    if start > end:
        raise ValueError(f"Invalid date range: start ({start}) must be <= end ({end}).")


class PriceSource(Protocol):
    name: str

    def fetch_prices(
        self,
        tickers: list[str],
        start: date,
        end: date,
    ) -> pd.DataFrame:
        """Return one row per ticker per trading day with standard OHLCV/action columns."""
        ...


class MacroSource(Protocol):
    name: str

    def fetch_series(
        self,
        series_id: str,
        start: date,
        end: date,
    ) -> pd.DataFrame:
        """Return one row per date with series_id, obs_date, and value."""
        ...