from __future__ import annotations

import copy
import hashlib
from collections.abc import Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

import psycopg.errors
from psycopg.types.json import Jsonb
from pydantic import BaseModel

from app.agents.base import AgentResult, Ctx, Intent, ProposalDraft
from app.db.repos import approvals, pieces
from app.domain.approval import Approval as DomainApproval
from app.domain.approval import Decision, can_execute
from app.domain.approval import Proposal as DomainProposal
from app.services.storage.base import ObjectInfo, PresignedPut, validate_artisan_key


class FakeLLMUnavailable(RuntimeError):
    """Fake LLM unavailable error used in tests."""


class FakeLLMInvalidOutput(ValueError):
    """Fake LLM invalid output error used in tests."""


class FakeSpeechUnavailable(RuntimeError):
    """Fake STT/TTS unavailable error used in tests."""


class FakeStorageError(RuntimeError):
    """Fake S3 storage error used in tests."""


@dataclass(frozen=True, slots=True)
class FakeTranscript:
    """Test double matching app.services.speech.Transcript."""

    text: str
    lang: str
    confidence: float | None
    provider: str = "sarvam"


@dataclass(frozen=True, slots=True)
class FakeAudio:
    """Test double matching app.services.speech.Audio."""

    bytes: bytes
    content_type: str = "audio/wav"
    duration_ms: int | None = 500


def make_artisan(
    *,
    artisan_id: UUID | None = None,
    locale: str = "hi-IN",
    name_native: str | None = "Rekha Devi",
    name_en: str | None = "Rekha Devi",
    craft: str | None = "Ikat",
    looms: int | None = 1,
    onboarded: bool | None = None,
) -> dict[str, Any]:
    """Build a test artisan dictionary."""
    data: dict[str, Any] = {
        "id": artisan_id or uuid4(),
        "phone_masked": "+91******1234",
        "name_native": name_native,
        "name_en": name_en,
        "locale": locale,
        "village": "Pochampally",
        "cluster": "Nalgonda",
        "cluster_native": "Pochampally",
        "craft": craft,
        "looms": looms,
        "days_per_piece_default": 5,
        "wage_rate_inr_hr": Decimal("75"),
    }
    if onboarded is not None:
        data["onboarded"] = onboarded
    return data


class FakeLLM:
    """Scripted fake LLM implementing complete_json and complete_text."""

    def __init__(
        self,
        *,
        json_responses: list[BaseModel | dict[str, Any] | Exception] | None = None,
        text_responses: list[str | Exception] | None = None,
    ) -> None:
        self._json_responses = list(json_responses or [])
        self._text_responses = list(text_responses or [])
        self.json_calls: list[dict[str, Any]] = []
        self.text_calls: list[dict[str, Any]] = []

    async def complete_json(
        self,
        *,
        system: str,
        user: str,
        schema: type[BaseModel],
        temperature: float = 0.0,
        max_tokens: int = 600,
    ) -> BaseModel:
        self.json_calls.append(
            {
                "system": system,
                "user": user,
                "schema": schema,
                "temperature": temperature,
                "max_tokens": max_tokens,
            }
        )
        if not self._json_responses:
            raise FakeLLMUnavailable("No scripted JSON response")
        item = self._json_responses.pop(0)
        if isinstance(item, Exception):
            raise item
        if isinstance(item, schema):
            return item
        return schema.model_validate(item)

    async def complete_text(
        self,
        *,
        system: str,
        user: str,
        temperature: float = 0.3,
        max_tokens: int = 200,
    ) -> str:
        self.text_calls.append(
            {
                "system": system,
                "user": user,
                "temperature": temperature,
                "max_tokens": max_tokens,
            }
        )
        if not self._text_responses:
            return "Fake reply in target locale."
        item = self._text_responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


