from __future__ import annotations

import base64
import hashlib
import inspect
import json
import os
from collections.abc import AsyncIterator, Iterator, Mapping
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Any
from uuid import UUID, uuid4

import psycopg
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from fastapi import Depends, Header, HTTPException, status
from pydantic import BaseModel, ConfigDict

from app.config import Settings
from app.config import get_settings as config_get_settings
from app.db import pool as db_pool
from app.db.repos import auth_sessions
from app.domain.canonical import to_utc_iso

if TYPE_CHECKING:
    from redis.asyncio import Redis

    from app.services.otp import OTPProvider
    from app.services.storage import Storage

DEFAULT_SESSION_TTL_SECONDS = 60 * 60 * 24 * 30
DEFAULT_OTP_TTL_SECONDS = 600
DEFAULT_MAX_PHOTO_BYTES = 8 * 1024 * 1024
DEFAULT_DEMO_OTP = "123456"


class CurrentArtisan(BaseModel):
    """Authenticated artisan resolved from a bearer session token."""

    model_config = ConfigDict(extra="ignore")

    id: UUID
    phone: str
    name_native: str | None = None
    name_en: str | None = None
    locale: str = "hi-IN"
    village: str | None = None
    cluster: str | None = None
    cluster_native: str | None = None
    craft: str | None = None
    looms: int = 1
    days_per_piece_default: int = 5
    wage_rate_inr_hr: Decimal = Decimal("75.00")
    is_fixture: bool = False


class ArtisanOut(BaseModel):
    """Public-to-self artisan representation per API.md."""

    id: str
    phone_masked: str
    name_native: str | None
    name_en: str | None
    locale: str
    village: str | None
    cluster: str | None
    cluster_native: str | None
    craft: str | None
    looms: int
    days_per_piece_default: int
    wage_rate_inr_hr: str
    onboarded: bool


class PhotoOut(BaseModel):
    """Registered piece photo metadata."""

    key: str
    sha256: str
    bytes: int | None = None


class MarketBandOut(BaseModel):
    """Market comparable price band summary with decimal-string money fields."""

    min: str
    median: str
    p90: str
    n: int


class PieceOut(BaseModel):
    """Artisan piece representation per API.md."""

    id: str
    stage: str
    title: str | None
    attributes: dict[str, Any]
    claims: list[dict[str, Any]]
    truth_lock_passed: bool
    photos: list[PhotoOut]
    story_native: str | None
    story_en: str | None
    craft_terms: list[str]
    cost_floor_inr: str | None
    market_band: MarketBandOut | None
    price_inr: str | None
    created_at: str
    updated_at: str


class PublicMakerOut(BaseModel):
    """Buyer-safe artisan summary (no phone number exposed)."""

    id: str
    name_native: str | None
    name_en: str | None
    locale: str
    village: str | None
    cluster: str | None
    cluster_native: str | None
    craft: str | None


