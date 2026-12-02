import time
from collections.abc import Callable, Sequence

from app.clients.deribit import DeribitClient
from app.core.tickers import Ticker
from app.db.models import Price
from app.repositories.price import PriceRepository


class PriceCollectorService:
    """Fetches current index prices from Deribit and stores them."""

    def __init__(
        self,
        client: DeribitClient,
        repository: PriceRepository,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._client = client
        self._repository = repository
        self._clock = clock

    async def collect(self, tickers: Sequence[Ticker]) -> list[Price]:
        prices = await self._client.get_index_prices(list(tickers))
        timestamp = int(self._clock())
        records = [
            Price(ticker=ticker.value, price=price, timestamp=timestamp)
            for ticker, price in prices.items()
        ]
        await self._repository.add_many(records)
        return records
