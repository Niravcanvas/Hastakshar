from __future__ import annotations

import hashlib
import hmac
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from app.domain.canonical import canonical_json

_MAX_AFFIRMATION_TOKENS = 6

# "na" as a tag question ("theek hai na") is treated as NA on purpose, the safe direction.
_NEGATION_TOKENS: frozenset[str] = frozenset(
    {
        "na",
        "no",
        "nahi",
        "nahin",
        "nai",
        "nako",
        "nakko",
        "illa",
        "illai",
        "vendam",
        "venda",
        "vaddu",
        "mat",
        "cancel",
        "nope",
        "नहीं",
        "नही",
        "ना",
        "नको",
        "नाही",
        "இல்லை",
        "வேண்டாம்",
        "না",
        "নাহ",
        "নয়",
        "వద్దు",
        "లేదు",
        "નહીં",
        "ના",
        "ਨਹੀਂ",
    }
)

_NEGATION_PHRASES: tuple[tuple[str, ...], ...] = (("na", "re"),)

_AFFIRMATION_TOKENS: frozenset[str] = frozenset(
    {
        "haan",
        "han",
        "haa",
        "haanji",
        "yes",
        "yep",
        "sahi",
        "sari",
        "aamaa",
        "aama",
        "aamam",
        "hoy",
        "हाँ",
        "हां",
        "हाँजी",
        "सही",
        "होय",
        "ஆமாம்",
        "சரி",
        "হ্যাঁ",
        "అవును",
        "సరే",
        "હા",
        "બરાબર",
        "ਹਾਂ",
    }
)

_AFFIRMATION_PHRASES: tuple[tuple[str, ...], ...] = (
    ("ha", "ji"),
    ("haan", "ji"),
    ("theek", "hai"),
    ("thik", "hai"),
    ("ঠিক", "আছে"),
    ("ठीक", "है"),
)


class Decision(StrEnum):
    """Normalized artisan approval decision."""

    HAAN = "HAAN"
    NA = "NA"
    UNCLEAR = "UNCLEAR"


@dataclass(frozen=True, slots=True)
class Proposal:
    """Proposal status and bound payload hash."""

    status: str
    payload_hash: str


@dataclass(frozen=True, slots=True)
class Approval:
    """Recorded artisan decision and the proposal payload hash it approved."""

    decision: Decision
    payload_hash: str


def _tokenize(utterance: str) -> list[str]:
    normalized = unicodedata.normalize("NFKC", utterance).casefold()
    cleaned = "".join(
        " " if unicodedata.category(ch).startswith("P") else ch for ch in normalized
    )
    return cleaned.split()


def _has_phrase(tokens: list[str], phrases: tuple[tuple[str, ...], ...]) -> bool:
    n = len(tokens)
    for phrase in phrases:
        width = len(phrase)
        if width <= n and any(tuple(tokens[i : i + width]) == phrase for i in range(n - width + 1)):
            return True
    return False


def classify(utterance: str, lang: str | None = None) -> Decision:
    """Classify an utterance into HAAN, NA, or UNCLEAR with negation checked first."""
    _ = lang
    tokens = _tokenize(utterance)
    if not tokens:
        return Decision.UNCLEAR
    if any(token in _NEGATION_TOKENS for token in tokens) or _has_phrase(
        tokens, _NEGATION_PHRASES
    ):
        return Decision.NA
    if len(tokens) <= _MAX_AFFIRMATION_TOKENS and (
        any(token in _AFFIRMATION_TOKENS for token in tokens)
        or _has_phrase(tokens, _AFFIRMATION_PHRASES)
    ):
        return Decision.HAAN
    return Decision.UNCLEAR


def payload_hash(payload: Mapping[str, Any]) -> str:
    """Return the SHA-256 hex digest of the canonical JSON representation of payload."""
    return hashlib.sha256(canonical_json(payload)).hexdigest()


def can_execute(
    proposal: Proposal,
    approval: Approval | None,
    payload: Mapping[str, Any],
) -> bool:
    """Return True only when proposal is approved, decision is HAAN, and all hashes match."""
    try:
        if approval is None or not isinstance(proposal, Proposal):
            return False
        if not isinstance(approval, Approval):
            return False
        if proposal.status != "approved" or approval.decision is not Decision.HAAN:
            return False
        if not isinstance(proposal.payload_hash, str) or not isinstance(
            approval.payload_hash, str
        ):
            return False
        expected_bytes = payload_hash(payload).encode("utf-8")
        proposal_bytes = proposal.payload_hash.encode("utf-8")
        approval_bytes = approval.payload_hash.encode("utf-8")
        return (
            hmac.compare_digest(expected_bytes, proposal_bytes)
            and hmac.compare_digest(expected_bytes, approval_bytes)
            and hmac.compare_digest(proposal_bytes, approval_bytes)
        )
    except Exception:
        return False
