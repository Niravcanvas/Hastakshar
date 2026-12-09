from __future__ import annotations

import csv
import inspect
import io
from contextlib import ExitStack
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, File, Query, Request, UploadFile, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.db.repos import comparables
from app.deps import (
    AdminDep,
    ConnDep,
    api_error,
    compute_onboarded,
    decimal_str,
    decode_cursor,
    encode_cursor,
    get_conn,
    get_redis,
    get_s3_client,
    get_settings,
    get_storage,
    mask_phone,
)
from app.domain.canonical import to_utc_iso

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])
health_router = APIRouter(tags=["health"])

_MAX_CSV_BYTES = 5 * 1024 * 1024
_REQUIRED_CSV_COLUMNS = frozenset({"craft", "material", "price_inr", "source", "observed_at"})


class AdminOverviewResponse(BaseModel):
    """Database-computed compliance and latency metrics for the admin console."""

    proposals_total: int
    proposals_approved_before_execution: int
    executions_without_matching_haan: int
    below_floor_blocked: int
    median_reply_ms: float | None
    fixtures_hidden: bool


class AdminApprovalItem(BaseModel):
    """Joined approval audit row."""

    id: str
    artisan_id: str
    artisan_name: str | None
    phone_masked: str
    proposal_id: str
    piece_id: str | None
    piece_title: str | None
    kind: str
    payload: dict[str, Any]
    payload_hash: str
    proposal_status: str
    spoken_summary: str
    decision: str
    utterance_native: str | None
    channel: str
    created_at: str


class AdminApprovalListResponse(BaseModel):
    """Paginated list of approval log entries."""

    items: list[AdminApprovalItem]
    next_cursor: str | None


class AdminArtisanItem(BaseModel):
    """Admin overview of an artisan account."""

    id: str
    phone_masked: str
    name_native: str | None
    name_en: str | None
    locale: str
    village: str | None
    cluster: str | None
    craft: str | None
    looms: int
    wage_rate_inr_hr: str
    onboarded: bool
    is_fixture: bool
    pieces_count: int
    published_count: int
    created_at: str


class AdminArtisanListResponse(BaseModel):
    """Paginated list of artisans."""

    items: list[AdminArtisanItem]
    next_cursor: str | None


class AdminAgentTraceItem(BaseModel):
    """Agent execution event trace row."""

    id: str
    artisan_id: str
    session_id: str | None
    piece_id: str | None
    agent_name: str
    latency_ms: int | None
    tokens: int | None
    metadata: dict[str, Any]
    created_at: str


class AdminAgentTraceResponse(BaseModel):
    """Agent trace list response."""

    items: list[AdminAgentTraceItem]
    next_cursor: str | None


class RejectedRow(BaseModel):
    """Row validation failure in comparables CSV import."""

    row: int
    reason: str


class ComparablesImportResponse(BaseModel):
    """Summary of row-by-row comparables CSV import."""

    imported: int
    rejected: list[RejectedRow]


def _format_ts(value: Any) -> str:
    if isinstance(value, datetime):
        return to_utc_iso(value)
    return str(value)


