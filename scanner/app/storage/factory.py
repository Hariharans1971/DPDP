from functools import lru_cache

from app.core.config import settings
from app.storage.base import StorageService
from app.storage.local import LocalStorageService
from app.storage.s3 import S3StorageService


@lru_cache
def get_storage_service() -> StorageService:
    """Factory providing singleton storage service according to configuration."""
    if settings.STORAGE_BACKEND == "s3":
        return S3StorageService()
    return LocalStorageService(base_path=settings.LOCAL_STORAGE_PATH)
