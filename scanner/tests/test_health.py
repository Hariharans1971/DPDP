import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_root_endpoint(async_client: AsyncClient):
    """Test root endpoint returns service info."""
    response = await async_client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "DPDP Ready Scanner"
    assert data["status"] == "online"
    assert "version" in data


@pytest.mark.asyncio
async def test_health_endpoint(async_client: AsyncClient):
    """Test /health endpoint returns health report."""
    response = await async_client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert "status" in data
    assert "components" in data
    assert "database" in data["components"]
    assert "redis" in data["components"]
    assert "storage" in data["components"]


@pytest.mark.asyncio
async def test_api_v1_health_endpoint(async_client: AsyncClient):
    """Test /api/v1/health endpoint returns health report."""
    response = await async_client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["service"] == "dpdp-ready-scanner"
    assert data["status"] in ["ok", "degraded", "error"]
