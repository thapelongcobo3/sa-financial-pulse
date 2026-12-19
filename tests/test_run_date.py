from datetime import date

import pytest

from config.paths import clean_file, raw_file
from config.run_args import parse_run_date
from loading.load_to_postgres import PriceLoader


def make_loader():
    return PriceLoader(host="x", database="x", user="x", password="x", port=5432)


def test_file_names_include_the_run_date():
    assert raw_file("data/raw", date(2026, 12, 19)).name == "prices_2026-12-19.csv"
    assert clean_file("data/clean", date(2026, 12, 19)).name == "clean_prices_2026-12-19.csv"


def test_parse_run_date_accepts_iso_dates():
    assert parse_run_date(["--date", "2026-12-19"]) == date(2026, 12, 19)


def test_parse_run_date_defaults_to_today():
    assert parse_run_date([]) == date.today()


def test_parse_run_date_rejects_bad_format():
    with pytest.raises(SystemExit):
        parse_run_date(["--date", "19-12-2026"])


def test_loader_reads_the_requested_date_not_the_newest_file(tmp_path):
    # The 12-20 file is written last, so it has the newest modification time
    clean_file(tmp_path, date(2026, 12, 19)).write_text("value\nolder_day\n")
    clean_file(tmp_path, date(2026, 12, 20)).write_text("value\nnewer_day\n")

    df = make_loader().read_clean(tmp_path, date(2026, 12, 19))

    assert df["value"].iloc[0] == "older_day"


def test_loader_fails_loudly_when_date_has_no_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        make_loader().read_clean(tmp_path, date(2026, 12, 19))