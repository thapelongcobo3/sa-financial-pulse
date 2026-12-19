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

logger = logging.getLogger("pipeline.load")


RAW_COLUMN_MAPPING = {
    "Date": "trade_date", "Open": "open_cents", "High": "high_cents",
    "Low": "low_cents", "Close": "close_cents", "Volume": "volume",
    "Dividends": "dividends", "Stock Splits": "stock_splits", "ticker": "ticker",
}
RAW_COLUMNS = [
    "ticker", "trade_date", "open_cents", "high_cents", "low_cents", "close_cents", "volume", "dividends", "stock_splits"
]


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
        return df[RAW_COLUMNS]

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
    
    def load_data(self, df, table_name: str, conflict_columns: list = None):
        if df is None or df.empty:
            raise ValueError(f"No data to load for {table_name}")

        columns = ", ".join(df.columns)
        placeholders = ", ".join(["%s"] * len(df.columns))

        # Base query
        insert_query = f"INSERT INTO {table_name} ({columns}) VALUES ({placeholders})"

        # prevents error during duplication
        if conflict_columns:
            conflict_targets = ", ".join(conflict_columns)
            # does nothing if duplication occures
            insert_query += f" ON CONFLICT ({conflict_targets}) DO NOTHING"

        # Convert df rows to python tuples
        data_tuples = [
            tuple(None if pd.isna(v) else v for v in row)
            for row in df.to_numpy()
        ]

        try:
            # insert data
            logger.info("Loading %s rows into '%s'...", len(df), table_name)
            psycopg2.extras.execute_batch(
            self.cursor, insert_query, data_tuples, page_size = 1000
            )

            # Commit changes to db
            self.conn.commit()
            logger.info("Database transaction successfully committed!")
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
        loader.load_data(clean_df, "analytics.company_daily", conflict_columns=["ticker", "trade_date"])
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
        




