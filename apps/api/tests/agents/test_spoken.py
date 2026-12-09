from __future__ import annotations

import pytest

from app.agents.spoken import states_amounts


@pytest.mark.parametrize(
    "text",
    ["Floor 1450, price 1,813.", "लागत ₹१,४५० है, दाम ₹१,८१३ रखें?", "দাম ১৮১৩, খরচ ১৪৫০।"],
)
def test_matching_amounts_pass_in_any_script(text: str) -> None:
    assert states_amounts(text, ["1813", "1450"])


@pytest.mark.parametrize(
    "text",
    [
        "Floor 1450, price 1831.",
        "I suggest 1813.",
        "Floor 1450, price 1813, was 2000.",
        "Eighteen hundred and thirteen. Confirm?",
    ],
)
def test_wrong_missing_extra_or_spelled_amounts_fail(text: str) -> None:
    assert not states_amounts(text, ["1813", "1450"])
