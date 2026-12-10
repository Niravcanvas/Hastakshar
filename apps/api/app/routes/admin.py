from __future__ import annotations

import csv
import inspect
import io
from contextlib import ExitStack
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, File, Query, Request, UploadFile, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app.agents.base import PROPOSAL_TTL
from app.db.repos import admin as admin_repo
from app.db.repos import comparables
from app.deps import (
    AdminDep,
    ConnDep,
    SettingsDep,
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
    load_provenance_public_key,
    mask_phone,
)
from app.domain import pricing as pricing_domain
from app.domain import provenance as provenance_domain
from app.domain.canonical import to_utc_iso

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])
health_router = APIRouter(tags=["health"])

_MAX_CSV_BYTES = 5 * 1024 * 1024
_REQUIRED_CSV_COLUMNS = frozenset({"craft", "material", "price_inr", "source", "observed_at"})
_MAX_RECORDING_SECONDS = 25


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


def _mask_contact(value: str) -> str:
    if "@" in value:
        local, _, domain = value.partition("@")
        return f"{local[:1]}***@{domain}"
    if value.startswith("+") or sum(ch.isdigit() for ch in value) >= 6:
        return mask_phone(value)
    if len(value) <= 2:
        return value[:1] + "*" * (len(value) - 1)
    return f"{value[:2]}{'*' * min(4, len(value) - 2)}"


def _mask_buyer(value: str | None) -> str | None:
    """Mask a stored buyer, which is either a bare value or "name (contact)"."""
    stripped = (value or "").strip()
    if not stripped:
        return None
    name, sep, contact = stripped.rpartition(" (")
    if sep and contact.endswith(")"):
        return f"{_mask_contact(name)} ({_mask_contact(contact[:-1].strip())})"
    return _mask_contact(stripped)


def _optional_cursor(cursor: str | None) -> tuple[datetime | None, UUID | None]:
    if cursor and cursor.strip():
        return decode_cursor(cursor.strip())
    return None, None


def _paginate_rows(
    rows: list[dict[str, Any]],
    limit: int,
    ts_key: str,
    id_key: str = "id",
) -> tuple[list[dict[str, Any]], str | None]:
    has_more = len(rows) > limit
    page = rows[:limit]
    next_cursor = (
        encode_cursor(page[-1][ts_key], page[-1][id_key]) if has_more and page else None
    )
    return page, next_cursor


class AdminArtisanActivity(BaseModel):
    """Recent agent event entry on an artisan detail page."""

    id: str
    time: str
    summary: str


class AdminArtisanPieceRow(BaseModel):
    """Compact piece summary on an artisan detail page."""

    id: str
    title: str | None
    stage: str
    price_inr: str | None


class AdminArtisanDetailResponse(AdminArtisanItem):
    """Detailed artisan view for the admin console."""

    cluster_native: str | None
    days_per_piece_default: int
    proposals_answered: int
    proposals_total: int
    orders_count: int
    card_scans_count: int
    recent_activity: list[AdminArtisanActivity]
    pieces: list[AdminArtisanPieceRow]


