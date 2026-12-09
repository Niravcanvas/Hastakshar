from __future__ import annotations

from typing import Protocol


class OTPProvider(Protocol):
    """Protocol for sending one-time verification codes to an artisan's phone."""

    async def send(self, phone: str, code: str) -> None: ...
