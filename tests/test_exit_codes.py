import pytest
from ingestion import fetch_prices

def test_fetch_main_returns_1_when_download_fails(monkeypatch):
    def boom(self):
        raise RuntimeError("network down")
    monkeypatch.setattr(fetch_prices.PriceFetcher, "download_prices", boom)
    assert fetch_prices.main([]) == 1 # [] = no command-line arguments


def test_fetch_main_rejects_a_bad_date():
    with pytest.raises(SystemExit) as exc_info:
        fetch_prices.main(["--date", "nonsense"])
    assert exc_info.value.code == 2