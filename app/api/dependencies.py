from collections.abc import AsyncIterator

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import Database
from app.repositories.price import PriceRepository
from app.services.price_query import PriceQueryService


def get_database(request: Request) -> Database:
    return request.app.state.database


async def get_session(database: Database = Depends(get_database)) -> AsyncIterator[AsyncSession]:
    async with database.session() as session:
        yield session


def get_price_query_service(session: AsyncSession = Depends(get_session)) -> PriceQueryService:
    return PriceQueryService(PriceRepository(session))
