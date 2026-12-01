from abc import ABC, abstractmethod


class StorageService(ABC):
    """Abstract interface for file storage services."""

    @abstractmethod
    async def save_file(
        self,
        file_path: str,
        data: bytes,
        content_type: str | None = None,
    ) -> str:
        """Save raw bytes to storage and return its identifier or URL."""
        pass

    @abstractmethod
    async def get_file(self, file_path: str) -> bytes:
        """Read and return raw file bytes from storage."""
        pass

    @abstractmethod
    async def delete_file(self, file_path: str) -> bool:
        """Delete a file from storage."""
        pass

    @abstractmethod
    async def file_exists(self, file_path: str) -> bool:
        """Check if a file exists in storage."""
        pass

    @abstractmethod
    async def get_url(self, file_path: str, expires_in: int = 3600) -> str:
        """Generate a public or pre-signed URL to access the file."""
        pass
