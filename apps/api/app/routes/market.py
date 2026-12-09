from __future__ import annotations

from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Query
from pydantic import BaseModel

from app.db.repos import comparables
from app.deps import ArtisanDep, ConnDep, MarketBandOut, decimal_str
from app.domain import pricing as domain_pricing

router = APIRouter(prefix="/api/v1/market", tags=["market"])


class ComparableSourceOut(BaseModel):
    """Comparable data source citation."""

    source: str
    observed_at: str | None


class MarketBandResponse(BaseModel):
    """Response body for GET /market/band."""

    band: MarketBandOut | None
    n: int
    sources: list[ComparableSourceOut]


@router.get("/band", response_model=MarketBandResponse)
def get_market_band(
    _artisan: ArtisanDep,
    conn: ConnDep,
    craft: Annotated[str | None, Query()] = None,
    material: Annotated[str | None, Query()] = None,
    size: Annotated[str | None, Query()] = None,
) -> MarketBandResponse:
    """Compute the comparable price band from non-fixture comparables."""
    craft_clean = craft.strip() if craft and craft.strip() else None
    material_clean = material.strip() if material and material.strip() else None
    size_clean = size.strip() if size and size.strip() else None

    rows = comparables.list_filtered(
        conn,
        craft=craft_clean,
        material=material_clean,
        size=size_clean,
    )
    if not rows:
        return MarketBandResponse(band=None, n=0, sources=[])

    prices = [Decimal(str(row["price_inr"])) for row in rows]
    computed = domain_pricing.market_band(prices)
    if computed is None:
        return MarketBandResponse(band=None, n=0, sources=[])

    seen_sources: set[tuple[str, str | None]] = set()
    sources: list[ComparableSourceOut] = []
    for row in rows:
        observed_raw = row.get("observed_at")
        observed_iso = (
            observed_raw.isoformat()
            if hasattr(observed_raw, "isoformat")
            else (str(observed_raw) if observed_raw is not None else None)
        )
        source_name = str(row["source"])
        key = (source_name, observed_iso)
        if key not in seen_sources:
            seen_sources.add(key)
            sources.append(ComparableSourceOut(source=source_name, observed_at=observed_iso))

    return MarketBandResponse(
        band=MarketBandOut(
            min=decimal_str(computed.min) or "0",
            median=decimal_str(computed.median) or "0",
            p90=decimal_str(computed.p90) or "0",
            n=computed.n,
        ),
        n=computed.n,
        sources=sources,
    )
