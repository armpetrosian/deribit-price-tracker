from collections.abc import Sequence
from datetime import datetime, timezone

from app.core.tickers import Ticker
from app.db.models import Price
from app.repositories.price import PriceRepository


class PriceNotFoundError(Exception):
    def __init__(self, ticker: Ticker) -> None:
        super().__init__(f"No prices stored for ticker '{ticker.value}'")
        self.ticker = ticker


class InvalidDateRangeError(ValueError):
    pass


class PriceQueryService:
    """Read-side business logic for stored prices."""

    def __init__(self, repository: PriceRepository) -> None:
        self._repository = repository

    async def get_all(self, ticker: Ticker) -> Sequence[Price]:
        return await self._repository.get_all(ticker)

    async def get_latest(self, ticker: Ticker) -> Price:
        price = await self._repository.get_latest(ticker)
        if price is None:
            raise PriceNotFoundError(ticker)
        return price

    async def get_by_date(
        self,
        ticker: Ticker,
        date_from: datetime | None,
        date_to: datetime | None,
    ) -> Sequence[Price]:
        timestamp_from = self._to_unix(date_from)
        timestamp_to = self._to_unix(date_to)
        if timestamp_from is not None and timestamp_to is not None and timestamp_from > timestamp_to:
            raise InvalidDateRangeError("date_from must be less than or equal to date_to")
        return await self._repository.get_in_range(ticker, timestamp_from, timestamp_to)

    @staticmethod
    def _to_unix(value: datetime | None) -> int | None:
        """Convert a datetime to UNIX seconds; naive datetimes are treated as UTC."""
        if value is None:
            return None
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return int(value.timestamp())
