from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone
from uuid import UUID

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from app.domain.provenance import canonical_record, key_id, sign, verify
from app.domain.truth_lock import Claim


def _sample_claims() -> list[Claim]:
    return [
        Claim("weave", "jamdani", ("photo:p2",)),
        Claim("fiber", "mulberry silk", ("transcript:0:03-0:09",)),
    ]


def test_canonical_record_structure_and_validation() -> None:
    ist = timezone(timedelta(hours=5, minutes=30))
    record = canonical_record(
        piece_id=UUID("11111111-1111-1111-1111-111111111111"),
        artisan_id=UUID("22222222-2222-2222-2222-222222222222"),
        title="Jamdani Saree",
        claims=_sample_claims(),
        photo_sha256=["bbbb", "aaaa"],
        approved_at=datetime(2026, 12, 9, 17, 30, 0, tzinfo=ist),
    )
    assert record == {
        "version": 1,
        "piece_id": "11111111-1111-1111-1111-111111111111",
        "artisan_id": "22222222-2222-2222-2222-222222222222",
        "title": "Jamdani Saree",
        "claims": [
            {"attribute": "fiber", "value": "mulberry silk", "evidence": ["transcript:0:03-0:09"]},
            {"attribute": "weave", "value": "jamdani", "evidence": ["photo:p2"]},
        ],
        "photos": ["aaaa", "bbbb"],
        "approved_at": datetime(2026, 12, 9, 12, 0, 0, tzinfo=UTC).isoformat(),
    }

    with pytest.raises(ValueError):
        canonical_record(
            piece_id="p1",
            artisan_id="a1",
            title="Unverified",
            claims=[],
            photo_sha256=["aaaa"],
            approved_at=datetime(2026, 12, 9, 12, 0, 0, tzinfo=UTC),
        )
    with pytest.raises(ValueError):
        canonical_record(
            piece_id="p1",
            artisan_id="a1",
            title="Unverified",
            claims=[Claim("weave", "jamdani", ())],
            photo_sha256=["aaaa"],
            approved_at=datetime(2026, 12, 9, 12, 0, 0, tzinfo=UTC),
        )


def test_sign_verify_round_trip_and_tamper_resistance() -> None:
    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key()
    other_public_key = Ed25519PrivateKey.generate().public_key()

    record = canonical_record(
        piece_id="piece-1",
        artisan_id="artisan-1",
        title="Paithani Dupatta",
        claims=_sample_claims(),
        photo_sha256=["hash1", "hash2"],
        approved_at=datetime(2026, 12, 9, 12, 0, 0, tzinfo=UTC),
    )
    signature = sign(record, private_key)
    assert "=" not in signature
    assert verify(record, signature, public_key) is True
    assert verify(record, signature, other_public_key) is False

    for field, tampered_value in [
        ("piece_id", "piece-2"),
        ("artisan_id", "artisan-2"),
        ("title", "Edited Title"),
        ("photos", ["hash1"]),
        ("approved_at", "2026-12-09T12:00:01+00:00"),
        ("version", 2),
    ]:
        tampered = dict(record)
        tampered[field] = tampered_value
        assert verify(tampered, signature, public_key) is False

    tampered_claims = dict(record)
    tampered_claims["claims"] = [{"attribute": "fiber", "value": "cotton", "evidence": ["photo:1"]}]
    assert verify(tampered_claims, signature, public_key) is False

    for bad_sig in ["", "not-base64!", "abcd", f"{signature}==", f"{signature}A", "   "]:
        assert verify(record, bad_sig, public_key) is False

    assert verify({"bad": 1.5}, signature, public_key) is False


def test_key_id_is_stable_16_hex_chars() -> None:
    pub1 = Ed25519PrivateKey.generate().public_key()
    pub2 = Ed25519PrivateKey.generate().public_key()
    kid1 = key_id(pub1)
    assert len(kid1) == 16
    assert kid1 == key_id(pub1)
    assert all(ch in "0123456789abcdef" for ch in kid1)
    assert kid1 != key_id(pub2)
