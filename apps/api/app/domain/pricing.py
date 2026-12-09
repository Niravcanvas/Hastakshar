from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import ROUND_CEILING, Decimal
from typing import Literal

_BULK_FLOOR_MULTIPLIER = Decimal("1.15")
_SUGGEST_LO_MULTIPLIER = Decimal("1.25")
_P90_QUANTILE = Decimal("0.9")


def ceil_inr(amount: Decimal) -> Decimal:
    """Round a rupee amount up to the nearest whole rupee."""
    return amount.quantize(Decimal(1), rounding=ROUND_CEILING)


def require_non_negative_decimal(value: Decimal, name: str) -> Decimal:
    """Validate that value is a finite, non-negative Decimal and never a float."""
    if isinstance(value, float):
        raise TypeError(f"{name} must be Decimal, not float")
    if isinstance(value, bool) or not isinstance(value, Decimal):
        raise TypeError(f"{name} must be Decimal, got {type(value).__name__}")
    if not value.is_finite():
        raise ValueError(f"{name} must be finite")
    if value < 0:
        raise ValueError(f"{name} must be >= 0")
    return value


@dataclass(frozen=True, slots=True)
class CostInputs:
    """Direct and indirect production cost components for one piece."""

    materials_inr: Decimal
    finishing_inr: Decimal
    loom_hours: Decimal
    overhead_inr: Decimal

    def __post_init__(self) -> None:
        require_non_negative_decimal(self.materials_inr, "materials_inr")
        require_non_negative_decimal(self.finishing_inr, "finishing_inr")
        require_non_negative_decimal(self.loom_hours, "loom_hours")
        require_non_negative_decimal(self.overhead_inr, "overhead_inr")


@dataclass(frozen=True, slots=True)
class Band:
    """Summary statistics of comparable market prices."""

    min: Decimal
    median: Decimal
    p90: Decimal
    n: int

    def __post_init__(self) -> None:
        require_non_negative_decimal(self.min, "min")
        require_non_negative_decimal(self.median, "median")
        require_non_negative_decimal(self.p90, "p90")
        if isinstance(self.n, bool) or not isinstance(self.n, int):
            raise TypeError(f"n must be int, got {type(self.n).__name__}")
        if self.n < 1:
            raise ValueError("n must be >= 1")


@dataclass(frozen=True, slots=True)
class Suggestion:
    """Suggested retail price and its pricing basis."""

    price: Decimal
    basis: Literal["band", "floor_only"]
    band_below_floor: bool


def cost_floor(inputs: CostInputs, wage_rate_inr_hr: Decimal) -> Decimal:
    """Compute the whole-rupee minimum cost floor including artisan labor."""
    require_non_negative_decimal(wage_rate_inr_hr, "wage_rate_inr_hr")
    total = (
        inputs.materials_inr
        + inputs.finishing_inr
        + inputs.loom_hours * wage_rate_inr_hr
        + inputs.overhead_inr
    )
    return ceil_inr(total)


def market_band(prices: Sequence[Decimal]) -> Band | None:
    """Compute min, median, and nearest-rank P90 from comparable prices."""
    ordered = sorted(require_non_negative_decimal(price, "price") for price in prices)
    n = len(ordered)
    if n == 0:
        return None
    mid = n // 2
    if n % 2 == 1:
        median = ordered[mid]
    else:
        median = (ordered[mid - 1] + ordered[mid]) / Decimal(2)
    p90_rank = int((_P90_QUANTILE * n).to_integral_value(rounding=ROUND_CEILING))
    p90 = ordered[p90_rank - 1]
    return Band(min=ordered[0], median=median, p90=p90, n=n)


def suggest_price(floor: Decimal, band: Band | None) -> Suggestion:
    """Suggest a retail price clamped to market band and never below the cost floor."""
    require_non_negative_decimal(floor, "floor")
    lo = ceil_inr(floor * _SUGGEST_LO_MULTIPLIER)
    if band is None:
        return Suggestion(price=lo, basis="floor_only", band_below_floor=False)
    clamped = min(max(band.median, lo), band.p90)
    band_below_floor = band.p90 < floor
    price = ceil_inr(max(clamped, floor))
    return Suggestion(price=price, basis="band", band_below_floor=band_below_floor)


def min_unit_price(floor: Decimal, bulk: bool) -> Decimal:
    """Return the minimum acceptable unit price for retail or bulk inquiries."""
    require_non_negative_decimal(floor, "floor")
    if bulk:
        return ceil_inr(floor * _BULK_FLOOR_MULTIPLIER)
    return ceil_inr(floor)


def is_above_floor(price: Decimal, floor: Decimal, bulk: bool = False) -> bool:
    """Check whether price meets or exceeds the applicable minimum unit price."""
    require_non_negative_decimal(price, "price")
    return price >= min_unit_price(floor, bulk)
