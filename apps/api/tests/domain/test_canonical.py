from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.domain.canonical import canonical_json


def test_key_order_independence() -> None:
    first = {"b": 2, "a": {"d": 4, "c": 3}}
    second = {"a": {"c": 3, "d": 4}, "b": 2}
    assert canonical_json(first) == canonical_json(second)
    assert canonical_json(first) == b'{"a":{"c":3,"d":4},"b":2}'


def test_decimal_normalization() -> None:
    payload = {
        "whole": Decimal("2600.00"),
        "fraction": Decimal("2600.50"),
        "zero": Decimal("0.00"),
        "neg_zero": Decimal("-0.00"),
        "sci": Decimal("1E+3"),
        "small": Decimal("1.230E-4"),
    }
    parsed = json.loads(canonical_json(payload).decode("utf-8"))
    assert parsed == {
        "whole": "2600",
        "fraction": "2600.5",
        "zero": "0",
        "neg_zero": "0",
        "sci": "1000",
        "small": "0.000123",
    }
    assert canonical_json({"p": Decimal("2600.00")}) == canonical_json({"p": Decimal("2600")})


@pytest.mark.parametrize("bad", [Decimal("NaN"), Decimal("Infinity"), Decimal("-Infinity")])
def test_non_finite_decimal_rejected(bad: Decimal) -> None:
    with pytest.raises(ValueError):
        canonical_json({"x": bad})


@pytest.mark.parametrize(
    "bad",
    [
        1.5,
        0.0,
        [Decimal("1"), 2.0],
        (1, 2.5),
        {"nested": {"price": 99.9}},
    ],
)
def test_float_rejected_everywhere(bad: object) -> None:
    with pytest.raises(TypeError):
        canonical_json(bad)


def test_non_str_dict_key_rejected() -> None:
    with pytest.raises(TypeError):
        canonical_json({1: "one"})
    with pytest.raises(TypeError):
        canonical_json({"nested": {True: "yes"}})


def test_tuple_converted_to_list_and_unicode_preserved() -> None:
    raw = canonical_json({"tags": ("jamdani", "जामदानी")})
    assert raw == '{"tags":["jamdani","जामदानी"]}'.encode()


def test_datetime_converted_to_utc_iso() -> None:
    ist = timezone(timedelta(hours=5, minutes=30))
    dt_ist = datetime(2026, 12, 9, 17, 30, 0, tzinfo=ist)
    dt_utc = datetime(2026, 12, 9, 12, 0, 0, tzinfo=UTC)
    dt_naive = datetime(2026, 12, 9, 12, 0, 0)
    assert canonical_json({"at": dt_ist}) == canonical_json({"at": dt_utc})
    assert canonical_json({"at": dt_naive}) == canonical_json({"at": dt_utc})


def test_bool_and_unsupported_type() -> None:
    assert canonical_json({"ok": True, "count": 1}) == b'{"count":1,"ok":true}'
    with pytest.raises(TypeError):
        canonical_json({"bad": {1, 2}})
