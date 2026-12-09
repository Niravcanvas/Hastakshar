from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

_EVIDENCE_PREFIXES = ("photo:", "transcript:", "measurement:")


@dataclass(frozen=True, slots=True)
class Claim:
    """A piece attribute claim together with its supporting evidence references."""

    attribute: str
    value: str
    evidence: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class TruthLockResult:
    """Outcome of checking claims for valid evidence."""

    passed: bool
    blocked: tuple[Claim, ...]


def _is_valid_evidence(item: str) -> bool:
    if not isinstance(item, str):
        return False
    for prefix in _EVIDENCE_PREFIXES:
        if item.startswith(prefix):
            return bool(item[len(prefix) :].strip())
    return False


def _has_valid_evidence(claim: Claim) -> bool:
    if isinstance(claim.evidence, str):
        return False
    return any(_is_valid_evidence(item) for item in claim.evidence)


def check(claims: Sequence[Claim]) -> TruthLockResult:
    """Block any claim without valid evidence and require at least one claim to pass."""
    blocked = tuple(claim for claim in claims if not _has_valid_evidence(claim))
    passed = len(claims) >= 1 and not blocked
    return TruthLockResult(passed=passed, blocked=blocked)
