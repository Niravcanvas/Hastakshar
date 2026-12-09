from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any
from uuid import UUID

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from app.agents.base import AgentResult, Ctx, Intent, NeedsKind
from app.agents.prompts.pehchaan import (
    PEHCHAAN_REPLY_SYSTEM_PROMPT,
    PEHCHAAN_REPLY_USER_TEMPLATE,
)
from app.agents.registry import AgentRegistry
from app.db.repos import provenance as provenance_repo
from app.domain import provenance as provenance_domain
from app.domain.truth_lock import Claim

if TYPE_CHECKING:
    from app.services.storage import Storage


class ProvenanceKeyError(PermissionError):
    """Raised when the configured Ed25519 signing key is missing, unreadable, or invalid."""


@dataclass(frozen=True, slots=True)
class ProvenanceBundle:
    """Stored provenance record, Ed25519 signature, key identifier, and QR payload."""

    row: dict[str, Any]
    record: dict[str, Any]
    signature: str
    key_id: str
    qr_payload: dict[str, Any]


def _artisan_id_from(artisan: Any) -> UUID:
    raw = artisan.get("id") if isinstance(artisan, Mapping) else getattr(artisan, "id", None)
    if raw is None:
        raise ValueError("Artisan object missing id")
    return raw if isinstance(raw, UUID) else UUID(str(raw))


def load_signing_key(settings: Any) -> Ed25519PrivateKey:
    """Load the Ed25519 private key from settings.provenance_key_path or refuse."""
    raw_path = str(getattr(settings, "provenance_key_path", "") or "").strip()
    if not raw_path:
        raise ProvenanceKeyError("Provenance signing key path is not configured")

    key_path = Path(raw_path)
    try:
        if not key_path.is_file():
            raise ProvenanceKeyError("Provenance signing key file does not exist")
        pem_bytes = key_path.read_bytes()
    except ProvenanceKeyError:
        raise
    except OSError as exc:
        raise ProvenanceKeyError("Provenance signing key file is unreadable") from exc

    try:
        private_key = serialization.load_pem_private_key(pem_bytes, password=None)
    except Exception as exc:
        raise ProvenanceKeyError("Provenance signing key could not be parsed") from exc

    if not isinstance(private_key, Ed25519PrivateKey):
        raise ProvenanceKeyError("Provenance signing key must be an Ed25519 private key")
    return private_key


def build_qr_payload(
    piece_id: UUID | str,
    *,
    signature: str,
    key_id: str,
) -> dict[str, Any]:
    """Build the QR story-card payload matching /public/story/{piece_id}."""
    pid = str(piece_id)
    return {
        "piece_id": pid,
        "story_path": f"/story/{pid}",
        "api_story_path": f"/api/v1/public/story/{pid}",
        "key_id": key_id,
        "sig": signature[:16],
        "signature": signature,
    }


async def _compose_pehchaan_reply(
    ctx: Ctx,
    *,
    instruction: str,
    fallback_en: str,
) -> tuple[str | None, str, NeedsKind | None]:
    if ctx.llm is None:
        return None, fallback_en, "type_instead"
    try:
        text = await ctx.llm.complete_text(
            system=PEHCHAAN_REPLY_SYSTEM_PROMPT,
            user=PEHCHAAN_REPLY_USER_TEMPLATE.format(
                locale=ctx.locale,
                instruction=instruction,
            ),
            temperature=0.3,
            max_tokens=200,
        )
        cleaned = text.strip()
        if cleaned:
            reply_en = cleaned if ctx.locale.lower().startswith("en") else fallback_en
            return cleaned, reply_en, None
    except Exception:
        pass
    return None, fallback_en, "type_instead"


class PehchaanAgent:
    """Specialist agent that builds, signs, and stores immutable provenance records."""

    name = "pehchaan"

    def __init__(
        self,
        *,
        settings: Any = None,
        storage: Storage | None = None,
    ) -> None:
        self._settings = settings
        self._storage = storage

    def load_key(self) -> Ed25519PrivateKey:
        """Load the configured Ed25519 signing key or raise ProvenanceKeyError."""
        return load_signing_key(self._settings)

    def issue_provenance(
        self,
        conn: Any,
        *,
        artisan_id: UUID,
        piece_id: UUID,
        title: str,
        claims: Sequence[Claim],
        photo_sha256: Sequence[str],
        approved_at: datetime,
        private_key: Ed25519PrivateKey | None = None,
    ) -> ProvenanceBundle:
        """Build canonical record, sign it with Ed25519, and append to provenance repo."""
        key = private_key if private_key is not None else self.load_key()
        record = provenance_domain.canonical_record(
            piece_id=piece_id,
            artisan_id=artisan_id,
            title=title,
            claims=claims,
            photo_sha256=photo_sha256,
            approved_at=approved_at,
        )
        kid = provenance_domain.key_id(key.public_key())
        signature = provenance_domain.sign(record, key)
        row = provenance_repo.append(
            conn,
            artisan_id,
            piece_id,
            record,
            signature,
            kid,
        )
        return ProvenanceBundle(
            row=row,
            record=record,
            signature=signature,
            key_id=kid,
            qr_payload=build_qr_payload(piece_id, signature=signature, key_id=kid),
        )

    async def handle(self, ctx: Ctx, intent: Intent, utterance: str) -> AgentResult:
        """Report provenance status for the active piece without modifying state."""
        _ = (intent, utterance)
        if ctx.piece is None:
            reply_native, reply_en, needs = await _compose_pehchaan_reply(
                ctx,
                instruction=(
                    "Tell the artisan honestly that no piece is selected, so provenance "
                    "cannot be checked."
                ),
                fallback_en="Please select a piece first to check its provenance record.",
            )
            return AgentResult(reply_native=reply_native, reply_en=reply_en, needs=needs)

        artisan_id = _artisan_id_from(ctx.artisan)
        piece_id = UUID(str(ctx.piece["id"]))
        existing = provenance_repo.get_for_piece(ctx.conn, artisan_id, piece_id)
        if existing is None:
            instruction = (
                "Tell the artisan honestly that this piece does not have a signed "
                "provenance record yet; it is issued when the piece is published."
            )
            fallback_en = (
                "This piece does not have a signed provenance record yet. "
                "It will be issued after you approve publishing."
            )
        else:
            instruction = (
                f"Tell the artisan that this piece has a signed provenance record "
                f"with key ID {existing['key_id']}."
            )
            fallback_en = (
                f"This piece has a signed provenance record (key ID {existing['key_id']})."
            )
        reply_native, reply_en, needs = await _compose_pehchaan_reply(
            ctx,
            instruction=instruction,
            fallback_en=fallback_en,
        )
        return AgentResult(reply_native=reply_native, reply_en=reply_en, needs=needs)


def register(
    registry: AgentRegistry,
    *,
    settings: Any = None,
    storage: Storage | None = None,
) -> None:
    """Configure Pehchaan dependencies; provenance runs on publish via Bazaar."""
    _ = (registry, PehchaanAgent(settings=settings, storage=storage))
