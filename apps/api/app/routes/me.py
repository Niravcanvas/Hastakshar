from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from typing import Any

from fastapi import APIRouter, status
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.db.repos import artisans
from app.deps import ArtisanDep, ArtisanOut, ConnDep, api_error, serialize_artisan

router = APIRouter(prefix="/api/v1/me", tags=["me"])

_LOCALE_RE = re.compile(r"^[a-z]{2,3}(?:-[A-Za-z]{2,4})?$")
_NON_NULLABLE_FIELDS = frozenset({"locale", "looms", "days_per_piece_default", "wage_rate_inr_hr"})


class MePatchRequest(BaseModel):
    """Allowlisted artisan profile fields for PATCH /me."""

    model_config = ConfigDict(extra="forbid")

    name_native: str | None = None
    name_en: str | None = None
    locale: str | None = None
    village: str | None = None
    cluster: str | None = None
    cluster_native: str | None = None
    craft: str | None = None
    looms: int | None = Field(default=None, ge=1)
    days_per_piece_default: int | None = Field(default=None, ge=1)
    wage_rate_inr_hr: Decimal | None = None

    @field_validator("locale")
    @classmethod
    def validate_locale(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not _LOCALE_RE.fullmatch(cleaned):
            raise ValueError("locale must be a valid BCP-47 language tag (e.g. hi-IN)")
        return cleaned

    @field_validator("wage_rate_inr_hr", mode="before")
    @classmethod
    def validate_wage(cls, value: Any) -> Decimal | None:
        if value is None:
            return None
        if isinstance(value, bool | float):
            raise ValueError("wage_rate_inr_hr must be a decimal string or integer, not float")
        try:
            dec = value if isinstance(value, Decimal) else Decimal(str(value).strip())
        except (InvalidOperation, ValueError) as exc:
            raise ValueError("wage_rate_inr_hr must be a valid decimal") from exc
        if not dec.is_finite() or dec < 0:
            raise ValueError("wage_rate_inr_hr must be finite and >= 0")
        return dec


@router.get("", response_model=ArtisanOut)
def get_me(artisan: ArtisanDep) -> ArtisanOut:
    """Return the authenticated artisan's profile with computed onboarded status."""
    return serialize_artisan(artisan)


@router.patch("", response_model=ArtisanOut)
def patch_me(
    body: MePatchRequest,
    artisan: ArtisanDep,
    conn: ConnDep,
) -> ArtisanOut:
    """Update allowlisted profile fields for the authenticated artisan."""
    updates = body.model_dump(exclude_unset=True)
    for field in _NON_NULLABLE_FIELDS:
        if field in updates and updates[field] is None:
            raise api_error(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                "validation_error",
                f"{field} cannot be null",
            )

    updated = artisans.update_profile(conn, artisan.id, **updates)
    if updated is None:
        raise api_error(status.HTTP_404_NOT_FOUND, "not_found", "Artisan not found")
    return serialize_artisan(updated)
