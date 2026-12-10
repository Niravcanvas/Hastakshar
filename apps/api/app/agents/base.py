from __future__ import annotations

import hmac
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from enum import StrEnum
from typing import TYPE_CHECKING, Any, Literal, Protocol, runtime_checkable
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from app.domain.approval import payload_hash as compute_payload_hash

if TYPE_CHECKING:
    from app.services.llm import LLM

ProposalKind = Literal["price", "publish", "counter_offer", "order_accept", "deadline"]
ProposalStatus = Literal["pending", "approved", "rejected", "expired"]
NeedsKind = Literal["repeat", "photo_retake", "type_instead"]
DegradedFlag = Literal["tts_fallback", "stt_fallback"]
ChannelKind = Literal["pwa", "button", "whatsapp", "voice"]
PROPOSAL_TTL = timedelta(hours=24)


class TurnError(Exception):
    """Base error raised by coordinator and turn validation paths."""


class PieceNotFoundError(TurnError):
    """Raised when a referenced piece does not exist for the artisan."""


class ProposalNotFoundError(TurnError):
    """Raised when a referenced proposal does not exist for the artisan."""


class ProposalPendingError(TurnError):
    """Raised when attempting to create a second pending proposal for an artisan."""


class ProposalConflictError(TurnError):
    """Raised when a proposal action conflicts with its current state."""


class TurnValidationError(TurnError):
    """Raised when turn inputs fail validation."""


class UpstreamUnavailableError(TurnError):
    """Raised when a required backend dependency is unavailable."""


class Intent(StrEnum):
    """Coordinator routing intents (AGENTS_SPEC §2)."""

    ONBOARD = "onboard"
    PHOTOS = "photos"
    STORY = "story"
    PRICE = "price"
    LISTING = "listing"
    INQUIRY_STATUS = "inquiry_status"
    SMALLTALK = "smalltalk"
    UNKNOWN = "unknown"


def _format_decimal_str(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, bool):
        raise TypeError("bool is not a valid decimal money value")
    if isinstance(value, Decimal):
        dec = value
    elif isinstance(value, int | str):
        dec = Decimal(str(value))
    else:
        raise TypeError(f"Unsupported money value type: {type(value).__name__}")
    if not dec.is_finite():
        raise ValueError("Money value must be finite")
    if dec == 0:
        return "0"
    rendered = format(dec, "f")
    if "." in rendered:
        rendered = rendered.rstrip("0").rstrip(".")
    return rendered


