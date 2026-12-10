from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Annotated, Any, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field

from app.agents.bazaar import build_ondc_catalog_item
from app.deps import (
    ConnDep,
    RedisDep,
    SettingsDep,
    api_error,
    check_rate_limit,
    decimal_str,
    resolve_client_ip,
)

router = APIRouter(prefix="/api/v1/ondc", tags=["ondc-sandbox"])

_ONDC_RATE_LIMIT = 30
_ONDC_WINDOW_SECONDS = 600
_SANDBOX_NETWORK = "ondc-sandbox"
_SANDBOX_BPP_ID = "hastakshar-ondc-sandbox"
_SANDBOX_BPP_URI = "https://sandbox-bpp.hastakshar.local/api/v1/ondc"
_SANDBOX_PROVIDER_ID = "hastakshar-sandbox-provider"
_SANDBOX_CONFIRM_NOTICE = (
    "Sandbox simulation only: no order, proposal, or approval was created "
    "and no piece was modified."
)

_BASE_PUBLIC_SELECT = (
    "SELECT "
    "p.*, "
    "a.name_native AS maker_name_native, "
    "a.name_en AS maker_name_en, "
    "a.locale AS maker_locale, "
    "a.village AS maker_village, "
    "a.cluster AS maker_cluster, "
    "a.cluster_native AS maker_cluster_native, "
    "a.craft AS maker_craft "
    "FROM pieces AS p "
    "JOIN artisans AS a ON a.id = p.artisan_id "
)


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class _BecknContextBase(_StrictModel):
    domain: Literal["ONDC:RET16"] = "ONDC:RET16"
    version: str = Field(default="1.2.0", min_length=1, max_length=20)
    bap_id: str = Field(default="sandbox-bap.local", min_length=1, max_length=200)
    bap_uri: str = Field(
        default="https://sandbox-bap.local/beckn", min_length=1, max_length=500
    )
    transaction_id: str = Field(
        default_factory=lambda: str(uuid4()), min_length=1, max_length=128
    )
    message_id: str = Field(
        default_factory=lambda: str(uuid4()), min_length=1, max_length=128
    )
    timestamp: str | None = Field(default=None, max_length=64)
    city: str | None = Field(default=None, max_length=64)
    country: str | None = Field(default="IND", max_length=16)


class BecknSearchContext(_BecknContextBase):
    action: Literal["search"] = "search"


class BecknSelectContext(_BecknContextBase):
    action: Literal["select"] = "select"


class BecknInitContext(_BecknContextBase):
    action: Literal["init"] = "init"


class BecknConfirmContext(_BecknContextBase):
    action: Literal["confirm"] = "confirm"


class BecknDescriptorFilter(_StrictModel):
    name: str | None = Field(default=None, max_length=200)


class BecknItemFilter(_StrictModel):
    descriptor: BecknDescriptorFilter | None = None


class BecknCategoryFilter(_StrictModel):
    id: str | None = Field(default=None, max_length=100)


class BecknFulfillmentFilter(_StrictModel):
    type: str | None = Field(default=None, max_length=50)


class BecknSearchIntent(_StrictModel):
    item: BecknItemFilter | None = None
    category: BecknCategoryFilter | None = None
    fulfillment: BecknFulfillmentFilter | None = None


class BecknSearchMessage(_StrictModel):
    intent: BecknSearchIntent = Field(default_factory=BecknSearchIntent)


class BecknSearchRequest(_StrictModel):
    """Strict Beckn search request for ONDC:RET16 sandbox."""

    context: BecknSearchContext = Field(default_factory=BecknSearchContext)
    message: BecknSearchMessage = Field(default_factory=BecknSearchMessage)


class BecknItemQuantity(_StrictModel):
    count: Literal[1] = 1


class BecknOrderItem(_StrictModel):
    id: UUID
    quantity: BecknItemQuantity = Field(default_factory=BecknItemQuantity)


class BecknSelectOrder(_StrictModel):
    items: list[BecknOrderItem] = Field(min_length=1, max_length=1)


class BecknSelectMessage(_StrictModel):
    order: BecknSelectOrder


