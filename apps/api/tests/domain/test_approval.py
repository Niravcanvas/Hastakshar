from __future__ import annotations

from decimal import Decimal

import pytest

from app.domain.approval import (
    Approval,
    Decision,
    Proposal,
    can_execute,
    classify,
    payload_hash,
)


@pytest.mark.parametrize(
    ("utterance", "expected"),
    [
        ("nahi ji", Decision.NA),
        ("nahi", Decision.NA),
        ("नहीं जी", Decision.NA),
        ("नको", Decision.NA),
        ("வேண்டாம்", Decision.NA),
        ("illa", Decision.NA),
        ("vendam", Decision.NA),
        ("na re", Decision.NA),
        ("haan", Decision.HAAN),
        ("haan ji", Decision.HAAN),
        ("हाँ", Decision.HAAN),
        ("ठीक है", Decision.HAAN),
        ("होय", Decision.HAAN),
        ("ஆமாம்", Decision.HAAN),
        ("ok", Decision.UNCLEAR),
        ("ji", Decision.UNCLEAR),
        ("ha", Decision.UNCLEAR),
        ("kahan hai", Decision.UNCLEAR),
        ("", Decision.UNCLEAR),
        ("haan nahi", Decision.NA),
        ("haan bhaiya main kal subah tak bata dunga", Decision.UNCLEAR),
        ("theek hai na", Decision.NA),
        ("okay", Decision.UNCLEAR),
        ("ho", Decision.UNCLEAR),
        ("hmm", Decision.UNCLEAR),
        ("accha", Decision.UNCLEAR),
        ("हाँ, ठीक है।", Decision.HAAN),
        ("ha ji!", Decision.HAAN),
        ("ঠিক আছে", Decision.HAAN),
        ("அவுனு", Decision.UNCLEAR),
        ("అవును", Decision.HAAN),
        ("હા", Decision.HAAN),
        ("ਹਾਂ", Decision.HAAN),
        ("haan main ye abhi nahi bechna chahta hoon", Decision.NA),
    ],
)
def test_classify_utterances(utterance: str, expected: Decision) -> None:
    assert classify(utterance) is expected


def test_payload_hash_stability_and_sensitivity() -> None:
    p1 = {"piece_id": "p1", "price": Decimal("2600.00"), "qty": 1}
    p2 = {"qty": 1, "price": Decimal("2600"), "piece_id": "p1"}
    p3 = {"piece_id": "p1", "price": Decimal("2601"), "qty": 1}
    assert payload_hash(p1) == payload_hash(p2)
    assert payload_hash(p1) != payload_hash(p3)


def test_can_execute_strict_gate() -> None:
    payload = {"piece_id": "p1", "price": Decimal("2600")}
    digest = payload_hash(payload)
    approved_proposal = Proposal(status="approved", payload_hash=digest)
    haan_approval = Approval(decision=Decision.HAAN, payload_hash=digest)

    assert can_execute(approved_proposal, haan_approval, payload) is True
    assert can_execute(approved_proposal, None, payload) is False
    assert (
        can_execute(Proposal(status="pending", payload_hash=digest), haan_approval, payload)
        is False
    )
    assert (
        can_execute(
            approved_proposal,
            Approval(decision=Decision.NA, payload_hash=digest),
            payload,
        )
        is False
    )
    assert (
        can_execute(
            approved_proposal,
            Approval(decision=Decision.UNCLEAR, payload_hash=digest),
            payload,
        )
        is False
    )
    assert (
        can_execute(approved_proposal, haan_approval, {"piece_id": "p1", "price": Decimal("2601")})
        is False
    )
    assert (
        can_execute(
            approved_proposal,
            Approval(decision=Decision.HAAN, payload_hash="0" * 64),
            payload,
        )
        is False
    )
    assert (
        can_execute(
            Proposal(status="approved", payload_hash="0" * 64),
            haan_approval,
            payload,
        )
        is False
    )
    assert can_execute(approved_proposal, haan_approval, {"price": 2600.0}) is False
    assert (
        can_execute(
            Proposal(status="approved", payload_hash="नहीं"),
            haan_approval,
            payload,
        )
        is False
    )
