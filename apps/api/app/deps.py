from __future__ import annotations

import base64
import contextlib
import hashlib
import inspect
import ipaddress
import json
import logging
from collections.abc import AsyncIterator, Callable, Iterator, Mapping, Sequence
from contextlib import AbstractContextManager, contextmanager
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Any
from uuid import UUID

import httpx
import psycopg
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from fastapi import Depends, Header, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict, model_serializer

from app.agents import bazaar, darpan, kahani, mol, order_accept
from app.agents.registry import AgentRegistry, default_registry
from app.config import Settings
from app.config import get_settings as config_get_settings
from app.db import pool as db_pool
from app.db.repos import auth_sessions
from app.domain.canonical import to_utc_iso
from app.services.errors import PaymentConfigError, PaymentUnavailable, WhatsAppUnavailable
from app.services.llm import LLM, GeminiLLM
from app.services.llm.groq import GroqLLM
from app.services.otp import MSG91OTP, DemoModeOTP, OTPProvider, OTPUnavailable, TwilioOTP
from app.services.payments import RazorpayClient
from app.services.speech import STT, TTS, GeminiSTT, GeminiTTS
from app.services.speech.faster_whisper import FasterWhisperSTT
from app.services.storage import S3Storage, Storage, key_for
from app.services.storage.s3 import build_s3_client
from app.services.whatsapp import WhatsAppClient

if TYPE_CHECKING:
    from redis.asyncio import Redis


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
    url: str | None = None

    @model_serializer
    def _serialize(self) -> dict[str, Any]:
        out: dict[str, Any] = {"key": self.key, "sha256": self.sha256, "bytes": self.bytes}
        if self.url is not None:
            out["url"] = self.url
        return out


class MarketBandOut(BaseModel):
    """Market comparable price band summary with decimal-string money fields."""

    min: str
    median: str
    p90: str
    n: int


class _PieceBaseOut(BaseModel):
    """Shared piece fields safe for both artisan and public representations."""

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
    price_inr: str | None
    created_at: str
    updated_at: str


class PublicPieceBaseOut(_PieceBaseOut):
    """Buyer-safe piece representation omitting private cost floor and market band."""


class PieceOut(_PieceBaseOut):
    """Artisan piece representation per API.md."""

    cost_floor_inr: str | None
    market_band: MarketBandOut | None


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


def _piece_common_fields(row: Mapping[str, Any]) -> dict[str, Any]:
    photos_out = [
        PhotoOut(
            key=str(item["key"]),
            sha256=str(item["sha256"]),
            bytes=int(item["bytes"]) if item.get("bytes") is not None else None,
            url=(
                str(item["url"])
                if item.get("url")
                else (f"/{item['key']}" if str(item["key"]).startswith("photos/") else None)
            ),
        )
        for item in (row.get("photos") or [])
        if isinstance(item, Mapping) and "key" in item and "sha256" in item
    ]
    claims_out = [dict(item) for item in (row.get("claims") or []) if isinstance(item, Mapping)]
    return {
        "id": str(row["id"]),
        "stage": str(row["stage"]),
        "title": row.get("title"),
        "attributes": dict(row.get("attributes") or {}),
        "claims": claims_out,
        "truth_lock_passed": bool(row.get("truth_lock_passed", False)),
        "photos": photos_out,
        "story_native": row.get("story_native"),
        "story_en": row.get("story_en"),
        "craft_terms": [str(t) for t in (row.get("craft_terms") or [])],
        "price_inr": decimal_str(row.get("price_inr")),
        "created_at": _format_timestamp(row["created_at"]),
        "updated_at": _format_timestamp(row["updated_at"]),
    }


def serialize_piece(row: Mapping[str, Any]) -> PieceOut:
    """Convert a piece DB row into the API.md Piece payload."""
    return PieceOut(
        **_piece_common_fields(row),
        cost_floor_inr=decimal_str(row.get("cost_floor_inr")),
        market_band=_serialize_market_band(row.get("market_band")),
    )


def serialize_public_piece(row: Mapping[str, Any]) -> PublicPieceBaseOut:
    """Convert a piece DB row into a buyer-safe Piece payload without private pricing."""
    return PublicPieceBaseOut(**_piece_common_fields(row))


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


def format_timestamp(value: Any) -> str:
    """Format a timestamp value as a UTC ISO-8601 string."""
    return _format_timestamp(value)


