from __future__ import annotations

import contextlib
import importlib
import inspect
import json
import logging
import time
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

from app.agents.base import (
    PROPOSAL_TTL,
    AgentResult,
    Ctx,
    DegradedFlag,
    Intent,
    NeedsKind,
    PieceNotFoundError,
    PieceView,
    ProposalConflictError,
    ProposalNotFoundError,
    ProposalPendingError,
    ProposalView,
    ReplyView,
    TranscriptView,
    TurnInput,
    TurnResult,
    parse_utc_datetime,
)
from app.agents.prompts.router import (
    COORDINATOR_REPLY_SYSTEM_PROMPT,
    COORDINATOR_REPLY_USER_TEMPLATE,
)
from app.agents.registry import AgentRegistry
from app.agents.router import route_intent
from app.db.repos import agent_events, approvals, pieces, proposals, sessions, whatsapp
from app.domain.approval import Approval as DomainApproval
from app.domain.approval import Decision, can_execute, classify, payload_hash
from app.domain.approval import Proposal as DomainProposal

if TYPE_CHECKING:
    from app.services.llm import LLM
    from app.services.speech import STT, TTS
    from app.services.storage import Storage

logger = logging.getLogger(__name__)

_STAGE_ALLOWED_INTENTS: dict[str, frozenset[Intent]] = {
    "DRAFT": frozenset({Intent.PHOTOS, Intent.STORY, Intent.SMALLTALK}),
    "PHOTOS_OK": frozenset({Intent.PHOTOS, Intent.STORY, Intent.PRICE}),
    "STORY_OK": frozenset({Intent.STORY, Intent.PRICE, Intent.LISTING}),
    "LISTING_OK": frozenset({Intent.STORY, Intent.PRICE, Intent.LISTING}),
    "PRICED": frozenset({Intent.PRICE, Intent.LISTING}),
    "APPROVED": frozenset({Intent.LISTING}),
    "PUBLISHED": frozenset({Intent.INQUIRY_STATUS, Intent.SMALLTALK}),
    "SOLD": frozenset({Intent.INQUIRY_STATUS, Intent.SMALLTALK}),
}

_FORBIDDEN_OUTSIDE_EXECUTE = frozenset(
    {"stage", "price_inr", "cost_floor_inr", "price", "cost_floor", "artisan_id", "id"}
)

_EXT_BY_AUDIO_MIME: dict[str, str] = {
    "audio/wav": "wav",
    "audio/x-wav": "wav",
    "audio/wave": "wav",
    "audio/mpeg": "mp3",
    "audio/mp3": "mp3",
    "audio/ogg": "ogg",
    "audio/webm": "webm",
    "audio/mp4": "mp4",
    "audio/m4a": "m4a",
    "audio/x-m4a": "m4a",
}


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _elapsed_ms(started: float) -> int:
    return max(0, int((time.monotonic() - started) * 1000))


def _field(obj: Any, name: str, default: Any = None) -> Any:
    if isinstance(obj, Mapping):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _artisan_id(artisan: Any) -> UUID:
    raw = _field(artisan, "id")
    if raw is None:
        raise ValueError("Artisan object missing id")
    return raw if isinstance(raw, UUID) else UUID(str(raw))


def _artisan_locale(artisan: Any) -> str:
    return str(_field(artisan, "locale") or "hi-IN")


def _artisan_onboarded(artisan: Any) -> bool:
    explicit = _field(artisan, "onboarded")
    if explicit is not None:
        return bool(explicit)
    has_name = bool(_field(artisan, "name_native") or _field(artisan, "name_en"))
    return bool(
        _field(artisan, "locale")
        and has_name
        and _field(artisan, "craft")
        and _field(artisan, "looms")
    )


def _audio_ext(content_type: str | None) -> str:
    if not content_type:
        return "wav"
    base = content_type.split(";", 1)[0].strip().lower()
    return _EXT_BY_AUDIO_MIME.get(base, "wav")


def _is_unique_violation(exc: Exception) -> bool:
    try:
        pg_errors = importlib.import_module("psycopg.errors")
        unique_cls = getattr(pg_errors, "UniqueViolation", None)
        if unique_cls is not None and isinstance(exc, unique_cls):
            return True
    except ImportError:
        pass
    return exc.__class__.__name__ == "UniqueViolation"


def _tx(conn: Any) -> Any:
    return conn.transaction() if hasattr(conn, "transaction") else contextlib.nullcontext()


@contextmanager
def open_conn(conn_or_factory: Any) -> Iterator[Any]:
    """Yield a DB connection from a connection object, factory, or context manager."""
    if callable(conn_or_factory):
        resource = conn_or_factory()
        if inspect.isgenerator(resource):
            try:
                yield next(resource)
            except BaseException as exc:
                try:
                    resource.throw(exc)
                except StopIteration:
                    return
            else:
                try:
                    next(resource)
                except StopIteration:
                    pass
            finally:
                resource.close()
        elif (
            hasattr(resource, "__enter__")
            and hasattr(resource, "__exit__")
            and not hasattr(resource, "execute")
        ):
            with resource as conn:
                yield conn
        else:
            yield resource
    else:
        yield conn_or_factory


def _log_step(
    turn_id: UUID,
    artisan_id: UUID,
    step: str,
    latency_ms: int,
    provider: str | None,
    ok: bool,
) -> None:
    payload = {
        "turn_id": str(turn_id),
        "artisan_id": str(artisan_id),
        "step": step,
        "latency_ms": max(0, latency_ms),
        "provider": provider,
        "ok": ok,
    }
    logger.info(json.dumps(payload, separators=(",", ":")))


def _record_event(
    conn: Any,
    *,
    artisan_id: UUID,
    session_id: UUID | None,
    piece_id: UUID | None,
    turn_id: UUID,
    step: str,
    agent_name: str,
    latency_ms: int,
    provider: str | None = None,
    tokens: int | None = None,
    ok: bool = True,
    extra: dict[str, Any] | None = None,
) -> None:
    meta: dict[str, Any] = {"turn_id": str(turn_id), "step": step, "ok": ok}
    if provider is not None:
        meta["provider"] = provider
    if extra:
        meta.update(extra)
    agent_events.append(
        conn,
        artisan_id,
        agent_name,
        session_id=session_id,
        piece_id=piece_id,
        latency_ms=max(0, latency_ms),
        tokens=tokens,
        metadata=meta,
    )
    _log_step(turn_id, artisan_id, step, latency_ms, provider, ok)


