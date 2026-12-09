from __future__ import annotations

import base64
import hashlib
import re
from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any
from uuid import UUID

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

from app.domain.canonical import canonical_json, to_utc_iso
from app.domain.truth_lock import Claim, check

_BASE64URL_UNPADDED_RE = re.compile(r"^[A-Za-z0-9_-]+$")
_ED25519_SIG_LEN = 64


def canonical_record(
    *,
    piece_id: str | UUID,
    artisan_id: str | UUID,
    title: str,
    claims: Sequence[Claim],
    photo_sha256: Sequence[str],
    approved_at: datetime,
) -> dict[str, Any]:
    """Build a canonical provenance record after enforcing truth_lock on claims."""
    result = check(claims)
    if not result.passed:
        raise ValueError("Cannot build provenance record for unverified claims")
    sorted_claims = sorted(claims, key=lambda claim: (claim.attribute, claim.value))
    return {
        "version": 1,
        "piece_id": str(piece_id),
        "artisan_id": str(artisan_id),
        "title": title,
        "claims": [
            {
                "attribute": claim.attribute,
                "value": claim.value,
                "evidence": list(claim.evidence),
            }
            for claim in sorted_claims
        ],
        "photos": sorted(photo_sha256),
        "approved_at": to_utc_iso(approved_at),
    }


def key_id(public_key: Ed25519PublicKey) -> str:
    """Return the first 16 hex chars of SHA-256 over the raw 32-byte public key."""
    raw = public_key.public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    return hashlib.sha256(raw).hexdigest()[:16]


def sign(record: Mapping[str, Any], private_key: Ed25519PrivateKey) -> str:
    """Sign canonical_json(record) with Ed25519 and return unpadded base64url."""
    sig_bytes = private_key.sign(canonical_json(record))
    return base64.urlsafe_b64encode(sig_bytes).rstrip(b"=").decode("ascii")


def verify(
    record: Mapping[str, Any],
    signature: str,
    public_key: Ed25519PublicKey,
) -> bool:
    """Verify an unpadded base64url Ed25519 signature without raising on bad input."""
    try:
        if not isinstance(signature, str) or not _BASE64URL_UNPADDED_RE.fullmatch(signature):
            return False
        if len(signature) % 4 == 1:
            return False
        padded = signature + "=" * (-len(signature) % 4)
        sig_bytes = base64.urlsafe_b64decode(padded.encode("ascii"))
        if len(sig_bytes) != _ED25519_SIG_LEN:
            return False
        public_key.verify(sig_bytes, canonical_json(record))
        return True
    except Exception:
        return False
