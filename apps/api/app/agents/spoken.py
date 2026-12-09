"""Check that a read-aloud proposal states the same amounts as its payload."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable
from decimal import Decimal

_COMMA_IN_NUMBER = re.compile(r"(?<=\d),(?=\d)")
_NUMBER = re.compile(r"\d+(?:\.\d+)?")


def numbers_in(text: str) -> set[Decimal]:
    """Every number written in digits, in any script."""
    ascii_text = "".join(str(unicodedata.digit(c)) if c.isdigit() else c for c in text)
    return {Decimal(match) for match in _NUMBER.findall(_COMMA_IN_NUMBER.sub("", ascii_text))}


def states_amounts(
    text: str,
    required: Iterable[str | Decimal],
    also_allowed: Iterable[str | Decimal] = (),
) -> bool:
    """True only if every required amount is written and no other number appears."""
    found = numbers_in(text)
    needed = {Decimal(value) for value in required}
    return needed <= found <= needed | {Decimal(value) for value in also_allowed}