def _is_intent_allowed(intent: Intent, stage: str | None, onboarded: bool) -> bool:
    if intent is Intent.UNKNOWN:
        return False
    if intent is Intent.ONBOARD:
        return not onboarded
    if intent is Intent.SMALLTALK:
        return True
    if stage is None:
        return False
    return intent in _STAGE_ALLOWED_INTENTS.get(stage, frozenset())


async def _compose_reply(
    llm: LLM | None,
    *,
    locale: str,
    instruction: str,
    fallback_en: str,
    default_needs: NeedsKind | None = None,
) -> tuple[str | None, str, NeedsKind | None]:
    if llm is not None:
        try:
            text = await llm.complete_text(
                system=COORDINATOR_REPLY_SYSTEM_PROMPT,
                user=COORDINATOR_REPLY_USER_TEMPLATE.format(
                    locale=locale,
                    instruction=instruction,
                ),
                temperature=0.3,
                max_tokens=200,
            )
            cleaned = text.strip()
            if cleaned:
                text_en = cleaned if locale.lower().startswith("en") else fallback_en
                return cleaned, text_en, default_needs
        except Exception:
            pass
    return None, fallback_en, default_needs or "type_instead"


@dataclass(slots=True)
class Deps:
    """Dependencies required by handle_turn."""

    conn: Callable[[], Any] | Any
    llm: LLM | None
    stt: STT | None
    tts: TTS | None
    storage: Storage | None
    agents: AgentRegistry
    clock: Callable[[], datetime] = field(default_factory=_utc_now)
    stt_min_confidence: float = 0.5


_ASSISTANT_NOT_CONNECTED_EN = "The assistant is not connected yet."
_ASSISTANT_NOT_CONNECTED_BY_LANG: dict[str, str] = {
    "en": _ASSISTANT_NOT_CONNECTED_EN,
    "hi": "सहायक अभी जुड़ा नहीं है।",
    "mr": "सहाय्यक अजून जोडलेला नाही.",
}

_WHATSAPP_CONFIRM_PROMPT_BY_LANG: dict[str, str] = {
    "hi": "कृपया हाँ या ना में जवाब दें।",
    "mr": "कृपया हो किंवा नाही उत्तर द्या.",
    "ta": "தயவுசெய்து ஆம் அல்லது இல்லை என பதிலளிக்கவும்.",
    "bn": "অনুগ্রহ করে হ্যাঁ বা না উত্তর দিন।",
    "te": "దయచేసి అవును లేదా కాదు అని సమాధానం ఇవ్వండి.",
    "gu": "કૃપા કરીને હા કે ના માં જવાબ આપો.",
    "en": "Please reply Haan or Na to confirm.",
}


def _format_unheard_whatsapp_proposal(spoken_summary: str, locale: str) -> str:
    lang = locale.strip().lower().split("-", 1)[0].split("_", 1)[0]
    prompt = _WHATSAPP_CONFIRM_PROMPT_BY_LANG.get(lang, _WHATSAPP_CONFIRM_PROMPT_BY_LANG["en"])
    summary = spoken_summary.strip()
    return f"{summary}\n{prompt}" if summary else prompt


def _is_llm_configured(deps: Deps) -> bool:
    # Only the real client can be unconfigured; it says so itself.
    return deps.llm is not None and bool(getattr(deps.llm, "is_configured", True))


def _assistant_not_connected_outcome(locale: str) -> _StepOutcome:
    lang = locale.strip().lower().split("-", 1)[0]
    reply_native = _ASSISTANT_NOT_CONNECTED_BY_LANG.get(lang)
    return _StepOutcome(
        reply_native=reply_native,
        reply_en=_ASSISTANT_NOT_CONNECTED_EN,
        needs=None,
        agent_name="coordinator",
    )


@dataclass(slots=True)
class _StepOutcome:
    reply_native: str | None
    reply_en: str
    needs: NeedsKind | None = None
    proposal: ProposalView | None = None
    agent_name: str = "coordinator"
    piece_id: UUID | None = None
    override_piece: bool = False


@dataclass(slots=True)
class _DeferredReply:
    instruction: str
    fallback_en: str
    default_needs: NeedsKind | None = None
    proposal: ProposalView | None = None
    agent_name: str = "approval_gate"
    piece_id: UUID | None = None
    override_piece: bool = False


@dataclass(slots=True)
class _ReplyAudioResult:
    audio_url: str | None
    latency_ms: int
    ok: bool = True
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class _InputState:
    utterance: str
    locale: str
    transcript: TranscriptView | None
    audio_key: str | None
    degraded: list[DegradedFlag]
    early_outcome: _StepOutcome | None = None


async def _archive_input_audio(
    storage: Storage | None,
    artisan_id: UUID,
    turn_id: UUID,
    audio: bytes,
    content_type: str,
) -> str | None:
    if storage is None or not audio:
        return None
    ext = _audio_ext(content_type)
    key = f"artisans/{artisan_id}/audio/{turn_id}-in.{ext}"
    try:
        await storage.put_bytes(artisan_id, key, audio, content_type=content_type)
        return key
    except Exception:
        return None


def _record_input_event(
    deps: Deps,
    *,
    artisan_id: UUID,
    session_id: UUID,
    piece_id: UUID | None,
    turn_id: UUID,
    agent_name: str,
    latency_ms: int,
    provider: str | None = None,
    ok: bool = True,
    extra: dict[str, Any] | None = None,
) -> None:
    with open_conn(deps.conn) as conn:
        with _tx(conn):
            _record_event(
                conn,
                artisan_id=artisan_id,
                session_id=session_id,
                piece_id=piece_id,
                turn_id=turn_id,
                step="input",
                agent_name=agent_name,
                latency_ms=latency_ms,
                provider=provider,
                ok=ok,
                extra=extra,
            )


