from __future__ import annotations

import hashlib
import hmac
import secrets
from uuid import UUID

from app.config import get_settings


def new_code() -> str:
    """Generate a cryptographically random 6-digit OTP code."""
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_code(
    challenge_id: UUID | str,
    code: str,
    secret: str | None = None,
) -> str:
    """Compute the HMAC-SHA256 hex digest binding a challenge_id and OTP code."""
    resolved_secret = secret if secret is not None else get_settings().jwt_secret
    if not resolved_secret:
        raise ValueError("JWT secret must not be empty")
    message = f"{challenge_id}:{code}".encode("utf-8")
    return hmac.new(
        resolved_secret.encode("utf-8"),
        message,
        hashlib.sha256,
    ).hexdigest()


def verify_code(
    challenge_id: UUID | str,
    code: str,
    expected_hash: str,
    secret: str | None = None,
) -> bool:
    """Verify an OTP code against expected_hash using constant-time comparison."""
    if not isinstance(code, str) or not isinstance(expected_hash, str) or not expected_hash:
        return False
    try:
        computed = hash_code(challenge_id, code, secret=secret)
        return hmac.compare_digest(computed.encode("utf-8"), expected_hash.encode("utf-8"))
    except UnicodeEncodeError:
        return False