@router.get("/overview", response_model=AdminOverviewResponse)
def admin_overview(
    _admin: AdminDep,
    conn: ConnDep,
    hide_fixtures: Annotated[bool, Query()] = True,
) -> AdminOverviewResponse:
    """Return DB-computed guardrail, approval, and latency overview counts."""
    row = conn.execute(
        """
        SELECT
            (
                SELECT COUNT(*)
                FROM proposals AS pr
                JOIN artisans AS art ON art.id = pr.artisan_id
                LEFT JOIN pieces AS pc
                    ON pc.id = pr.piece_id AND pc.artisan_id = pr.artisan_id
                WHERE (%s = FALSE OR (
                    art.is_fixture = FALSE AND COALESCE(pc.is_fixture, FALSE) = FALSE
                ))
            ) AS proposals_total,
            (
                SELECT COUNT(*)
                FROM proposals AS pr
                JOIN artisans AS art ON art.id = pr.artisan_id
                LEFT JOIN pieces AS pc
                    ON pc.id = pr.piece_id AND pc.artisan_id = pr.artisan_id
                WHERE pr.status = 'approved'
                  AND (%s = FALSE OR (
                      art.is_fixture = FALSE AND COALESCE(pc.is_fixture, FALSE) = FALSE
                  ))
                  AND EXISTS (
                      SELECT 1
                      FROM approvals AS ap
                      WHERE ap.proposal_id = pr.id
                        AND ap.artisan_id = pr.artisan_id
                        AND ap.decision = 'HAAN'
                        AND ap.payload_hash = pr.payload_hash
                        AND ap.created_at <= COALESCE(pr.decided_at, now())
                  )
            ) AS proposals_approved_before_execution,
            (
                SELECT COUNT(*)
                FROM pieces AS pc
                JOIN artisans AS art ON art.id = pc.artisan_id
                WHERE pc.stage IN ('APPROVED', 'PUBLISHED', 'SOLD')
                  AND (%s = FALSE OR (pc.is_fixture = FALSE AND art.is_fixture = FALSE))
                  AND NOT EXISTS (
                      SELECT 1
                      FROM proposals AS pr
                      JOIN approvals AS ap
                        ON ap.proposal_id = pr.id
                       AND ap.artisan_id = pr.artisan_id
                       AND ap.decision = 'HAAN'
                       AND ap.payload_hash = pr.payload_hash
                      WHERE pr.piece_id = pc.id
                        AND pr.artisan_id = pc.artisan_id
                        AND pr.status = 'approved'
                        AND pr.kind = CASE pc.stage
                            WHEN 'APPROVED' THEN 'price'
                            WHEN 'PUBLISHED' THEN 'publish'
                            WHEN 'SOLD' THEN 'order_accept'
                        END
                  )
            ) AS executions_without_matching_haan,
            (
                SELECT COUNT(*)
                FROM agent_events AS ev
                JOIN artisans AS art ON art.id = ev.artisan_id
                WHERE ev.metadata->>'blocked' = 'below_floor'
                  AND (%s = FALSE OR art.is_fixture = FALSE)
            ) AS below_floor_blocked,
            (
                SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY ev.latency_ms)
                FROM agent_events AS ev
                JOIN artisans AS art ON art.id = ev.artisan_id
                WHERE ev.latency_ms IS NOT NULL
                  AND (%s = FALSE OR art.is_fixture = FALSE)
            ) AS median_reply_ms
        """,
        (hide_fixtures, hide_fixtures, hide_fixtures, hide_fixtures, hide_fixtures),
    ).fetchone()
    if row is None:
        raise RuntimeError("Failed to read admin overview metrics.")

    median_raw = row.get("median_reply_ms")
    median_val = float(median_raw) if median_raw is not None else None
    return AdminOverviewResponse(
        proposals_total=int(row["proposals_total"]),
        proposals_approved_before_execution=int(row["proposals_approved_before_execution"]),
        executions_without_matching_haan=int(row["executions_without_matching_haan"]),
        below_floor_blocked=int(row["below_floor_blocked"]),
        median_reply_ms=median_val,
        fixtures_hidden=hide_fixtures,
    )