@router.get("/artisans/{artisan_id}", response_model=AdminArtisanDetailResponse)
def admin_artisan_detail(
    artisan_id: UUID,
    _admin: AdminDep,
    conn: ConnDep,
) -> AdminArtisanDetailResponse:
    """Return detailed artisan profile, piece list, and recent agent activity."""
    row = admin_repo.admin_get_artisan_detail(conn, artisan_id)
    if row is None:
        raise api_error(status.HTTP_404_NOT_FOUND, "not_found", "Artisan not found")

    pieces = [
        AdminArtisanPieceRow(
            id=str(pc["id"]),
            title=pc.get("title"),
            stage=str(pc["stage"]),
            price_inr=decimal_str(pc.get("price_inr")),
        )
        for pc in admin_repo.admin_artisan_pieces(conn, artisan_id)
    ]
    activity_rows = admin_repo.admin_artisan_recent_activity(conn, artisan_id)
    recent_activity = [
        AdminArtisanActivity(
            id=str(ev["id"]),
            time=_format_ts(ev["created_at"]),
            summary=str(ev.get("output_text") or ev.get("input_text") or ev["agent_name"]),
        )
        for ev in activity_rows
    ]
    return AdminArtisanDetailResponse(
        id=str(row["id"]),
        phone_masked=mask_phone(str(row["phone"])),
        name_native=row.get("name_native"),
        name_en=row.get("name_en"),
        locale=str(row.get("locale") or "hi-IN"),
        village=row.get("village"),
        cluster=row.get("cluster"),
        cluster_native=row.get("cluster_native"),
        craft=row.get("craft"),
        looms=int(row.get("looms") or 1),
        days_per_piece_default=int(row.get("days_per_piece_default") or 5),
        wage_rate_inr_hr=decimal_str(row.get("wage_rate_inr_hr", "75.00")) or "75",
        onboarded=compute_onboarded(row),
        is_fixture=bool(row.get("is_fixture", False)),
        pieces_count=int(row.get("pieces_count") or 0),
        published_count=int(row.get("published_count") or 0),
        proposals_answered=int(row.get("proposals_answered") or 0),
        proposals_total=int(row.get("proposals_total") or 0),
        orders_count=int(row.get("orders_count") or 0),
        card_scans_count=int(row.get("card_scans_count") or 0),
        recent_activity=recent_activity,
        pieces=pieces,
        created_at=_format_ts(row["created_at"]),
    )


class AdminPieceRow(BaseModel):
    """Piece summary row in the admin pieces table."""

    id: str
    title: str | None
    artisan_id: str
    artisan_name: str | None
    stage: str
    truth_lock_passed: bool
    truth_lock_status: str
    cost_floor_inr: str | None
    price_inr: str | None
    updated_at: str


class AdminPieceListResponse(BaseModel):
    """Paginated list of pieces for admin inspection."""

    items: list[AdminPieceRow]
    next_cursor: str | None


def _compute_truth_lock_status(row: dict[str, Any]) -> str:
    if bool(row.get("truth_lock_passed", False)):
        return "passed"
    claims = row.get("claims") or []
    if any(not (c.get("evidence") or []) for c in claims if isinstance(c, dict)):
        return "held"
    return "pending"


@router.get("/pieces", response_model=AdminPieceListResponse)
def admin_pieces(
    _admin: AdminDep,
    conn: ConnDep,
    stage: Annotated[str | None, Query()] = None,
    q: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    cursor: Annotated[str | None, Query()] = None,
    hide_fixtures: Annotated[bool, Query()] = True,
) -> AdminPieceListResponse:
    """List pieces across artisans with Truth-Lock status and pricing summary."""
    cursor_ts, cursor_id = _optional_cursor(cursor)
    rows = admin_repo.admin_list_pieces(
        conn,
        stage=stage,
        q=q,
        hide_fixtures=hide_fixtures,
        cursor_ts=cursor_ts,
        cursor_id=cursor_id,
        limit=limit,
    )
    page, next_cursor = _paginate_rows(rows, limit, "updated_at")
    items = [
        AdminPieceRow(
            id=str(row["id"]),
            title=row.get("title"),
            artisan_id=str(row["artisan_id"]),
            artisan_name=row.get("artisan_name_en") or row.get("artisan_name_native"),
            stage=str(row["stage"]),
            truth_lock_passed=bool(row.get("truth_lock_passed", False)),
            truth_lock_status=_compute_truth_lock_status(row),
            cost_floor_inr=decimal_str(row.get("cost_floor_inr")),
            price_inr=decimal_str(row.get("price_inr")),
            updated_at=_format_ts(row["updated_at"]),
        )
        for row in page
    ]
    return AdminPieceListResponse(items=items, next_cursor=next_cursor)


class AdminPieceClaim(BaseModel):
    """Truth-Lock claim with evidence status."""

    attribute: str
    value: str
    evidence_label: str | None
    evidence: list[str]
    listed: bool


class AdminPiecePhoto(BaseModel):
    """Photo metadata on an admin piece detail view."""

    key: str
    sha256: str
    passed_quality: bool | None


class AdminPieceProposalHistory(BaseModel):
    """Proposal and decision history entry for a piece."""

    id: str
    time: str
    terms: str
    answer: str


class AdminPieceProvenanceSummary(BaseModel):
    """Provenance signature summary for a piece."""

    signed: bool
    key_id: str | None
    signed_at: str | None
    summary: str | None


