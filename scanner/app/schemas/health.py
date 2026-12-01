from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, Field


class ComponentHealth(BaseModel):
    status: Literal["healthy", "unhealthy", "disabled"]
    latency_ms: float = 0.0
    details: str = "Operational"


class HealthCheckResponse(BaseModel):
    status: Literal["ok", "degraded", "error"]
    service: str = "dpdp-ready-scanner"
    version: str = "0.1.0"
    environment: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    components: dict[str, ComponentHealth]
