from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from app.domain.pricing import ceil_inr, min_unit_price, require_non_negative_decimal


def _require_int(value: int, name: str, minimum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be int, got {type(value).__name__}")
    if value < minimum:
        raise ValueError(f"{name} must be >= {minimum}")
    return value


@dataclass(frozen=True, slots=True)
class Offer:
    """Counter-offer terms generated from capacity and bulk-floor checks."""

    qty: int
    unit_price: Decimal
    days: int
    reasons: tuple[str, ...]
    as_asked: bool


def free_capacity(
    looms: int,
    days_per_piece: int,
    window_days: int,
    committed_pieces: int,
) -> int:
    """Return available piece capacity within window_days after existing commitments."""
    _require_int(looms, "looms", 1)
    _require_int(days_per_piece, "days_per_piece", 1)
    _require_int(window_days, "window_days", 0)
    _require_int(committed_pieces, "committed_pieces", 0)
    total = (window_days // days_per_piece) * looms
    return max(0, total - committed_pieces)


def days_needed(qty: int, looms: int, days_per_piece: int, committed_pieces: int) -> int:
    """Return days to weave qty after the pieces already committed."""
    _require_int(qty, "qty", 1)
    _require_int(looms, "looms", 1)
    _require_int(days_per_piece, "days_per_piece", 1)
    _require_int(committed_pieces, "committed_pieces", 0)
    return ((committed_pieces + qty + looms - 1) // looms) * days_per_piece


def counter_offer(
    qty: int,
    offered_unit_price: Decimal,
    requested_days: int,
    floor: Decimal,
    looms: int,
    days_per_piece: int,
    committed_pieces: int,
) -> Offer:
    """Build a counter-offer enforcing the bulk price floor and loom capacity."""
    _require_int(qty, "qty", 1)
    require_non_negative_decimal(offered_unit_price, "offered_unit_price")
    min_price = min_unit_price(floor, bulk=True)
    cap = free_capacity(looms, days_per_piece, requested_days, committed_pieces)

    reasons: list[str] = []
    rounded_offer = ceil_inr(offered_unit_price)
    if rounded_offer < min_price:
        unit_price = min_price
        reasons.append("price_raised_to_bulk_floor")
    else:
        unit_price = rounded_offer

    if qty <= cap:
        qty_out = qty
        days = requested_days
    elif cap > 0:
        qty_out = cap
        days = requested_days
        reasons.append("qty_limited_to_capacity")
    else:
        qty_out = qty
        days = days_needed(qty, looms, days_per_piece, committed_pieces)
        reasons.append("days_extended_no_capacity")

    return Offer(
        qty=qty_out,
        unit_price=unit_price,
        days=days,
        reasons=tuple(reasons),
        as_asked=not reasons,
    )