async def _step_input(
    deps: Deps,
    *,
    artisan_id: UUID,
    session_id: UUID,
    piece_id: UUID | None,
    turn_id: UUID,
    turn: TurnInput,
    artisan_locale: str,
) -> _InputState:
    started = time.monotonic()
    locale = turn.lang or artisan_locale
    degraded: list[DegradedFlag] = []

    if turn.channel == "button":
        _record_input_event(
            deps,
            artisan_id=artisan_id,
            session_id=session_id,
            piece_id=piece_id,
            turn_id=turn_id,
            agent_name="coordinator",
            latency_ms=_elapsed_ms(started),
            extra={"channel": "button"},
        )
        return _InputState("", locale, None, None, degraded)

    if turn.text is not None:
        _record_input_event(
            deps,
            artisan_id=artisan_id,
            session_id=session_id,
            piece_id=piece_id,
            turn_id=turn_id,
            agent_name="coordinator",
            latency_ms=_elapsed_ms(started),
            extra={"channel": turn.channel},
        )
        return _InputState(turn.text.strip(), locale, None, None, degraded)

    assert turn.audio is not None
    content_type = turn.audio_content_type or "audio/webm"
    audio_key = turn.audio_key or await _archive_input_audio(
        deps.storage, artisan_id, turn_id, turn.audio, content_type
    )

    if deps.stt is None:
        _record_input_event(
            deps,
            artisan_id=artisan_id,
            session_id=session_id,
            piece_id=piece_id,
            turn_id=turn_id,
            agent_name="stt",
            latency_ms=_elapsed_ms(started),
            ok=False,
            extra={"reason": "stt_unavailable"},
        )
        if not _is_llm_configured(deps):
            return _InputState(
                "",
                locale,
                None,
                audio_key,
                degraded,
                _assistant_not_connected_outcome(locale),
            )
        return _InputState(
            "",
            locale,
            None,
            audio_key,
            degraded,
            _StepOutcome(
                reply_native=None,
                reply_en=(
                    "Voice transcription is temporarily unavailable. "
                    "Please type your message."
                ),
                needs="type_instead",
                agent_name="stt",
            ),
        )

    try:
        stt_result = await deps.stt.transcribe(
            turn.audio,
            content_type=content_type,
            lang_hint=turn.lang or artisan_locale,
        )
    except Exception:
        degraded.append("stt_fallback")
        _record_input_event(
            deps,
            artisan_id=artisan_id,
            session_id=session_id,
            piece_id=piece_id,
            turn_id=turn_id,
            agent_name="stt",
            latency_ms=_elapsed_ms(started),
            ok=False,
            extra={"reason": "stt_error"},
        )
        if not _is_llm_configured(deps):
            return _InputState(
                "",
                locale,
                None,
                audio_key,
                degraded,
                _assistant_not_connected_outcome(locale),
            )
        return _InputState(
            "",
            locale,
            None,
            audio_key,
            degraded,
            _StepOutcome(
                reply_native=None,
                reply_en=(
                    "Voice transcription is temporarily unavailable. "
                    "Please type your message."
                ),
                needs="type_instead",
                agent_name="stt",
            ),
        )

    text = str(_field(stt_result, "text", _field(stt_result, "text_native", "")) or "")
    transcript_lang = str(_field(stt_result, "lang") or locale)
    confidence = _field(stt_result, "confidence")
    provider = _field(stt_result, "provider")
    provider_str = str(provider) if provider is not None else None
    if provider_str and (
        "groq" in provider_str.lower() or "fallback" in provider_str.lower()
    ):
        degraded.append("stt_fallback")

    resolved_locale = turn.lang or transcript_lang or artisan_locale
    cleaned_text = text.strip()
    transcript = TranscriptView(
        text_native=cleaned_text,
        lang=transcript_lang,
        confidence=confidence,
    )

    is_low_conf = not cleaned_text or (
        confidence is not None and confidence < deps.stt_min_confidence
    )
    if is_low_conf:
        reason = "empty_transcript" if not cleaned_text else "low_confidence"
        _record_input_event(
            deps,
            artisan_id=artisan_id,
            session_id=session_id,
            piece_id=piece_id,
            turn_id=turn_id,
            agent_name="stt",
            latency_ms=_elapsed_ms(started),
            provider=provider_str,
            ok=False,
            extra={"reason": reason},
        )
        reply_native, reply_en, needs = await _compose_reply(
            deps.llm,
            locale=resolved_locale,
            instruction=(
                "You could not hear the artisan clearly. Politely ask them to repeat "
                "what they said in one short sentence."
            ),
            fallback_en="I could not hear that clearly. Please repeat what you said.",
            default_needs="repeat",
        )
        return _InputState(
            cleaned_text,
            resolved_locale,
            transcript,
            audio_key,
            degraded,
            _StepOutcome(
                reply_native=reply_native,
                reply_en=reply_en,
                needs=needs,
                agent_name="stt",
            ),
        )

    _record_input_event(
        deps,
        artisan_id=artisan_id,
        session_id=session_id,
        piece_id=piece_id,
        turn_id=turn_id,
        agent_name="stt",
        latency_ms=_elapsed_ms(started),
        provider=provider_str,
    )
    return _InputState(cleaned_text, resolved_locale, transcript, audio_key, degraded)


def _uuid_or_none(value: Any) -> UUID | None:
    if value is None:
        return None
    return value if isinstance(value, UUID) else UUID(str(value))


