from ingestion import fetch_prices

def test_fetch_main_returns_1_when_download_fails(monkeypatch):
    def boom(self):
        raise RuntimeError("network down")
    monkeypatch.setattr(fetch_prices.PriceFetcher, "download_prices", boom)
    assert fetch_prices.main() == 1