import pandas as pd
from pathlib import Path
import psycopg2
import psycopg2.extras
from config.settings import load_database_settings
import logging
import sys
from config.logging_setup import setup_logging
from config.paths import clean_file, raw_file
from config.run_args import parse_run_date
from loading.upsert import upsert_dataframe


logger = logging.getLogger("pipeline.load")


RAW_COLUMN_MAPPING = {
    "Date": "trade_date", "Open": "open_cents", "High": "high_cents",
    "Low": "low_cents", "Close": "close_cents", "Volume": "volume",
    "Dividends": "dividends", "Stock Splits": "stock_splits", "ticker": "ticker",
}
RAW_COLUMNS = [
    "ticker", "trade_date", "open_cents", "high_cents", "low_cents", "close_cents", "volume", "dividends", "stock_splits"
]
REQUIRED_RAW_COLUMNS = ["open_cents", "high_cents", "low_cents", "close_cents", "volume"]


class PriceLoader:
    def __init__(self, host, database, user, password, port="5432"):
        self.db_config = {
            "host": host,
            "database": database,
            "user": user,
            "password": password,
            "port": port
        }
        self.conn = None
        self.cursor = None

    def _read_csv(self, path):
        if not path.exists():
            raise FileNotFoundError(f"Expected file not found: {path}")
        logger.info("Reading %s...", path)
        try:
            return pd.read_csv(path)
        except Exception as e:
            raise RuntimeError(f"Failed to read {path}") from e
    
    def read_raw(self, raw_dir, run_date):
        df = self._read_csv(raw_file(raw_dir, run_date)).rename(columns=RAW_COLUMN_MAPPING)
        df = df[RAW_COLUMNS]

        # The table cannot hold rows without prices (e.g a ticker that has not traded yet)
        incomplete = df[REQUIRED_RAW_COLUMNS].isna().any(axis=1)
        for row in df.loc[incomplete, ["ticker", "trade_date"]].itertuples(index=False):
            logger.warning("Skipping incomplete raw row: %s on %s", row.ticker, row.trade_date)
        return df.loc[~incomplete]

    def read_clean(self, clean_dir, run_date):
        return self._read_csv(clean_file(clean_dir, run_date))

    def connect_to_database(self):
        try:
            self.conn = psycopg2.connect(**self.db_config)
            self.cursor = self.conn.cursor()
            logger.info("Successfully connected to the database.")
            return True
        except Exception as e:
            if self.conn is not None:
                self.conn.rollback()
            raise ConnectionError("Could not connect to the database") from e
    
    def load_data(self, df, table_name, conflict_columns, keep_existing_columns=()):
        if df is None or df.empty:
            raise ValueError(f"No data to load for {table_name}")
        try:
            logger.info("Loading %s rows into '%s'...", len(df), table_name)
            result = upsert_dataframe(
                self.cursor, df, table_name, conflict_columns, keep_existing_columns
            )
            self.conn.commit()
            logger.info(
                "%s: %d inserted, %d updated, %d unchanged",
                table_name, result.inserted, result.updated, result.unchanged,
            )
            return result
        except Exception as e:
            self.conn.rollback()
            raise RuntimeError(f"Failed to insert data into {table_name}") from e

    def close_connection(self):
        if self.conn is None:
            return
        if self.cursor is not None:
            self.cursor.close()
        self.conn.close()
        logger.info("Database connection closed.")


def main(argv = None) -> int:
    setup_logging()
    run_date = parse_run_date(argv)
    loader = None
    try:
        settings = load_database_settings()
        loader = PriceLoader(
            host = settings.host,
            database = settings.name,
            user = settings.user,
            password = settings.password,
            port = settings.port
        )
        raw_df = loader.read_raw("data/raw", run_date)
        clean_df = loader.read_clean("data/clean", run_date)
        loader.connect_to_database() # must raise on failure
        logger.info("Loading %d raw and %d clean rows", len(raw_df), len(clean_df))
        loader.load_data(raw_df, "raw.daily_prices", conflict_columns=["ticker", "trade_date"])
        loader.load_data(clean_df, "analytics.company_daily", conflict_columns=["ticker", "trade_date"],
        keep_existing_columns=["daily_return_pct", " ma_7_day", "ma_30_day"],)
        logger.info("Load complete")
        return 0
    except Exception:
        logger.exception("Load stage failed")
        return 1
    finally:
        if loader is not None:
            loader.close_connection()


if __name__ == "__main__":
        sys.exit(main())
        




