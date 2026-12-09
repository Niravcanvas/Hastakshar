from __future__ import annotations

from app.services.errors import StorageError
from app.services.storage.base import ObjectInfo, PresignedPut, Storage, key_for
from app.services.storage.s3 import S3Storage

__all__ = [
    "Storage",
    "S3Storage",
    "PresignedPut",
    "ObjectInfo",
    "key_for",
    "StorageError",
]
