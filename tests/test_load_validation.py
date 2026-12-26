from datetime import date

from config.paths import raw_file
from loading.load_to_postgres import PriceLoader

RAW_HEADER = "Date,Open,High,Low,Close,Volume,Dividends,Stock Splits,ticker\n"

def make_loader():
    return PriceLoader(host="x", database="x", user="x", password="x", port=5432)


def test_read_raw_skips_rows_without_prices_and_warns(tmp_path, caplog):
    run_date = date(2026, 12, 23)
    raw_file(tmp_path, run_date).write_text(
        RAW_HEADER
        + "2026-12-23,100,110,90,105,5000,0,0,AAA.JO\n"
        + "2026-12-23,,,,,,,,BBB.JO\n"
    )

    with caplog.at_level("WARNING"):
        df = make_loader().read_raw(tmp_path, run_date)
    
    assert list(df["ticker"]) == ["AAA.JO"]
    assert "BBB.JO" in caplog.text