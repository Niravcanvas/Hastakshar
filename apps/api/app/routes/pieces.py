from __future__ import annotations

import hashlib
import re
from datetime import UTC, datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Body, Query, status
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.db.repos import pieces
from app.deps import (
    DEFAULT_MAX_PHOTO_BYTES,
    ArtisanDep,
    ConnDep,
    PieceOut,
    SettingsDep,
    StorageDep,
    api_error,
    decode_cursor,
    encode_cursor,
    make_photo_key,
    serialize_piece,
    setting_int,
)

router = APIRouter(prefix="/api/v1/pieces", tags=["pieces"])

_ALLOWED_CONTENT_TYPES: dict[str, str] = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
}
_ALLOWED_EXTS = frozenset({"jpg", "jpeg", "png", "webp"})
_SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")
_NON_NULLABLE_PATCH_FIELDS = frozenset({"attributes", "craft_terms", "cost_inputs"})
_PRESIGN_EXPIRES_SECONDS = 300


class PieceListResponse(BaseModel):
    """Paginated list of pieces."""

    items: list[PieceOut]
    next_cursor: str | None


class CreatePieceRequest(BaseModel):
    """Request body for POST /pieces."""

    model_config = ConfigDict(extra="forbid")

    title: str | None = None


class PatchPieceRequest(BaseModel):
    """Allowlisted mutable fields for PATCH /pieces/{id}."""

    model_config = ConfigDict(extra="forbid")

    title: str | None = None
    attributes: dict[str, Any] | None = None
    story_native: str | None = None
    story_en: str | None = None
    craft_terms: list[str] | None = None
    cost_inputs: dict[str, Any] | None = None