class FakeSTT:
    """Scripted fake STT service."""

    def __init__(self, responses: list[FakeTranscript | Exception] | None = None) -> None:
        self._responses = list(responses or [])
        self.calls: list[dict[str, Any]] = []

    async def transcribe(
        self,
        audio: bytes,
        *,
        content_type: str,
        lang_hint: str | None,
    ) -> FakeTranscript:
        self.calls.append(
            {"audio": audio, "content_type": content_type, "lang_hint": lang_hint}
        )
        if not self._responses:
            raise FakeSpeechUnavailable("No scripted STT response")
        item = self._responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


class FakeTTS:
    """Scripted fake TTS service."""

    def __init__(self, responses: list[FakeAudio | Exception] | None = None) -> None:
        self._responses = list(responses or [])
        self.calls: list[dict[str, Any]] = []

    async def synthesize(self, text: str, *, lang: str) -> FakeAudio:
        self.calls.append({"text": text, "lang": lang})
        if not self._responses:
            return FakeAudio(bytes=b"RIFFfakewav", content_type="audio/wav", duration_ms=420)
        item = self._responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


class FakeStorage:
    """In-memory S3 storage fake enforcing S3Storage signatures and artisan scoping."""

    def __init__(self, *, fail_put: bool = False) -> None:
        self.objects: dict[str, tuple[bytes, str]] = {}
        self.put_calls: list[tuple[str, str]] = []
        self.presign_calls: list[str] = []
        self.fail_put = fail_put

    def presign_put(
        self,
        artisan_id: UUID | str,
        key: str,
        *,
        content_type: str,
        max_bytes: int,
        expires: int = 300,
    ) -> PresignedPut:
        validated = validate_artisan_key(artisan_id, key)
        return PresignedPut(
            url=f"https://storage.fake/put/{validated}?expires={expires}",
            method="PUT",
            headers={"Content-Type": content_type},
            key=validated,
            max_bytes=max_bytes,
            expires_in=expires,
        )

    def presign_get(
        self,
        artisan_id: UUID | str,
        key: str,
        *,
        expires: int = 300,
    ) -> str:
        validated = validate_artisan_key(artisan_id, key)
        self.presign_calls.append(validated)
        return f"https://storage.fake/{validated}?expires={expires}"

    async def head(self, artisan_id: UUID | str, key: str) -> ObjectInfo | None:
        validated = validate_artisan_key(artisan_id, key)
        item = self.objects.get(validated)
        if item is None:
            return None
        data, content_type = item
        return ObjectInfo(
            size=len(data),
            content_type=content_type,
            etag=hashlib.md5(data).hexdigest(),
        )

    async def put_bytes(
        self,
        artisan_id: UUID | str,
        key: str,
        data: bytes,
        *,
        content_type: str,
    ) -> None:
        validated = validate_artisan_key(artisan_id, key)
        self.put_calls.append((validated, content_type))
        if self.fail_put:
            raise FakeStorageError("Simulated storage upload failure")
        self.objects[validated] = (data, content_type)

    async def get_bytes(self, artisan_id: UUID | str, key: str) -> bytes:
        validated = validate_artisan_key(artisan_id, key)
        return self.objects[validated][0]


class FakeRedis:
    """Minimal Redis fake for Idempotency-Key route testing."""

    def __init__(self, *, fail_get: bool = False) -> None:
        self.store: dict[str, str] = {}
        self.fail_get = fail_get

    def get(self, key: str) -> str | None:
        if self.fail_get:
            raise ConnectionError("Redis unavailable")
        return self.store.get(key)

    def set(self, key: str, value: str, *, ex: int | None = None) -> bool:
        _ = ex
        self.store[key] = value
        return True


def _unwrap_jsonb(val: Any) -> Any:
    if isinstance(val, Jsonb):
        return copy.deepcopy(val.obj)
    return copy.deepcopy(val)


class _RecordingCursor:
    def __init__(self, row: dict[str, Any] | None, rows: list[dict[str, Any]]) -> None:
        self._row = row
        self._rows = rows

    def fetchone(self) -> dict[str, Any] | None:
        return copy.deepcopy(self._row)

    def fetchall(self) -> list[dict[str, Any]]:
        return copy.deepcopy(self._rows)


