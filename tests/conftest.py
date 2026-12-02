from collections.abc import AsyncIterator, Sequence
from decimal import Decimal

import pytest
from httpx import ASGITransport, AsyncClient

from app.api.dependencies import get_price_query_service
from app.core.config import Settings
from app.core.tickers import Ticker
from app.db.models import Price
from app.main import create_app
from app.services.price_query import PriceQueryService


class InMemoryPriceRepository:
    """Test double with the same interface as PriceRepository."""

    def __init__(self, prices: Sequence[Price] = ()) -> None:
        self.prices: list[Price] = list(prices)

    async def add_many(self, prices: Sequence[Price]) -> None:
        self.prices.extend(prices)

    async def get_all(self, ticker: Ticker) -> list[Price]:
        return sorted((p for p in self.prices if p.ticker == ticker.value), key=lambda p: p.timestamp)

    async def get_latest(self, ticker: Ticker) -> Price | None:
        prices = await self.get_all(ticker)
        return prices[-1] if prices else None

    async def get_in_range(self, ticker: Ticker, timestamp_from: int | None, timestamp_to: int | None) -> list[Price]:
        return [
            p
            for p in await self.get_all(ticker)
            if (timestamp_from is None or p.timestamp >= timestamp_from)
            and (timestamp_to is None or p.timestamp <= timestamp_to)
        ]


@pytest.fixture
def stored_prices() -> list[Price]:
    return [
        Price(ticker="btc_usd", price=Decimal("90000.5"), timestamp=1_700_000_000),
        Price(ticker="btc_usd", price=Decimal("91000.0"), timestamp=1_700_000_060),
        Price(ticker="btc_usd", price=Decimal("92000.0"), timestamp=1_700_086_400),
        Price(ticker="eth_usd", price=Decimal("3000.25"), timestamp=1_700_000_000),
    ]


@pytest.fixture
def repository(stored_prices: list[Price]) -> InMemoryPriceRepository:
    return InMemoryPriceRepository(stored_prices)


@pytest.fixture
async def api_client(repository: InMemoryPriceRepository) -> AsyncIterator[AsyncClient]:
    app = create_app(Settings())
    app.dependency_overrides[get_price_query_service] = lambda: PriceQueryService(repository)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client