def sanitize_json_value(value: Any) -> Any:
    """Convert Decimal and datetime values inside payloads to JSON-safe strings."""
    if isinstance(value, Decimal):
        return _format_decimal_str(value)
    if isinstance(value, datetime):
        dt = value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
        return dt.isoformat()
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, Mapping):
        return {str(k): sanitize_json_value(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [sanitize_json_value(item) for item in value]
    return value


def parse_utc_datetime(value: datetime | str) -> datetime:
    """Normalize a datetime or ISO timestamp string to timezone-aware UTC."""
    dt = datetime.fromisoformat(value) if isinstance(value, str) else value
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


class ProposalDraft(BaseModel):
    """Pending proposal draft returned by an agent before persistence."""

    kind: ProposalKind
    payload: dict[str, Any]
    spoken_summary: str
    piece_id: UUID | None = None
    inquiry_id: UUID | None = None
    payload_hash: str | None = None

    @model_validator(mode="after")
    def _bind_payload_hash(self) -> ProposalDraft:
        expected = compute_payload_hash(self.payload)
        if self.payload_hash is None:
            self.payload_hash = expected
        elif not hmac.compare_digest(self.payload_hash, expected):
            raise ValueError("ProposalDraft.payload_hash does not match payload")
        return self


class AgentResult(BaseModel):
    """Structured outcome returned by specialist agents."""

    reply_native: str | None = None
    reply_en: str
    piece_updates: dict[str, Any] = Field(default_factory=dict)
    proposal: ProposalDraft | None = None
    needs: NeedsKind | None = None
    tokens: int | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


@dataclass(slots=True)
class Ctx:
    """Execution context passed to specialist agents."""

    conn: Any
    artisan: Any
    piece: dict[str, Any] | None
    llm: LLM | None
    locale: str
    turn_id: UUID | None = None
    session_id: UUID | None = None
    clock: Callable[[], datetime] | None = None


@runtime_checkable
class Agent(Protocol):
    """Protocol for specialist agents handling an intent."""

    async def handle(self, ctx: Ctx, intent: Intent, utterance: str) -> AgentResult: ...


@runtime_checkable
class ProposalExecutor(Agent, Protocol):
    """Protocol for specialist agents that also execute approved proposals."""

    async def execute_proposal(
        self, ctx: Ctx, proposal: Mapping[str, Any]
    ) -> AgentResult: ...


class TurnInput(BaseModel):
    """Normalized turn input from PWA voice/text or Haan/Na button tap."""

    piece_id: UUID | None = None
    session_id: UUID | None = None
    lang: str | None = None
    text: str | None = None
    audio: bytes | None = None
    audio_content_type: str | None = None
    audio_key: str | None = None
    channel: ChannelKind = "pwa"
    # When the person sent it, for channels that deliver late or out of order.
    sent_at: datetime | None = None
    proposal_id: UUID | None = None
    decision: Literal["HAAN", "NA"] | None = None

    @model_validator(mode="after")
    def _validate_channel_fields(self) -> TurnInput:
        if self.channel == "button":
            if self.proposal_id is None or self.decision is None:
                raise ValueError("Button turns require proposal_id and decision")
            if self.audio is not None or self.text is not None:
                raise ValueError("Button turns must not include audio or text")
            return self

        has_audio = self.audio is not None
        has_text = self.text is not None
        if has_audio == has_text:
            raise ValueError("Exactly one of audio or text is required")
        if self.proposal_id is not None or self.decision is not None:
            raise ValueError("proposal_id and decision are only valid for button turns")
        if self.text is not None and not self.text.strip():
            raise ValueError("text must not be blank")
        return self


class TranscriptView(BaseModel):
    """Transcribed speech metadata returned for audio turns."""

    text_native: str
    lang: str
    confidence: float | None = None


class ReplyView(BaseModel):
    """Coordinator or agent reply returned to the client."""

    text_native: str | None = None
    text_en: str
    audio_url: str | None = None
    lang: str


class ProposalView(BaseModel):
    """Pending proposal card payload returned on turns and GET /proposals/pending."""

    id: UUID
    kind: ProposalKind
    spoken_summary: str
    payload: dict[str, Any]
    payload_hash: str
    status: ProposalStatus
    expires_at: datetime

    @classmethod
    def from_row(cls, row: Mapping[str, Any]) -> ProposalView:
        created_at = parse_utc_datetime(row["created_at"])
        return cls(
            id=UUID(str(row["id"])),
            kind=row["kind"],
            spoken_summary=row["spoken_summary"],
            payload=sanitize_json_value(dict(row["payload"])),
            payload_hash=row["payload_hash"],
            status=row["status"],
            expires_at=created_at + PROPOSAL_TTL,
        )


class ApprovalView(BaseModel):
    """Append-only approval record attached to GET /proposals/{id}."""

    id: UUID
    proposal_id: UUID
    payload_hash: str
    decision: Literal["HAAN", "NA", "UNCLEAR"]
    utterance_native: str | None = None
    audio_key: str | None = None
    channel: str
    created_at: datetime

    @classmethod
    def from_row(cls, row: Mapping[str, Any]) -> ApprovalView:
        return cls(
            id=UUID(str(row["id"])),
            proposal_id=UUID(str(row["proposal_id"])),
            payload_hash=row["payload_hash"],
            decision=row["decision"],
            utterance_native=row.get("utterance_native"),
            audio_key=row.get("audio_key"),
            channel=row["channel"],
            created_at=parse_utc_datetime(row["created_at"]),
        )


class ProposalDetailView(ProposalView):
    """Detailed proposal view with its approval log for GET /proposals/{id}."""

    piece_id: UUID | None = None
    inquiry_id: UUID | None = None
    created_at: datetime
    decided_at: datetime | None = None
    approvals: list[ApprovalView] = Field(default_factory=list)

    @classmethod
    def from_rows(
        cls,
        row: Mapping[str, Any],
        approval_rows: list[Mapping[str, Any]],
    ) -> ProposalDetailView:
        base = ProposalView.from_row(row)
        decided_raw = row.get("decided_at")
        piece_raw = row.get("piece_id")
        inquiry_raw = row.get("inquiry_id")
        return cls(
            **base.model_dump(),
            piece_id=UUID(str(piece_raw)) if piece_raw is not None else None,
            inquiry_id=UUID(str(inquiry_raw)) if inquiry_raw is not None else None,
            created_at=parse_utc_datetime(row["created_at"]),
            decided_at=parse_utc_datetime(decided_raw) if decided_raw is not None else None,
            approvals=[ApprovalView.from_row(item) for item in approval_rows],
        )


class PieceView(BaseModel):
    """Public-safe piece representation per API.md."""

    id: UUID
    stage: str
    title: str | None = None
    attributes: dict[str, Any] = Field(default_factory=dict)
    claims: list[dict[str, Any]] = Field(default_factory=list)
    truth_lock_passed: bool = False
    photos: list[dict[str, Any]] = Field(default_factory=list)
    story_native: str | None = None
    story_en: str | None = None
    craft_terms: list[str] = Field(default_factory=list)
    cost_floor_inr: str | None = None
    market_band: dict[str, Any] | None = None
    price_inr: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None

    @classmethod
    def from_row(cls, row: Mapping[str, Any]) -> PieceView:
        raw_band = row.get("market_band")
        normalized_band = sanitize_json_value(dict(raw_band)) if raw_band else None
        created_raw = row.get("created_at")
        updated_raw = row.get("updated_at")
        return cls(
            id=UUID(str(row["id"])),
            stage=row["stage"],
            title=row.get("title"),
            attributes=sanitize_json_value(dict(row.get("attributes") or {})),
            claims=sanitize_json_value(list(row.get("claims") or [])),
            truth_lock_passed=bool(row.get("truth_lock_passed", False)),
            photos=sanitize_json_value(list(row.get("photos") or [])),
            story_native=row.get("story_native"),
            story_en=row.get("story_en"),
            craft_terms=list(row.get("craft_terms") or []),
            cost_floor_inr=_format_decimal_str(row.get("cost_floor_inr")),
            market_band=normalized_band,
            price_inr=_format_decimal_str(row.get("price_inr")),
            created_at=parse_utc_datetime(created_raw) if created_raw is not None else None,
            updated_at=parse_utc_datetime(updated_raw) if updated_raw is not None else None,
        )


class TurnResult(BaseModel):
    """Response payload for POST /api/v1/turn per API.md."""

    turn_id: UUID
    transcript: TranscriptView | None = None
    reply: ReplyView
    proposal: ProposalView | None = None
    piece: PieceView | None = None
    needs: NeedsKind | None = None
    degraded: list[DegradedFlag] = Field(default_factory=list)
