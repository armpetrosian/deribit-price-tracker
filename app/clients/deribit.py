import asyncio
from decimal import Decimal

import aiohttp

from app.core.tickers import Ticker


class DeribitClientError(Exception):
    """Raised when Deribit returns an error or an unexpected response."""


class DeribitClient:
    """Thin async client for the public Deribit JSON-RPC over HTTP API."""

    INDEX_PRICE_PATH = "/public/get_index_price"

    def __init__(self, session: aiohttp.ClientSession, base_url: str) -> None:
        self._session = session
        self._base_url = base_url.rstrip("/")

    async def get_index_price(self, ticker: Ticker) -> Decimal:
        url = f"{self._base_url}{self.INDEX_PRICE_PATH}"
        try:
            async with self._session.get(url, params={"index_name": ticker.value}) as response:
                payload = await response.json(content_type=None)
        except (aiohttp.ClientError, asyncio.TimeoutError) as exc:
            raise DeribitClientError(f"Request to Deribit failed for {ticker.value}: {exc}") from exc

        if "error" in payload:
            raise DeribitClientError(f"Deribit error for {ticker.value}: {payload['error']}")
        try:
            return Decimal(str(payload["result"]["index_price"]))
        except (KeyError, TypeError) as exc:
            raise DeribitClientError(f"Unexpected Deribit response for {ticker.value}: {payload}") from exc

    async def get_index_prices(self, tickers: list[Ticker]) -> dict[Ticker, Decimal]:
        prices = await asyncio.gather(*(self.get_index_price(ticker) for ticker in tickers))
        return dict(zip(tickers, prices))
