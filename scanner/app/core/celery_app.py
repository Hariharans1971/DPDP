import logging

import redis.asyncio as aioredis
from celery import Celery

from app.core.config import settings
from app.core.logging_filters import configure_logging
from app.core.telemetry import init_error_tracking

configure_logging()
init_error_tracking(with_celery=True)
logger = logging.getLogger(__name__)

# Initialize Celery app
celery_app = Celery(
    "dpdp_scanner",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=["app.workers.tasks"],
)

# Celery Configurations
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=3600,  # 1 hour max for data scans
    worker_prefetch_multiplier=1,
)


async def check_redis_health() -> bool:
    """Check connectivity to Redis cache/broker."""
    try:
        client = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
        ping_result = await client.ping()
        await client.aclose()
        return bool(ping_result)
    except Exception as exc:
        logger.warning("Redis health check failed: %s", exc)
        return False