async def _execute_haan_in_tx(
    deps: Deps,
    conn: Any,
    *,
    artisan: Any,
    artisan_id: UUID,
    session_id: UUID,
    piece_id: UUID | None,
    prop_piece_id: UUID | None,
    prop_piece: dict[str, Any] | None,
    event_piece_id: UUID | None,
    effective_piece_id: UUID | None,
    turn_id: UUID,
    started: float,
    pending: dict[str, Any],
    utterance_for_log: str | None,
    audio_key: str | None,
    approval_channel: str,
    locale: str,
) -> tuple[_StepOutcome | None, _DeferredReply | None]:
    try:
        expected_hash: str | None = payload_hash(pending["payload"])
    except Exception:
        expected_hash = None

    pre_ok = expected_hash is not None and can_execute(
        DomainProposal(status="approved", payload_hash=pending["payload_hash"]),
        DomainApproval(decision=Decision.HAAN, payload_hash=expected_hash),
        pending["payload"],
    )
    if not pre_ok:
        proposals.mark_decided(conn, artisan_id, pending["id"], "rejected")
        _record_event(
            conn,
            artisan_id=artisan_id,
            session_id=session_id,
            piece_id=event_piece_id,
            turn_id=turn_id,
            step="pending_proposal",
            agent_name="approval_gate",
            latency_ms=_elapsed_ms(started),
            ok=False,
            extra={
                "proposal_id": str(pending["id"]),
                "decision": "HAAN",
                "reason": "hash_mismatch",
            },
        )
        return None, _DeferredReply(
            instruction=(
                "Tell the artisan that the proposal verification hash did not match, "
                "so the action was refused and nothing changed."
            ),
            fallback_en=(
                "Proposal verification failed because the details changed. "
                "No action was taken."
            ),
            piece_id=effective_piece_id,
            override_piece=prop_piece_id is not None,
        )

    executor = deps.agents.get_for_proposal(pending["kind"])
    if executor is None:
        _record_event(
            conn,
            artisan_id=artisan_id,
            session_id=session_id,
            piece_id=event_piece_id,
            turn_id=turn_id,
            step="pending_proposal",
            agent_name="approval_gate",
            latency_ms=_elapsed_ms(started),
            ok=False,
            extra={
                "proposal_id": str(pending["id"]),
                "decision": "HAAN",
                "reason": "no_executor",
            },
        )
        return None, _DeferredReply(
            instruction=(
                "Tell the artisan honestly that executing this proposal step is not "
                "available yet, so no changes were made."
            ),
            fallback_en="This proposal step is not available yet, so no changes were made.",
            proposal=ProposalView.from_row(pending),
            piece_id=effective_piece_id,
            override_piece=prop_piece_id is not None,
        )

    if prop_piece_id is not None and prop_piece is None:
        proposals.mark_decided(conn, artisan_id, pending["id"], "rejected")
        _record_event(
            conn,
            artisan_id=artisan_id,
            session_id=session_id,
            piece_id=None,
            turn_id=turn_id,
            step="pending_proposal",
            agent_name="approval_gate",
            latency_ms=_elapsed_ms(started),
            ok=False,
            extra={
                "proposal_id": str(pending["id"]),
                "decision": "HAAN",
                "reason": "piece_not_found",
                "missing_piece_id": str(prop_piece_id),
            },
        )
        return None, _DeferredReply(
            instruction=(
                "Tell the artisan honestly that the piece for this proposal could not "
                "be found, so nothing was changed."
            ),
            fallback_en=(
                "The piece for this proposal could not be found, so no changes were made."
            ),
            piece_id=None,
            override_piece=True,
        )

    assert expected_hash is not None
    executor_name = str(getattr(executor, "name", executor.__class__.__name__))
    try:
        with _tx(conn):
            approval_row = approvals.append(
                conn,
                artisan_id,
                proposal_id=pending["id"],
                payload_hash=expected_hash,
                decision="HAAN",
                utterance_native=utterance_for_log,
                audio_key=audio_key,
                channel=approval_channel,
            )
            decided = proposals.mark_decided(conn, artisan_id, pending["id"], "approved")
            post_ok = can_execute(
                DomainProposal(status=decided["status"], payload_hash=decided["payload_hash"]),
                DomainApproval(
                    decision=Decision(approval_row["decision"]),
                    payload_hash=approval_row["payload_hash"],
                ),
                decided["payload"],
            )
            if not post_ok:
                raise PermissionError("Proposal failed post-approval verification")
            exec_ctx = Ctx(
                conn=conn,
                artisan=artisan,
                piece=prop_piece,
                llm=deps.llm,
                locale=locale,
                turn_id=turn_id,
                session_id=session_id,
                clock=deps.clock,
            )
            exec_result = await executor.execute_proposal(exec_ctx, decided)
    except PermissionError:
        proposals.mark_decided(conn, artisan_id, pending["id"], "rejected")
        _record_event(
            conn,
            artisan_id=artisan_id,
            session_id=session_id,
            piece_id=event_piece_id,
            turn_id=turn_id,
            step="pending_proposal",
            agent_name=executor_name,
            latency_ms=_elapsed_ms(started),
            ok=False,
            extra={
                "proposal_id": str(pending["id"]),
                "decision": "HAAN",
                "reason": "executor_refused",
            },
        )
        return None, _DeferredReply(
            instruction=(
                "Tell the artisan honestly that executing the proposal was refused "
                "because verification failed, so nothing changed."
            ),
            fallback_en=(
                "Proposal execution was refused because verification failed. "
                "No changes were made."
            ),
            agent_name=executor_name,
            piece_id=effective_piece_id,
            override_piece=prop_piece_id is not None,
        )

    _record_event(
        conn,
        artisan_id=artisan_id,
        session_id=session_id,
        piece_id=event_piece_id,
        turn_id=turn_id,
        step="pending_proposal",
        agent_name=executor_name,
        latency_ms=_elapsed_ms(started),
        tokens=exec_result.tokens,
        extra={
            "proposal_id": str(pending["id"]),
            "decision": "HAAN",
            "kind": pending["kind"],
        },
    )
    return (
        _StepOutcome(
            reply_native=exec_result.reply_native,
            reply_en=exec_result.reply_en,
            needs=exec_result.needs,
            proposal=None,
            agent_name=executor_name,
            piece_id=effective_piece_id,
            override_piece=prop_piece_id is not None,
        ),
        None,
    )


