import os
import sys
from decimal import Decimal
from pathlib import Path
from typing import Any

import psycopg
from psycopg.types.json import Jsonb

FIXTURE_ARTISANS: tuple[dict[str, Any], ...] = (
    {
        "phone": "+910000000001",
        "name_native": "मीरा देवी (Fixture)",
        "name_en": "Fixture Weaver Meera Devi",
        "locale": "hi-IN",
        "village": "Bargarh",
        "cluster": "Sambalpur",
        "cluster_native": "संबलपुर",
        "craft": "Sambalpuri Ikat",
        "looms": 1,
        "days_per_piece_default": 4,
        "wage_rate_inr_hr": Decimal("95.00"),
    },
    {
        "phone": "+910000000002",
        "name_native": "रफ़ीक़ अंसारी (Fixture)",
        "name_en": "Fixture Weaver Rafiq Ansari",
        "locale": "mr-IN",
        "village": "Paithan",
        "cluster": "Paithani",
        "cluster_native": "पैठणी",
        "craft": "Paithani Silk",
        "looms": 2,
        "days_per_piece_default": 6,
        "wage_rate_inr_hr": Decimal("110.00"),
    },
)

FIXTURE_PIECES: tuple[dict[str, Any], ...] = (
    {
        "artisan_phone": "+910000000001",
        "title": "Fixture — Sambalpuri Ikat Dupatta",
        "stage": "DRAFT",
        "attributes": {"fabric": "cotton", "weave": "double ikat"},
        "claims": (
            ("weave", "double ikat", ("transcript:fixture-1",)),
        ),
        "story_native": "यह संबलपुरी इकत दुपट्टा हाथ से बुना गया है।",
        "story_en": "Handwoven Sambalpuri double ikat cotton dupatta (local fixture).",
        "craft_terms": ["ikat", "kargah"],
        "cost_inputs": {"materials_inr": "650", "finishing_inr": "200", "loom_hours": "8"},
        "cost_floor_inr": Decimal("1610.00"),
        "price_inr": None,
    },
    {
        "artisan_phone": "+910000000002",
        "title": "Fixture — Paithani Peacock Pallu",
        "stage": "PRICED",
        "attributes": {"fabric": "mulberry silk", "motif": "mor"},
        "claims": (
            ("motif", "peacock pallu", ("measurement:fixture-loom-log",)),
        ),
        "story_native": "पैठणी रेशमी पदरावर हाताने विणलेला मोर.",
        "story_en": "Handwoven mulberry silk Paithani pallu with peacock motif (local fixture).",
        "craft_terms": ["paithani", "zari", "mor"],
        "cost_inputs": {"materials_inr": "1400", "finishing_inr": "400", "loom_hours": "14"},
        "cost_floor_inr": Decimal("3340.00"),
        "price_inr": None,
    },
)


def require_development_env(app_env: str | None = None) -> None:
    """Refuse to run unless APP_ENV is explicitly set to development."""
    if app_env is not None:
        env_value = app_env
    else:
        from app.config import get_settings

        env_value = os.environ.get("APP_ENV") or str(getattr(get_settings(), "app_env", ""))
    normalized = env_value.strip().lower()
    if normalized != "development":
        raise RuntimeError(
            f"Refusing to seed dev fixtures when APP_ENV={normalized!r}; "
            "set APP_ENV=development."
        )


def seed_dev_fixtures(
    database_url: str | None = None,
    *,
    app_env: str | None = None,
) -> dict[str, int]:
    """Insert clearly labelled local development fixture rows with is_fixture=true."""
    require_development_env(app_env)
    from app.config import get_settings
    from app.domain.truth_lock import Claim, check

    dsn = database_url or get_settings().database_url
    artisan_ids: dict[str, Any] = {}
    created_artisans = 0
    created_pieces = 0

    with psycopg.connect(dsn) as conn:
        with conn.transaction():
            for item in FIXTURE_ARTISANS:
                inserted = conn.execute(
                    """
                    INSERT INTO artisans (
                        phone,
                        name_native,
                        name_en,
                        locale,
                        village,
                        cluster,
                        cluster_native,
                        craft,
                        looms,
                        days_per_piece_default,
                        wage_rate_inr_hr,
                        is_fixture
                    )
                    VALUES (
                        %(phone)s,
                        %(name_native)s,
                        %(name_en)s,
                        %(locale)s,
                        %(village)s,
                        %(cluster)s,
                        %(cluster_native)s,
                        %(craft)s,
                        %(looms)s,
                        %(days_per_piece_default)s,
                        %(wage_rate_inr_hr)s,
                        TRUE
                    )
                    ON CONFLICT (phone) DO NOTHING
                    RETURNING id
                    """,
                    item,
                ).fetchone()
                if inserted is not None:
                    created_artisans += 1
                    artisan_ids[item["phone"]] = inserted[0]
                else:
                    existing = conn.execute(
                        "SELECT id FROM artisans WHERE phone = %s",
                        (item["phone"],),
                    ).fetchone()
                    if existing is None:
                        raise RuntimeError("Failed to look up fixture artisan.")
                    artisan_ids[item["phone"]] = existing[0]

            for piece in FIXTURE_PIECES:
                artisan_id = artisan_ids[piece["artisan_phone"]]
                existing_piece = conn.execute(
                    "SELECT id FROM pieces WHERE artisan_id = %s AND title = %s",
                    (artisan_id, piece["title"]),
                ).fetchone()
                if existing_piece is not None:
                    continue

                claim_objs = [
                    Claim(attribute=attr, value=val, evidence=ev)
                    for attr, val, ev in piece["claims"]
                ]
                tl_result = check(claim_objs)
                claims_json = [
                    {
                        "attribute": c.attribute,
                        "value": c.value,
                        "evidence": list(c.evidence),
                    }
                    for c in claim_objs
                ]
                conn.execute(
                    """
                    INSERT INTO pieces (
                        artisan_id,
                        stage,
                        title,
                        attributes,
                        claims,
                        truth_lock_passed,
                        story_native,
                        story_en,
                        craft_terms,
                        cost_inputs,
                        cost_floor_inr,
                        price_inr,
                        is_fixture
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, TRUE)
                    """,
                    (
                        artisan_id,
                        piece["stage"],
                        piece["title"],
                        Jsonb(piece["attributes"]),
                        Jsonb(claims_json),
                        tl_result.passed,
                        piece["story_native"],
                        piece["story_en"],
                        piece["craft_terms"],
                        Jsonb(piece["cost_inputs"]),
                        piece["cost_floor_inr"],
                        piece["price_inr"],
                    ),
                )
                created_pieces += 1

    return {"artisans": created_artisans, "pieces": created_pieces}


def main() -> None:
    """CLI entry point for local development fixtures."""
    try:
        counts = seed_dev_fixtures()
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(1) from exc
    print(
        f"Seeded dev fixtures (is_fixture=true): "
        f"{counts['artisans']} artisans, {counts['pieces']} pieces"
    )


if __name__ == "__main__":
    if __package__ is None:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    main()
