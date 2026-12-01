from typing import Any

from fastapi import Request, status
from fastapi.responses import JSONResponse


def _sanitize_error_text(value: str) -> str:
    from app.services.privacy_masking import sanitize_for_llm

    return sanitize_for_llm(value)


class AppError(Exception):
    """Base application exception."""

    def __init__(
        self,
        message: str,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = _sanitize_error_text(message)
        self.status_code = status_code
        self.details = details or {}


class NotFoundError(AppError):
    def __init__(self, resource: str, identifier: Any) -> None:
        super().__init__(
            message=f"{resource} with identifier '{identifier}' not found.",
            status_code=status.HTTP_404_NOT_FOUND,
            details={"resource": resource, "identifier": str(identifier)},
        )


class StorageError(AppError):
    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(
            message="Storage operation could not be completed.",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            details=details or {},
        )
        self.internal_message = _sanitize_error_text(message)


async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    """Exception handler for custom AppError."""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "success": False,
            "error": {
                "message": exc.message,
                "type": exc.__class__.__name__,
                "details": exc.details,
            },
        },
    )


async def general_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Fallback handler for unhandled exceptions with telemetry capture."""
    from app.core.telemetry import capture_exception

    capture_exception(
        exc,
        extra={
            "method": request.method,
            "path": request.url.path,
        },
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "success": False,
            "error": {
                "message": "An unexpected internal server error occurred.",
                "type": "InternalServerError",
            },
        },
    )