async def _process_pending_in_tx(
    deps: Deps,
    conn: Any,
    *,
    artisan: Any,
    artisan_id: UUID,
    session_id: UUID,
    piece_id: UUID | None,
    turn_id: UUID,
    turn: TurnInput,
    utterance: str,
    locale: str,
    audio_key: str | None,
    started: float,
) -> tuple[bool, _StepOutcome | None, _DeferredReply | None]:
    pending = proposals.get_pending(conn, artisan_id)
    if pending is None:
        if turn.channel == "button" and turn.proposal_id is not None:
            existing = proposals.get(conn, artisan_id, turn.proposal_id)
            _record_event(
                conn,
                artisan_id=artisan_id,
                session_id=session_id,
                piece_id=piece_id,
                turn_id=turn_id,
                step="pending_proposal",
                agent_name="approval_gate",
                latency_ms=_elapsed_ms(started),
                ok=False,
                extra={"reason": "button_no_pending"},
            )
            if existing is None:
                raise ProposalNotFoundError("Proposal not found")
            raise ProposalConflictError(f"Proposal is already {existing['status']}")

        _record_event(
            conn,
            artisan_id=artisan_id,
            session_id=session_id,
            piece_id=piece_id,
            turn_id=turn_id,
            step="pending_proposal",
            agent_name="approval_gate",
            latency_ms=_elapsed_ms(started),
            extra={"pending": False},
        )
        return False, None, None

    prop_piece_id = _uuid_or_none(pending.get("piece_id"))
    prop_piece = pieces.get(conn, artisan_id, prop_piece_id) if prop_piece_id is not None else None
    effective_piece_id = prop_piece_id if prop_piece_id is not None else piece_id
    event_piece_id = prop_piece_id if prop_piece is not None else piece_id

    created_at = parse_utc_datetime(pending["created_at"])
    if parse_utc_datetime(deps.clock()) >= created_at + PROPOSAL_TTL:
        proposals.mark_decided(conn, artisan_id, pending["id"], "expired")
        _record_event(
            conn,
            artisan_id=artisan_id,
            session_id=session_id,
            piece_id=event_piece_id,
            turn_id=turn_id,
            step="pending_proposal",
            agent_name="approval_gate",
            latency_ms=_elapsed_ms(started),
            extra={"proposal_id": str(pending["id"]), "decision": "EXPIRED"},
        )
        return (
            True,
            None,
            _DeferredReply(
                instruction=(
                    "Tell the artisan that the previous proposal expired after 24 hours, "
                    "no changes were made, and they can start again."
                ),
                fallback_en=(
                    "The previous proposal expired after 24 hours, so no changes were made. "
                    "Please tell me what you would like to do next."
                ),
                agent_name="coordinator",
                piece_id=effective_piece_id,
                override_piece=prop_piece_id is not None,
            ),
        )

    if turn.channel == "button" and turn.proposal_id != UUID(str(pending["id"])):
        existing = (
            proposals.get(conn, artisan_id, turn.proposal_id)
            if turn.proposal_id is not None
            else None
        )
        _record_event(
            conn,
            artisan_id=artisan_id,
            session_id=session_id,
            piece_id=event_piece_id,
            turn_id=turn_id,
            step="pending_proposal",
            agent_name="approval_gate",
            latency_ms=_elapsed_ms(started),
            ok=False,
            extra={"reason": "button_proposal_mismatch"},
        )
        if existing is None:
            raise ProposalNotFoundError("Proposal not found")
        raise ProposalConflictError("Proposal does not match the active pending proposal")

    if turn.channel == "button":
        decision = Decision(turn.decision)
        approval_channel = "button"
        utterance_for_log: str | None = None
    else:
        if turn.channel == "whatsapp" and not whatsapp.is_proposal_delivered(
            conn,
            artisan_id,
            pending["id"],
            pending["payload_hash"],
            sent_at=turn.sent_at,
        ):
            _record_event(
                conn,
                artisan_id=artisan_id,
                session_id=session_id,
                piece_id=event_piece_id,
                turn_id=turn_id,
                step="pending_proposal",
                agent_name="approval_gate",
                latency_ms=_elapsed_ms(started),
                ok=False,
                extra={
                    "proposal_id": str(pending["id"]),
                    "reason": "whatsapp_proposal_not_delivered",
                },
            )
            return (
                True,
                _StepOutcome(
                    reply_native=_format_unheard_whatsapp_proposal(
                        str(pending["spoken_summary"]),
                        locale,
                    ),
                    reply_en=(
                        "Please review this pending proposal and reply Haan or Na to confirm."
                    ),
                    proposal=ProposalView.from_row(pending),
                    agent_name="approval_gate",
                    piece_id=effective_piece_id,
                    override_piece=prop_piece_id is not None,
                ),
                None,
            )
        decision = classify(utterance, locale)
        approval_channel = (
            "voice" if (turn.audio is not None and turn.channel == "pwa") else turn.channel
        )
        utterance_for_log = utterance

    if decision is Decision.UNCLEAR:
        approvals.append(
            conn,
            artisan_id,
            proposal_id=pending["id"],
            payload_hash=pending["payload_hash"],
            decision="UNCLEAR",
            utterance_native=utterance_for_log,
            audio_key=audio_key,
            channel=approval_channel,
        )
        _record_event(
            conn,
            artisan_id=artisan_id,
            session_id=session_id,
            piece_id=event_piece_id,
            turn_id=turn_id,
            step="pending_proposal",
            agent_name="approval_gate",
            latency_ms=_elapsed_ms(started),
            extra={"proposal_id": str(pending["id"]), "decision": "UNCLEAR"},
        )
        return (
            True,
            _StepOutcome(
                reply_native=pending["spoken_summary"],
                reply_en=(
                    "I did not catch a clear yes or no. Please confirm the pending proposal."
                ),
                proposal=ProposalView.from_row(pending),
                agent_name="approval_gate",
                piece_id=effective_piece_id,
                override_piece=prop_piece_id is not None,
            ),
            None,
        )

    if decision is Decision.NA:
        approvals.append(
            conn,
            artisan_id,
            proposal_id=pending["id"],
            payload_hash=pending["payload_hash"],
            decision="NA",
            utterance_native=utterance_for_log,
            audio_key=audio_key,
            channel=approval_channel,
        )
        proposals.mark_decided(conn, artisan_id, pending["id"], "rejected")
        _record_event(
            conn,
            artisan_id=artisan_id,
            session_id=session_id,
            piece_id=event_piece_id,
            turn_id=turn_id,
            step="pending_proposal",
            agent_name="approval_gate",
            latency_ms=_elapsed_ms(started),
            extra={"proposal_id": str(pending["id"]), "decision": "NA"},
        )
        return (
            True,
            None,
            _DeferredReply(
                instruction=(
                    "The artisan said no to the proposal and it was cancelled "
                    "without changes. Politely ask what they would like to change."
                ),
                fallback_en="Okay, I cancelled that proposal. What would you like to change?",
                piece_id=effective_piece_id,
                override_piece=prop_piece_id is not None,
            ),
        )

    immediate, deferred = await _execute_haan_in_tx(
        deps,
        conn,
        artisan=artisan,
        artisan_id=artisan_id,
        session_id=session_id,
        piece_id=piece_id,
        prop_piece_id=prop_piece_id,
        prop_piece=prop_piece,
        event_piece_id=event_piece_id,
        effective_piece_id=effective_piece_id,
        turn_id=turn_id,
        started=started,
        pending=pending,
        utterance_for_log=utterance_for_log,
        audio_key=audio_key,
        approval_channel=approval_channel,
        locale=locale,
    )
    return True, immediate, deferred


