from datetime import datetime, timedelta, timezone

import pytest

from app.core.tickers import Ticker
from app.services.price_query import InvalidDateRangeError, PriceNotFoundError, PriceQueryService
from tests.conftest import InMemoryPriceRepository


@pytest.fixture
def service(repository: InMemoryPriceRepository) -> PriceQueryService:
    return PriceQueryService(repository)


async def test_get_all_returns_only_requested_ticker(service):
    prices = await service.get_all(Ticker.BTC_USD)

    assert [p.timestamp for p in prices] == [1_700_000_000, 1_700_000_060, 1_700_086_400]
    assert {p.ticker for p in prices} == {"btc_usd"}


async def test_get_latest_returns_most_recent_price(service):
    price = await service.get_latest(Ticker.BTC_USD)

    assert price.timestamp == 1_700_086_400


async def test_get_latest_raises_when_no_prices():
    service = PriceQueryService(InMemoryPriceRepository())

    with pytest.raises(PriceNotFoundError):
        await service.get_latest(Ticker.ETH_USD)


async def test_get_by_date_filters_inclusive_range(service):
    date_from = datetime.fromtimestamp(1_700_000_000, tz=timezone.utc)
    date_to = datetime.fromtimestamp(1_700_000_060, tz=timezone.utc)

    prices = await service.get_by_date(Ticker.BTC_USD, date_from, date_to)

    assert [p.timestamp for p in prices] == [1_700_000_000, 1_700_000_060]


async def test_get_by_date_treats_naive_datetime_as_utc(service):
    naive_from = datetime.fromtimestamp(1_700_086_400, tz=timezone.utc).replace(tzinfo=None)

    prices = await service.get_by_date(Ticker.BTC_USD, naive_from, None)

    assert [p.timestamp for p in prices] == [1_700_086_400]


async def test_get_by_date_respects_timezone_offset(service):
    plus_three = timezone(timedelta(hours=3))
    date_to = datetime.fromtimestamp(1_700_000_000, tz=plus_three)

    prices = await service.get_by_date(Ticker.BTC_USD, None, date_to)

    assert [p.timestamp for p in prices] == [1_700_000_000]


async def test_get_by_date_rejects_inverted_range(service):
    later = datetime(2024, 1, 2, tzinfo=timezone.utc)
    earlier = datetime(2024, 1, 1, tzinfo=timezone.utc)

    with pytest.raises(InvalidDateRangeError):
        await service.get_by_date(Ticker.BTC_USD, later, earlier)
