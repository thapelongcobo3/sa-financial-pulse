import pandas as pd
import pytest

from loading import upsert
from loading.upsert import build_upsert_query, upsert_dataframe

COLUMNS = ["ticker", "trade_date", "close_rands", "ma_30_day"]
KEYS = ["ticker", "trade_date"]
TABLE = "analytics.company_daily"


def make_df(tickers):
    return pd.DataFrame({
        "ticker": tickers,
        "trade_date": ["2026-12-01"] * len(tickers),
        "close_rands": [1.0] * len(tickers),
        "ma_30_day": [None] * len(tickers),
    })


def test_conflict_updates_instead_of_ignoring():
    query = build_upsert_query(TABLE, COLUMNS, KEYS)
    assert "DO UPDATE" in query
    assert "DO NOTHING" not in query


def test_key_columns_are_never_updated():
    query = build_upsert_query(TABLE, COLUMNS, KEYS)
    set_clause = query.split("DO UPDATE SET")[1].split("WHERE")[0]
    assert "ticker =" not in set_clause
    assert "trade_date =" not in set_clause
    assert "close_rands = EXCLUDED.close_rands" in set_clause


def test_unchanged_rows_are_skipped():
    assert "IS DISTINCT FROM" in build_upsert_query(TABLE, COLUMNS, KEYS)


def test_keep_existing_columns_do_not_overwrite_with_null():
    query = build_upsert_query(TABLE, COLUMNS, KEYS, keep_existing_columns=["ma_30_day"])
    assert "ma_30_day = COALESCE(EXCLUDED.ma_30_day, t.ma_30_day)" in query
    assert "close_rands = EXCLUDED.close_rands" in query


def test_unknown_conflict_column_is_rejected():
    with pytest.raises(ValueError):
        build_upsert_query(TABLE, COLUMNS, ["ticker", "nope"])


def test_duplicate_keys_in_the_data_are_rejected():
    with pytest.raises(ValueError, match="duplicate"):
        upsert_dataframe(None, make_df(["AAA", "AAA"]), TABLE, KEYS)


def test_empty_data_is_rejected():
    with pytest.raises(ValueError):
        upsert_dataframe(None, pd.DataFrame(columns=COLUMNS), TABLE, KEYS)


def test_counts_inserted_updated_and_unchanged(monkeypatch):
    # The database reports 1 new row and 1 changed row; the other 2 were skipped
    fake = lambda cursor, query, data, **kwargs: [(True,), (False,)]
    monkeypatch.setattr(upsert.psycopg2.extras, "execute_values", fake)

    result = upsert_dataframe(None, make_df(["AAA", "BBB", "CCC", "DDD"]), TABLE, KEYS)

    assert (result.inserted, result.updated, result.unchanged) == (1, 1, 2)