async def _step_pending_proposal(
    deps: Deps,
    *,
    artisan: Any,
    artisan_id: UUID,
    session_id: UUID,
    piece_id: UUID | None,
    turn_id: UUID,
    turn: TurnInput,
    utterance: str,
    locale: str,
    audio_key: str | None,
) -> _StepOutcome | None:
    started = time.monotonic()
    with open_conn(deps.conn) as conn:
        with _tx(conn):
            handled, immediate, deferred = await _process_pending_in_tx(
                deps,
                conn,
                artisan=artisan,
                artisan_id=artisan_id,
                session_id=session_id,
                piece_id=piece_id,
                turn_id=turn_id,
                turn=turn,
                utterance=utterance,
                locale=locale,
                audio_key=audio_key,
                started=started,
            )

    if not handled:
        return None
    if immediate is not None:
        return immediate
    assert deferred is not None
    reply_native, reply_en, needs = await _compose_reply(
        deps.llm,
        locale=locale,
        instruction=deferred.instruction,
        fallback_en=deferred.fallback_en,
        default_needs=deferred.default_needs,
    )
    return _StepOutcome(
        reply_native=reply_native,
        reply_en=reply_en,
        needs=needs,
        proposal=deferred.proposal,
        agent_name=deferred.agent_name,
        piece_id=deferred.piece_id,
        override_piece=deferred.override_piece,
    )