class AdminPieceDetailResponse(BaseModel):
    """Full piece audit detail for the admin console."""

    id: str
    title: str | None
    artisan_id: str
    artisan_name: str | None
    stage: str
    truth_lock_passed: bool
    claims: list[AdminPieceClaim]
    story_native: str | None
    story_en: str | None
    craft_terms: list[str]
    photos_count: int
    photos: list[AdminPiecePhoto]
    material_inr: str | None
    labour_detail: str | None
    labour_inr: str | None
    overheads_inr: str | None
    cost_floor_inr: str | None
    market_band: dict[str, Any] | None
    price_inr: str | None
    proposal_history: list[AdminPieceProposalHistory]
    provenance_record: AdminPieceProvenanceSummary | None


@router.get("/pieces/{piece_id}", response_model=AdminPieceDetailResponse)
def admin_piece_detail(
    piece_id: UUID,
    _admin: AdminDep,
    conn: ConnDep,
) -> AdminPieceDetailResponse:
    """Return full Truth-Lock claims, pricing breakdown, proposals, and provenance for a piece."""
    row = admin_repo.admin_get_piece_detail(conn, piece_id)
    if row is None:
        raise api_error(status.HTTP_404_NOT_FOUND, "not_found", "Piece not found")

    raw_claims = [c for c in (row.get("claims") or []) if isinstance(c, dict)]
    claims = []
    for c in raw_claims:
        ev_list = [str(e) for e in (c.get("evidence") or []) if str(e).strip()]
        claims.append(
            AdminPieceClaim(
                attribute=str(c.get("attribute") or ""),
                value=str(c.get("value") or ""),
                evidence_label=", ".join(ev_list) if ev_list else None,
                evidence=ev_list,
                listed=bool(ev_list),
            )
        )

    raw_photos = [p for p in (row.get("photos") or []) if isinstance(p, dict) and "key" in p]
    photos = [
        AdminPiecePhoto(
            key=str(p["key"]),
            sha256=str(p.get("sha256") or ""),
            passed_quality=(
                bool(p["passed_quality"]) if p.get("passed_quality") is not None else None
            ),
        )
        for p in raw_photos
    ]

    cost_inputs = row.get("cost_inputs") or {}
    mat_raw = cost_inputs.get("materials_inr")
    fin_raw = cost_inputs.get("finishing_inr")
    hours_raw = cost_inputs.get("loom_hours")
    ovh_raw = cost_inputs.get("overhead_inr")
    wage_raw = row.get("artisan_wage_rate_inr_hr")

    material_inr = None
    if mat_raw is not None or fin_raw is not None:
        mat_dec = Decimal(str(mat_raw or 0)) + Decimal(str(fin_raw or 0))
        material_inr = decimal_str(mat_dec)

    labour_inr = None
    labour_detail = None
    if hours_raw is not None and wage_raw is not None:
        hours_dec = Decimal(str(hours_raw))
        wage_dec = Decimal(str(wage_raw))
        labour_inr = decimal_str(pricing_domain.ceil_inr(hours_dec * wage_dec))
        labour_detail = f"{decimal_str(hours_dec)}h @ ₹{decimal_str(wage_dec)}/hr"

    overheads_inr = decimal_str(ovh_raw) if ovh_raw is not None else None

    raw_band = row.get("market_band") or {}
    market_band = (
        {
            "min": decimal_str(raw_band["min"]) or "0",
            "median": decimal_str(raw_band["median"]) or "0",
            "p90": decimal_str(raw_band["p90"]) or "0",
            "n": int(raw_band["n"]),
        }
        if isinstance(raw_band, dict)
        and all(k in raw_band for k in ("min", "median", "p90", "n"))
        else None
    )

    proposal_history = [
        AdminPieceProposalHistory(
            id=str(pr["id"]),
            time=_format_ts(pr["created_at"]),
            terms=str(pr["spoken_summary"]),
            answer=str(pr.get("latest_decision") or pr["status"]),
        )
        for pr in admin_repo.admin_piece_proposals(conn, piece_id)
    ]

    prov = admin_repo.admin_piece_latest_provenance(conn, piece_id)
    provenance_record = (
        AdminPieceProvenanceSummary(
            signed=True,
            key_id=str(prov["key_id"]),
            signed_at=_format_ts(prov["created_at"]),
            summary=f"Signed with Ed25519 key {prov['key_id']}",
        )
        if prov is not None
        else None
    )

    return AdminPieceDetailResponse(
        id=str(row["id"]),
        title=row.get("title"),
        artisan_id=str(row["artisan_id"]),
        artisan_name=row.get("artisan_name_en") or row.get("artisan_name_native"),
        stage=str(row["stage"]),
        truth_lock_passed=bool(row.get("truth_lock_passed", False)),
        claims=claims,
        story_native=row.get("story_native"),
        story_en=row.get("story_en"),
        craft_terms=[str(t) for t in (row.get("craft_terms") or [])],
        photos_count=len(photos),
        photos=photos,
        material_inr=material_inr,
        labour_detail=labour_detail,
        labour_inr=labour_inr,
        overheads_inr=overheads_inr,
        cost_floor_inr=decimal_str(row.get("cost_floor_inr")),
        market_band=market_band,
        price_inr=decimal_str(row.get("price_inr")),
        proposal_history=proposal_history,
        provenance_record=provenance_record,
    )


