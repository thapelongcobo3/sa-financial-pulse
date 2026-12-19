import argparse
from datetime import date, datetime


def _iso_date(value: str) -> date:
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"Invalid date '{value}': use YYYY-MM-DD"
        ) from None

def parse_run_date(argv=None) -> date:
    """Read --date from the command line; default to today."""
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--date", type = _iso_date, default = None,
        help = "Run date, YYYY-MM-DD (default: today)",
    )
    args = parser.parse_args(argv)
    return args.date or date.today()