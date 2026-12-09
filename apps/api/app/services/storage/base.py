from __future__ import annotations

import re
from typing import Literal, Protocol
from uuid import UUID, uuid4

from pydantic import BaseModel

from app.services.errors import StorageError

_SEGMENT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$")
_EXT_RE = re.compile(r"^[a-z0-9]{1,16}$")

StorageKeyKind = Literal["piece", "photo", "piece_photo", "audio"]


class PresignedPut(BaseModel):
    """Presigned PUT upload target binding Content-Type via signed headers.

    Note: S3 presigned PUT URLs do not natively enforce max_bytes during upload;
    callers enforce max_bytes by inspecting object size via head() after upload.
    """

    url: str
    method: Literal["PUT"] = "PUT"
    headers: dict[str, str]
    key: str
    max_bytes: int
    expires_in: int


class ObjectInfo(BaseModel):
    """Metadata returned from an S3 HEAD object check."""

    size: int
    content_type: str | None = None
    etag: str | None = None


class Storage(Protocol):
    """Artisan-scoped object storage protocol."""

    def presign_put(
        self,
        artisan_id: UUID | str,
        key: str,
        *,
        content_type: str,
        max_bytes: int,
        expires: int = 300,
    ) -> PresignedPut: ...

    def presign_get(
        self,
        artisan_id: UUID | str,
        key: str,
        *,
        expires: int = 300,
    ) -> str: ...

    async def head(
        self,
        artisan_id: UUID | str,
        key: str,
    ) -> ObjectInfo | None: ...

    async def put_bytes(
        self,
        artisan_id: UUID | str,
        key: str,
        data: bytes,
        *,
        content_type: str,
    ) -> None: ...

    async def get_bytes(
        self,
        artisan_id: UUID | str,
        key: str,
    ) -> bytes: ...


def _validate_segment(value: UUID | str, field_name: str) -> str:
    segment = str(value).strip()
    if not _SEGMENT_RE.match(segment):
        raise StorageError(f"Invalid {field_name} for storage key")
    return segment


def _validate_ext(ext: str) -> str:
    cleaned = ext.strip().lstrip(".").lower()
    if not _EXT_RE.match(cleaned):
        raise StorageError(f"Invalid file extension for storage key: {ext!r}")
    return cleaned


def key_for(
    artisan_id: UUID | str,
    *,
    kind: StorageKeyKind,
    ext: str,
    piece_id: UUID | str | None = None,
    turn_id: UUID | str | None = None,
    object_id: UUID | str | None = None,
) -> str:
    """Build a namespaced storage key scoped under artisans/{artisan_id}/."""
    artisan_seg = _validate_segment(artisan_id, "artisan_id")
    clean_ext = _validate_ext(ext)

    if kind in {"piece", "photo", "piece_photo"}:
        if piece_id is None:
            raise StorageError("piece_id is required for piece/photo storage keys")
        piece_seg = _validate_segment(piece_id, "piece_id")
        obj_seg = _validate_segment(object_id if object_id is not None else uuid4(), "object_id")
        return f"artisans/{artisan_seg}/pieces/{piece_seg}/{obj_seg}.{clean_ext}"

    if kind == "audio":
        if turn_id is None:
            raise StorageError("turn_id is required for audio storage keys")
        turn_seg = _validate_segment(turn_id, "turn_id")
        return f"artisans/{artisan_seg}/audio/{turn_seg}.{clean_ext}"

    raise StorageError(f"Unsupported storage key kind: {kind!r}")


def validate_artisan_key(artisan_id: UUID | str, key: str) -> str:
    """Verify that key is normalized and strictly under artisans/{artisan_id}/."""
    artisan_seg = _validate_segment(artisan_id, "artisan_id")
    if not isinstance(key, str) or not key:
        raise StorageError("Storage key must be a non-empty string")
    if "\\" in key or "\x00" in key:
        raise StorageError("Storage key contains illegal characters")

    parts = key.split("/")
    if any(part in {"", ".", ".."} for part in parts):
        raise StorageError("Storage key contains invalid path segments")

    prefix = f"artisans/{artisan_seg}/"
    if not key.startswith(prefix) or len(key) <= len(prefix):
        raise StorageError(f"Storage key must stay within prefix {prefix}")
    return key
