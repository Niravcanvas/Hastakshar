from __future__ import annotations

import inspect
import json
import logging
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from app.agents.base import (
    PROPOSAL_TTL,
    PieceNotFoundError,
    ProposalConflictError,
    ProposalDetailView,
    ProposalNotFoundError,
    ProposalPendingError,
    ProposalView,
    TurnInput,
    TurnResult,
    TurnValidationError,
    UpstreamUnavailableError,
    parse_utc_datetime,
)
from app.agents.coordinator import Deps, handle_turn, open_conn
from app.db.repos import approvals, proposals
from app.deps import (
    AgentRegistryDep,
    ArtisanDep,
    ClockDep,
    ConnFactoryDep,
    LLMDep,
    RedisDep,
    SettingsDep,
    StorageDep,
    STTDep,
    TTSDep,
    tx_context,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["turn"])

_MAX_AUDIO_BYTES = 2 * 1024 * 1024  # 2 MiB limit per API.md (duration checked by size only)
_IDEMPOTENCY_TTL_SECONDS = 86_400
_ALLOWED_AUDIO_MIME_TYPES = frozenset(
    {
        "audio/webm",
        "audio/ogg",
        "audio/wav",
        "audio/x-wav",
        "audio/wave",
        "audio/mp4",
        "audio/m4a",
        "audio/x-m4a",
    }
)


def _error_response(
    status_code: int,
    code: str,
    message: str,
    details: dict[str, Any] | None = None,
) -> JSONResponse:
    body: dict[str, Any] = {"error": {"code": code, "message": message}}
    if details is not None:
        body["error"]["details"] = details
    return JSONResponse(status_code=status_code, content=body)


def _extract_artisan_id(artisan: Any) -> UUID:
    if artisan is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unauthenticated",
        )
    raw = artisan["id"] if isinstance(artisan, dict) else getattr(artisan, "id", None)
    if raw is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated artisan missing id",
        )
    return raw if isinstance(raw, UUID) else UUID(str(raw))


def _get_turn_deps(
    conn_factory: ConnFactoryDep,
    llm: LLMDep,
    stt: STTDep,
    tts: TTSDep,
    storage: StorageDep,
    agents: AgentRegistryDep,
    clock: ClockDep,
    settings: SettingsDep,
) -> Deps:
    """Assemble coordinator Deps from app.deps providers."""
    return Deps(
        conn=conn_factory,
        llm=llm,
        stt=stt,
        tts=tts,
        storage=storage,
        agents=agents,
        clock=clock,
        stt_min_confidence=settings.stt_min_confidence,
    )


TurnDeps = Annotated[Deps, Depends(_get_turn_deps)]


def _parse_uuid(value: Any, field_name: str) -> UUID | None:
    if value is None:
        return None
    if isinstance(value, UUID):
        return value
    text = str(value).strip()
    if not text:
        return None
    try:
        return UUID(text)
    except ValueError as exc:
        raise TurnValidationError(f"Invalid UUID for {field_name}") from exc


