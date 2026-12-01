import time

from fastapi import APIRouter

from app.core.celery_app import check_redis_health
from app.core.config import settings
from app.core.database import check_database_health
from app.schemas.health import ComponentHealth, HealthCheckResponse
from app.storage.factory import get_storage_service

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    response_model=HealthCheckResponse,
    summary="Health Check",
    description="Check the operational status of the service, database, Redis, and storage.",
)
async def get_health() -> HealthCheckResponse:
    components = {}
    is_fully_healthy = True

    # 1. Database Check
    db_start = time.perf_counter()
    db_ok = await check_database_health()
    db_latency = (time.perf_counter() - db_start) * 1000
    components["database"] = ComponentHealth(
        status="healthy" if db_ok else "unhealthy",
        latency_ms=round(db_latency, 2),
        details="PostgreSQL 16 connection operational" if db_ok else "Cannot connect to PostgreSQL",
    )
    if not db_ok:
        is_fully_healthy = False

    # 2. Redis Check
    redis_start = time.perf_counter()
    redis_ok = await check_redis_health()
    redis_latency = (time.perf_counter() - redis_start) * 1000
    components["redis"] = ComponentHealth(
        status="healthy" if redis_ok else "unhealthy",
        latency_ms=round(redis_latency, 2),
        details="Redis broker connection operational" if redis_ok else "Cannot connect to Redis",
    )
    if not redis_ok:
        is_fully_healthy = False

    # 3. Storage Check
    storage_start = time.perf_counter()
    try:
        get_storage_service()
        storage_status = "healthy"
        storage_details = f"Storage backend '{settings.STORAGE_BACKEND}' ready"
    except Exception as exc:
        storage_status = "unhealthy"
        storage_details = str(exc)
        is_fully_healthy = False
    storage_latency = (time.perf_counter() - storage_start) * 1000

    components["storage"] = ComponentHealth(
        status=storage_status,
        latency_ms=round(storage_latency, 2),
        details=storage_details,
    )

    overall_status = "ok" if is_fully_healthy else "degraded"

    return HealthCheckResponse(
        status=overall_status,
        service="dpdp-ready-scanner",
        version="0.1.0",
        environment=settings.ENVIRONMENT,
        components=components,
    )
