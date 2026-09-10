"""Storage backend initialization and factory."""
from apps.backend.services.storage.base import ObjectStorage
from apps.backend.services.storage.local_backend import LocalStorage
from apps.backend.services.storage.minio_backend import MinIOStorage
from apps.backend.core.config import settings

_storage_instance: ObjectStorage = None


def get_storage() -> ObjectStorage:
    """Obtain the configured evidence storage backend instance."""
    global _storage_instance
    if _storage_instance is None:
        if settings.STORAGE_BACKEND.lower() == "minio":
            _storage_instance = MinIOStorage()
        else:
            _storage_instance = LocalStorage()
    return _storage_instance


__all__ = ["ObjectStorage", "LocalStorage", "MinIOStorage", "get_storage"]
