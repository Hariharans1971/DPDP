import asyncio
import os
from pathlib import Path

from app.core.config import settings
from app.core.crypto import decrypt_bytes, encrypt_bytes
from app.core.errors import StorageError
from app.storage.base import StorageService


class LocalStorageService(StorageService):
    """Local filesystem implementation of the storage abstraction with encryption & secure delete."""

    def __init__(self, base_path: str | None = None) -> None:
        self.base_path = Path(base_path or settings.LOCAL_STORAGE_PATH)
        self.base_path.mkdir(parents=True, exist_ok=True)

    def _resolve_path(self, file_path: str) -> Path:
        cleaned = file_path.lstrip("/\\")
        if not cleaned or "\x00" in cleaned:
            raise StorageError("Invalid storage file path.")
        root = self.base_path.resolve()
        resolved = (root / cleaned).resolve()
        # Strict directory traversal check (prevents sibling-prefix bypasses)
        if not resolved.is_relative_to(root) or resolved == root:
            raise StorageError("Access denied: path traverses outside storage root.")
        return resolved

    def _write_bytes(self, target: Path, data: bytes) -> None:
        target.parent.mkdir(parents=True, exist_ok=True)
        encrypted = encrypt_bytes(data)
        with open(target, "wb") as f:
            f.write(encrypted)

    def _read_bytes(self, target: Path) -> bytes:
        if not target.is_file():
            raise StorageError("Requested storage artifact was not found.")
        with open(target, "rb") as f:
            raw = f.read()
        return decrypt_bytes(raw)

    def _secure_remove(self, target: Path) -> bool:
        if not target.is_file():
            return False
        size = target.stat().st_size
        if size > 0:
            with open(target, "r+b") as f:
                f.seek(0)
                f.write(b"\x00" * size)
                f.flush()
                os.fsync(f.fileno())
        os.remove(target)
        return True

    async def save_file(
        self,
        file_path: str,
        data: bytes,
        content_type: str | None = None,
    ) -> str:
        try:
            target = self._resolve_path(file_path)
            await asyncio.to_thread(self._write_bytes, target, data)
            return str(target)
        except StorageError:
            raise
        except Exception as exc:
            raise StorageError("Failed to persist storage artifact.") from exc

    async def get_file(self, file_path: str) -> bytes:
        try:
            target = self._resolve_path(file_path)
            return await asyncio.to_thread(self._read_bytes, target)
        except StorageError:
            raise
        except Exception as exc:
            raise StorageError("Failed to read storage artifact.") from exc

    async def delete_file(self, file_path: str) -> bool:
        try:
            target = self._resolve_path(file_path)
            return await asyncio.to_thread(self._secure_remove, target)
        except StorageError:
            raise
        except Exception as exc:
            raise StorageError("Failed to securely delete storage artifact.") from exc

    async def file_exists(self, file_path: str) -> bool:
        try:
            target = self._resolve_path(file_path)
            return target.is_file()
        except Exception:
            return False

    async def get_url(self, file_path: str, expires_in: int = 3600) -> str:
        self._resolve_path(file_path)
        return f"/api/v1/storage/files/{file_path.lstrip('/')}"

