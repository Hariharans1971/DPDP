from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ConfigDict

T = TypeVar("T")


class APIResponse(BaseModel, Generic[T]):
    """Standard generic API response wrapper."""

    model_config = ConfigDict(from_attributes=True)

    success: bool = True
    message: str | None = None
    data: T | None = None


class ErrorDetail(BaseModel):
    message: str
    type: str
    details: dict[str, Any] | None = None


class ErrorResponse(BaseModel):
    success: bool = False
    error: ErrorDetail