class AdminHeldClaimItem(BaseModel):
    """Unsupported claim held by Truth-Lock."""

    id: str
    piece_id: str
    piece_title: str | None
    artisan_id: str
    artisan_name: str | None
    attribute: str
    value: str
    reason: str
    created_at: str


class AdminClaimsResponse(BaseModel):
    """Truth-Lock held claims summary and paginated items."""

    pieces_held: int
    claims_without_evidence: int
    published_with_unsupported: int
    items: list[AdminHeldClaimItem]
    next_cursor: str | None


@router.get("/claims", response_model=AdminClaimsResponse)
def admin_claims(
    _admin: AdminDep,
    conn: ConnDep,
    evidence: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    cursor: Annotated[str | None, Query()] = None,
    hide_fixtures: Annotated[bool, Query()] = True,
) -> AdminClaimsResponse:
    """List claims without supporting evidence held by Truth-Lock."""
    cursor_ts, cursor_id = _optional_cursor(cursor)
    piece_rows = admin_repo.admin_list_pieces_with_claims(conn, hide_fixtures=hide_fixtures)

    pieces_held = 0
    claims_without_evidence = 0
    published_with_unsupported = 0
    all_held: list[tuple[datetime, UUID, AdminHeldClaimItem]] = []

    for row in piece_rows:
        raw_claims = [c for c in (row.get("claims") or []) if isinstance(c, dict)]
        unsupported = [c for c in raw_claims if not (c.get("evidence") or [])]
        if unsupported:
            pieces_held += 1
            claims_without_evidence += len(unsupported)
            if row.get("stage") == "PUBLISHED":
                published_with_unsupported += 1

        target_claims = raw_claims if evidence == "all" else unsupported
        for idx, claim in enumerate(target_claims):
            if cursor_ts is not None and cursor_id is not None:
                if (row["updated_at"], str(row["id"])) >= (cursor_ts, str(cursor_id)):
                    continue
            all_held.append(
                (
                    row["updated_at"],
                    row["id"],
                    AdminHeldClaimItem(
                        id=f"{row['id']}:{idx}",
                        piece_id=str(row["id"]),
                        piece_title=row.get("title"),
                        artisan_id=str(row["artisan_id"]),
                        artisan_name=row.get("artisan_name_en") or row.get("artisan_name_native"),
                        attribute=str(claim.get("attribute") or ""),
                        value=str(claim.get("value") or ""),
                        reason="No supporting photo, measurement, or transcript evidence",
                        created_at=_format_ts(row["updated_at"]),
                    ),
                )
            )

    end = min(limit, len(all_held))
    # The cursor is per piece, so a page never splits one piece's claims.
    while 0 < end < len(all_held) and all_held[end][1] == all_held[end - 1][1]:
        end += 1
    has_more = len(all_held) > end
    page = all_held[:end]
    next_cursor = encode_cursor(page[-1][0], page[-1][1]) if has_more and page else None
    return AdminClaimsResponse(
        pieces_held=pieces_held,
        claims_without_evidence=claims_without_evidence,
        published_with_unsupported=published_with_unsupported,
        items=[entry[2] for entry in page],
        next_cursor=next_cursor,
    )


