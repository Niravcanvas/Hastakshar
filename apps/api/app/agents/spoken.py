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


_SPOKEN_UNITS: dict[str, int] = {
    "zero": 0, "shunya": 0, "शून्य": 0,
    "one": 1, "ek": 1, "एक": 1,
    "two": 2, "do": 2, "दो": 2,
    "three": 3, "teen": 3, "तीन": 3,
    "four": 4, "char": 4, "chaar": 4, "चार": 4,
    "five": 5, "paanch": 5, "panch": 5, "पाँच": 5, "पांच": 5,
    "six": 6, "chhe": 6, "che": 6, "छह": 6, "छे": 6,
    "seven": 7, "saat": 7, "sat": 7, "सात": 7,
    "eight": 8, "aath": 8, "ath": 8, "आठ": 8,
    "nine": 9, "nau": 9, "नौ": 9,
    "ten": 10, "das": 10, "दस": 10,
    "eleven": 11, "gyarah": 11, "ग्यारह": 11,
    "twelve": 12, "barah": 12, "बारह": 12,
    "thirteen": 13, "terah": 13, "तेरह": 13,
    "fourteen": 14, "chaudah": 14, "चौदह": 14,
    "fifteen": 15, "pandrah": 15, "पंद्रह": 15,
    "sixteen": 16, "solah": 16, "सोलह": 16,
    "seventeen": 17, "satrah": 17, "सत्रह": 17,
    "eighteen": 18, "atharah": 18, "अठारह": 18,
    "nineteen": 19, "unnis": 19, "उन्नीस": 19,
    "twenty": 20, "bees": 20, "बीस": 20,
    "twentyfive": 25, "pachis": 25, "pachchis": 25, "पच्चीस": 25,
    "thirty": 30, "tees": 30, "तीस": 30,
    "forty": 40, "chalis": 40, "चाळीस": 40, "चालीस": 40,
    "fifty": 50, "pachas": 50, "pachaas": 50, "पचास": 50,
    "sixty": 60, "saath": 60, "साठ": 60,
    "seventy": 70, "sattar": 70, "सत्तर": 70,
    "eighty": 80, "assi": 80, "अस्सी": 80,
    "ninety": 90, "nabbe": 90, "नब्बे": 90,
}

_SPOKEN_SCALES: dict[str, int] = {
    "hundred": 100, "sau": 100, "सौ": 100,
    "thousand": 1000, "hazar": 1000, "hazaar": 1000, "हज़ार": 1000, "हजार": 1000,
    "lakh": 100_000, "lac": 100_000, "लाख": 100_000,
}


def parse_spoken_numbers(text: str) -> list[int]:
    """Extract contiguous spoken number-word sequences (Hindi/Hinglish/English) as ints."""
    tokens = re.findall(r"[\w\u0900-\u097F]+", text.lower())
    results: list[int] = []
    total = 0
    current = 0
    in_number = False

    def _flush() -> None:
        nonlocal total, current, in_number
        if in_number:
            results.append(total + current)
            total = 0
            current = 0
            in_number = False

    for tok in tokens:
        if tok in _SPOKEN_UNITS:
            current += _SPOKEN_UNITS[tok]
            in_number = True
        elif tok in _SPOKEN_SCALES:
            scale = _SPOKEN_SCALES[tok]
            base = current if current > 0 else 1
            if scale >= 1000:
                total += base * scale
                current = 0
            else:
                current = base * scale
            in_number = True
        elif tok == "and" and in_number:
            continue
        else:
            _flush()

    _flush()
    return results
