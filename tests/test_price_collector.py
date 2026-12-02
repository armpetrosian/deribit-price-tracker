from decimal import Decimal

import pytest

from app.clients.deribit import DeribitClientError
from app.core.tickers import Ticker
from app.services.price_collector import PriceCollectorService
from tests.conftest import InMemoryPriceRepository


class StubDeribitClient:
    def __init__(self, prices: dict[Ticker, Decimal] | None = None, error: Exception | None = None) -> None:
        self._prices = prices or {}
        self._error = error

    async def get_index_prices(self, tickers: list[Ticker]) -> dict[Ticker, Decimal]:
        if self._error:
            raise self._error
        return {ticker: self._prices[ticker] for ticker in tickers}


async def test_collect_saves_price_for_each_ticker_with_unix_timestamp():
    repository = InMemoryPriceRepository()
    client = StubDeribitClient({Ticker.BTC_USD: Decimal("97000.1"), Ticker.ETH_USD: Decimal("3600.2")})
    collector = PriceCollectorService(client, repository, clock=lambda: 1_700_000_000.9)

    await collector.collect([Ticker.BTC_USD, Ticker.ETH_USD])

    saved = {(p.ticker, p.price, p.timestamp) for p in repository.prices}
    assert saved == {
        ("btc_usd", Decimal("97000.1"), 1_700_000_000),
        ("eth_usd", Decimal("3600.2"), 1_700_000_000),
    }


async def test_collect_saves_nothing_when_client_fails():
    repository = InMemoryPriceRepository()
    collector = PriceCollectorService(StubDeribitClient(error=DeribitClientError("down")), repository)

    with pytest.raises(DeribitClientError):
        await collector.collect([Ticker.BTC_USD])

    assert repository.prices == []
