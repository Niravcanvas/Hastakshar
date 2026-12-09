from __future__ import annotations

from decimal import Decimal

import pytest

from app.domain.capacity import Offer, counter_offer, days_needed, free_capacity
from app.domain.pricing import min_unit_price


def test_free_capacity_cases() -> None:
    assert free_capacity(looms=2, days_per_piece=5, window_days=15, committed_pieces=1) == 5
    assert free_capacity(looms=2, days_per_piece=5, window_days=10, committed_pieces=6) == 0
    assert free_capacity(looms=1, days_per_piece=5, window_days=0, committed_pieces=0) == 0

    with pytest.raises(ValueError):
        free_capacity(looms=0, days_per_piece=5, window_days=10, committed_pieces=0)
    with pytest.raises(ValueError):
        free_capacity(looms=1, days_per_piece=0, window_days=10, committed_pieces=0)
    with pytest.raises(ValueError):
        free_capacity(looms=1, days_per_piece=5, window_days=-1, committed_pieces=0)
    with pytest.raises(ValueError):
        free_capacity(looms=1, days_per_piece=5, window_days=10, committed_pieces=-1)
    with pytest.raises(TypeError):
        free_capacity(looms=True, days_per_piece=5, window_days=10, committed_pieces=0)


def test_counter_offer_as_asked() -> None:
    offer = counter_offer(
        qty=4,
        offered_unit_price=Decimal("1200"),
        requested_days=15,
        floor=Decimal("1000"),
        looms=2,
        days_per_piece=5,
        committed_pieces=2,
    )
    assert offer == Offer(
        qty=4,
        unit_price=Decimal("1200"),
        days=15,
        reasons=(),
        as_asked=True,
    )


def test_counter_offer_price_raised() -> None:
    offer = counter_offer(
        qty=2,
        offered_unit_price=Decimal("1000"),
        requested_days=15,
        floor=Decimal("1000"),
        looms=2,
        days_per_piece=5,
        committed_pieces=0,
    )
    assert offer.qty == 2
    assert offer.unit_price == Decimal("1150")
    assert offer.days == 15
    assert offer.reasons == ("price_raised_to_bulk_floor",)
    assert offer.as_asked is False


def test_counter_offer_qty_limited_to_capacity() -> None:
    offer = counter_offer(
        qty=5,
        offered_unit_price=Decimal("1300"),
        requested_days=15,
        floor=Decimal("1000"),
        looms=2,
        days_per_piece=5,
        committed_pieces=4,
    )
    assert offer.qty == 2
    assert offer.unit_price == Decimal("1300")
    assert offer.days == 15
    assert offer.reasons == ("qty_limited_to_capacity",)
    assert offer.as_asked is False


def test_counter_offer_days_extended_when_no_capacity() -> None:
    offer = counter_offer(
        qty=5,
        offered_unit_price=Decimal("1050"),
        requested_days=10,
        floor=Decimal("1000"),
        looms=2,
        days_per_piece=5,
        committed_pieces=4,
    )
    assert offer.qty == 5
    assert offer.unit_price == Decimal("1150")
    assert offer.days == 25
    assert offer.reasons == ("price_raised_to_bulk_floor", "days_extended_no_capacity")
    assert offer.as_asked is False


def test_counter_offer_invariants_across_grid() -> None:
    for floor_val in (Decimal("101"), Decimal("1000"), Decimal("2500.50")):
        bulk_min = min_unit_price(floor_val, bulk=True)
        for offered in (Decimal("0"), Decimal("500"), Decimal("1500"), Decimal("4000")):
            for looms in (1, 2, 3):
                for committed in (0, 2, 7):
                    for qty in (1, 3, 8):
                        offer = counter_offer(
                            qty=qty,
                            offered_unit_price=offered,
                            requested_days=10,
                            floor=floor_val,
                            looms=looms,
                            days_per_piece=5,
                            committed_pieces=committed,
                        )
                        assert offer.unit_price >= bulk_min
                        assert offer.qty >= 1


def test_counter_offer_rejects_float_and_invalid_qty() -> None:
    with pytest.raises(TypeError):
        counter_offer(
            qty=2,
            offered_unit_price=1200.0,  # type: ignore[arg-type]
            requested_days=10,
            floor=Decimal("1000"),
            looms=1,
            days_per_piece=5,
            committed_pieces=0,
        )
    with pytest.raises(ValueError):
        counter_offer(
            qty=0,
            offered_unit_price=Decimal("1200"),
            requested_days=10,
            floor=Decimal("1000"),
            looms=1,
            days_per_piece=5,
            committed_pieces=0,
        )


def test_days_needed_counts_committed_pieces_and_rounds_up_to_a_full_batch() -> None:
    assert days_needed(qty=5, looms=2, days_per_piece=4, committed_pieces=0) == 12
    assert days_needed(qty=5, looms=2, days_per_piece=4, committed_pieces=1) == 12
    assert days_needed(qty=5, looms=2, days_per_piece=4, committed_pieces=2) == 16
    with pytest.raises(ValueError):
        days_needed(qty=0, looms=1, days_per_piece=1, committed_pieces=0)