def _normalize_utc_dt(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value if value.tzinfo is not None else value.replace(tzinfo=UTC)
    parsed = datetime.fromisoformat(str(value))
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=UTC)


def paginate_rows(
    rows: Sequence[Mapping[str, Any]],
    *,
    limit: int,
    cursor: str | None,
) -> tuple[list[dict[str, Any]], str | None]:
    """Sort rows newest-first by (created_at, id) and return (page, next_cursor)."""
    rows_sorted = sorted(
        (dict(row) for row in rows),
        key=lambda row: (_normalize_utc_dt(row["created_at"]), str(row["id"])),
        reverse=True,
    )
    if cursor is not None and cursor.strip():
        cursor_ts, cursor_id = decode_cursor(cursor.strip())
        rows_sorted = [
            row
            for row in rows_sorted
            if (_normalize_utc_dt(row["created_at"]), str(row["id"])) < (cursor_ts, str(cursor_id))
        ]
    page_rows = rows_sorted[:limit]
    has_more = len(rows_sorted) > limit
    next_cursor = (
        encode_cursor(page_rows[-1]["created_at"], page_rows[-1]["id"])
        if has_more and page_rows
        else None
    )
    return page_rows, next_cursor


def get_settings() -> Settings:
    """Return cached application settings."""
    return config_get_settings()


def parse_admin_phones(raw: Any) -> frozenset[str]:
    """Normalize ADMIN_PHONES from comma-separated string or sequence into a frozenset."""
    if raw is None:
        return frozenset()
    if isinstance(raw, str):
        return frozenset(item.strip() for item in raw.split(",") if item.strip())
    return frozenset(str(item).strip() for item in raw if str(item).strip())


def tx_context(conn: Any) -> AbstractContextManager[Any]:
    """Return a transaction/savepoint context manager when supported by conn."""
    if hasattr(conn, "transaction"):
        return conn.transaction()
    return contextlib.nullcontext()


@contextmanager
def _wrap_conn_provider(provider: Any) -> Iterator[Any]:
    result = provider()
    if inspect.isgenerator(result):
        try:
            yield next(result)
        except BaseException as exc:
            try:
                result.throw(exc)
            except StopIteration:
                return
        else:
            try:
                next(result)
            except StopIteration:
                pass
        finally:
            result.close()
    elif (
        hasattr(result, "__enter__")
        and hasattr(result, "__exit__")
        and not hasattr(result, "execute")
    ):
        with result as conn:
            yield conn
    else:
        yield result


def get_conn() -> Iterator[psycopg.Connection[dict[str, Any]]]:
    """Yield a pooled psycopg connection inside a transaction."""
    with db_pool.get_conn() as conn:
        with conn.transaction():
            yield conn


def get_conn_factory(request: Request) -> Callable[[], AbstractContextManager[Any]]:
    """Return a connection context manager factory honoring get_conn overrides."""
    overrides = getattr(request.app, "dependency_overrides", {})
    override = overrides.get(get_conn)
    if override is not None:
        return lambda: _wrap_conn_provider(override)
    return db_pool.get_conn


async def get_redis(
    settings: Annotated[Settings, Depends(get_settings)],
) -> AsyncIterator[Redis]:
    """Yield a lazy async Redis client."""
    from redis.asyncio import from_url

    client = from_url(settings.redis_url, decode_responses=True)
    try:
        yield client
    finally:
        await client.aclose()


async def get_http_client() -> AsyncIterator[httpx.AsyncClient]:
    """Yield a shared async HTTP client for outbound service calls."""
    async with httpx.AsyncClient() as client:
        yield client


def get_s3_client(
    settings: Annotated[Settings, Depends(get_settings)],
) -> Any:
    """Build the S3 client from settings."""
    return build_s3_client(settings)


def get_storage(
    settings: Annotated[Settings, Depends(get_settings)],
    client: Annotated[Any, Depends(get_s3_client)],
) -> Storage:
    """Instantiate and return the S3 storage service."""
    return S3Storage(settings, client=client)