class AdminProvenanceRecordItem(BaseModel):
    """Provenance signature audit row."""

    piece_id: str
    piece_title: str | None
    artisan_name: str | None
    signed_at: str
    key_id: str
    check_status: str
    scans: int


class AdminSigningKeyInfo(BaseModel):
    """Active Ed25519 verification key metadata."""

    active_key_id: str | None
    algorithm: str
    public_key_path: str | None


class AdminDailyScanCount(BaseModel):
    """Daily QR scan count."""

    day: str
    count: int


class AdminProvenanceResponse(BaseModel):
    """Provenance audit list with key info and recent QR scan counts."""

    items: list[AdminProvenanceRecordItem]
    signing_key: AdminSigningKeyInfo
    scans_last_4_days: list[AdminDailyScanCount]
    next_cursor: str | None


@router.get("/provenance", response_model=AdminProvenanceResponse)
def admin_provenance(
    _admin: AdminDep,
    conn: ConnDep,
    settings: SettingsDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    cursor: Annotated[str | None, Query()] = None,
    hide_fixtures: Annotated[bool, Query()] = True,
) -> AdminProvenanceResponse:
    """List signed provenance records and verify signatures against the active public key."""
    cursor_ts, cursor_id = _optional_cursor(cursor)
    rows = admin_repo.admin_list_provenance(
        conn,
        hide_fixtures=hide_fixtures,
        cursor_ts=cursor_ts,
        cursor_id=cursor_id,
        limit=limit,
    )
    page, next_cursor = _paginate_rows(rows, limit, "created_at")
    pub_key = load_provenance_public_key(settings)
    active_kid = provenance_domain.key_id(pub_key) if pub_key is not None else None

    items: list[AdminProvenanceRecordItem] = []
    for row in page:
        if pub_key is None:
            check_status = "key_unconfigured"
        elif active_kid == str(row["key_id"]) and provenance_domain.verify(
            row["record"], str(row["signature"]), pub_key
        ):
            check_status = "verified"
        else:
            check_status = "mismatch"
        items.append(
            AdminProvenanceRecordItem(
                piece_id=str(row["piece_id"]),
                piece_title=row.get("piece_title"),
                artisan_name=row.get("artisan_name_en") or row.get("artisan_name_native"),
                signed_at=_format_ts(row["created_at"]),
                key_id=str(row["key_id"]),
                check_status=check_status,
                scans=int(row.get("scans") or 0),
            )
        )

    scan_rows = admin_repo.admin_qr_scans_last_4_days(conn, hide_fixtures=hide_fixtures)
    scans_last_4_days = [
        AdminDailyScanCount(day=str(r["day"]), count=int(r["count"])) for r in scan_rows
    ]
    key_path = Path(settings.provenance_key_path).name if settings.provenance_key_path else None
    return AdminProvenanceResponse(
        items=items,
        signing_key=AdminSigningKeyInfo(
            active_key_id=active_kid,
            algorithm="Ed25519",
            public_key_path=key_path,
        ),
        scans_last_4_days=scans_last_4_days,
        next_cursor=next_cursor,
    )


class AdminOrderItem(BaseModel):
    """Order row for admin inspection with masked buyer identity."""

    id: str
    piece_id: str
    piece_title: str | None
    artisan_name: str | None
    buyer_masked: str | None
    buyer: str | None
    amount_inr: str
    channel: str
    status: str
    updated_at: str
    created_at: str


class AdminOrderListResponse(BaseModel):
    """Paginated list of orders."""

    items: list[AdminOrderItem]
    next_cursor: str | None