@router.get("/approvals", response_model=AdminApprovalListResponse)
def admin_approvals(
    _admin: AdminDep,
    conn: ConnDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    cursor: Annotated[str | None, Query()] = None,
    hide_fixtures: Annotated[bool, Query()] = True,
) -> AdminApprovalListResponse:
    """List append-only approval decisions joined with proposals and artisans."""
    clauses: list[str] = ["1=1"]
    params: list[Any] = []
    if hide_fixtures:
        clauses.append("art.is_fixture = FALSE")
        clauses.append("COALESCE(pc.is_fixture, FALSE) = FALSE")

    if cursor and cursor.strip():
        cursor_ts, cursor_id = decode_cursor(cursor.strip())
        clauses.append("(a.created_at, a.id) < (%s, %s)")
        params.extend([cursor_ts, cursor_id])

    params.append(limit + 1)
    stmt = (
        "SELECT "
        "a.id, a.artisan_id, a.proposal_id, a.payload_hash, a.decision, "
        "a.utterance_native, a.channel, a.created_at, "
        "p.piece_id, p.kind, p.payload, p.status AS proposal_status, p.spoken_summary, "
        "art.name_en AS artisan_name_en, art.name_native AS artisan_name_native, "
        "art.phone AS artisan_phone, pc.title AS piece_title "
        "FROM approvals AS a "
        "JOIN proposals AS p ON p.id = a.proposal_id AND p.artisan_id = a.artisan_id "
        "JOIN artisans AS art ON art.id = a.artisan_id "
        "LEFT JOIN pieces AS pc ON pc.id = p.piece_id AND pc.artisan_id = p.artisan_id "
        "WHERE "
        + " AND ".join(clauses)
        + " ORDER BY a.created_at DESC, a.id DESC LIMIT %s"
    )
    rows = conn.execute(stmt, tuple(params)).fetchall()
    has_more = len(rows) > limit
    page_rows = rows[:limit]
    next_cursor = (
        encode_cursor(page_rows[-1]["created_at"], page_rows[-1]["id"])
        if has_more and page_rows
        else None
    )

    items = [
        AdminApprovalItem(
            id=str(row["id"]),
            artisan_id=str(row["artisan_id"]),
            artisan_name=row.get("artisan_name_en") or row.get("artisan_name_native"),
            phone_masked=mask_phone(str(row["artisan_phone"])),
            proposal_id=str(row["proposal_id"]),
            piece_id=str(row["piece_id"]) if row.get("piece_id") is not None else None,
            piece_title=row.get("piece_title"),
            kind=str(row["kind"]),
            payload=dict(row.get("payload") or {}),
            payload_hash=str(row["payload_hash"]),
            proposal_status=str(row["proposal_status"]),
            spoken_summary=str(row["spoken_summary"]),
            decision=str(row["decision"]),
            utterance_native=row.get("utterance_native"),
            channel=str(row["channel"]),
            created_at=_format_ts(row["created_at"]),
        )
        for row in page_rows
    ]
    return AdminApprovalListResponse(items=items, next_cursor=next_cursor)


@router.get("/artisans", response_model=AdminArtisanListResponse)
def admin_artisans(
    _admin: AdminDep,
    conn: ConnDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    cursor: Annotated[str | None, Query()] = None,
    hide_fixtures: Annotated[bool, Query()] = True,
) -> AdminArtisanListResponse:
    """List artisans with piece counts for the admin console."""
    clauses: list[str] = ["1=1"]
    params: list[Any] = []
    if hide_fixtures:
        clauses.append("art.is_fixture = FALSE")

    if cursor and cursor.strip():
        cursor_ts, cursor_id = decode_cursor(cursor.strip())
        clauses.append("(art.created_at, art.id) < (%s, %s)")
        params.extend([cursor_ts, cursor_id])

    params.append(limit + 1)
    stmt = (
        "SELECT "
        "art.*, "
        "COUNT(pc.id) AS pieces_count, "
        "COUNT(pc.id) FILTER (WHERE pc.stage = 'PUBLISHED') AS published_count "
        "FROM artisans AS art "
        "LEFT JOIN pieces AS pc ON pc.artisan_id = art.id "
        "WHERE "
        + " AND ".join(clauses)
        + " GROUP BY art.id "
        + " ORDER BY art.created_at DESC, art.id DESC LIMIT %s"
    )
    rows = conn.execute(stmt, tuple(params)).fetchall()
    has_more = len(rows) > limit
    page_rows = rows[:limit]
    next_cursor = (
        encode_cursor(page_rows[-1]["created_at"], page_rows[-1]["id"])
        if has_more and page_rows
        else None
    )

    items = [
        AdminArtisanItem(
            id=str(row["id"]),
            phone_masked=mask_phone(str(row["phone"])),
            name_native=row.get("name_native"),
            name_en=row.get("name_en"),
            locale=str(row.get("locale") or "hi-IN"),
            village=row.get("village"),
            cluster=row.get("cluster"),
            craft=row.get("craft"),
            looms=int(row.get("looms") or 1),
            wage_rate_inr_hr=decimal_str(row.get("wage_rate_inr_hr", "75.00")) or "75",
            onboarded=compute_onboarded(row),
            is_fixture=bool(row.get("is_fixture", False)),
            pieces_count=int(row.get("pieces_count") or 0),
            published_count=int(row.get("published_count") or 0),
            created_at=_format_ts(row["created_at"]),
        )
        for row in page_rows
    ]
    return AdminArtisanListResponse(items=items, next_cursor=next_cursor)


