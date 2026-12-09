import argparse
from pathlib import Path

import psycopg

from app.config import get_settings

DEFAULT_MIGRATIONS_DIR = Path(__file__).resolve().parents[2] / "migrations"


def apply_migrations(
    database_url: str | None = None,
    migrations_dir: Path | None = None,
) -> list[str]:
    """Apply pending SQL migrations in filename order, one transaction per file."""
    dsn = database_url or get_settings().database_url
    target_dir = migrations_dir or DEFAULT_MIGRATIONS_DIR
    sql_files = sorted(target_dir.glob("*.sql"), key=lambda path: path.name)

    applied_now: list[str] = []
    # Autocommit avoids opening an implicit transaction on SELECT before conn.transaction().
    with psycopg.connect(dsn, autocommit=True) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                filename TEXT PRIMARY KEY,
                applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
            )
            """
        )
        rows = conn.execute("SELECT filename FROM schema_migrations").fetchall()
        already_applied = {row[0] for row in rows}

        for sql_file in sql_files:
            if sql_file.name in already_applied:
                continue
            sql = sql_file.read_text(encoding="utf-8")
            with conn.transaction():
                conn.execute(sql)
                conn.execute(
                    "INSERT INTO schema_migrations (filename) VALUES (%s)",
                    (sql_file.name,),
                )
            applied_now.append(sql_file.name)

    return applied_now


def main() -> None:
    """CLI entry point for applying pending SQL migrations."""
    parser = argparse.ArgumentParser(description="Apply Hastakshar SQL migrations.")
    parser.add_argument(
        "--migrations-dir",
        type=Path,
        default=DEFAULT_MIGRATIONS_DIR,
        help="Directory containing ordered *.sql migration files.",
    )
    args = parser.parse_args()
    applied = apply_migrations(migrations_dir=args.migrations_dir)
    if applied:
        print(f"Applied migrations: {', '.join(applied)}")
    else:
        print("No pending migrations.")


if __name__ == "__main__":
    main()