async def _parse_turn_request(request: Request) -> TurnInput:
    raw_ct = request.headers.get("content-type") or ""
    content_type = raw_ct.split(";", 1)[0].strip().lower()

    if content_type == "application/json":
        try:
            body = await request.json()
        except Exception as exc:
            raise TurnValidationError("Request body must be valid JSON") from exc
        if not isinstance(body, dict):
            raise TurnValidationError("JSON body must be an object")
        if body.get("audio") is not None:
            raise TurnValidationError("Audio uploads must use multipart/form-data")

        channel = body.get("channel", "pwa")
        if channel not in {"pwa", "button", "whatsapp"}:
            raise TurnValidationError("Unsupported channel")

        piece_id = _parse_uuid(body.get("piece_id"), "piece_id")
        session_id = _parse_uuid(body.get("session_id"), "session_id")
        lang = body.get("lang")
        if lang is not None and not isinstance(lang, str):
            raise TurnValidationError("lang must be a string")

        try:
            if channel == "button":
                proposal_id = _parse_uuid(body.get("proposal_id"), "proposal_id")
                return TurnInput(
                    piece_id=piece_id,
                    session_id=session_id,
                    lang=lang,
                    channel="button",
                    proposal_id=proposal_id,
                    decision=body.get("decision"),
                )
            text = body.get("text")
            if not isinstance(text, str) or not text.strip():
                raise TurnValidationError("text must be a non-empty string")
            return TurnInput(
                piece_id=piece_id,
                session_id=session_id,
                lang=lang,
                text=text,
                channel=channel,
                proposal_id=_parse_uuid(body.get("proposal_id"), "proposal_id"),
                decision=body.get("decision"),
            )
        except ValidationError as exc:
            raise TurnValidationError(str(exc)) from exc

    if content_type == "multipart/form-data":
        form = await request.form()
        raw_channel = str(form.get("channel") or "pwa")
        mp_channel: Literal["pwa", "whatsapp"]
        if raw_channel == "pwa":
            mp_channel = "pwa"
        elif raw_channel == "whatsapp":
            mp_channel = "whatsapp"
        else:
            raise TurnValidationError("Multipart turns support pwa or whatsapp channel only")

        piece_id = _parse_uuid(form.get("piece_id"), "piece_id")
        session_id = _parse_uuid(form.get("session_id"), "session_id")
        raw_lang = form.get("lang")
        lang = str(raw_lang).strip() if isinstance(raw_lang, str) and raw_lang.strip() else None

        audio_field = form.get("audio")
        text_field = form.get("text")
        has_text = isinstance(text_field, str) and bool(text_field.strip())

        if audio_field is not None and hasattr(audio_field, "read"):
            if has_text:
                raise TurnValidationError("Provide either audio or text, not both")
            audio_ct_raw = getattr(audio_field, "content_type", None) or ""
            audio_ct = audio_ct_raw.split(";", 1)[0].strip().lower()
            if audio_ct not in _ALLOWED_AUDIO_MIME_TYPES:
                raise TurnValidationError(
                    f"Unsupported audio content type: {audio_ct or 'unknown'}"
                )
            audio_bytes = await audio_field.read(_MAX_AUDIO_BYTES + 1)
            if not audio_bytes:
                raise TurnValidationError("Audio file must not be empty")
            if len(audio_bytes) > _MAX_AUDIO_BYTES:
                raise TurnValidationError("Audio exceeds 2 MiB maximum size")
            return TurnInput(
                piece_id=piece_id,
                session_id=session_id,
                lang=lang,
                audio=audio_bytes,
                audio_content_type=audio_ct,
                channel=mp_channel,
            )

        if has_text:
            return TurnInput(
                piece_id=piece_id,
                session_id=session_id,
                lang=lang,
                text=str(text_field),
                channel=mp_channel,
            )
        raise TurnValidationError("Multipart turn requires an audio file or non-empty text")

    raise TurnValidationError("Content-Type must be application/json or multipart/form-data")


async def _read_idempotent_response(
    redis_client: Any,
    cache_key: str,
) -> dict[str, Any] | None:
    if redis_client is None:
        return None
    try:
        raw = redis_client.get(cache_key)
        if inspect.isawaitable(raw):
            raw = await raw
        if raw is None:
            return None
        decoded = raw.decode("utf-8") if isinstance(raw, bytes) else str(raw)
        data = json.loads(decoded)
        return data if isinstance(data, dict) else None
    except Exception:
        logger.warning("Redis idempotency read failed; proceeding without cache")
        return None


async def _write_idempotent_response(
    redis_client: Any,
    cache_key: str,
    payload: dict[str, Any],
) -> None:
    if redis_client is None:
        return
    try:
        res = redis_client.set(cache_key, json.dumps(payload), ex=_IDEMPOTENCY_TTL_SECONDS)
        if inspect.isawaitable(res):
            await res
    except Exception:
        logger.warning("Redis idempotency write failed; response returned uncached")