class RecordingConn:
    """In-memory SQL-aware connection recording every SQL call and enforcing repo constraints."""

    def __init__(self, *, now: datetime | None = None) -> None:
        self.now = now or datetime(2026, 12, 9, 12, 0, 0, tzinfo=UTC)
        self.calls: list[tuple[str, tuple[Any, ...] | None]] = []
        self.pieces: dict[UUID, dict[str, Any]] = {}
        self.proposals: dict[UUID, dict[str, Any]] = {}
        self.approvals: list[dict[str, Any]] = []
        self.sessions: dict[UUID, dict[str, Any]] = {}
        self.messages: list[dict[str, Any]] = []
        self.agent_events: list[dict[str, Any]] = []
        self.whatsapp_proposal_deliveries: dict[tuple[UUID, UUID, str], dict[str, Any]] = {}
        self.in_transaction = 0
        self.committed_count = 0
        self.rolled_back_count = 0

    @contextmanager
    def transaction(self) -> Any:
        snapshot = (
            copy.deepcopy(self.pieces),
            copy.deepcopy(self.proposals),
            copy.deepcopy(self.approvals),
            copy.deepcopy(self.sessions),
            copy.deepcopy(self.messages),
            copy.deepcopy(self.agent_events),
            copy.deepcopy(self.whatsapp_proposal_deliveries),
        )
        self.in_transaction += 1
        try:
            yield self
        except Exception:
            (
                self.pieces,
                self.proposals,
                self.approvals,
                self.sessions,
                self.messages,
                self.agent_events,
                self.whatsapp_proposal_deliveries,
            ) = snapshot
            self.rolled_back_count += 1
            raise
        else:
            if self.in_transaction == 1:
                self.committed_count += 1
        finally:
            self.in_transaction -= 1

    def seed_piece(
        self,
        artisan_id: UUID,
        *,
        piece_id: UUID | None = None,
        stage: str = "DRAFT",
        title: str | None = "Ikat Dupatta",
        price_inr: Decimal | None = None,
        cost_floor_inr: Decimal | None = None,
    ) -> dict[str, Any]:
        pid = piece_id or uuid4()
        row = {
            "id": pid,
            "artisan_id": artisan_id,
            "stage": stage,
            "title": title,
            "attributes": {},
            "claims": [],
            "truth_lock_passed": False,
            "photos": [],
            "story_native": None,
            "story_en": None,
            "craft_terms": [],
            "cost_inputs": {},
            "cost_floor_inr": cost_floor_inr,
            "market_band": {},
            "price_inr": price_inr,
            "created_at": self.now,
            "updated_at": self.now,
        }
        self.pieces[pid] = row
        return copy.deepcopy(row)

    def seed_pending_proposal(
        self,
        artisan_id: UUID,
        *,
        piece_id: UUID | None = None,
        kind: str = "price",
        payload: dict[str, Any],
        payload_hash: str,
        spoken_summary: str,
        created_at: datetime | None = None,
    ) -> dict[str, Any]:
        for existing in self.proposals.values():
            if existing["artisan_id"] == artisan_id and existing["status"] == "pending":
                raise psycopg.errors.UniqueViolation(
                    "duplicate key value violates unique constraint "
                    "idx_proposals_one_pending_per_artisan"
                )
        prop_id = uuid4()
        row = {
            "id": prop_id,
            "artisan_id": artisan_id,
            "piece_id": piece_id,
            "inquiry_id": None,
            "kind": kind,
            "payload": copy.deepcopy(payload),
            "payload_hash": payload_hash,
            "spoken_summary": spoken_summary,
            "status": "pending",
            "created_at": created_at or self.now,
            "decided_at": None,
        }
        self.proposals[prop_id] = row
        return copy.deepcopy(row)

    def execute(self, sql: str, params: tuple[Any, ...] | None = None) -> _RecordingCursor:
        self.calls.append((sql, params))
        normalized = " ".join(sql.split()).upper()
        args = params or ()

        if normalized.startswith("INSERT INTO PIECES"):
            artisan_id, title = args
            row = self.seed_piece(artisan_id, title=title)
            return _RecordingCursor(row, [row])

        if "SELECT * FROM PIECES WHERE ID = %S AND ARTISAN_ID = %S" in normalized:
            piece_id, artisan_id = args
            row = self.pieces.get(piece_id)
            match = row if row is not None and row["artisan_id"] == artisan_id else None
            return _RecordingCursor(match, [match] if match else [])

        if (
            normalized.startswith("UPDATE PIECES SET STAGE = %S")
            and "FROM PROPOSALS AS P" in normalized
        ):
            stage, piece_id, artisan_id, proposal_id, p_aid, kind, a_aid = args
            piece = self.pieces.get(piece_id)
            prop = self.proposals.get(proposal_id)
            has_haan = any(
                app["proposal_id"] == proposal_id
                and app["artisan_id"] == a_aid
                and app["decision"] == "HAAN"
                and prop is not None
                and app["payload_hash"] == prop["payload_hash"]
                for app in self.approvals
            )
            if (
                piece is not None
                and piece["artisan_id"] == artisan_id
                and prop is not None
                and prop["artisan_id"] == p_aid
                and prop["piece_id"] == piece_id
                and prop["kind"] == kind
                and prop["status"] == "approved"
                and has_haan
            ):
                piece["stage"] = stage
                piece["updated_at"] = self.now
                return _RecordingCursor(piece, [piece])
            return _RecordingCursor(None, [])

        if normalized.startswith("UPDATE PIECES SET STAGE = %S"):
            stage, piece_id, artisan_id = args
            piece = self.pieces.get(piece_id)
            if piece is not None and piece["artisan_id"] == artisan_id:
                piece["stage"] = stage
                piece["updated_at"] = self.now
                return _RecordingCursor(piece, [piece])
            return _RecordingCursor(None, [])

        if normalized.startswith("UPDATE PIECES SET "):
            set_part = sql.split("SET", 1)[1].split("WHERE", 1)[0]
            assignments = [part.strip() for part in set_part.split(",")]
            field_names = [
                item.split("=", 1)[0].strip()
                for item in assignments
                if "updated_at" not in item.lower()
            ]
            piece_id, artisan_id = args[-2], args[-1]
            piece = self.pieces.get(piece_id)
            if piece is not None and piece["artisan_id"] == artisan_id:
                for col, val in zip(field_names, args[:-2], strict=True):
                    piece[col] = _unwrap_jsonb(val)
                piece["updated_at"] = self.now
                return _RecordingCursor(piece, [piece])
            return _RecordingCursor(None, [])

        if normalized.startswith("INSERT INTO PROPOSALS"):
            artisan_id, piece_id, inquiry_id, kind, payload, p_hash, summary = args
            for existing in self.proposals.values():
                if existing["artisan_id"] == artisan_id and existing["status"] == "pending":
                    raise psycopg.errors.UniqueViolation(
                        "duplicate key value violates unique constraint "
                        "idx_proposals_one_pending_per_artisan"
                    )
            prop_id = uuid4()
            row = {
                "id": prop_id,
                "artisan_id": artisan_id,
                "piece_id": piece_id,
                "inquiry_id": inquiry_id,
                "kind": kind,
                "payload": _unwrap_jsonb(payload),
                "payload_hash": p_hash,
                "spoken_summary": summary,
                "status": "pending",
                "created_at": self.now,
                "decided_at": None,
            }
            self.proposals[prop_id] = row
            return _RecordingCursor(row, [row])

        if "FROM PROPOSALS WHERE ARTISAN_ID = %S AND STATUS = 'PENDING'" in normalized:
            (artisan_id,) = args
            match = next(
                (
                    p
                    for p in self.proposals.values()
                    if p["artisan_id"] == artisan_id and p["status"] == "pending"
                ),
                None,
            )
            return _RecordingCursor(match, [match] if match else [])

        if "FROM PROPOSALS WHERE ID = %S AND ARTISAN_ID = %S" in normalized:
            proposal_id, artisan_id = args
            row = self.proposals.get(proposal_id)
            match = row if row is not None and row["artisan_id"] == artisan_id else None
            return _RecordingCursor(match, [match] if match else [])

        if normalized.startswith("UPDATE PROPOSALS SET STATUS = %S"):
            status_val, proposal_id, artisan_id, _ = args
            prop = self.proposals.get(proposal_id)
            if prop is None or prop["artisan_id"] != artisan_id or prop["status"] != "pending":
                return _RecordingCursor(None, [])
            if status_val == "approved":
                has_haan = any(
                    app["proposal_id"] == proposal_id
                    and app["artisan_id"] == artisan_id
                    and app["decision"] == "HAAN"
                    and app["payload_hash"] == prop["payload_hash"]
                    for app in self.approvals
                )
                if not has_haan:
                    return _RecordingCursor(None, [])
            prop["status"] = status_val
            prop["decided_at"] = self.now
            return _RecordingCursor(prop, [prop])

        if normalized.startswith("INSERT INTO APPROVALS"):
            artisan_id, proposal_id, p_hash, decision, utt, audio_key, channel = args
            row = {
                "id": uuid4(),
                "artisan_id": artisan_id,
                "proposal_id": proposal_id,
                "payload_hash": p_hash,
                "decision": decision,
                "utterance_native": utt,
                "audio_key": audio_key,
                "channel": channel,
                "created_at": self.now,
            }
            self.approvals.append(row)
            return _RecordingCursor(row, [row])

        if "FROM APPROVALS WHERE ARTISAN_ID = %S AND PROPOSAL_ID = %S" in normalized:
            artisan_id, proposal_id = args
            rows = [
                app
                for app in self.approvals
                if app["artisan_id"] == artisan_id and app["proposal_id"] == proposal_id
            ]
            return _RecordingCursor(rows[0] if rows else None, rows)

        if normalized.startswith("INSERT INTO SESSIONS"):
            artisan_id, active_piece_id, locale, channel = args
            sid = uuid4()
            row = {
                "id": sid,
                "artisan_id": artisan_id,
                "active_piece_id": active_piece_id,
                "locale": locale,
                "channel": channel,
                "created_at": self.now,
                "updated_at": self.now,
            }
            self.sessions[sid] = row
            return _RecordingCursor(row, [row])

        if "FROM SESSIONS WHERE ID = %S AND ARTISAN_ID = %S" in normalized:
            sid, artisan_id = args
            row = self.sessions.get(sid)
            match = row if row is not None and row["artisan_id"] == artisan_id else None
            return _RecordingCursor(match, [match] if match else [])

        if "FROM SESSIONS WHERE ARTISAN_ID = %S AND CHANNEL = %S" in normalized:
            artisan_id, channel = args
            matches = [
                sess
                for sess in self.sessions.values()
                if sess["artisan_id"] == artisan_id and sess["channel"] == channel
            ]
            matches.sort(key=lambda r: r["created_at"], reverse=True)
            return _RecordingCursor(matches[0] if matches else None, matches[:1])

        if "FROM WHATSAPP_PROPOSAL_DELIVERIES WHERE ARTISAN_ID = %S" in normalized:
            artisan_id, proposal_id, p_hash, sent_at = args
            row = self.whatsapp_proposal_deliveries.get((artisan_id, proposal_id, p_hash))
            if row is not None and row["delivered_at"] > sent_at:
                row = None
            return _RecordingCursor(
                {"?column?": 1} if row is not None else None,
                [{"?column?": 1}] if row is not None else [],
            )

        if normalized.startswith("INSERT INTO WHATSAPP_PROPOSAL_DELIVERIES"):
            artisan_id, proposal_id, p_hash, wa_msg_id = args
            key = (artisan_id, proposal_id, p_hash)
            row = {
                "id": uuid4(),
                "artisan_id": artisan_id,
                "proposal_id": proposal_id,
                "payload_hash": p_hash,
                "wa_message_id": wa_msg_id,
                "delivered_at": self.now,
            }
            self.whatsapp_proposal_deliveries[key] = row
            return _RecordingCursor(row, [row])

        if normalized.startswith("INSERT INTO MESSAGES"):
            artisan_id, session_id, role, content_native, content_en, locale, agent_name = args
            row = {
                "id": uuid4(),
                "artisan_id": artisan_id,
                "session_id": session_id,
                "role": role,
                "content_native": content_native,
                "content_en": content_en,
                "locale": locale,
                "agent_name": agent_name,
                "created_at": self.now,
            }
            self.messages.append(row)
            return _RecordingCursor(row, [row])

        if normalized.startswith("INSERT INTO AGENT_EVENTS"):
            aid, sid, pid, agent_name, latency_ms, tokens, in_txt, out_txt, meta = args
            row = {
                "id": uuid4(),
                "artisan_id": aid,
                "session_id": sid,
                "piece_id": pid,
                "agent_name": agent_name,
                "latency_ms": latency_ms,
                "tokens": tokens,
                "input_text": in_txt,
                "output_text": out_txt,
                "metadata": _unwrap_jsonb(meta),
                "created_at": self.now,
            }
            self.agent_events.append(row)
            return _RecordingCursor(row, [row])

        raise AssertionError(f"Unhandled SQL in RecordingConn: {sql}")