class BecknSelectRequest(_StrictModel):
    """Strict Beckn select request for ONDC:RET16 sandbox (no caller price)."""

    context: BecknSelectContext
    message: BecknSelectMessage


class BecknBilling(_StrictModel):
    name: str | None = Field(default=None, max_length=200)


class BecknFulfillment(_StrictModel):
    id: str = Field(default="F1", min_length=1, max_length=32)
    type: str = Field(default="Delivery", min_length=1, max_length=32)


class BecknInitOrder(_StrictModel):
    items: list[BecknOrderItem] = Field(min_length=1, max_length=1)
    billing: BecknBilling | None = None
    fulfillment: BecknFulfillment | None = None


class BecknInitMessage(_StrictModel):
    order: BecknInitOrder


class BecknInitRequest(_StrictModel):
    """Strict Beckn init request for ONDC:RET16 sandbox (no caller price)."""

    context: BecknInitContext
    message: BecknInitMessage


class BecknConfirmOrder(_StrictModel):
    items: list[BecknOrderItem] = Field(min_length=1, max_length=1)
    billing: BecknBilling | None = None
    fulfillment: BecknFulfillment | None = None


class BecknConfirmMessage(_StrictModel):
    order: BecknConfirmOrder


class BecknConfirmRequest(_StrictModel):
    """Strict Beckn confirm request for ONDC:RET16 sandbox (simulation only)."""

    context: BecknConfirmContext
    message: BecknConfirmMessage


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _parse_decimal(value: Any) -> Decimal | None:
    if value is None or isinstance(value, bool | float):
        return None
    try:
        dec = value if isinstance(value, Decimal) else Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        return None
    return dec if dec.is_finite() else None


def _to_artisan_dict(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row["artisan_id"],
        "name_native": row.get("maker_name_native"),
        "name_en": row.get("maker_name_en"),
        "locale": row.get("maker_locale"),
        "village": row.get("maker_village"),
        "cluster": row.get("maker_cluster"),
        "cluster_native": row.get("maker_cluster_native"),
        "craft": row.get("maker_craft"),
    }


def _response_context(req_ctx: _BecknContextBase, *, action: str) -> dict[str, Any]:
    return {
        "domain": "ONDC:RET16",
        "action": action,
        "version": req_ctx.version,
        "bap_id": req_ctx.bap_id,
        "bap_uri": req_ctx.bap_uri,
        "bpp_id": _SANDBOX_BPP_ID,
        "bpp_uri": _SANDBOX_BPP_URI,
        "transaction_id": req_ctx.transaction_id,
        "message_id": req_ctx.message_id,
        "timestamp": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        "city": req_ctx.city,
        "country": req_ctx.country,
        "sandbox": True,
    }


def _fetch_published_piece(
    conn: Any,
    piece_id: UUID,
    *,
    hide_fixtures: bool,
) -> dict[str, Any] | None:
    clauses = ["p.id = %s", "p.stage = 'PUBLISHED'"]
    if hide_fixtures:
        clauses.append("p.is_fixture = FALSE")
        clauses.append("a.is_fixture = FALSE")
    stmt = _BASE_PUBLIC_SELECT + "WHERE " + " AND ".join(clauses)
    return conn.execute(stmt, (piece_id,)).fetchone()


