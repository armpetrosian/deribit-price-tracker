import asyncio
import logging

import aiohttp

from app.clients.deribit import DeribitClient, DeribitClientError
from app.core.config import Settings, get_settings
from app.core.tickers import Ticker
from app.db.database import Database
from app.repositories.price import PriceRepository
from app.services.price_collector import PriceCollectorService
from app.tasks.celery_app import COLLECT_PRICES_TASK, celery_app

logger = logging.getLogger(__name__)


async def collect_prices(settings: Settings) -> None:
    """Build all dependencies for one run, collect prices and release resources."""
    # NullPool: every task run has its own event loop, pooled connections can't be reused across loops.
    database = Database(settings.database_url, use_pool=False)
    timeout = aiohttp.ClientTimeout(total=settings.deribit_request_timeout_seconds)
    try:
        async with aiohttp.ClientSession(timeout=timeout) as http_session, database.session() as db_session:
            collector = PriceCollectorService(
                client=DeribitClient(http_session, settings.deribit_base_url),
                repository=PriceRepository(db_session),
            )
            records = await collector.collect(list(Ticker))
            for record in records:
                logger.info("Saved %s = %s at %s", record.ticker, record.price, record.timestamp)
    finally:
        await database.dispose()


@celery_app.task(
    name=COLLECT_PRICES_TASK,
    autoretry_for=(DeribitClientError,),
    retry_backoff=5,
    max_retries=3,
)
def collect_prices_task() -> None:
    asyncio.run(collect_prices(get_settings()))
