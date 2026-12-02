from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.tickers import Ticker
from app.db.models import Price


class PriceRepository:
    """Data access layer for the `prices` table."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add_many(self, prices: Sequence[Price]) -> None:
        self._session.add_all(prices)
        await self._session.commit()

    async def get_all(self, ticker: Ticker) -> Sequence[Price]:
        query = select(Price).where(Price.ticker == ticker.value).order_by(Price.timestamp)
        return (await self._session.scalars(query)).all()

    async def get_latest(self, ticker: Ticker) -> Price | None:
        query = (
            select(Price)
            .where(Price.ticker == ticker.value)
            .order_by(Price.timestamp.desc(), Price.id.desc())
            .limit(1)
        )
        return await self._session.scalar(query)

    async def get_in_range(
        self,
        ticker: Ticker,
        timestamp_from: int | None,
        timestamp_to: int | None,
    ) -> Sequence[Price]:
        query = select(Price).where(Price.ticker == ticker.value)
        if timestamp_from is not None:
            query = query.where(Price.timestamp >= timestamp_from)
        if timestamp_to is not None:
            query = query.where(Price.timestamp <= timestamp_to)
        return (await self._session.scalars(query.order_by(Price.timestamp))).all()