class FakePriceAgent:
    """Fake specialist agent implementing proposal drafting and guarded execution."""

    name = "mol"

    def __init__(
        self,
        *,
        price_inr: str = "2600",
        cost_floor_inr: str = "1900",
        spoken_summary: str = "Suggested price is 2600 rupees. Haan?",
    ) -> None:
        self.price_inr = price_inr
        self.cost_floor_inr = cost_floor_inr
        self.spoken_summary = spoken_summary
        self.handle_calls: list[tuple[Intent, str]] = []
        self.executed_proposals: list[dict[str, Any]] = []

    async def handle(self, ctx: Ctx, intent: Intent, utterance: str) -> AgentResult:
        self.handle_calls.append((intent, utterance))
        piece_id = UUID(str(ctx.piece["id"])) if ctx.piece is not None else None
        draft = ProposalDraft(
            kind="price",
            piece_id=piece_id,
            payload={
                "piece_id": str(piece_id),
                "price_inr": self.price_inr,
                "cost_floor_inr": self.cost_floor_inr,
            },
            spoken_summary=self.spoken_summary,
        )
        return AgentResult(
            reply_native=self.spoken_summary,
            reply_en=f"Suggested price {self.price_inr} INR.",
            proposal=draft,
            tokens=42,
        )

    async def execute_proposal(self, ctx: Ctx, proposal: Mapping[str, Any]) -> AgentResult:
        artisan_id = UUID(str(ctx.artisan["id"])) if isinstance(ctx.artisan, Mapping) else UUID(
            str(ctx.artisan.id)
        )
        proposal_id = UUID(str(proposal["id"]))
        approval_rows = approvals.list_for_proposal(ctx.conn, artisan_id, proposal_id)
        latest_approval = (
            DomainApproval(
                decision=Decision(approval_rows[-1]["decision"]),
                payload_hash=approval_rows[-1]["payload_hash"],
            )
            if approval_rows
            else None
        )
        if not can_execute(
            DomainProposal(
                status=str(proposal["status"]),
                payload_hash=str(proposal["payload_hash"]),
            ),
            latest_approval,
            proposal["payload"],
        ):
            raise PermissionError("Proposal failed can_execute inside execute_proposal")

        payload = proposal["payload"]
        piece_id = UUID(str(payload["piece_id"]))
        pieces.update_fields(
            ctx.conn,
            artisan_id,
            piece_id,
            price_inr=Decimal(str(payload["price_inr"])),
            cost_floor_inr=Decimal(str(payload["cost_floor_inr"])),
        )
        pieces.set_stage_from_approved_proposal(
            ctx.conn,
            artisan_id,
            piece_id,
            proposal_id,
            "APPROVED",
        )
        self.executed_proposals.append(dict(proposal))
        return AgentResult(
            reply_native=f"Price set to {payload['price_inr']}.",
            reply_en=f"Approved price {payload['price_inr']} INR.",
            tokens=15,
        )