def api_error(
    status_code: int,
    code: str,
    message: str,
    *,
    details: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> HTTPException:
    """Build an HTTPException whose detail renders in the API.md error envelope."""
    payload: dict[str, Any] = {"code": code, "message": message}
    if details is not None:
        payload["details"] = details
    return HTTPException(status_code=status_code, detail=payload, headers=headers)


def hash_token(token: str) -> str:
    """Return the SHA-256 hex digest of a bearer session token."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def hash_otp(phone: str, code: str) -> str:
    """Return the salted SHA-256 hex digest of an OTP code for a phone."""
    return hashlib.sha256(f"{phone}:{code}".encode()).hexdigest()


def decimal_str(value: Decimal | int | str | None) -> str | None:
    """Format a numeric value as a decimal rupee string without trailing fractional zeros."""
    if value is None:
        return None
    if isinstance(value, float):
        raise TypeError("float is not allowed for money; use Decimal or str")
    dec = value if isinstance(value, Decimal) else Decimal(str(value))
    if not dec.is_finite():
        raise ValueError(f"Decimal value must be finite, got {value!r}")
    if dec == 0:
        return "0"
    rendered = format(dec, "f")
    if "." in rendered:
        rendered = rendered.rstrip("0").rstrip(".")
    return rendered


def mask_phone(phone: str) -> str:
    """Mask all but prefix and last 4 digits of a phone number."""
    if len(phone) <= 4:
        return "*" * len(phone)
    if phone.startswith("+") and len(phone) > 7:
        return f"{phone[:3]}{'*' * (len(phone) - 7)}{phone[-4:]}"
    return f"{'*' * (len(phone) - 4)}{phone[-4:]}"


def compute_onboarded(row: Mapping[str, Any] | CurrentArtisan) -> bool:
    """Return True when locale, name (native or English), craft, and looms are all set."""
    getter = row.get if isinstance(row, Mapping) else lambda k, d=None: getattr(row, k, d)
    locale = str(getter("locale") or "").strip()
    name_native = str(getter("name_native") or "").strip()
    name_en = str(getter("name_en") or "").strip()
    craft = str(getter("craft") or "").strip()
    looms = getter("looms")
    has_looms = isinstance(looms, int) and not isinstance(looms, bool) and looms > 0
    return bool(locale and (name_native or name_en) and craft and has_looms)


def serialize_artisan(row: Mapping[str, Any] | CurrentArtisan) -> ArtisanOut:
    """Convert an artisan DB row or CurrentArtisan model to the API.md Artisan payload."""
    data = row if isinstance(row, Mapping) else row.model_dump()
    return ArtisanOut(
        id=str(data["id"]),
        phone_masked=mask_phone(str(data["phone"])),
        name_native=data.get("name_native"),
        name_en=data.get("name_en"),
        locale=str(data.get("locale") or "hi-IN"),
        village=data.get("village"),
        cluster=data.get("cluster"),
        cluster_native=data.get("cluster_native"),
        craft=data.get("craft"),
        looms=int(data.get("looms") or 1),
        days_per_piece_default=int(data.get("days_per_piece_default") or 5),
        wage_rate_inr_hr=decimal_str(data.get("wage_rate_inr_hr", "75.00")) or "75",
        onboarded=compute_onboarded(data),
    )


def _format_timestamp(value: Any) -> str:
    if isinstance(value, datetime):
        return to_utc_iso(value)
    return str(value)


def _serialize_market_band(raw: Any) -> MarketBandOut | None:
    if not isinstance(raw, Mapping) or not raw:
        return None
    if not all(key in raw for key in ("min", "median", "p90", "n")):
        return None
    return MarketBandOut(
        min=decimal_str(raw["min"]) or "0",
        median=decimal_str(raw["median"]) or "0",
        p90=decimal_str(raw["p90"]) or "0",
        n=int(raw["n"]),
    )


def serialize_piece(row: Mapping[str, Any]) -> PieceOut:
    """Convert a piece DB row into the API.md Piece payload."""
    photos_out = [
        PhotoOut(
            key=str(item["key"]),
            sha256=str(item["sha256"]),
            bytes=int(item["bytes"]) if item.get("bytes") is not None else None,
        )
        for item in (row.get("photos") or [])
        if isinstance(item, Mapping) and "key" in item and "sha256" in item
    ]
    claims_out = [dict(item) for item in (row.get("claims") or []) if isinstance(item, Mapping)]
    return PieceOut(
        id=str(row["id"]),
        stage=str(row["stage"]),
        title=row.get("title"),
        attributes=dict(row.get("attributes") or {}),
        claims=claims_out,
        truth_lock_passed=bool(row.get("truth_lock_passed", False)),
        photos=photos_out,
        story_native=row.get("story_native"),
        story_en=row.get("story_en"),
        craft_terms=[str(t) for t in (row.get("craft_terms") or [])],
        cost_floor_inr=decimal_str(row.get("cost_floor_inr")),
        market_band=_serialize_market_band(row.get("market_band")),
        price_inr=decimal_str(row.get("price_inr")),
        created_at=_format_timestamp(row["created_at"]),
        updated_at=_format_timestamp(row["updated_at"]),
    )


def serialize_public_maker(row: Mapping[str, Any]) -> PublicMakerOut:
    """Serialize buyer-visible maker fields without exposing any phone number."""
    return PublicMakerOut(
        id=str(row.get("artisan_id") or row["id"]),
        name_native=row.get("maker_name_native", row.get("name_native")),
        name_en=row.get("maker_name_en", row.get("name_en")),
        locale=str(row.get("maker_locale", row.get("locale")) or "hi-IN"),
        village=row.get("maker_village", row.get("village")),
        cluster=row.get("maker_cluster", row.get("cluster")),
        cluster_native=row.get("maker_cluster_native", row.get("cluster_native")),
        craft=row.get("maker_craft", row.get("craft")),
    )


def encode_cursor(created_at: datetime | str, row_id: UUID | str) -> str:
    """Encode a keyset pagination cursor from (created_at, id)."""
    ts = to_utc_iso(created_at) if isinstance(created_at, datetime) else str(created_at)
    payload = json.dumps({"ts": ts, "id": str(row_id)}, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(payload).rstrip(b"=").decode("ascii")


def decode_cursor(cursor: str) -> tuple[datetime, UUID]:
    """Decode and validate an opaque pagination cursor into (created_at, id)."""
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        raw = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8"))
        if not isinstance(raw, dict) or "ts" not in raw or "id" not in raw:
            raise ValueError("Invalid cursor keys")
        ts = datetime.fromisoformat(str(raw["ts"]))
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=UTC)
        row_id = UUID(str(raw["id"]))
        return ts, row_id
    except Exception as exc:
        raise api_error(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "validation_error",
            "Invalid pagination cursor",
        ) from exc


def get_settings() -> Settings:
    """Return cached application settings."""
    return config_get_settings()


def setting_str(settings: Settings, name: str, env_name: str, default: str) -> str:
    """Read a string setting with env fallback before services-core lands config fields."""
    if hasattr(settings, name):
        value = getattr(settings, name)
        return str(value) if value is not None else default
    return os.environ.get(env_name, default)


def setting_int(settings: Settings, name: str, env_name: str, default: int) -> int:
    """Read an integer setting with env fallback."""
    if hasattr(settings, name):
        return int(getattr(settings, name))
    raw = os.environ.get(env_name)
    return int(raw) if raw is not None else default


def setting_bool(settings: Settings, name: str, env_name: str, default: bool) -> bool:
    """Read a boolean setting with env fallback."""
    if hasattr(settings, name):
        return bool(getattr(settings, name))
    raw = os.environ.get(env_name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def parse_admin_phones(raw: Any) -> frozenset[str]:
    """Normalize ADMIN_PHONES from comma-separated string or sequence into a frozenset."""
    if raw is None:
        return frozenset()
    if isinstance(raw, str):
        return frozenset(item.strip() for item in raw.split(",") if item.strip())
    return frozenset(str(item).strip() for item in raw if str(item).strip())


def get_conn() -> Iterator[psycopg.Connection[dict[str, Any]]]:
    """Yield a pooled psycopg connection inside a transaction."""
    with db_pool.get_conn() as conn:
        with conn.transaction():
            yield conn


async def get_redis(
    settings: Annotated[Settings, Depends(get_settings)],
) -> AsyncIterator[Redis]:
    """Yield a lazy async Redis client."""
    from redis.asyncio import from_url

    redis_url = str(getattr(settings, "redis_url", "redis://localhost:6379/0"))
    client = from_url(redis_url, decode_responses=True)
    try:
        yield client
    finally:
        await client.aclose()


def _instantiate_with_settings(cls: type[Any], settings: Settings, mapping: dict[str, Any]) -> Any:
    sig = inspect.signature(cls.__init__)
    params = [p for name, p in sig.parameters.items() if name != "self"]
    if not params:
        return cls()
    if "settings" in sig.parameters:
        return cls(settings=settings)
    if len(params) == 1 and params[0].name in {"settings", "cfg", "config"}:
        return cls(settings)
    kwargs = {name: mapping[name] for name in sig.parameters if name in mapping}
    return cls(**kwargs)


def get_storage(
    settings: Annotated[Settings, Depends(get_settings)],
) -> Storage:
    """Lazily instantiate and return the S3 storage service."""
    try:
        from app.services.storage import S3Storage
    except ImportError as exc:
        raise api_error(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "upstream_unavailable",
            "Storage service is not available",
        ) from exc

    field_map = {
        "endpoint": getattr(settings, "s3_endpoint", "http://localhost:9000"),
        "endpoint_url": getattr(settings, "s3_endpoint", "http://localhost:9000"),
        "bucket": getattr(settings, "s3_bucket", "hastakshar-media"),
        "access_key": getattr(settings, "s3_access_key", "hastakshar"),
        "secret_key": getattr(settings, "s3_secret_key", "hastakshar-dev"),
    }
    return _instantiate_with_settings(S3Storage, settings, field_map)


def get_otp(
    settings: Annotated[Settings, Depends(get_settings)],
) -> OTPProvider:
    """Lazily instantiate the configured OTP provider, refusing DEMO_MODE in production."""
    app_env = setting_str(settings, "app_env", "APP_ENV", "development").strip().lower()
    demo_mode = setting_bool(settings, "demo_mode", "DEMO_MODE", False)
    if app_env == "production" and demo_mode:
        raise api_error(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "upstream_unavailable",
            "Demo mode cannot be enabled in production",
        )
    if not demo_mode:
        raise api_error(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "upstream_unavailable",
            "Live OTP provider is not configured",
        )

    try:
        from app.services.otp import DemoModeOTP
    except ImportError as exc:
        raise api_error(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "upstream_unavailable",
            "OTP service is not available",
        ) from exc

    demo_otp = setting_str(settings, "demo_otp", "DEMO_OTP", DEFAULT_DEMO_OTP)
    return _instantiate_with_settings(
        DemoModeOTP,
        settings,
        {"demo_otp": demo_otp, "code": demo_otp},
    )


def make_photo_key(artisan_id: UUID, piece_id: UUID, ext: str) -> str:
    """Build a scoped storage key for a piece photo using storage.key_for when available."""
    filename = f"{uuid4()}.{ext}"
    try:
        from app.services.storage import key_for
    except ImportError:
        return f"artisans/{artisan_id}/pieces/{piece_id}/{filename}"

    try:
        candidate = key_for(artisan_id, "pieces", str(piece_id), filename)
    except TypeError:
        try:
            candidate = key_for(artisan_id, piece_id=piece_id, filename=filename)
        except TypeError:
            candidate = f"artisans/{artisan_id}/pieces/{piece_id}/{filename}"

    expected_prefix = f"artisans/{artisan_id}/pieces/{piece_id}/"
    if isinstance(candidate, str) and candidate.startswith(expected_prefix):
        return candidate
    return f"{expected_prefix}{filename}"


def load_provenance_public_key(settings: Settings) -> Ed25519PublicKey | None:
    """Load the configured Ed25519 public key from provenance_key_path, or None if unavailable."""
    raw_path = setting_str(settings, "provenance_key_path", "PROVENANCE_KEY_PATH", "").strip()
    if not raw_path:
        return None
    key_path = Path(raw_path)
    if not key_path.is_file():
        return None
    try:
        pem_bytes = key_path.read_bytes()
        try:
            private_key = serialization.load_pem_private_key(pem_bytes, password=None)
            pub = private_key.public_key()
        except Exception:
            pub = serialization.load_pem_public_key(pem_bytes)
        if isinstance(pub, Ed25519PublicKey):
            return pub
        return None
    except Exception:
        return None


def extract_bearer_token(authorization: str | None) -> str:
    """Extract a bearer token from an Authorization header or raise 401."""
    if not authorization:
        raise api_error(
            status.HTTP_401_UNAUTHORIZED,
            "unauthenticated",
            "Missing Authorization header",
        )
    parts = authorization.strip().split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
        raise api_error(
            status.HTTP_401_UNAUTHORIZED,
            "unauthenticated",
            "Invalid Authorization header",
        )
    return parts[1].strip()


def current_artisan(
    conn: Annotated[Any, Depends(get_conn)],
    authorization: Annotated[str | None, Header()] = None,
) -> CurrentArtisan:
    """Resolve and return the authenticated artisan for a valid bearer session token."""
    token = extract_bearer_token(authorization)
    row = auth_sessions.get_active_with_artisan(conn, hash_token(token))
    if row is None:
        raise api_error(
            status.HTTP_401_UNAUTHORIZED,
            "unauthenticated",
            "Invalid or expired session token",
        )
    return CurrentArtisan.model_validate(row)


def require_admin(
    artisan: Annotated[CurrentArtisan, Depends(current_artisan)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> CurrentArtisan:
    """Ensure the authenticated artisan phone is in ADMIN_PHONES."""
    raw_admins = getattr(settings, "admin_phones", os.environ.get("ADMIN_PHONES", ""))
    admin_phones = parse_admin_phones(raw_admins)
    if artisan.phone not in admin_phones:
        raise api_error(
            status.HTTP_403_FORBIDDEN,
            "forbidden",
            "Admin access required",
        )
    return artisan


async def check_rate_limit(
    redis: Any,
    key: str,
    *,
    limit: int,
    window_seconds: int,
) -> None:
    """Enforce a fixed-window Redis rate limit via INCR + EXPIRE."""
    try:
        count = int(await redis.incr(key))
        if count == 1:
            await redis.expire(key, window_seconds)
        if count > limit:
            ttl = await redis.ttl(key)
            if not isinstance(ttl, int) or ttl <= 0:
                await redis.expire(key, window_seconds)
                ttl = window_seconds
            raise api_error(
                status.HTTP_429_TOO_MANY_REQUESTS,
                "rate_limited",
                "Too many requests; try again later",
                details={"retry_after_seconds": ttl},
                headers={"Retry-After": str(ttl)},
            )
    except HTTPException:
        raise
    except Exception as exc:
        raise api_error(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "upstream_unavailable",
            "Rate limiter unavailable",
        ) from exc


ConnDep = Annotated[Any, Depends(get_conn)]
SettingsDep = Annotated[Settings, Depends(get_settings)]
RedisDep = Annotated[Any, Depends(get_redis)]
StorageDep = Annotated[Any, Depends(get_storage)]
OTPDep = Annotated[Any, Depends(get_otp)]
ArtisanDep = Annotated[CurrentArtisan, Depends(current_artisan)]
AdminDep = Annotated[CurrentArtisan, Depends(require_admin)]
