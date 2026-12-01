from typing import Any

import httpx


class ScannerApiClient:
    """Backend Python API client for the Scanner service.

    Used by backend workers, microservices, or CLI scripts to interact with
    the Scanner API without frontend coupling.
    """

    def __init__(
        self,
        base_url: str = "http://localhost:8000/api/v1",
        timeout: float = 10.0,
        api_key: str | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.headers: dict[str, str] = {
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        if api_key:
            self.headers["Authorization"] = f"Bearer {api_key}"
            self.headers["X-Scanner-Api-Key"] = api_key

    async def _request(
        self,
        method: str,
        path: str,
        params: dict[str, Any] | None = None,
        json_data: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        url = f"{self.base_url}/{path.lstrip('/')}"
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.request(
                method=method,
                url=url,
                params=params,
                json=json_data,
                headers=self.headers,
            )
            response.raise_for_status()
            return response.json()

    async def get_health(self) -> dict[str, Any]:
        """Check scanner health status."""
        return await self._request("GET", "/health")

    async def root_info(self) -> dict[str, Any]:
        """Fetch root API metadata."""
        url = self.base_url.rsplit("/api/v1", 1)[0] or "http://localhost:8000"
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.get(url, headers=self.headers)
            response.raise_for_status()
            return response.json()
