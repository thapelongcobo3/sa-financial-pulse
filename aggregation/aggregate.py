import pandas as pd
import psycopg2
import psycopg2.extras
from config.settings import load_database_settings
import logging
import sys
from config.logging_setup import setup_logging

logger = logging.getLogger("pipeline.aggregate")


class SectorAggregator:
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
    
    def connect_to_database(self):
        try:
            self.conn = psycopg2.connect(**self.db_config)
            self.cursor = self.conn.cursor()
            logger.info("Successfully connected to the database.")
            return True
        except Exception as e:
            raise RuntimeError("Database connection failed") from e
    
    def read_company_data(self):
        # Read daily company metrics from the analytics layer.
        base_query = "SELECT * FROM analytics.company_daily;"
        try:
            logger.info("Extracting data from analytics.company_daily...")
            return pd.read_sql(base_query, self.conn)
        except Exception as e:
            raise RuntimeError("Failed to extract company data") from e
        
    def aggregate_sector_data(self, df):
        if df is None or df.empty:
            raise ValueError("No data available to aggregate")
        
        logger.info("Calculating sector-level aggregations...")

        # Group by sector and date
        grouped = df.groupby(["sector", "trade_date"])

        # Run aggregations
        df = grouped.agg(
            avg_daily_return_pct = ("daily_return_pct", "mean"),
            total_volume = ("volume", "sum"),
            company_count = ("ticker", "count")
        ).reset_index()
        return df
    

    def load_sector_data(self, df, table_name: str, conflict_columns: list = None):
        if df is None or df.empty:
            raise ValueError(f"No data to load for {table_name}")
        
        columns = ", ".join(df.columns)
        placeholders = ", ".join(["%s"] * len(df.columns))
        insert_query = f"INSERT INTO {table_name} ({columns}) VALUES ({placeholders})"

        if conflict_columns:
            conflict_targets = ", ".join(conflict_columns)
            insert_query += f" ON CONFLICT ({conflict_targets}) DO NOTHING"
        
        data_tuples = [
            tuple(None if pd.isna(v) else v for v in row)
            for row in df.to_numpy()
        ]

        try:
            logger.info("Loading %s rows into '%s'...", len(df), table_name)
            psycopg2.extras.execute_batch(
                self.cursor, insert_query, data_tuples, page_size = 1000
            )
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


def main() -> int:
    setup_logging()
    aggregator = None
    try:
        settings = load_database_settings()
        aggregator = SectorAggregator(
            host = settings.host,
            database = settings.name,
            user = settings.user,
            password = settings.password,
            port = settings.port
        )
        aggregator.connect_to_database()
        company_df = aggregator.read_company_data()
        if company_df.empty:
            raise RuntimeError("No company data to aggregate")
        sector_df = aggregator.aggregate_sector_data(company_df)
        aggregator.load_sector_data(
            df = sector_df,
            table_name = "analytics.sector_daily",
            conflict_columns=["sector", "trade_date"],
        )
        logger.info("Aggregation complete: %d sector rows", len(sector_df))
        return 0
    except Exception:
        logger.exception("Aggregation stage failed")
        return 1
    finally:
        if aggregator is not None:
            aggregator.close_connection()


if __name__ == "__main__":
    sys.exit(main())






