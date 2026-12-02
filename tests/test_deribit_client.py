from decimal import Decimal

import aiohttp
import pytest
from aioresponses import aioresponses

from app.clients.deribit import DeribitClient, DeribitClientError
from app.core.tickers import Ticker

BASE_URL = "https://deribit.test/api/v2"


@pytest.fixture
async def client():
    async with aiohttp.ClientSession() as session:
        yield DeribitClient(session, BASE_URL)


@pytest.fixture
def mocked_http():
    with aioresponses() as mocked:
        yield mocked


def index_url(ticker: Ticker) -> str:
    return f"{BASE_URL}/public/get_index_price?index_name={ticker.value}"


async def test_get_index_price_returns_decimal(client, mocked_http):
    mocked_http.get(
        index_url(Ticker.BTC_USD),
        payload={"jsonrpc": "2.0", "result": {"index_price": 97123.45, "estimated_delivery_price": 97123.45}},
    )

    assert await client.get_index_price(Ticker.BTC_USD) == Decimal("97123.45")


async def test_get_index_price_raises_on_api_error(client, mocked_http):
    mocked_http.get(
        index_url(Ticker.ETH_USD),
        status=400,
        payload={"jsonrpc": "2.0", "error": {"code": 10000, "message": "bad request"}},
    )

    with pytest.raises(DeribitClientError, match="Deribit error"):
        await client.get_index_price(Ticker.ETH_USD)


async def test_get_index_price_raises_on_unexpected_payload(client, mocked_http):
    mocked_http.get(index_url(Ticker.BTC_USD), payload={"jsonrpc": "2.0", "result": {}})

    with pytest.raises(DeribitClientError, match="Unexpected"):
        await client.get_index_price(Ticker.BTC_USD)


async def test_get_index_price_wraps_network_errors(client, mocked_http):
    mocked_http.get(index_url(Ticker.BTC_USD), exception=aiohttp.ClientConnectionError("boom"))

    with pytest.raises(DeribitClientError, match="Request to Deribit failed"):
        await client.get_index_price(Ticker.BTC_USD)


async def test_get_index_prices_fetches_every_ticker(client, mocked_http):
    mocked_http.get(index_url(Ticker.BTC_USD), payload={"result": {"index_price": 100000}})
    mocked_http.get(index_url(Ticker.ETH_USD), payload={"result": {"index_price": 3500.5}})

    prices = await client.get_index_prices([Ticker.BTC_USD, Ticker.ETH_USD])

    assert prices == {Ticker.BTC_USD: Decimal("100000"), Ticker.ETH_USD: Decimal("3500.5")}
