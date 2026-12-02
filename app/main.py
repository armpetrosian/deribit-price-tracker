from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.routes.prices import router as prices_router
from app.core.config import Settings, get_settings
from app.db.database import Database


def create_app(settings: Settings | None = None) -> FastAPI:
    """Application factory: run with `uvicorn app.main:create_app --factory`."""
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.database = Database(settings.database_url)
        yield
        await app.state.database.dispose()

    app = FastAPI(
        title="Deribit Price Tracker",
        description="Stores BTC/ETH index prices from Deribit and exposes them via HTTP API.",
        version="1.0.0",
        lifespan=lifespan,
    )
    app.include_router(prices_router)
    return app
