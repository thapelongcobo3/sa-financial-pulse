import pandas as pd
import pytest

from transformation.clean_prices import add_moving_averages



def make_prices(n_days, ticker="AAA", start=1.0):
    return pd.DataFrame({
        "ticker": ticker,
        "trade_date": pd.date_range("2026-01-01", periods=n_days, freq="D"),
        "close_rands": [start + i for i in range(n_days)], # start, start+1, ...
    })


def test_30_day_average_is_empty_until_a_full_window_exists():
    result = add_moving_averages(make_prices(40))
    assert result["ma_30_day"].iloc[:29].isna().all()
    assert result["ma_30_day"].iloc[29:].notna().all()


def test_30_day_average_is_the_mean_of_the_first_30_values():
    result = add_moving_averages(make_prices(40))
    assert result["ma_30_day"].iloc[29] == pytest.approx(15.5) # mean of 1..30


def test_7_day_average_uses_full_window():
    result = add_moving_averages(make_prices(10))
    assert result["ma_7_day"].iloc[:6].isna().all()
    assert result["ma_7_day"].iloc[6] == pytest.approx(4.0)  # mean of 1..7


def test_each_ticker_is_calculated_separately():
    df = pd.concat(
        [make_prices(30, "AAA", 1.0), make_prices(30, "BBB", 1000.0)],
        ignore_index=True,
    )
    result = add_moving_averages(df)
    aaa = result[result["ticker"] == "AAA"]
    bbb = result[result["ticker"] == "BBB"]
    assert aaa["ma_30_day"].iloc[29] == pytest.approx(15.5)
    assert bbb["ma_30_day"].iloc[29] == pytest.approx(1014.5)  # mean of 1000..1029
    assert bbb["ma_30_day"].iloc[:29].isna().all()


def test_rows_in_the_wrong_order_are_still_averaged_by_date():
    shuffled = make_prices(30).sample(frac=1, random_state=1)
    result = add_moving_averages(shuffled)
    latest = result.loc[result["trade_date"].idxmax()]
    earliest = result.loc[result["trade_date"].idxmin()]
    assert latest["ma_30_day"] == pytest.approx(15.5)
    assert pd.isna(earliest["ma_30_day"])