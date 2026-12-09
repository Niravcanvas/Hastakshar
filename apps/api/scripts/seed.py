import sys
from pathlib import Path

import psycopg

DEMO_ARTISAN = {
    "phone": "+910000000000",
    "name_native": "Demo Weaver",
    "name_en": "Demo Weaver",
    "locale": "hi-IN",
    "village": "Demo Village",
    "cluster": "Demo Cluster",
    "craft": "Handloom",
    "looms": 1,
    "days_per_piece_default": 5,
    "wage_rate_inr_hr": 75.00,
}


def seed_demo_artisan(database_url: str | None = None) -> str:
    """Insert a fake demo artisan idempotently and return its UUID."""
    if database_url is None:
        from app.config import get_settings

        dsn = get_settings().database_url
    else:
        dsn = database_url
    with psycopg.connect(dsn) as conn:
        with conn.transaction():
            conn.execute(
                """
                INSERT INTO artisans (
                    phone,
                    name_native,
                    name_en,
                    locale,
                    village,
                    cluster,
                    craft,
                    looms,
                    days_per_piece_default,
                    wage_rate_inr_hr
                )
                VALUES (
                    %(phone)s,
                    %(name_native)s,
                    %(name_en)s,
                    %(locale)s,
                    %(village)s,
                    %(cluster)s,
                    %(craft)s,
                    %(looms)s,
                    %(days_per_piece_default)s,
                    %(wage_rate_inr_hr)s
                )
                ON CONFLICT (phone) DO NOTHING
                """,
                DEMO_ARTISAN,
            )
            row = conn.execute(
                "SELECT id FROM artisans WHERE phone = %s",
                (DEMO_ARTISAN["phone"],),
            ).fetchone()
    if row is None:
        raise RuntimeError("Failed to seed or retrieve demo artisan.")
    return str(row[0])


def main() -> None:
    """CLI entry point for seeding demo data."""
    artisan_id = seed_demo_artisan()
    print(f"Seeded demo artisan: {artisan_id}")


if __name__ == "__main__":
    if __package__ is None:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    main()