async def _step_route_and_agent(
    deps: Deps,
    *,
    artisan: Any,
    artisan_id: UUID,
    session_id: UUID,
    piece: dict[str, Any] | None,
    piece_id: UUID | None,
    turn_id: UUID,
    utterance: str,
    locale: str,
) -> _StepOutcome:
    stage: str | None = str(piece["stage"]) if piece is not None else None
    onboarded = _artisan_onboarded(artisan)

    if not _is_llm_configured(deps):
        return _assistant_not_connected_outcome(locale)

    route_started = time.monotonic()
    intent = await route_intent(deps.llm, utterance, stage, locale)
    if stage is None and intent in {Intent.PHOTOS, Intent.STORY}:
        with open_conn(deps.conn) as conn:
            with _tx(conn):
                piece = pieces.create(conn, artisan_id)
                piece_id = UUID(str(piece["id"]))
                stage = str(piece.get("stage") or "DRAFT")
                conn.execute(
                    "UPDATE sessions SET active_piece_id = %s WHERE id = %s AND artisan_id = %s",
                    (piece_id, session_id, artisan_id),
                )

    allowed = _is_intent_allowed(intent, stage, onboarded)

    with open_conn(deps.conn) as conn:
        with _tx(conn):
            _record_event(
                conn,
                artisan_id=artisan_id,
                session_id=session_id,
                piece_id=piece_id,
                turn_id=turn_id,
                step="route",
                agent_name="router",
                latency_ms=_elapsed_ms(route_started),
                extra={"intent": intent.value, "stage": stage, "allowed": allowed},
            )

    if not allowed:
        if intent is Intent.ONBOARD and onboarded:
            instruction = (
                "Tell the artisan briefly that their profile is already set up, "
                "and ask how you can help with a piece."
            )
            fallback_en = "Your profile is already set up. How can I help with a piece?"
        elif intent is Intent.UNKNOWN:
            instruction = (
                f"The artisan said: {utterance!r}. Answer their message naturally, warmly, and "
                "helpfully in 1 or 2 short sentences as their Hastakshar craft assistant, and "
                "gently mention you can help with photos, story, pricing, or orders."
            )
            fallback_en = (
                "I did not understand that. Please tell me if you want help with photos, "
                "story, price, or listing."
            )
        elif stage is None:
            instruction = (
                f"Tell the artisan politely that '{intent.value}' needs an active piece first, "
                "and ask them to open or create a piece."
            )
            fallback_en = "Please select or create a piece first before doing that step."
        else:
            allowed_list = ", ".join(
                sorted(item.value for item in _STAGE_ALLOWED_INTENTS.get(stage, frozenset()))
            )
            instruction = (
                f"Tell the artisan politely that '{intent.value}' is not allowed while the piece "
                f"is in stage '{stage}', and mention the allowed steps: {allowed_list}."
            )
            fallback_en = (
                f"That step is not allowed while the piece is in {stage}. "
                f"Available steps here: {allowed_list}."
            )
        reply_native, reply_en, needs = await _compose_reply(
            deps.llm,
            locale=locale,
            instruction=instruction,
            fallback_en=fallback_en,
        )
        return _StepOutcome(reply_native=reply_native, reply_en=reply_en, needs=needs)

    if intent is Intent.SMALLTALK:
        if stage is None:
            instruction = (
                f"The artisan said: {utterance!r}. Reply warmly in 1 or 2 short sentences "
                "and ask if they want help starting a piece, adding photos, writing a story, "
                "setting a price, or checking orders."
            )
            fallback_en = (
                "Namaste! How can I help you today — photos, story, pricing, or orders?"
            )
        else:
            allowed_list = ", ".join(
                sorted(item.value for item in _STAGE_ALLOWED_INTENTS.get(stage, frozenset()))
            )
            instruction = (
                f"The artisan said: {utterance!r} while working on a piece in stage '{stage}'. "
                f"Reply warmly in 1 or 2 short sentences and mention they can continue with: "
                f"{allowed_list}."
            )
            fallback_en = (
                f"Namaste! Your piece is in {stage}. Tell me if you want help with {allowed_list}."
            )
        reply_native, reply_en, needs = await _compose_reply(
            deps.llm,
            locale=locale,
            instruction=instruction,
            fallback_en=fallback_en,
        )
        return _StepOutcome(
            reply_native=reply_native,
            reply_en=reply_en,
            needs=needs,
            agent_name="coordinator",
        )

    agent_started = time.monotonic()
    agent = deps.agents.get_for_intent(intent)
    if agent is None:
        with open_conn(deps.conn) as conn:
            with _tx(conn):
                _record_event(
                    conn,
                    artisan_id=artisan_id,
                    session_id=session_id,
                    piece_id=piece_id,
                    turn_id=turn_id,
                    step="agent",
                    agent_name="coordinator",
                    latency_ms=_elapsed_ms(agent_started),
                    extra={"intent": intent.value, "registered": False},
                )
        reply_native, reply_en, needs = await _compose_reply(
            deps.llm,
            locale=locale,
            instruction=(
                f"Tell the artisan honestly in 1 or 2 short sentences that the '{intent.value}' "
                "step is not available yet and no changes were made."
            ),
            fallback_en="This step is not available yet.",
        )
        return _StepOutcome(reply_native=reply_native, reply_en=reply_en, needs=needs)

    agent_name = str(getattr(agent, "name", agent.__class__.__name__))
    with open_conn(deps.conn) as conn:
        with _tx(conn):
            ctx = Ctx(
                conn=conn,
                artisan=artisan,
                piece=piece,
                llm=deps.llm,
                locale=locale,
                turn_id=turn_id,
                session_id=session_id,
                clock=deps.clock,
            )
            try:
                agent_result: AgentResult = await agent.handle(ctx, intent, utterance)
            except Exception as exc:
                if _is_unique_violation(exc):
                    raise ProposalPendingError(
                        "An active pending proposal already exists for this artisan"
                    ) from exc
                raise

            forbidden = _FORBIDDEN_OUTSIDE_EXECUTE & set(agent_result.piece_updates)
            if forbidden:
                raise PermissionError(
                    "Agent cannot write protected fields "
                    f"{sorted(forbidden)} outside execute_proposal"
                )
            if agent_result.piece_updates and piece_id is not None:
                pieces.update_fields(conn, artisan_id, piece_id, **agent_result.piece_updates)

            active_proposal: ProposalView | None = None
            if agent_result.proposal is not None:
                if proposals.get_pending(conn, artisan_id) is not None:
                    raise ProposalPendingError(
                        "An active pending proposal already exists for this artisan"
                    )
                draft = agent_result.proposal
                p_hash = payload_hash(draft.payload)
                try:
                    created_prop = proposals.create_pending(
                        conn,
                        artisan_id,
                        piece_id=draft.piece_id or piece_id,
                        inquiry_id=draft.inquiry_id,
                        kind=draft.kind,
                        payload=draft.payload,
                        payload_hash=p_hash,
                        spoken_summary=draft.spoken_summary,
                    )
                except Exception as exc:
                    if _is_unique_violation(exc):
                        raise ProposalPendingError(
                            "An active pending proposal already exists for this artisan"
                        ) from exc
                    raise
                active_proposal = ProposalView.from_row(created_prop)
            else:
                pending_after = proposals.get_pending(conn, artisan_id)
                if pending_after is not None:
                    active_proposal = ProposalView.from_row(pending_after)

            _record_event(
                conn,
                artisan_id=artisan_id,
                session_id=session_id,
                piece_id=piece_id,
                turn_id=turn_id,
                step="agent",
                agent_name=agent_name,
                latency_ms=_elapsed_ms(agent_started),
                tokens=agent_result.tokens,
                extra={"intent": intent.value, **agent_result.metadata},
            )
            return _StepOutcome(
                reply_native=agent_result.reply_native,
                reply_en=agent_result.reply_en,
                needs=agent_result.needs,
                proposal=active_proposal,
                agent_name=agent_name,
            )


async def _step_reply_audio(
    deps: Deps,
    *,
    artisan_id: UUID,
    turn_id: UUID,
    reply_native: str | None,
    locale: str,
    degraded: list[DegradedFlag],
) -> _ReplyAudioResult:
    started = time.monotonic()
    if reply_native is None or not reply_native.strip():
        return _ReplyAudioResult(
            audio_url=None,
            latency_ms=_elapsed_ms(started),
            ok=True,
            extra={"skipped": True},
        )

    if deps.tts is None or deps.storage is None:
        if "tts_fallback" not in degraded:
            degraded.append("tts_fallback")
        return _ReplyAudioResult(
            audio_url=None,
            latency_ms=_elapsed_ms(started),
            ok=False,
            extra={"degraded": "tts_fallback", "reason": "service_unavailable"},
        )

    try:
        audio_out = await deps.tts.synthesize(reply_native, lang=locale)
        raw_bytes: bytes | None = None
        for attr in ("bytes", "data", "audio", "content"):
            candidate = _field(audio_out, attr)
            if candidate is not None:
                raw_bytes = bytes(candidate)
                break
        if raw_bytes is None:
            raise ValueError("TTS audio payload missing bytes")
        content_type = str(_field(audio_out, "content_type") or "audio/wav")
        ext = _audio_ext(content_type)
        audio_key = f"artisans/{artisan_id}/audio/{turn_id}.{ext}"
        await deps.storage.put_bytes(artisan_id, audio_key, raw_bytes, content_type=content_type)
        signed = deps.storage.presign_get(artisan_id, audio_key)
        if inspect.isawaitable(signed):
            signed = await signed
        audio_url = str(signed)
    except Exception:
        if "tts_fallback" not in degraded:
            degraded.append("tts_fallback")
        return _ReplyAudioResult(
            audio_url=None,
            latency_ms=_elapsed_ms(started),
            ok=False,
            extra={"degraded": "tts_fallback"},
        )

    return _ReplyAudioResult(
        audio_url=audio_url,
        latency_ms=_elapsed_ms(started),
        ok=True,
        extra={"audio_key": audio_key},
    )


