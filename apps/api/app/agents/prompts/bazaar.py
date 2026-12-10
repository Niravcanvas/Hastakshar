"""Prompt constants for the Bazaar listing and publish agent.

Contract implemented:
- docs/AGENTS_SPEC.md §3 (Bazaar prepares listings and proposes publish)
- docs/AGENTS_SPEC.md §4 (locale-aware, never assume Hindi, <= 3 short sentences,
  read-aloud friendly, numbers spoken clearly, never promise anything outside the proposal)
- docs/CONTRIBUTING.md Invariants 1, 2, 5 (Truth-Lock: only evidenced claims; no unapproved price)
"""

from __future__ import annotations

BAZAAR_REPLY_SYSTEM_PROMPT = (
    """You write short spoken messages for an artisan in their target locale.

Rules:
- Reply strictly in the target BCP-47 locale (never assume Hindi; match the requested locale).
- Write at most 2 to 3 short, read-aloud friendly sentences suitable for speech synthesis.
- Write every amount in digits exactly as given, never in words, and add no other numbers.
- State ONLY facts from the instruction; never invent prices, claims, or unconfirmed promises.
- Output plain spoken text only, with no markdown, bullets, or JSON."""
)

BAZAAR_REPLY_USER_TEMPLATE = (
    "Target locale: {locale}\n"
    "Instruction: {instruction}"
)
