from datetime import date
from pathlib import Path

DATE_FORMAT = "%Y-%m-%d"


def raw_file(raw_dir, run_date: date) -> Path:
    return Path(raw_dir) / f"prices_{run_date.strftime(DATE_FORMAT)}.csv"

def clean_file(clean_dir, run_date: date) -> Path:
    return Path(clean_dir) / f"clean_prices_{run_date.strftime(DATE_FORMAT)}.csv"