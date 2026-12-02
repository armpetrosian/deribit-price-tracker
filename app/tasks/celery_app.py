from celery import Celery

from app.core.config import Settings, get_settings

COLLECT_PRICES_TASK = "prices.collect"


def create_celery_app(settings: Settings) -> Celery:
    app = Celery("deribit_price_tracker", broker=settings.redis_url)
    app.conf.update(
        task_serializer="json",
        accept_content=["json"],
        timezone="UTC",
        enable_utc=True,
        include=["app.tasks.prices"],
        beat_schedule={
            "collect-index-prices": {
                "task": COLLECT_PRICES_TASK,
                "schedule": settings.fetch_interval_seconds,
                # A price older than one interval is useless: drop it instead of queueing up.
                "options": {"expires": settings.fetch_interval_seconds},
            },
        },
    )
    return app


# Entry point object required by the Celery CLI (`celery -A app.tasks.celery_app worker`).
celery_app = create_celery_app(get_settings())
