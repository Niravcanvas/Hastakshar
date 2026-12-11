from __future__ import annotations

from typing import Annotated, Any
from uuid import UUID

from cryptography.hazmat.primitives import serialization
from fastapi import APIRouter, Query, status
from pydantic import BaseModel

from app.deps import (
    ConnDep,
    PieceOut,
    PublicMakerOut,
    SettingsDep,
    api_error,
    decode_cursor,
    encode_cursor,
    load_provenance_public_key,
    serialize_piece,
    serialize_public_maker,
)
from app.domain import provenance as provenance_domain

router = APIRouter(prefix="/api/v1/public", tags=["public"])


class PublicPieceOut(PieceOut):
    """Published piece joined with buyer-safe maker and cluster fields."""

    maker: PublicMakerOut
    cluster: str | None


class PublicPieceListResponse(BaseModel):
    """Paginated list of published pieces."""

    items: list[PublicPieceOut]
    next_cursor: str | None


class ProvenanceOut(BaseModel):
    """Signed provenance record with live verification outcome."""

    record: dict[str, Any]
    signature: str
    key_id: str
    verified: bool


class PublicStoryResponse(BaseModel):
    """Public story card payload for GET /public/story/{id}."""

    piece: PieceOut
    maker: PublicMakerOut
    provenance: ProvenanceOut


class ProvenanceKeyResponse(BaseModel):
    """Public Ed25519 verification key metadata."""

    key_id: str
    public_key: str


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


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _to_public_piece(row: dict[str, Any]) -> PublicPieceOut:
    piece = serialize_piece(row, include_pricing_internals=False)
    maker = serialize_public_maker(row)
    return PublicPieceOut(
        **piece.model_dump(),
        maker=maker,
        cluster=maker.cluster,
    )


@router.get("/pieces", response_model=PublicPieceListResponse)
def list_public_pieces(
    conn: ConnDep,
    settings: SettingsDep,
    craft: Annotated[str | None, Query()] = None,
    cluster: Annotated[str | None, Query()] = None,
    q: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    cursor: Annotated[str | None, Query()] = None,
) -> PublicPieceListResponse:
    """List published pieces only, joined with maker and cluster."""
    clauses: list[str] = ["p.stage = 'PUBLISHED'"]
    params: list[Any] = []

    app_env = settings.app_env.strip().lower()
    if app_env == "production":
        clauses.append("p.is_fixture = FALSE")
        clauses.append("a.is_fixture = FALSE")

    if craft and craft.strip():
        clauses.append("LOWER(a.craft) = LOWER(%s)")
        params.append(craft.strip())
    if cluster and cluster.strip():
        clauses.append("LOWER(a.cluster) = LOWER(%s)")
        params.append(cluster.strip())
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

    if cursor and cursor.strip():
        cursor_ts, cursor_id = decode_cursor(cursor.strip())
        clauses.append("(p.created_at, p.id) < (%s, %s)")
        params.extend([cursor_ts, cursor_id])

    params.append(limit + 1)
    stmt = (
        _BASE_PUBLIC_SELECT
        + "WHERE "
        + " AND ".join(clauses)
        + " ORDER BY p.created_at DESC, p.id DESC LIMIT %s"
    )
    rows = conn.execute(stmt, tuple(params)).fetchall()

    has_more = len(rows) > limit
    page_rows = rows[:limit]
    next_cursor = (
        encode_cursor(page_rows[-1]["created_at"], page_rows[-1]["id"])
        if has_more and page_rows
        else None
    )
    return PublicPieceListResponse(
        items=[_to_public_piece(row) for row in page_rows],
        next_cursor=next_cursor,
    )


def _fetch_published_piece(
    conn: Any,
    piece_id: UUID,
    *,
    hide_fixtures: bool,
    include_sold: bool = False,
) -> dict[str, Any] | None:
    stages = "p.stage IN ('PUBLISHED', 'SOLD')" if include_sold else "p.stage = 'PUBLISHED'"
    clauses = ["p.id = %s", stages]
    if hide_fixtures:
        clauses.append("p.is_fixture = FALSE")
        clauses.append("a.is_fixture = FALSE")
    stmt = _BASE_PUBLIC_SELECT + "WHERE " + " AND ".join(clauses)
    return conn.execute(stmt, (piece_id,)).fetchone()


@router.get("/pieces/{piece_id}", response_model=PublicPieceOut)
def get_public_piece(
    piece_id: UUID,
    conn: ConnDep,
    settings: SettingsDep,
) -> PublicPieceOut:
    """Return a single published piece with maker and cluster."""
    app_env = settings.app_env.strip().lower()
    row = _fetch_published_piece(conn, piece_id, hide_fixtures=(app_env == "production"))
    if row is None:
        raise api_error(status.HTTP_404_NOT_FOUND, "not_found", "Published piece not found")
    return _to_public_piece(row)


@router.get("/story/{piece_id}", response_model=PublicStoryResponse)
def get_public_story(
    piece_id: UUID,
    conn: ConnDep,
    settings: SettingsDep,
) -> PublicStoryResponse:
    """Return a piece's story card and verified provenance record (404 until signed).

    Sold pieces stay readable: the buyer scans the card after the sale.
    """
    app_env = settings.app_env.strip().lower()
    row = _fetch_published_piece(
        conn, piece_id, hide_fixtures=(app_env == "production"), include_sold=True
    )
    if row is None:
        raise api_error(status.HTTP_404_NOT_FOUND, "not_found", "Published piece not found")

    prov = conn.execute(
        """
        SELECT id, piece_id, artisan_id, record, signature, key_id, created_at
        FROM provenance
        WHERE piece_id = %s AND artisan_id = %s
        ORDER BY created_at DESC
        LIMIT 1
        """,
        (piece_id, row["artisan_id"]),
    ).fetchone()
    if prov is None:
        raise api_error(status.HTTP_404_NOT_FOUND, "not_found", "Provenance record not found")

    pub_key = load_provenance_public_key(settings)
    verified = False
    if pub_key is not None and provenance_domain.key_id(pub_key) == str(prov["key_id"]):
        verified = provenance_domain.verify(
            prov["record"],
            str(prov["signature"]),
            pub_key,
        )

    return PublicStoryResponse(
        piece=serialize_piece(row, include_pricing_internals=False),
        maker=serialize_public_maker(row),
        provenance=ProvenanceOut(
            record=dict(prov["record"]),
            signature=str(prov["signature"]),
            key_id=str(prov["key_id"]),
            verified=verified,
        ),
    )


@router.get("/provenance/key", response_model=ProvenanceKeyResponse)
def get_provenance_public_key(settings: SettingsDep) -> ProvenanceKeyResponse:
    """Return the active Ed25519 public verification key and key_id."""
    pub_key = load_provenance_public_key(settings)
    if pub_key is None:
        raise api_error(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "upstream_unavailable",
            "Provenance verification key is not configured",
        )
    pem_text = pub_key.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("ascii")
    return ProvenanceKeyResponse(
        key_id=provenance_domain.key_id(pub_key),
        public_key=pem_text,
    )
