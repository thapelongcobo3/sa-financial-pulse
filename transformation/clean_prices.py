import logging
import sys
from pathlib import Path

import pandas as pd

from config.companies import companies
from config.logging_setup import setup_logging
from config.paths import clean_file, raw_file
from config.run_args import parse_run_date

logger = logging.getLogger("pipeline.clean")


SHORT_WINDOW = 7
LONG_WINDOW = 30


def add_moving_averages(df: pd.DataFrame) -> pd.DataFrame:
    """Add 7 and 30-day moving averages of close_rands for each ticker.
    
    A day only egts an average once a full window of history exists; earlier days stay empty (NaN) instead of showing a partial-window value.
    """
    df = df.copy()
    ordered = df.sort_values("trade_date")
    closes = ordered.groupby("ticker")["close_rands"]
    df["ma_7_day"] = closes.transform(
        lambda s: s.rolling(window = SHORT_WINDOW, min_periods = SHORT_WINDOW).mean()
    )
    df["ma_30_day"] = closes.transform(
        lambda s: s.rolling(window = LONG_WINDOW, min_periods = LONG_WINDOW).mean()
    )
    return df

class PriceTransformer:
    def __init__(self, companies, raw_dir, clean_dir):
        self.companies = pd.DataFrame(companies)
        self.raw_dir = Path(raw_dir)
        self.clean_dir = Path(clean_dir)

    def read_raw_csv(self, run_date):
        path = raw_file(self.raw_dir, run_date)
        if not path.exists():
            raise FileNotFoundError(f"No raw file for {run_date}: {path}")
        logger.info("Reading %s...", path)
        try:
            return pd.read_csv(path)
        except Exception as e:
            raise RuntimeError(f"Failed to read {path}") from e
        
    def transform(self, df):
        # Enrich price data with company metadata
        try:
            logger.info("Merging company meta-data to prices-data...")
            df = df.merge(self.companies, on="ticker", how="left")

        except Exception as e:
            raise RuntimeError("Failed to merge company meta-data to prices data") from e
        
        try:
            # Make sure data tickers from company list and price csv still match
            unmapped_rows = df[df["company_name"].isna()]
            if not unmapped_rows.empty:
                unmapped_tickers = unmapped_rows["ticker"].unique()
                logger.warning(
                    "Join failure! The following tickers were not found: %s. Dropping problem rows...",
                    unmapped_tickers,
                )
                df = df.dropna(subset=["company_name", "sector"])

            if df.empty:
                raise ValueError("Post-join validation resulted in an empty DataFrame")

            

            # Convert prices from cents to rands
            price_cols = ["Open", "High", "Low", "Close"]
            df[price_cols] = df[price_cols] / 100.0

            # Handle nulls on Open, High, Low, Close, Volume after standardization
            critical_fields = ["Open", "High", "Low", "Close", "Volume", "ticker"]
            missing_data_rows = df[df[critical_fields].isna().any(axis=1)]
            if not missing_data_rows.empty:
                logger.warning(
                    "Detected %s partial or corrupted pricing rows in raw dataset. Dropping records...",
                    len(missing_data_rows),
                )
                df = df.dropna(subset=critical_fields)

            if df.empty:
                raise ValueError("Post-field validation resulted in an empty DataFrame")


            # Rename columns to match analytics.company_daily
            renamed_columns = {
                "Date": "trade_date",
                "Open": "open_rands",
                "High": "high_rands",
                "Low": "low_rands",
                "Close": "close_rands",
                "Volume": "volume"
            }
            df = df.rename(columns = renamed_columns)

            # Convert to datetime
            df["trade_date"] = pd.to_datetime(df["trade_date"])

            # Sort by ticker and date
            df = df.sort_values(
                ["ticker", "trade_date"]
            )


            # Calculate daily returns and moving averages
            logger.info("Computing financial indicators...")

            # Daily Percentage Price Returns
            df["daily_return_pct"] = df.groupby("ticker")["close_rands"].pct_change() * 100

            df = add_moving_averages(df)


            # Restructure and select exact targeted columns
            target_columns = [
                    "ticker", "company_name", "sector", "trade_date", 
                    "open_rands", "high_rands", "low_rands", "close_rands", 
                    "volume", "daily_return_pct", "ma_7_day", "ma_30_day"
                ]
            # Reform timestamps back to standard clean date outputs
            df["trade_date"] = df["trade_date"].dt.strftime("%Y-%m-%d")

            return df[target_columns]
        
        except Exception as e:
            raise RuntimeError("Transformation failed") from e
        
    def save_to_clean(self, df, run_date):
        path = clean_file(self.clean_dir, run_date)
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            df.to_csv(path, index=False)
            logger.info("Saved %d rows to %s", len(df), path)
        
        except Exception as e:
            raise RuntimeError(f"Failed to save {path}") from e


def main(argv = None) -> int:
    setup_logging()
    run_date = parse_run_date(argv)
    try:
        transformer = PriceTransformer(
            companies=companies, raw_dir="data/raw", clean_dir="data/clean"
        )
        raw_df = transformer.read_raw_csv(run_date) # must raise if no file
        cleaned = transformer.transform(raw_df) # must raise on failure
        if cleaned.empty:
            raise RuntimeError("Transformation produced no rows")
        transformer.save_to_clean(cleaned, run_date)
        logger.info("Clean complete: %d rows for %s", len(cleaned), run_date)
        return 0
    except Exception:
        logger.exception("Clean stage failed")
        return 1

if __name__ == "__main__":
    sys.exit(main())