def get_otp(
    settings: Annotated[Settings, Depends(get_settings)],
    client: Annotated[httpx.AsyncClient | None, Depends(get_http_client)] = None,
) -> OTPProvider:
    """Instantiate the configured OTP provider, refusing DEMO_MODE in production."""
    provider_name = settings.otp_provider.strip().lower()
    try:
        if provider_name == "twilio":
            return TwilioOTP(settings, client=client)
        if provider_name == "msg91":
            return MSG91OTP(settings, client=client)
        if provider_name in ("", "demo"):
            return DemoModeOTP(settings)
        raise OTPUnavailable(f"Unsupported OTP_PROVIDER: {provider_name}")
    except OTPUnavailable as exc:
        raise api_error(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "upstream_unavailable",
            str(exc),
        ) from exc


def get_llm(
    settings: Annotated[Settings, Depends(get_settings)],
    client: Annotated[httpx.AsyncClient, Depends(get_http_client)],
) -> LLM:
    """Instantiate the configured LLM service (Groq or Gemini)."""
    if settings.llm_provider == "groq":
        return GroqLLM(settings, client=client)
    return GeminiLLM(settings, client=client)


def get_stt(
    settings: Annotated[Settings, Depends(get_settings)],
    client: Annotated[httpx.AsyncClient, Depends(get_http_client)],
) -> STT:
    """Instantiate the configured STT service (faster-whisper or Gemini)."""
    if settings.stt_provider == "faster_whisper":
        return FasterWhisperSTT(settings)
    return GeminiSTT(settings, client=client)


def get_tts(
    settings: Annotated[Settings, Depends(get_settings)],
    client: Annotated[httpx.AsyncClient, Depends(get_http_client)],
) -> TTS | None:
    """Instantiate the configured TTS service, or None to use client-side speechSynthesis."""
    if settings.tts_provider == "none":
        return None
    return GeminiTTS(settings, client=client)


def get_agent_registry(
    settings: Annotated[Settings, Depends(get_settings)],
    storage: Annotated[Storage, Depends(get_storage)],
) -> AgentRegistry:
    """Return the coordinator registry with the specialist agents wired in."""
    registry = default_registry()
    darpan.register(registry, storage=storage)
    kahani.register(registry)
    mol.register(registry)
    bazaar.register(registry, storage=storage, settings=settings)
    order_accept.register(registry)
    return registry


def get_razorpay_client(
    settings: Annotated[Settings, Depends(get_settings)],
    client: Annotated[httpx.AsyncClient, Depends(get_http_client)],
) -> RazorpayClient:
    """Instantiate the Razorpay test-mode client, raising 503 when unconfigured or live-keyed."""
    try:
        return RazorpayClient(settings, client=client)
    except (PaymentUnavailable, PaymentConfigError) as exc:
        raise api_error(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "upstream_unavailable",
            str(exc),
        ) from exc


def get_whatsapp_client(
    settings: Annotated[Settings, Depends(get_settings)],
    client: Annotated[httpx.AsyncClient, Depends(get_http_client)],
) -> WhatsAppClient:
    """Instantiate the WhatsApp Cloud API client, raising 503 when unconfigured."""
    try:
        return WhatsAppClient(settings, client=client)
    except WhatsAppUnavailable as exc:
        raise api_error(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "upstream_unavailable",
            str(exc),
        ) from exc


def get_clock() -> Callable[[], datetime]:
    """Return a UTC wall-clock callable."""
    return lambda: datetime.now(UTC)


def make_photo_key(artisan_id: UUID, piece_id: UUID, ext: str) -> str:
    """Build an artisan-scoped storage key for a piece photo using key_for."""
    return key_for(artisan_id, kind="photo", piece_id=piece_id, ext=ext)


def load_provenance_public_key(settings: Settings) -> Ed25519PublicKey | None:
    """Load the configured Ed25519 public key from provenance_key_path, or None if unavailable."""
    raw_path = settings.provenance_key_path.strip()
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
    conn_factory: Annotated[Callable[[], AbstractContextManager[Any]], Depends(get_conn_factory)],
    authorization: Annotated[str | None, Header()] = None,
) -> CurrentArtisan:
    """Resolve and return the authenticated artisan for a valid bearer session token."""
    token = extract_bearer_token(authorization)
    with conn_factory() as conn:
        with tx_context(conn):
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
    admin_phones = parse_admin_phones(settings.admin_phones)
    if artisan.phone not in admin_phones:
        raise api_error(
            status.HTTP_403_FORBIDDEN,
            "forbidden",
            "Admin access required",
        )
    return artisan