class PhotoUploadUrlRequest(BaseModel):
    """Request body for POST /pieces/{id}/photos/upload-url."""

    model_config = ConfigDict(extra="forbid")

    content_type: str
    sha256: str
    bytes: int

    @field_validator("sha256")
    @classmethod
    def validate_sha256(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if not _SHA256_RE.fullmatch(cleaned):
            raise ValueError("sha256 must be 64 hexadecimal characters")
        return cleaned


class PhotoUploadUrlResponse(BaseModel):
    """Presigned upload details returned by upload-url."""

    upload_url: str
    photo_key: str
    expires_in: int


class RegisterPhotoRequest(BaseModel):
    """Request body for POST /pieces/{id}/photos."""

    model_config = ConfigDict(extra="forbid")

    photo_key: str = Field(min_length=1)
    sha256: str

    @field_validator("sha256")
    @classmethod
    def validate_sha256(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if not _SHA256_RE.fullmatch(cleaned):
            raise ValueError("sha256 must be 64 hexadecimal characters")
        return cleaned


class PhotoSignedUrlResponse(BaseModel):
    """Short-lived signed GET URL response."""

    url: str
    expires_in: int


def _normalize_dt(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value if value.tzinfo is not None else value.replace(tzinfo=UTC)
    parsed = datetime.fromisoformat(str(value))
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=UTC)


@router.get("", response_model=PieceListResponse)
def list_pieces(
    artisan: ArtisanDep,
    conn: ConnDep,
    stage: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    cursor: Annotated[str | None, Query()] = None,
) -> PieceListResponse:
    """List the authenticated artisan's pieces newest first."""
    stage_filter = stage.strip() if stage and stage.strip() else None
    try:
        rows = pieces.list_for_artisan(conn, artisan.id, stage=stage_filter)
    except ValueError as exc:
        raise api_error(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "validation_error",
            str(exc),
        ) from exc

    rows_sorted = sorted(
        rows,
        key=lambda row: (_normalize_dt(row["created_at"]), str(row["id"])),
        reverse=True,
    )
    if cursor is not None and cursor.strip():
        cursor_ts, cursor_id = decode_cursor(cursor.strip())
        rows_sorted = [
            row
            for row in rows_sorted
            if (_normalize_dt(row["created_at"]), str(row["id"])) < (cursor_ts, str(cursor_id))
        ]

    page_rows = rows_sorted[:limit]
    has_more = len(rows_sorted) > limit
    next_cursor = (
        encode_cursor(page_rows[-1]["created_at"], page_rows[-1]["id"])
        if has_more and page_rows
        else None
    )
    return PieceListResponse(
        items=[serialize_piece(row) for row in page_rows],
        next_cursor=next_cursor,
    )


@router.post("", status_code=status.HTTP_201_CREATED, response_model=PieceOut)
def create_piece(
    artisan: ArtisanDep,
    conn: ConnDep,
    body: Annotated[CreatePieceRequest | None, Body()] = None,
) -> PieceOut:
    """Create a new DRAFT piece for the authenticated artisan."""
    title = body.title if body is not None else None
    row = pieces.create(conn, artisan.id, title=title)
    return serialize_piece(row)


@router.get("/{piece_id}", response_model=PieceOut)
def get_piece(
    piece_id: UUID,
    artisan: ArtisanDep,
    conn: ConnDep,
) -> PieceOut:
    """Fetch a single piece owned by the authenticated artisan."""
    row = pieces.get(conn, artisan.id, piece_id)
    if row is None:
        raise api_error(status.HTTP_404_NOT_FOUND, "not_found", "Piece not found")
    return serialize_piece(row)


@router.patch("/{piece_id}", response_model=PieceOut)
def patch_piece(
    piece_id: UUID,
    body: PatchPieceRequest,
    artisan: ArtisanDep,
    conn: ConnDep,
) -> PieceOut:
    """Update allowlisted fields on a piece owned by the authenticated artisan."""
    updates = body.model_dump(exclude_unset=True)
    for field in _NON_NULLABLE_PATCH_FIELDS:
        if field in updates and updates[field] is None:
            raise api_error(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                "validation_error",
                f"{field} cannot be null",
            )

    try:
        updated = pieces.update_fields(conn, artisan.id, piece_id, **updates)
    except ValueError as exc:
        raise api_error(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "validation_error",
            str(exc),
        ) from exc

    if updated is None:
        raise api_error(status.HTTP_404_NOT_FOUND, "not_found", "Piece not found")
    return serialize_piece(updated)


@router.post("/{piece_id}/photos/upload-url", response_model=PhotoUploadUrlResponse)
def create_photo_upload_url(
    piece_id: UUID,
    body: PhotoUploadUrlRequest,
    artisan: ArtisanDep,
    conn: ConnDep,
    storage: StorageDep,
    settings: SettingsDep,
) -> PhotoUploadUrlResponse:
    """Validate upload metadata and return a presigned PUT URL for a piece photo."""
    piece = pieces.get(conn, artisan.id, piece_id)
    if piece is None:
        raise api_error(status.HTTP_404_NOT_FOUND, "not_found", "Piece not found")

    ext = _ALLOWED_CONTENT_TYPES.get(body.content_type)
    if ext is None:
        raise api_error(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "validation_error",
            "content_type must be image/jpeg, image/png, or image/webp",
        )

    max_photo_bytes = setting_int(
        settings,
        "max_photo_bytes",
        "MAX_PHOTO_BYTES",
        DEFAULT_MAX_PHOTO_BYTES,
    )
    if body.bytes <= 0 or body.bytes > max_photo_bytes:
        raise api_error(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "validation_error",
            f"bytes must be between 1 and {max_photo_bytes}",
        )

    photo_key = make_photo_key(artisan.id, piece_id, ext)
    presigned = storage.presign_put(
        photo_key,
        content_type=body.content_type,
        max_bytes=body.bytes,
        expires=_PRESIGN_EXPIRES_SECONDS,
    )
    upload_url = (
        presigned
        if isinstance(presigned, str)
        else getattr(presigned, "url", None) or getattr(presigned, "upload_url", None)
    )
    if not upload_url:
        raise api_error(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "upstream_unavailable",
            "Storage did not return an upload URL",
        )
    expires_in = (
        _PRESIGN_EXPIRES_SECONDS
        if isinstance(presigned, str)
        else int(
            getattr(presigned, "expires_in", None)
            or getattr(presigned, "expires", None)
            or _PRESIGN_EXPIRES_SECONDS
        )
    )
    return PhotoUploadUrlResponse(
        upload_url=str(upload_url),
        photo_key=photo_key,
        expires_in=expires_in,
    )


def _validate_piece_photo_key(artisan_id: UUID, piece_id: UUID, photo_key: str) -> None:
    expected_prefix = f"artisans/{artisan_id}/pieces/{piece_id}/"
    if ".." in photo_key or "//" in photo_key:
        raise api_error(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "validation_error",
            "Invalid photo_key format",
        )
    if not photo_key.startswith(expected_prefix):
        if photo_key.startswith("artisans/"):
            raise api_error(
                status.HTTP_403_FORBIDDEN,
                "forbidden",
                "photo_key does not belong to this artisan piece",
            )
        raise api_error(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "validation_error",
            "photo_key must use the piece's scoped storage prefix",
        )
    ext = photo_key.rsplit(".", 1)[-1].lower() if "." in photo_key else ""
    if ext not in _ALLOWED_EXTS:
        raise api_error(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "validation_error",
            "photo_key must have a supported image extension",
        )


@router.post("/{piece_id}/photos", response_model=PieceOut)
async def register_photo(
    piece_id: UUID,
    body: RegisterPhotoRequest,
    artisan: ArtisanDep,
    conn: ConnDep,
    storage: StorageDep,
    settings: SettingsDep,
) -> PieceOut:
    """Verify uploaded object exists and matches sha256, then record photo on the piece."""
    piece = pieces.get(conn, artisan.id, piece_id)
    if piece is None:
        raise api_error(status.HTTP_404_NOT_FOUND, "not_found", "Piece not found")

    _validate_piece_photo_key(artisan.id, piece_id, body.photo_key)

    max_photo_bytes = setting_int(
        settings,
        "max_photo_bytes",
        "MAX_PHOTO_BYTES",
        DEFAULT_MAX_PHOTO_BYTES,
    )
    info = await storage.head(body.photo_key)
    if info is None:
        raise api_error(
            status.HTTP_404_NOT_FOUND,
            "not_found",
            "Uploaded photo not found in storage",
        )

    size = getattr(info, "size", None)
    if not isinstance(size, int) or size <= 0 or size > max_photo_bytes:
        raise api_error(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "validation_error",
            f"Uploaded photo size must be between 1 and {max_photo_bytes} bytes",
        )

    content_type = getattr(info, "content_type", None)
    if content_type is not None and content_type not in _ALLOWED_CONTENT_TYPES:
        raise api_error(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "validation_error",
            "Uploaded photo has unsupported content_type",
        )

    data = await storage.get_bytes(body.photo_key)
    if len(data) <= 0 or len(data) > max_photo_bytes:
        raise api_error(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "validation_error",
            "Uploaded photo size out of bounds",
        )
    actual_sha256 = hashlib.sha256(data).hexdigest()
    if actual_sha256 != body.sha256:
        raise api_error(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "validation_error",
            "Uploaded photo sha256 does not match declared sha256",
        )

    existing_photos = [dict(item) for item in (piece.get("photos") or [])]
    for item in existing_photos:
        if item.get("key") == body.photo_key:
            if item.get("sha256") == body.sha256:
                return serialize_piece(piece)
            raise api_error(
                status.HTTP_409_CONFLICT,
                "conflict",
                "photo_key is already registered with a different sha256",
            )

    existing_photos.append(
        {
            "key": body.photo_key,
            "sha256": body.sha256,
            "bytes": len(data),
        }
    )
    updated = pieces.update_fields(conn, artisan.id, piece_id, photos=existing_photos)
    if updated is None:
        raise api_error(status.HTTP_404_NOT_FOUND, "not_found", "Piece not found")
    return serialize_piece(updated)


@router.get("/{piece_id}/photos/{photo_key:path}/url", response_model=PhotoSignedUrlResponse)
def get_photo_signed_url(
    piece_id: UUID,
    photo_key: str,
    artisan: ArtisanDep,
    conn: ConnDep,
    storage: StorageDep,
) -> PhotoSignedUrlResponse:
    """Return a short-lived signed GET URL for a registered piece photo."""
    piece = pieces.get(conn, artisan.id, piece_id)
    if piece is None:
        raise api_error(status.HTTP_404_NOT_FOUND, "not_found", "Piece not found")

    expected_prefix = f"artisans/{artisan.id}/pieces/{piece_id}/"
    registered_keys = {
        str(item.get("key"))
        for item in (piece.get("photos") or [])
        if isinstance(item, dict) and "key" in item
    }
    if not photo_key.startswith(expected_prefix) or photo_key not in registered_keys:
        raise api_error(status.HTTP_404_NOT_FOUND, "not_found", "Photo not found for piece")

    signed_url = storage.presign_get(photo_key, expires=_PRESIGN_EXPIRES_SECONDS)
    return PhotoSignedUrlResponse(url=str(signed_url), expires_in=_PRESIGN_EXPIRES_SECONDS)