@router.get("/agent-trace", response_model=AdminAgentTraceResponse)
def admin_agent_trace(
    _admin: AdminDep,
    conn: ConnDep,
    turn_id: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    cursor: Annotated[str | None, Query()] = None,
) -> AdminAgentTraceResponse:
    """Return agent execution trace events optionally filtered by turn_id."""
    clauses: list[str] = ["1=1"]
    params: list[Any] = []
    if turn_id and turn_id.strip():
        clauses.append("ev.metadata->>'turn_id' = %s")
        params.append(turn_id.strip())
    if cursor and cursor.strip():
        cursor_ts, cursor_id = decode_cursor(cursor.strip())
        clauses.append("(ev.created_at, ev.id) < (%s, %s)")
        params.extend([cursor_ts, cursor_id])

    params.append(limit + 1)
    stmt = (
        "SELECT ev.id, ev.artisan_id, ev.session_id, ev.piece_id, ev.agent_name, "
        "ev.latency_ms, ev.tokens, ev.metadata, ev.created_at "
        "FROM agent_events AS ev "
        "WHERE "
        + " AND ".join(clauses)
        + " ORDER BY ev.created_at DESC, ev.id DESC LIMIT %s"
    )
    rows = conn.execute(stmt, tuple(params)).fetchall()
    has_more = len(rows) > limit
    page_rows = rows[:limit]
    next_cursor = (
        encode_cursor(page_rows[-1]["created_at"], page_rows[-1]["id"])
        if has_more and page_rows
        else None
    )

    items = [
        AdminAgentTraceItem(
            id=str(row["id"]),
            artisan_id=str(row["artisan_id"]),
            session_id=str(row["session_id"]) if row.get("session_id") is not None else None,
            piece_id=str(row["piece_id"]) if row.get("piece_id") is not None else None,
            agent_name=str(row["agent_name"]),
            latency_ms=int(row["latency_ms"]) if row.get("latency_ms") is not None else None,
            tokens=int(row["tokens"]) if row.get("tokens") is not None else None,
            metadata=dict(row.get("metadata") or {}),
            created_at=_format_ts(row["created_at"]),
        )
        for row in page_rows
    ]
    return AdminAgentTraceResponse(items=items, next_cursor=next_cursor)


def _validate_comparable_row(raw: dict[str, Any]) -> tuple[dict[str, Any] | None, str | None]:
    if None in raw:
        return None, "Row has extra columns beyond CSV header"

    craft = (raw.get("craft") or "").strip()
    if not craft:
        return None, "craft is required"

    material = (raw.get("material") or "").strip()
    if not material:
        return None, "material is required"

    source = (raw.get("source") or "").strip()
    if not source:
        return None, "source is required"

    raw_price = (raw.get("price_inr") or "").strip()
    if not raw_price:
        return None, "price_inr is required"
    try:
        price = Decimal(raw_price)
    except (InvalidOperation, ValueError):
        return None, f"Invalid decimal price_inr: {raw_price!r}"
    if not price.is_finite() or price <= 0:
        return None, "price_inr must be a finite positive number"

    raw_date = (raw.get("observed_at") or "").strip()
    if not raw_date:
        return None, "observed_at is required"
    try:
        observed_at = date.fromisoformat(raw_date)
    except ValueError:
        return None, f"Invalid ISO date observed_at: {raw_date!r}"

    raw_size = (raw.get("size") or "").strip()
    size = raw_size or None

    raw_url = (raw.get("source_url") or "").strip()
    if raw_url and not (raw_url.startswith("https://") or raw_url.startswith("http://")):
        return None, "source_url must start with http:// or https://"
    source_url = raw_url or None

    return (
        {
            "craft": craft,
            "material": material,
            "size": size,
            "price_inr": price,
            "source": source,
            "source_url": source_url,
            "observed_at": observed_at,
        },
        None,
    )


