from __future__ import annotations

from datetime import date, timedelta

import pandas as pd
import yfinance as yf

from .base import PRICE_COLUMNS, validate_date_range


class YFinancePriceSource:
    name = "yfinance"

    def fetch_prices(
        self,
        tickers: list[str],
        start: date,
        end: date,
    ) -> pd.DataFrame:
        validate_date_range(start, end)
        if not tickers:
            return pd.DataFrame(columns=PRICE_COLUMNS)

        frames: list[pd.DataFrame] = []
        # yfinance end date is exclusive, so add 1 day to include `end`.
        yf_end = (end + timedelta(days=1)).isoformat()
        yf_start = start.isoformat()

        for ticker in tickers:
            raw = yf.Ticker(ticker).history(
                start=yf_start,
                end=yf_end,
                auto_adjust=False,
            )
            if raw is None or raw.empty:
                continue

            df = raw.reset_index()
            date_col = "Date" if "Date" in df.columns else df.columns[0]
            df["trade_date"] = pd.to_datetime(df[date_col]).dt.date
            df["ticker"] = ticker

            normalized = pd.DataFrame(
                {
                    "ticker": df["ticker"],
                    "trade_date": df["trade_date"],
                    "open": df.get("Open"),
                    "high": df.get("High"),
                    "low": df.get("Low"),
                    "close": df.get("Close"),
                    "volume": df.get("Volume"),
                    "dividends": df.get("Dividends", 0.0),
                    "stock_splits": df.get("Stock Splits", 0.0),
                }
            )
            frames.append(normalized[PRICE_COLUMNS])

        if not frames:
            return pd.DataFrame(columns=PRICE_COLUMNS)

        return pd.concat(frames, ignore_index=True)