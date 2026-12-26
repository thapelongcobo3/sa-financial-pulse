import logging
import sys
from datetime import date

import pandas as pd
import yfinance as yf

from config.companies import companies
from config.logging_setup import setup_logging
from config.paths import raw_file
from config.run_args import parse_run_date

logger = logging.getLogger("pipeline.fetch")


class PriceFetcher:
    def __init__(self, companies, output_dir):
        self.companies = companies
        self.output_dir = output_dir

    def get_tickers(self):
        return [company["ticker"] for company in self.companies]

    def download_prices(self):
        try:
            logger.info("Downloading price data for %s tickers...", len(self.get_tickers()))
            data = yf.download(
                tickers=self.get_tickers(),
                period="3mo",
                group_by="ticker",
                auto_adjust=False,
                actions=True,
                progress=False
            )
            return data

        except Exception as e:
            raise RuntimeError("Price download failed") from e

    def build_records(self, raw_df):
        try:
            all_dfs = []

            for ticker in self.get_tickers():
                try:
                    df = raw_df[ticker].copy()
                    if df["Close"].isna().all():
                        logger.warning("%s has no data skipping...", ticker)
                        continue
                    df["ticker"] = ticker
                    df = df.drop(columns=["Adj Close"])
                    all_dfs.append(df)

                except KeyError:
                    logger.warning("Warning: no data for %s, skipping...", ticker)
                    continue

            if all_dfs:
                final_df = pd.concat(all_dfs).reset_index()
                final_df["Date"] = pd.to_datetime(final_df["Date"]).dt.date
                return final_df
            else:
                return pd.DataFrame()

        except Exception as e:
            raise RuntimeError("build_records failed") from e

    def save_to_csv(self, df, run_date):
        path = raw_file(self.output_dir, run_date)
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
        if run_date != date.today():
            raise ValueError(
                f"fetch always downloads the latest 3 months, so it cannot run for {run_date}; "
                "omit --date"
            )
        fetcher = PriceFetcher(companies, "data/raw")
        raw = fetcher.download_prices() # must raise on failure
        df = fetcher.build_records(raw) # must raise on failure
        if df.empty:
            raise RuntimeError("No price data returned (market closed or source problem)")
        fetcher.save_to_csv(df, run_date)
        logger.info("Fetch complete: %d rows saved", len(df))
        return 0
    except Exception:
        logger.exception("Fetch stage failed")
        return 1


if __name__ == "__main__":
    sys.exit(main())