@router.post("/comparables/import", response_model=ComparablesImportResponse)
async def import_comparables_csv(
    admin: AdminDep,
    conn: ConnDep,
    file: Annotated[UploadFile, File()],
) -> ComparablesImportResponse:
    """Validate and import market comparables from a CSV upload row by row."""
    raw_bytes = await file.read(_MAX_CSV_BYTES + 1)
    if len(raw_bytes) > _MAX_CSV_BYTES:
        raise api_error(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "validation_error",
            f"CSV upload exceeds {_MAX_CSV_BYTES} bytes",
        )
    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise api_error(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "validation_error",
            "CSV file must be UTF-8 encoded",
        ) from exc

    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise api_error(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "validation_error",
            "CSV file is missing a header row",
        )

    normalized_headers = [name.strip() for name in reader.fieldnames]
    reader.fieldnames = normalized_headers
    missing = sorted(_REQUIRED_CSV_COLUMNS - set(normalized_headers))
    if missing:
        raise api_error(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "validation_error",
            "CSV header is missing required columns",
            details={"missing_columns": missing},
        )

    imported = 0
    rejected: list[RejectedRow] = []
    for row_num, raw_row in enumerate(reader, start=1):
        parsed, reason = _validate_comparable_row(raw_row)
        if reason is not None or parsed is None:
            rejected.append(RejectedRow(row=row_num, reason=reason or "Invalid row"))
            continue
        comparables.insert_row(
            conn,
            craft=parsed["craft"],
            material=parsed["material"],
            size=parsed["size"],
            price_inr=parsed["price_inr"],
            source=parsed["source"],
            source_url=parsed["source_url"],
            observed_at=parsed["observed_at"],
            imported_by=UUID(str(admin.id)),
            is_fixture=False,
        )
        imported += 1

    return ComparablesImportResponse(imported=imported, rejected=rejected)


def _finish_sync_gen(gen: Any) -> None:
    try:
        next(gen, None)
    finally:
        gen.close()


async def _finish_async_gen(agen: Any) -> None:
    try:
        await anext(agen, None)
    finally:
        await agen.aclose()


async def _resolve_dep(provider: Any, *args: Any, stack: ExitStack) -> Any:
    result = provider(*args)
    if inspect.isgenerator(result):
        value = next(result)
        stack.callback(_finish_sync_gen, result)
        return value
    if inspect.isasyncgen(result):
        value = await anext(result)
        return (value, result)
    if hasattr(result, "__enter__") and hasattr(result, "__exit__"):
        return stack.enter_context(result)
    if inspect.isawaitable(result):
        return await result
    return result


@health_router.get("/readyz")
async def readyz(request: Request) -> JSONResponse:
    """Verify db, redis, and storage readiness; return 503 if any check fails."""
    overrides = request.app.dependency_overrides
    settings_fn = overrides.get(get_settings, get_settings)
    conn_fn = overrides.get(get_conn, get_conn)
    redis_fn = overrides.get(get_redis, get_redis)
    storage_fn = overrides.get(get_storage, get_storage)
    s3_client_fn = overrides.get(get_s3_client, get_s3_client)

    checks: dict[str, str] = {"db": "error", "redis": "error", "storage": "error"}

    try:
        settings = settings_fn()
    except Exception:
        settings = get_settings()

    with ExitStack() as stack:
        try:
            conn = await _resolve_dep(conn_fn, stack=stack)
            conn.execute("SELECT 1").fetchone()
            checks["db"] = "ok"
        except Exception:
            checks["db"] = "error"

        redis_gen = None
        try:
            sig = inspect.signature(redis_fn)
            redis_args = (settings,) if sig.parameters else ()
            resolved = await _resolve_dep(redis_fn, *redis_args, stack=stack)
            if (
                isinstance(resolved, tuple)
                and len(resolved) == 2
                and inspect.isasyncgen(resolved[1])
            ):
                redis_client, redis_gen = resolved
            else:
                redis_client = resolved
            await redis_client.ping()
            checks["redis"] = "ok"
        except Exception:
            checks["redis"] = "error"
        finally:
            if redis_gen is not None:
                await _finish_async_gen(redis_gen)

        try:
            if storage_fn is get_storage:
                s3_sig = inspect.signature(s3_client_fn)
                s3_args = (settings,) if s3_sig.parameters else ()
                s3_client = await _resolve_dep(s3_client_fn, *s3_args, stack=stack)
                storage = get_storage(settings, s3_client)
            else:
                sig = inspect.signature(storage_fn)
                storage_args = (settings,) if sig.parameters else ()
                storage = await _resolve_dep(storage_fn, *storage_args, stack=stack)
            await storage.head(
                "00000000-0000-0000-0000-000000000000",
                "artisans/00000000-0000-0000-0000-000000000000/audio/readyz.probe",
            )
            checks["storage"] = "ok"
        except Exception:
            checks["storage"] = "error"

    if all(status_val == "ok" for status_val in checks.values()):
        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content={"status": "ok", "checks": checks},
        )

    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={
            "error": {
                "code": "upstream_unavailable",
                "message": "One or more backing services are unavailable",
                "details": {"checks": checks},
            }
        },
    )