def _quote_for_piece(row: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    artisan = _to_artisan_dict(row)
    try:
        catalog_payload = build_ondc_catalog_item(row, artisan)
    except ValueError as exc:
        raise api_error(
            status.HTTP_409_CONFLICT,
            "conflict",
            "Piece is not eligible for ONDC sandbox quote",
        ) from exc

    price_dec = _parse_decimal(row.get("price_inr"))
    floor_dec = _parse_decimal(row.get("cost_floor_inr"))
    if price_dec is None or price_dec <= 0:
        raise api_error(
            status.HTTP_409_CONFLICT,
            "conflict",
            "Piece does not have a valid stored price",
        )
    if floor_dec is not None and price_dec < floor_dec:
        raise api_error(
            status.HTTP_409_CONFLICT,
            "conflict",
            "Piece price is below cost floor",
        )

    item = catalog_payload["item"]
    price_str = decimal_str(price_dec) or item["price"]["value"]
    item["price"] = {"currency": "INR", "value": price_str}
    quote = {
        "price": {"currency": "INR", "value": price_str},
        "breakup": [
            {
                "title": item["descriptor"]["name"],
                "@ondc/org/item_id": item["id"],
                "@ondc/org/item_quantity": {"count": 1},
                "@ondc/org/title_type": "item",
                "price": {"currency": "INR", "value": price_str},
            }
        ],
    }
    return item, quote


async def _guard_ondc_sandbox(
    request: Request,
    redis: RedisDep,
    settings: SettingsDep,
    *,
    action: str,
) -> None:
    if not bool(getattr(settings, "ondc_sandbox_enabled", False)):
        raise api_error(
            status.HTTP_404_NOT_FOUND,
            "not_found",
            "ONDC sandbox is not enabled",
        )
    client_ip = resolve_client_ip(request, settings.trusted_proxies)
    await check_rate_limit(
        redis,
        f"rl:ondc:{action}:{client_ip}",
        limit=_ONDC_RATE_LIMIT,
        window_seconds=_ONDC_WINDOW_SECONDS,
    )


@router.post("/search")
async def ondc_search(
    request: Request,
    body: BecknSearchRequest,
    conn: ConnDep,
    redis: RedisDep,
    settings: SettingsDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> dict[str, Any]:
    """Synchronously return a sandbox ONDC:RET16 on_search catalog for published pieces."""
    await _guard_ondc_sandbox(request, redis, settings, action="search")

    clauses: list[str] = ["p.stage = 'PUBLISHED'"]
    params: list[Any] = []
    if settings.app_env.strip().lower() == "production":
        clauses.append("p.is_fixture = FALSE")
        clauses.append("a.is_fixture = FALSE")

    category = body.message.intent.category
    if category and category.id and category.id.strip():
        clauses.append("LOWER(a.craft) = LOWER(%s)")
        params.append(category.id.strip())

    item_filter = body.message.intent.item
    q = item_filter.descriptor.name if item_filter and item_filter.descriptor else None
    if q and q.strip():
        pattern = f"%{_escape_like(q.strip())}%"
        clauses.append(
            "("
            "COALESCE(p.title, '') ILIKE %s ESCAPE '\\' OR "
            "COALESCE(p.story_en, '') ILIKE %s ESCAPE '\\' OR "
            "COALESCE(p.story_native, '') ILIKE %s ESCAPE '\\' OR "
            "COALESCE(a.craft, '') ILIKE %s ESCAPE '\\' OR "
            "COALESCE(a.cluster, '') ILIKE %s ESCAPE '\\' OR "
            "COALESCE(a.name_en, '') ILIKE %s ESCAPE '\\' OR "
            "COALESCE(a.name_native, '') ILIKE %s ESCAPE '\\'"
            ")"
        )
        params.extend([pattern] * 7)

    params.append(limit)
    stmt = (
        _BASE_PUBLIC_SELECT
        + "WHERE "
        + " AND ".join(clauses)
        + " ORDER BY p.created_at DESC, p.id DESC LIMIT %s"
    )
    rows = conn.execute(stmt, tuple(params)).fetchall()

    catalog_items: list[dict[str, Any]] = []
    for row in rows:
        try:
            built = build_ondc_catalog_item(row, _to_artisan_dict(row))
        except ValueError:
            continue
        catalog_items.append(built["item"])

    return {
        "mock": True,
        "sandbox": True,
        "network": _SANDBOX_NETWORK,
        "context": _response_context(body.context, action="on_search"),
        "message": {
            "catalog": {
                "bpp/descriptor": {"name": "Hastakshar ONDC Sandbox (Mock)"},
                "bpp/providers": [
                    {
                        "id": _SANDBOX_PROVIDER_ID,
                        "descriptor": {"name": "Hastakshar Artisans (Sandbox)"},
                        "items": catalog_items,
                    }
                ],
            }
        },
    }


@router.post("/select")
async def ondc_select(
    request: Request,
    body: BecknSelectRequest,
    conn: ConnDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> dict[str, Any]:
    """Synchronously return a sandbox ONDC:RET16 on_select quote from stored DB price."""
    await _guard_ondc_sandbox(request, redis, settings, action="select")

    piece_id = body.message.order.items[0].id
    hide_fixtures = settings.app_env.strip().lower() == "production"
    row = _fetch_published_piece(conn, piece_id, hide_fixtures=hide_fixtures)
    if row is None:
        raise api_error(status.HTTP_404_NOT_FOUND, "not_found", "Published piece not found")

    item, quote = _quote_for_piece(row)
    return {
        "mock": True,
        "sandbox": True,
        "network": _SANDBOX_NETWORK,
        "context": _response_context(body.context, action="on_select"),
        "message": {
            "order": {
                "provider": {"id": _SANDBOX_PROVIDER_ID},
                "items": [{"id": item["id"], "quantity": {"count": 1}}],
                "fulfillments": [{"id": "F1", "type": "Delivery", "tracking": False}],
                "quote": quote,
            }
        },
    }


@router.post("/init")
async def ondc_init(
    request: Request,
    body: BecknInitRequest,
    conn: ConnDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> dict[str, Any]:
    """Synchronously return a sandbox ONDC:RET16 on_init draft using stored DB price."""
    await _guard_ondc_sandbox(request, redis, settings, action="init")

    piece_id = body.message.order.items[0].id
    hide_fixtures = settings.app_env.strip().lower() == "production"
    row = _fetch_published_piece(conn, piece_id, hide_fixtures=hide_fixtures)
    if row is None:
        raise api_error(status.HTTP_404_NOT_FOUND, "not_found", "Published piece not found")

    item, quote = _quote_for_piece(row)
    fulfillment = body.message.order.fulfillment or BecknFulfillment()
    return {
        "mock": True,
        "sandbox": True,
        "network": _SANDBOX_NETWORK,
        "context": _response_context(body.context, action="on_init"),
        "message": {
            "order": {
                "provider": {"id": _SANDBOX_PROVIDER_ID},
                "items": [{"id": item["id"], "quantity": {"count": 1}}],
                "fulfillments": [{"id": fulfillment.id, "type": fulfillment.type}],
                "quote": quote,
                "payment": {
                    "type": "ON-ORDER",
                    "status": "NOT-PAID",
                    "collected_by": "BPP",
                    "sandbox": True,
                },
            }
        },
    }


@router.post("/confirm")
async def ondc_confirm(
    request: Request,
    body: BecknConfirmRequest,
    conn: ConnDep,
    redis: RedisDep,
    settings: SettingsDep,
) -> dict[str, Any]:
    """Return a sandbox ONDC:RET16 on_confirm simulation without writing any DB state."""
    await _guard_ondc_sandbox(request, redis, settings, action="confirm")

    piece_id = body.message.order.items[0].id
    hide_fixtures = settings.app_env.strip().lower() == "production"
    row = _fetch_published_piece(conn, piece_id, hide_fixtures=hide_fixtures)
    if row is None:
        raise api_error(status.HTTP_404_NOT_FOUND, "not_found", "Published piece not found")

    item, quote = _quote_for_piece(row)
    fulfillment = body.message.order.fulfillment or BecknFulfillment()
    return {
        "mock": True,
        "sandbox": True,
        "network": _SANDBOX_NETWORK,
        "sandbox_notice": _SANDBOX_CONFIRM_NOTICE,
        "context": _response_context(body.context, action="on_confirm"),
        "message": {
            "order": {
                "id": f"sandbox-{uuid4()}",
                "state": "SANDBOX_CONFIRMED_NO_WRITE",
                "provider": {"id": _SANDBOX_PROVIDER_ID},
                "items": [{"id": item["id"], "quantity": {"count": 1}}],
                "fulfillments": [{"id": fulfillment.id, "type": fulfillment.type}],
                "quote": quote,
                "tags": [
                    {
                        "code": "sandbox",
                        "list": [
                            {"code": "persisted", "value": "false"},
                            {"code": "notice", "value": _SANDBOX_CONFIRM_NOTICE},
                        ],
                    }
                ],
            }
        },
    }