@router.get("/orders", response_model=AdminOrderListResponse)
def admin_orders(
    _admin: AdminDep,
    conn: ConnDep,
    order_status: Annotated[str | None, Query(alias="status")] = None,
    q: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    cursor: Annotated[str | None, Query()] = None,
    hide_fixtures: Annotated[bool, Query()] = True,
) -> AdminOrderListResponse:
    """List orders across artisans with masked buyer information."""
    cursor_ts, cursor_id = _optional_cursor(cursor)
    rows = admin_repo.admin_list_orders(
        conn,
        order_status=order_status,
        q=q,
        hide_fixtures=hide_fixtures,
        cursor_ts=cursor_ts,
        cursor_id=cursor_id,
        limit=limit,
    )
    page, next_cursor = _paginate_rows(rows, limit, "created_at")
    items = []
    for row in page:
        masked = _mask_buyer(row.get("buyer"))
        items.append(
            AdminOrderItem(
                id=str(row["id"]),
                piece_id=str(row["piece_id"]),
                piece_title=row.get("piece_title"),
                artisan_name=row.get("artisan_name_en") or row.get("artisan_name_native"),
                buyer_masked=masked,
                buyer=masked,
                amount_inr=decimal_str(row["amount_inr"]) or "0",
                channel=str(row["channel"]),
                status=str(row["status"]),
                updated_at=_format_ts(row["updated_at"]),
                created_at=_format_ts(row["created_at"]),
            )
        )
    return AdminOrderListResponse(items=items, next_cursor=next_cursor)


class AdminInquiryItem(BaseModel):
    """Bulk inquiry row with capacity and bulk floor checks."""

    id: str
    buyer_name: str
    piece_id: str
    piece_title: str | None
    qty: int
    offered_unit_price_inr: str
    requested_days: int
    status: str
    looms: int | None
    days_per_piece: int | None
    can_make_in_days: int | None
    days_needed_for_qty: int | None
    cost_floor_inr: str | None
    bulk_minimum_inr: str | None
    counter_qty: int | None
    counter_unit_price_inr: str | None
    counter_days: int | None
    maker_answer: str | None
    created_at: str


class AdminInquiryListResponse(BaseModel):
    """Paginated list of bulk inquiries."""

    items: list[AdminInquiryItem]
    next_cursor: str | None


