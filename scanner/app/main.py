import logging
import time
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.health import router as health_router
from app.api.v1.router import api_v1_router
from app.core.config import settings
from app.core.errors import AppError, app_error_handler, general_exception_handler
from app.core.logging_filters import configure_logging
from app.core.metrics import record_http_request, render_prometheus_metrics
from app.core.telemetry import init_error_tracking

# Configure structured logging (JSON in production) with PII & secret redaction
configure_logging()
logger = logging.getLogger("dpdp_scanner")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application startup and shutdown events."""
    init_error_tracking(with_celery=False)
    logger.info("Starting up %s in %s mode...", settings.APP_NAME, settings.ENVIRONMENT)
    logger.info("Storage backend initialized: %s", settings.STORAGE_BACKEND)
    yield
    logger.info("Shutting down %s...", settings.APP_NAME)


def create_application() -> FastAPI:
    """FastAPI application factory."""
    is_prod = settings.ENVIRONMENT == "production"
    app = FastAPI(
        title=settings.APP_NAME,
        description="DPDP Compliance Scanner Microservice for data discovery and audit readiness.",
        version="0.1.0",
        docs_url=None if is_prod else "/docs",
        redoc_url=None if is_prod else "/redoc",
        openapi_url=None if is_prod else "/openapi.json",
        lifespan=lifespan,
    )

    @app.middleware("http")
    async def security_and_size_middleware(request: Request, call_next):
        content_length = request.headers.get("content-length")
        if content_length is not None:
            try:
                size = int(content_length)
            except ValueError:
                return JSONResponse(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    content={
                        "success": False,
                        "error": {"message": "Invalid Content-Length header.", "type": "BadRequest"},
                    },
                )
            limit = (
                settings.MAX_REQUEST_BODY_BYTES
                if request.url.path.endswith("/run")
                else settings.MAX_JSON_BODY_BYTES
            )
            if size > limit:
                return JSONResponse(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    content={
                        "success": False,
                        "error": {
                            "message": "Request payload exceeds maximum allowed size.",
                            "type": "PayloadTooLarge",
                        },
                    },
                )

        start = time.perf_counter()
        response = await call_next(request)
        record_http_request(
            status_code=response.status_code,
            duration_sec=time.perf_counter() - start,
        )
        response.headers["X-API-Version"] = "1"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Cache-Control"] = "no-store"
        return response

    # Restricted CORS Middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.CORS_ORIGINS),
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=[
            "Authorization",
            "Content-Type",
            "Accept",
            "X-Company-Id",
            "X-User-Id",
            "X-User-Role",
            "X-Scanner-Api-Key",
            "X-Request-Id",
        ],
    )

    # Exception Handlers
    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(Exception, general_exception_handler)

    # Root endpoint
    @app.get("/", tags=["Root"])
    async def root():
        return {
            "name": settings.APP_NAME,
            "version": "0.1.0",
            "environment": settings.ENVIRONMENT,
            "status": "online",
            "docs": "/docs" if not is_prod else "disabled",
        }

    @app.get("/metrics", tags=["Observability"])
    async def prometheus_metrics() -> Response:
        return Response(
            content=render_prometheus_metrics(),
            media_type="text/plain; version=0.0.4; charset=utf-8",
        )

    # Register Health check at root `/health` as requested in requirements
    app.include_router(health_router, prefix="")

    # Register API v1 routes (/api/v1/health, etc.)
    app.include_router(api_v1_router, prefix=settings.SCANNER_API_PREFIX)

    return app


app = create_application()
