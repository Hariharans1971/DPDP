import os
from collections.abc import AsyncGenerator
from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

# Set test environment before importing app
os.environ["ENVIRONMENT"] = "test"
os.environ["DEBUG"] = "false"
os.environ.setdefault("SCANNER_API_KEY", "test-scanner-api-key-32-chars-minimum")
os.environ.setdefault("DATA_ENCRYPTION_KEY", "test-data-encryption-key-32-chars")

from app.core.config import get_settings
from app.main import app

TEST_SCANNER_API_KEY = get_settings().effective_scanner_api_key


@pytest.fixture(autouse=True)
def mock_external_services():
    """Mock database and redis connectivity during unit tests."""
    with (
        patch("app.api.v1.health.check_database_health", new_callable=AsyncMock) as mock_db,
        patch("app.api.v1.health.check_redis_health", new_callable=AsyncMock) as mock_redis,
    ):
        mock_db.return_value = True
        mock_redis.return_value = True
        yield


@pytest.fixture
async def async_client() -> AsyncGenerator[AsyncClient, None]:
    """Test client for FastAPI app with internal service API key."""
    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
        headers={"X-Scanner-Api-Key": TEST_SCANNER_API_KEY},
    ) as client:
        yield client
