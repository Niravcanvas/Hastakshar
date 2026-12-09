from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any


def to_utc_iso(dt: datetime) -> str:
    """Convert a datetime to an ISO 8601 UTC string (naive treated as UTC)."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC).isoformat()
    return dt.astimezone(UTC).isoformat()


def _normalize_decimal(value: Decimal) -> str:
    if not value.is_finite():
        raise ValueError(f"Decimal value must be finite, got {value!r}")
    if value == 0:
        return "0"
    rendered = format(value, "f")
    if "." in rendered:
        rendered = rendered.rstrip("0").rstrip(".")
    return rendered


def _normalize_value(value: Any) -> Any:
    if isinstance(value, float):
        raise TypeError("float is not allowed in canonical JSON; use Decimal")
    if value is None or isinstance(value, bool | int | str):
        return value
    if isinstance(value, Decimal):
        return _normalize_decimal(value)
    if isinstance(value, datetime):
        return to_utc_iso(value)
    if isinstance(value, tuple | list):
        return [_normalize_value(item) for item in value]
    if isinstance(value, Mapping):
        normalized: dict[str, Any] = {}
        for key, item in value.items():
            if not isinstance(key, str):
                raise TypeError(f"dict keys must be str, got {type(key).__name__}")
            normalized[key] = _normalize_value(item)
        return normalized
    raise TypeError(f"Unsupported type for canonical JSON: {type(value).__name__}")


def canonical_json(obj: Any) -> bytes:
    """Serialize obj into deterministic UTF-8 canonical JSON bytes."""
    normalized = _normalize_value(obj)
    encoded = json.dumps(
        normalized,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )
    return encoded.encode("utf-8")