def _step_persist(
    conn: Any,
    *,
    artisan_id: UUID,
    session_id: UUID,
    piece_id: UUID | None,
    turn_id: UUID,
    turn: TurnInput,
    utterance: str,
    locale: str,
    outcome: _StepOutcome,
) -> dict[str, Any] | None:
    started = time.monotonic()
    user_content = f"[{turn.decision}]" if turn.channel == "button" else utterance
    sessions.add_message(
        conn,
        artisan_id,
        session_id,
        role="user",
        content_native=user_content,
        content_en=None,
        locale=locale,
        agent_name=None,
    )
    sessions.add_message(
        conn,
        artisan_id,
        session_id,
        role="assistant",
        content_native=outcome.reply_native or outcome.reply_en,
        content_en=outcome.reply_en,
        locale=locale,
        agent_name=outcome.agent_name,
    )
    refreshed_piece = pieces.get(conn, artisan_id, piece_id) if piece_id is not None else None
    _record_event(
        conn,
        artisan_id=artisan_id,
        session_id=session_id,
        piece_id=refreshed_piece["id"] if refreshed_piece is not None else None,
        turn_id=turn_id,
        step="persist",
        agent_name="persist",
        latency_ms=_elapsed_ms(started),
    )
    return refreshed_piece


def _resolve_session_and_piece(
    conn: Any,
    *,
    artisan_id: UUID,
    turn: TurnInput,
    default_locale: str,
) -> tuple[UUID, dict[str, Any] | None]:
    session_row: dict[str, Any] | None = None
    if turn.session_id is not None:
        session_row = sessions.get(conn, artisan_id, turn.session_id)

    piece_id = turn.piece_id
    if piece_id is None and session_row is not None:
        raw_active = session_row.get("active_piece_id")
        if raw_active is not None:
            piece_id = raw_active if isinstance(raw_active, UUID) else UUID(str(raw_active))

    piece: dict[str, Any] | None = None
    if piece_id is not None:
        piece = pieces.get(conn, artisan_id, piece_id)
        if piece is None:
            raise PieceNotFoundError("Piece not found")

    if session_row is None:
        session_row = sessions.create(
            conn,
            artisan_id,
            active_piece_id=piece_id,
            locale=turn.lang or default_locale,
            channel=turn.channel,
        )

    raw_sid = session_row["id"]
    session_id = raw_sid if isinstance(raw_sid, UUID) else UUID(str(raw_sid))
    return session_id, piece


async def handle_turn(deps: Deps, artisan: Any, turn: TurnInput) -> TurnResult:
    """Execute one voice, text, or button turn through the coordinator state machine."""
    turn_id = uuid4()
    artisan_id = _artisan_id(artisan)
    artisan_locale = _artisan_locale(artisan)

    with open_conn(deps.conn) as conn:
        with _tx(conn):
            session_id, piece = _resolve_session_and_piece(
                conn,
                artisan_id=artisan_id,
                turn=turn,
                default_locale=artisan_locale,
            )
    piece_id = UUID(str(piece["id"])) if piece is not None else None

    input_state = await _step_input(
        deps,
        artisan_id=artisan_id,
        session_id=session_id,
        piece_id=piece_id,
        turn_id=turn_id,
        turn=turn,
        artisan_locale=artisan_locale,
    )

    outcome = input_state.early_outcome
    if outcome is None:
        outcome = await _step_pending_proposal(
            deps,
            artisan=artisan,
            artisan_id=artisan_id,
            session_id=session_id,
            piece_id=piece_id,
            turn_id=turn_id,
            turn=turn,
            utterance=input_state.utterance,
            locale=input_state.locale,
            audio_key=input_state.audio_key,
        )

    if outcome is None:
        outcome = await _step_route_and_agent(
            deps,
            artisan=artisan,
            artisan_id=artisan_id,
            session_id=session_id,
            piece=piece,
            piece_id=piece_id,
            turn_id=turn_id,
            utterance=input_state.utterance,
            locale=input_state.locale,
        )

    target_piece_id = outcome.piece_id if outcome.override_piece else piece_id

    reply_audio = await _step_reply_audio(
        deps,
        artisan_id=artisan_id,
        turn_id=turn_id,
        reply_native=outcome.reply_native,
        locale=input_state.locale,
        degraded=input_state.degraded,
    )

    with open_conn(deps.conn) as conn:
        with _tx(conn):
            event_piece_id = (
                target_piece_id
                if (target_piece_id is not None and pieces.get(conn, artisan_id, target_piece_id))
                else None
            )
            _record_event(
                conn,
                artisan_id=artisan_id,
                session_id=session_id,
                piece_id=event_piece_id,
                turn_id=turn_id,
                step="reply",
                agent_name="tts",
                latency_ms=reply_audio.latency_ms,
                ok=reply_audio.ok,
                extra=reply_audio.extra,
            )
            refreshed_piece = _step_persist(
                conn,
                artisan_id=artisan_id,
                session_id=session_id,
                piece_id=target_piece_id,
                turn_id=turn_id,
                turn=turn,
                utterance=input_state.utterance,
                locale=input_state.locale,
                outcome=outcome,
            )

    return TurnResult(
        turn_id=turn_id,
        transcript=input_state.transcript,
        reply=ReplyView(
            text_native=outcome.reply_native,
            text_en=outcome.reply_en,
            audio_url=reply_audio.audio_url,
            lang=input_state.locale,
        ),
        proposal=outcome.proposal,
        piece=PieceView.from_row(refreshed_piece) if refreshed_piece is not None else None,
        needs=outcome.needs,
        degraded=input_state.degraded,
    )
