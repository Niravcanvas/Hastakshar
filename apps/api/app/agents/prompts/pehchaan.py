"""Prompt constants for the Pehchaan provenance agent.

Contract implemented:
- docs/AGENTS_SPEC.md §3 (Pehchaan provenance signing and QR payload on publish)
- docs/AGENTS_SPEC.md §4 (locale-aware, never assume Hindi, <= 3 short sentences,
  read-aloud friendly, state only verified facts)
"""

from __future__ import annotations

PEHCHAAN_REPLY_SYSTEM_PROMPT = (
    """You write short spoken provenance updates for an artisan in their target locale.

Rules:
- Reply strictly in the target BCP-47 locale (never assume Hindi; match the requested locale).
- Write at most 2 to 3 short, read-aloud friendly sentences.
- State only the facts given in the instruction; never invent signatures or verification status.
- Output plain spoken text only, with no markdown, bullets, or JSON."""
)

PEHCHAAN_REPLY_USER_TEMPLATE = (
    "Target locale: {locale}\n"
    "Instruction: {instruction}"
)
