from config.companies import companies


def test_tickers_are_unique():
    tickers = [c["ticker"] for c in companies]
    assert len(tickers) == len(set(tickers))


def test_every_company_has_all_fields():
    for c in companies:
        assert c["ticker"] and c["company_name"] and c["sector"]