@router.get("/inquiries", response_model=AdminInquiryListResponse)
def admin_inquiries(
    _admin: AdminDep,
    conn: ConnDep,
    inquiry_status: Annotated[str | None, Query(alias="status")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    cursor: Annotated[str | None, Query()] = None,
    hide_fixtures: Annotated[bool, Query()] = True,
) -> AdminInquiryListResponse:
    """List bulk buyer inquiries with computed bulk floor and capacity audit."""
    cursor_ts, cursor_id = _optional_cursor(cursor)
    rows = admin_repo.admin_list_inquiries(
        conn,
        inquiry_status=inquiry_status,
        hide_fixtures=hide_fixtures,
        cursor_ts=cursor_ts,
        cursor_id=cursor_id,
        limit=limit,
    )
    page, next_cursor = _paginate_rows(rows, limit, "created_at")
    items: list[AdminInquiryItem] = []
    for row in page:
        audit = row.get("capacity_audit") or {}
        counter = row.get("counter_offer") or {}
        floor_raw = row.get("cost_floor_inr")
        bulk_min = (
            decimal_str(pricing_domain.min_unit_price(Decimal(str(floor_raw)), bulk=True))
            if floor_raw is not None
            else None
        )
        items.append(
            AdminInquiryItem(
                id=str(row["id"]),
                buyer_name=_mask_buyer(str(row["buyer"])) or "Buyer",
                piece_id=str(row["piece_id"]),
                piece_title=row.get("piece_title"),
                qty=int(row["qty"]),
                offered_unit_price_inr=decimal_str(row["offered_price_inr"]) or "0",
                requested_days=int(row["requested_days"]),
                status=str(row["status"]),
                looms=int(row["looms"]) if row.get("looms") is not None else None,
                days_per_piece=(
                    int(row["days_per_piece_default"])
                    if row.get("days_per_piece_default") is not None
                    else None
                ),
                can_make_in_days=(
                    int(audit["can_make_qty"])
                    if audit.get("can_make_qty") is not None
                    else None
                ),
                days_needed_for_qty=(
                    int(audit["needed_days"])
                    if audit.get("needed_days") is not None
                    else None
                ),
                cost_floor_inr=decimal_str(floor_raw),
                bulk_minimum_inr=bulk_min,
                counter_qty=int(counter["qty"]) if counter.get("qty") is not None else None,
                counter_unit_price_inr=(
                    decimal_str(counter["unit_price_inr"])
                    if counter.get("unit_price_inr") is not None
                    else None
                ),
                counter_days=int(counter["days"]) if counter.get("days") is not None else None,
                maker_answer=None,
                created_at=_format_ts(row["created_at"]),
            )
        )
    return AdminInquiryListResponse(items=items, next_cursor=next_cursor)


class AdminComparableItem(BaseModel):
    """Market comparable entry."""

    id: str
    craft: str
    material: str | None
    size: str | None
    price_inr: str
    source: str
    source_url: str | None
    observed_at: str | None


class AdminComparableCoverage(BaseModel):
    """Comparable count per craft."""

    craft: str
    count: int


class AdminComparablesResponse(BaseModel):
    """Paginated comparables list with craft coverage counts."""

    items: list[AdminComparableItem]
    coverage: list[AdminComparableCoverage]
    next_cursor: str | None


@router.get("/comparables", response_model=AdminComparablesResponse)
def admin_comparables(
    _admin: AdminDep,
    conn: ConnDep,
    craft: Annotated[str | None, Query()] = None,
    q: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    cursor: Annotated[str | None, Query()] = None,
    hide_fixtures: Annotated[bool, Query()] = True,
) -> AdminComparablesResponse:
    """List market comparables with craft coverage counts."""
    cursor_ts, cursor_id = _optional_cursor(cursor)
    rows = admin_repo.admin_list_comparables(
        conn,
        craft=craft,
        q=q,
        hide_fixtures=hide_fixtures,
        cursor_ts=cursor_ts,
        cursor_id=cursor_id,
        limit=limit,
    )
    page, next_cursor = _paginate_rows(rows, limit, "created_at")
    coverage_rows = admin_repo.admin_comparables_coverage(conn, hide_fixtures=hide_fixtures)
    items = [
        AdminComparableItem(
            id=str(row["id"]),
            craft=str(row["craft"]),
            material=row.get("material"),
            size=row.get("size"),
            price_inr=decimal_str(row["price_inr"]) or "0",
            source=str(row["source"]),
            source_url=row.get("source_url"),
            observed_at=(
                row["observed_at"].isoformat()
                if isinstance(row.get("observed_at"), date)
                else (str(row["observed_at"]) if row.get("observed_at") is not None else None)
            ),
        )
        for row in page
    ]
    coverage = [
        AdminComparableCoverage(craft=str(r["craft"]), count=int(r["count"]))
        for r in coverage_rows
    ]
    return AdminComparablesResponse(items=items, coverage=coverage, next_cursor=next_cursor)


class AdminWageItem(BaseModel):
    """State minimum wage row."""

    state: str
    rate_inr_hr: str
    source: str
    observed_on: str


class AdminWageListResponse(BaseModel):
    """List of state minimum wages."""

    items: list[AdminWageItem]
    next_cursor: str | None


class AdminWageUpsertRequest(BaseModel):
    """Validated payload to create or update a state minimum wage row."""

    state: str = Field(min_length=1, max_length=120)
    rate_inr_hr: Decimal | str
    source: str = Field(min_length=1, max_length=255)
    observed_on: date


def _serialize_wage_row(row: dict[str, Any]) -> AdminWageItem:
    obs = row["observed_at"]
    return AdminWageItem(
        state=str(row["state"]),
        rate_inr_hr=decimal_str(row["skilled_min_wage_inr_hr"]) or "0",
        source=str(row["source"]),
        observed_on=obs.isoformat() if isinstance(obs, date) else str(obs),
    )


@router.get("/wages", response_model=AdminWageListResponse)
def admin_wages_list(
    _admin: AdminDep,
    conn: ConnDep,
) -> AdminWageListResponse:
    """List configured state minimum wage floors."""
    rows = admin_repo.admin_list_state_wages(conn)
    return AdminWageListResponse(items=[_serialize_wage_row(r) for r in rows], next_cursor=None)


@router.put("/wages", response_model=AdminWageItem)
def admin_wages_upsert(
    body: AdminWageUpsertRequest,
    _admin: AdminDep,
    conn: ConnDep,
) -> AdminWageItem:
    """Create or update a state minimum wage row with positive rate validation."""
    state = body.state.strip()
    source = body.source.strip()
    if not state:
        raise api_error(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "validation_error",
            "state must be non-empty",
        )
    if not source:
        raise api_error(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "validation_error",
            "source must be non-empty",
        )
    try:
        rate = (
            body.rate_inr_hr
            if isinstance(body.rate_inr_hr, Decimal)
            else Decimal(str(body.rate_inr_hr).strip())
        )
    except (InvalidOperation, ValueError) as exc:
        raise api_error(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "validation_error",
            "rate_inr_hr must be a valid decimal number",
        ) from exc
    if not rate.is_finite() or rate <= 0:
        raise api_error(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "validation_error",
            "rate_inr_hr must be a finite positive number",
        )

    row = conn.execute(
        """
        INSERT INTO state_wages (state, skilled_min_wage_inr_hr, source, observed_at)
        VALUES (%s, %s, %s, %s)
        ON CONFLICT (state) DO UPDATE SET
            skilled_min_wage_inr_hr = EXCLUDED.skilled_min_wage_inr_hr,
            source = EXCLUDED.source,
            observed_at = EXCLUDED.observed_at
        RETURNING state, skilled_min_wage_inr_hr, source, observed_at
        """,
        (state, rate, source, body.observed_on),
    ).fetchone()
    if row is None:
        raise RuntimeError("Failed to upsert state wage row.")
    return _serialize_wage_row(row)


class AdminSettingsResponse(BaseModel):
    """Non-secret runtime settings and code-computed guardrail constants."""

    environment: str
    demo_otp: bool
    payments_mode: str
    ondc_mode: str
    bulk_minimum_multiplier: str
    proposal_ttl_hours: int
    max_recording_seconds: int
    admin_phones_masked: list[str]
    fixtures_hidden: bool
    configured: dict[str, bool]


@router.get("/settings", response_model=AdminSettingsResponse)
def admin_settings(
    _admin: AdminDep,
    settings: SettingsDep,
) -> AdminSettingsResponse:
    """Return non-secret environment flags, configured booleans, and domain constants."""
    raw_phones = getattr(settings, "admin_phones", set())
    if isinstance(raw_phones, str):
        phones_list = [p.strip() for p in raw_phones.split(",") if p.strip()]
    else:
        phones_list = sorted(str(p) for p in raw_phones)
    jwt_secret = str(getattr(settings, "jwt_secret", "") or "")
    rzp_key_id = str(getattr(settings, "razorpay_key_id", "") or "").strip()
    rzp_key_secret = str(getattr(settings, "razorpay_key_secret", "") or "").strip()
    wa_configured = all(
        bool(str(getattr(settings, field, "") or "").strip())
        for field in (
            "whatsapp_verify_token",
            "whatsapp_app_secret",
            "whatsapp_access_token",
            "whatsapp_phone_number_id",
        )
    )
    return AdminSettingsResponse(
        environment=settings.app_env,
        demo_otp=bool(getattr(settings, "demo_mode", False)),
        payments_mode="test_mode",
        ondc_mode="sandbox",
        bulk_minimum_multiplier=str(pricing_domain._BULK_FLOOR_MULTIPLIER),
        proposal_ttl_hours=int(PROPOSAL_TTL.total_seconds() // 3600),
        max_recording_seconds=_MAX_RECORDING_SECONDS,
        admin_phones_masked=[mask_phone(p) for p in phones_list],
        fixtures_hidden=settings.app_env.strip().lower() == "production",
        configured={
            "gemini_api_key": bool(getattr(settings, "gemini_api_key", "")),
            "provenance_key": bool(getattr(settings, "provenance_key_path", "")),
            "s3": bool(
                getattr(settings, "s3_endpoint", "") and getattr(settings, "s3_bucket", "")
            ),
            "jwt_secret_changed": bool(jwt_secret and jwt_secret != "change-me"),
            "razorpay": bool(rzp_key_id.startswith("rzp_test_") and rzp_key_secret),
            "whatsapp": wa_configured,
        },
    )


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

    checks["gemini"] = "configured" if settings.gemini_api_key.strip() else "not_configured"

    if all(checks[key] == "ok" for key in ("db", "redis", "storage")):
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
