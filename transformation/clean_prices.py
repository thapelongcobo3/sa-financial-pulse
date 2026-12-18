import pandas as pd
from pathlib import Path
from config.companies import companies
import logging
import sys
from config.logging_setup import setup_logging

logger = logging.getLogger("pipeline.clean")


class PriceTransformer:
    def __init__(self, companies, raw_dir, clean_dir):
        self.companies = pd.DataFrame(companies)
        self.raw_dir = Path(raw_dir)
        self.clean_dir = Path(clean_dir)

    def read_raw_csv(self):

        # Find all csv files in data/raw
        csv_files = list(self.raw_dir.glob("*.csv"))

        # Check if they exist
        if not csv_files:
            raise FileNotFoundError(f"No raw CSV files found in {self.raw_dir}")
        else:
            # Get the newest file
            latest_file = max(csv_files, key=lambda f: f.stat().st_mtime)

            # get the datestamp
            filename = latest_file.name
            if filename.startswith("prices_") and filename.endswith(".csv"):
                date_stamp = (
                    filename.removeprefix("prices_").removesuffix(".csv")
                )
            else:
                date_stamp = "processed"
        
        try:
            logger.info("Reading %s...", latest_file)
            return pd.read_csv(latest_file), date_stamp
        except Exception as e:
            raise RuntimeError(f"Failed to read {latest_file}") from e
        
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

            # Moving Window Averages (min_periods=1 ensures calculation safety during initial timeline days)
            df["ma_7_day"] = df.groupby("ticker")["close_rands"].transform(
                lambda x: x.rolling(window=7, min_periods=1).mean()
            )
            df["ma_30_day"] = df.groupby("ticker")["close_rands"].transform(
                lambda x: x.rolling(window=30, min_periods=1).mean()
            )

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
        
    def save_to_clean(self, df, date_stamp):
        try:
            self.clean_dir.mkdir(
                parents =True,
                exist_ok = True
            )
            filename = f"clean_prices_{date_stamp}.csv"
            path = self.clean_dir /filename

            df.to_csv(path, index=False)
            logger.info("Save %d rows to %s", len(df), path)
        
        except Exception as e:
            raise RuntimeError("Saved failed") from e


def main() -> int:
    setup_logging()
    try:
        transformer = PriceTransformer(
            companies=companies, raw_dir="data/raw", clean_dir="data/clean"
        )
        raw_df, execution_date = transformer.read_raw_csv() # must raise if no file
        cleaned = transformer.transform(raw_df) # must raise on failure
        if cleaned.empty:
            raise RuntimeError("Transformation produced no rows")
        transformer.save_to_clean(cleaned, execution_date)
        logger.info("Clean complete: %d rows for %s", len(cleaned), execution_date)
        return 0
    except Exception:
        logger.exception("Clean stage failed")
        return 1

if __name__ == "__main__":
    sys.exit(main())









