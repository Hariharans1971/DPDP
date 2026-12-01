import pytest

from app.storage.factory import get_storage_service
from app.storage.local import LocalStorageService


@pytest.mark.asyncio
async def test_local_storage_crud(tmp_path):
    """Test LocalStorageService save, retrieve, exists, and delete."""
    service = LocalStorageService(base_path=str(tmp_path))
    file_path = "test/sample.txt"
    payload = b"DPDP compliance test file content"

    # Save
    saved_path = await service.save_file(file_path, payload)
    assert saved_path is not None

    # Exists
    exists = await service.file_exists(file_path)
    assert exists is True

    # Get
    content = await service.get_file(file_path)
    assert content == payload

    # Delete
    deleted = await service.delete_file(file_path)
    assert deleted is True

    # Exists after deletion
    exists_after = await service.file_exists(file_path)
    assert exists_after is False


def test_storage_factory():
    """Verify storage factory returns an active StorageService."""
    service = get_storage_service()
    assert service is not None