@router.post("/turn", response_model=TurnResult)
async def post_turn(
    request: Request,
    artisan: ArtisanDep,
    deps: TurnDeps,
    redis_client: RedisDep,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> TurnResult | JSONResponse:
    """Handle one artisan voice, text, or Haan/Na button turn.

    Idempotency-Key is cached in Redis (scoped by artisan_id) when Redis is configured;
    when Redis is not configured or unreachable, requests execute without caching.
    """
    artisan_id = _extract_artisan_id(artisan)
    clean_key = idempotency_key.strip() if idempotency_key and idempotency_key.strip() else None
    cache_key = f"idempotency:turn:{artisan_id}:{clean_key}" if clean_key else None

    if cache_key is not None and redis_client is not None:
        cached = await _read_idempotent_response(redis_client, cache_key)
        if cached is not None:
            return JSONResponse(status_code=status.HTTP_200_OK, content=cached)

    try:
        turn_input = await _parse_turn_request(request)
        result = await handle_turn(deps, artisan, turn_input)
    except TurnValidationError as exc:
        return _error_response(status.HTTP_422_UNPROCESSABLE_ENTITY, "validation_error", str(exc))
    except (PieceNotFoundError, ProposalNotFoundError) as exc:
        return _error_response(status.HTTP_404_NOT_FOUND, "not_found", str(exc))
    except ProposalPendingError as exc:
        return _error_response(status.HTTP_409_CONFLICT, "proposal_pending", str(exc))
    except ProposalConflictError as exc:
        return _error_response(status.HTTP_409_CONFLICT, "conflict", str(exc))
    except UpstreamUnavailableError as exc:
        return _error_response(
            status.HTTP_503_SERVICE_UNAVAILABLE, "upstream_unavailable", str(exc)
        )

    if cache_key is not None and redis_client is not None:
        await _write_idempotent_response(redis_client, cache_key, result.model_dump(mode="json"))

    return result


@router.get("/proposals/pending", response_model=ProposalView)
async def get_pending_proposal(
    artisan: ArtisanDep,
    conn_factory: ConnFactoryDep,
    clock: ClockDep,
) -> ProposalView | JSONResponse:
    """Return the authenticated artisan's single active pending proposal, or 404."""
    artisan_id = _extract_artisan_id(artisan)
    with open_conn(conn_factory) as conn:
        with tx_context(conn):
            row = proposals.get_pending(conn, artisan_id)
            if row is None:
                return _error_response(
                    status.HTTP_404_NOT_FOUND, "not_found", "No pending proposal"
                )
            if parse_utc_datetime(clock()) >= parse_utc_datetime(row["created_at"]) + PROPOSAL_TTL:
                proposals.mark_decided(conn, artisan_id, row["id"], "expired")
                return _error_response(
                    status.HTTP_404_NOT_FOUND, "not_found", "No pending proposal"
                )
            return ProposalView.from_row(row)


@router.get("/proposals/{proposal_id}", response_model=ProposalDetailView)
async def get_proposal(
    proposal_id: str,
    artisan: ArtisanDep,
    conn_factory: ConnFactoryDep,
) -> ProposalDetailView | JSONResponse:
    """Return a single proposal and its approval history scoped to the authenticated artisan."""
    try:
        parsed_id = UUID(proposal_id)
    except ValueError:
        return _error_response(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "validation_error",
            "Invalid UUID for proposal_id",
        )

    artisan_id = _extract_artisan_id(artisan)
    with open_conn(conn_factory) as conn:
        with tx_context(conn):
            row = proposals.get(conn, artisan_id, parsed_id)
            if row is None:
                return _error_response(
                    status.HTTP_404_NOT_FOUND, "not_found", "Proposal not found"
                )
            app_rows = approvals.list_for_proposal(conn, artisan_id, parsed_id)
            return ProposalDetailView.from_rows(row, app_rows)
