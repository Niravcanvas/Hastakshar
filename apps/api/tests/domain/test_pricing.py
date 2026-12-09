from __future__ import annotations

from decimal import Decimal

import pytest

from app.domain.pricing import (
    Band,
    CostInputs,
    cost_floor,
    is_above_floor,
    market_band,
    min_unit_price,
    suggest_price,
)


def test_cost_floor_example_and_rounding_up() -> None:
    inputs = CostInputs(
        materials_inr=Decimal("600"),
        finishing_inr=Decimal("150"),
        loom_hours=Decimal("14"),
        overhead_inr=Decimal("100"),
    )
    assert cost_floor(inputs, Decimal("75")) == Decimal("1900")

    fractional = CostInputs(
        materials_inr=Decimal("600.01"),
        finishing_inr=Decimal("150"),
        loom_hours=Decimal("14"),
        overhead_inr=Decimal("100"),
    )
    assert cost_floor(fractional, Decimal("75")) == Decimal("1901")


def test_cost_inputs_and_wage_reject_negative_and_float() -> None:
    with pytest.raises(ValueError):
        CostInputs(Decimal("-1"), Decimal("0"), Decimal("0"), Decimal("0"))
    with pytest.raises(ValueError):
        CostInputs(Decimal("0"), Decimal("-0.01"), Decimal("0"), Decimal("0"))
    with pytest.raises(TypeError):
        CostInputs(600.0, Decimal("150"), Decimal("14"), Decimal("100"))  # type: ignore[arg-type]

    valid = CostInputs(Decimal("100"), Decimal("50"), Decimal("2"), Decimal("25"))
    with pytest.raises(ValueError):
        cost_floor(valid, Decimal("-5"))
    with pytest.raises(TypeError):
        cost_floor(valid, 75.0)  # type: ignore[arg-type]


def test_market_band_empty_odd_even_and_p90_nearest_rank() -> None:
    assert market_band([]) is None

    odd = market_band([Decimal("3000"), Decimal("1000"), Decimal("2000")])
    assert odd == Band(min=Decimal("1000"), median=Decimal("2000"), p90=Decimal("3000"), n=3)

    even = market_band([Decimal("100"), Decimal("400"), Decimal("200"), Decimal("300")])
    assert even == Band(min=Decimal("100"), median=Decimal("250"), p90=Decimal("400"), n=4)

    ten = market_band([Decimal(i * 100) for i in range(10, 0, -1)])
    assert ten == Band(min=Decimal("100"), median=Decimal("550"), p90=Decimal("900"), n=10)

    eleven = market_band([Decimal(i * 100) for i in range(1, 12)])
    assert eleven is not None
    assert eleven.p90 == Decimal("1000")

    with pytest.raises(ValueError):
        market_band([Decimal("100"), Decimal("-1")])
    with pytest.raises(TypeError):
        market_band([100.0])  # type: ignore[list-item]


def test_suggest_price_variants_and_floor_invariant_grid() -> None:
    floor = Decimal("1000")
    no_band = suggest_price(floor, None)
    assert no_band.price == Decimal("1250")
    assert no_band.basis == "floor_only"
    assert no_band.band_below_floor is False

    low_band = Band(min=Decimal("500"), median=Decimal("700"), p90=Decimal("900"), n=5)
    below = suggest_price(floor, low_band)
    assert below.price == Decimal("1000")
    assert below.basis == "band"
    assert below.band_below_floor is True

    median_below_lo = Band(min=Decimal("900"), median=Decimal("1100"), p90=Decimal("2000"), n=5)
    raised = suggest_price(floor, median_below_lo)
    assert raised.price == Decimal("1250")
    assert raised.basis == "band"
    assert raised.band_below_floor is False

    bands: list[Band | None] = [
        None,
        Band(min=Decimal("50"), median=Decimal("75"), p90=Decimal("90"), n=5),
        Band(min=Decimal("200"), median=Decimal("400"), p90=Decimal("900"), n=5),
        Band(min=Decimal("800"), median=Decimal("1500.5"), p90=Decimal("3200.2"), n=6),
        Band(min=Decimal("3000"), median=Decimal("6000"), p90=Decimal("9000"), n=10),
    ]
    for floor_int in range(100, 5001, 137):
        grid_floor = Decimal(floor_int)
        for band in bands:
            suggestion = suggest_price(grid_floor, band)
            assert suggestion.price >= grid_floor
            assert suggestion.price == suggestion.price.to_integral_value()


def test_min_unit_price_and_is_above_floor() -> None:
    assert min_unit_price(Decimal("1000"), bulk=False) == Decimal("1000")
    assert min_unit_price(Decimal("1000.01"), bulk=False) == Decimal("1001")
    assert min_unit_price(Decimal("1000"), bulk=True) == Decimal("1150")
    assert min_unit_price(Decimal("101"), bulk=True) == Decimal("117")

    assert is_above_floor(Decimal("1000"), Decimal("1000"), bulk=False) is True
    assert is_above_floor(Decimal("999"), Decimal("1000"), bulk=False) is False
    assert is_above_floor(Decimal("1150"), Decimal("1000"), bulk=True) is True
    assert is_above_floor(Decimal("1149"), Decimal("1000"), bulk=True) is False

    with pytest.raises(TypeError):
        min_unit_price(1000.0, bulk=True)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        is_above_floor(1150.0, Decimal("1000"), bulk=True)  # type: ignore[arg-type]