def _parse_ip_address(raw: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    try:
        return ipaddress.ip_address(raw.strip())
    except ValueError:
        return None


def _parse_trusted_networks(
    trusted_proxies: Sequence[str],
) -> tuple[ipaddress.IPv4Network | ipaddress.IPv6Network, ...]:
    networks: list[ipaddress.IPv4Network | ipaddress.IPv6Network] = []
    for entry in trusted_proxies:
        cleaned = entry.strip()
        if not cleaned:
            continue
        try:
            networks.append(ipaddress.ip_network(cleaned, strict=False))
        except ValueError:
            continue
    return tuple(networks)


def resolve_client_ip(request: Request, trusted_proxies: Sequence[str] = ()) -> str:
    """Return the client IP, honoring proxy headers only when the direct peer is trusted."""
    peer_raw = request.client.host.strip() if request.client and request.client.host else ""
    if not peer_raw:
        return "unknown"

    networks = _parse_trusted_networks(trusted_proxies)
    peer_ip = _parse_ip_address(peer_raw)
    if not networks or peer_ip is None or not any(peer_ip in net for net in networks):
        return peer_raw

    cf_ip_raw = request.headers.get("CF-Connecting-IP", "").strip()
    if cf_ip_raw:
        cf_ip = _parse_ip_address(cf_ip_raw)
        if cf_ip is not None:
            return str(cf_ip)

    xff_raw = request.headers.get("X-Forwarded-For", "")
    if xff_raw:
        for entry in reversed(xff_raw.split(",")):
            candidate = _parse_ip_address(entry)
            if candidate is None:
                continue
            if not any(candidate in net for net in networks):
                return str(candidate)

    return peer_raw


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


_DEPS_LOGGER = logging.getLogger(__name__)


async def read_idempotent_json(redis: Any, cache_key: str) -> dict[str, Any] | None:
    """Read a cached idempotency payload from Redis, returning None on miss or error."""
    if redis is None:
        return None
    try:
        raw = redis.get(cache_key)
        if inspect.isawaitable(raw):
            raw = await raw
        if raw is None:
            return None
        decoded = raw.decode("utf-8") if isinstance(raw, bytes) else str(raw)
        parsed = json.loads(decoded)
        return parsed if isinstance(parsed, dict) else None
    except Exception:
        _DEPS_LOGGER.warning("Redis idempotency read failed; proceeding without cache")
        return None


async def write_idempotent_json(
    redis: Any,
    cache_key: str,
    payload: dict[str, Any],
    *,
    ttl_seconds: int = 86_400,
) -> None:
    """Store an idempotency payload in Redis, ignoring transient cache failures."""
    if redis is None:
        return
    try:
        res = redis.set(cache_key, json.dumps(payload), ex=ttl_seconds)
        if inspect.isawaitable(res):
            await res
    except Exception:
        _DEPS_LOGGER.warning("Redis idempotency write failed; response returned uncached")


ConnDep = Annotated[Any, Depends(get_conn)]
ConnFactoryDep = Annotated[Callable[[], AbstractContextManager[Any]], Depends(get_conn_factory)]
SettingsDep = Annotated[Settings, Depends(get_settings)]
RedisDep = Annotated[Any, Depends(get_redis)]
HttpClientDep = Annotated[httpx.AsyncClient, Depends(get_http_client)]
S3ClientDep = Annotated[Any, Depends(get_s3_client)]
StorageDep = Annotated[Storage, Depends(get_storage)]
OTPDep = Annotated[OTPProvider, Depends(get_otp)]
LLMDep = Annotated[LLM, Depends(get_llm)]
STTDep = Annotated[STT, Depends(get_stt)]
TTSDep = Annotated[TTS | None, Depends(get_tts)]
AgentRegistryDep = Annotated[AgentRegistry, Depends(get_agent_registry)]
RazorpayDep = Annotated[RazorpayClient, Depends(get_razorpay_client)]
WhatsAppDep = Annotated[WhatsAppClient, Depends(get_whatsapp_client)]
ClockDep = Annotated[Callable[[], datetime], Depends(get_clock)]
ArtisanDep = Annotated[CurrentArtisan, Depends(current_artisan)]
AdminDep = Annotated[CurrentArtisan, Depends(require_admin)]
