from __future__ import annotations

from app.domain.truth_lock import Claim, TruthLockResult, check


def test_empty_claims_fails() -> None:
    assert check([]) == TruthLockResult(passed=False, blocked=())


def test_claim_without_evidence_or_empty_ref_is_blocked() -> None:
    no_evidence = Claim("weave", "jamdani")
    empty_photo = Claim("dye", "indigo", ("photo:",))
    blank_transcript = Claim("loom", "pit-loom", ("transcript:   ",))
    blank_measurement = Claim("width", "120cm", ("measurement: ",))
    unknown_prefix = Claim("fiber", "cotton", ("guess:cotton",))

    result = check([no_evidence, empty_photo, blank_transcript, blank_measurement, unknown_prefix])
    assert result.passed is False
    assert result.blocked == (
        no_evidence,
        empty_photo,
        blank_transcript,
        blank_measurement,
        unknown_prefix,
    )


def test_valid_evidence_passes_and_mixed_evidence_unblocks_claim() -> None:
    claims = [
        Claim("weave", "jamdani", ("photo:p1",)),
        Claim("story_span", "handspun", ("transcript:00:05-00:12",)),
        Claim("length", "5.5m", ("photo:", "measurement:550cm")),
    ]
    assert check(claims) == TruthLockResult(passed=True, blocked=())


def test_partially_blocked_claims_fails() -> None:
    valid = Claim("weave", "jamdani", ("photo:p1",))
    blocked = Claim("dye", "natural indigo", ())
    result = check([valid, blocked])
    assert result.passed is False
    assert result.blocked == (blocked,)
