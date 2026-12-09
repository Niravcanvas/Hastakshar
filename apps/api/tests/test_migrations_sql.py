import re
from pathlib import Path

MIGRATION_PATH = Path(__file__).resolve().parents[1] / "migrations" / "0001_init.sql"
TABLE_BLOCK_RE = re.compile(
    r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?(\w+)\s*\((.*?)\n\);",
    re.IGNORECASE | re.DOTALL,
)


def _read_migration() -> str:
    assert MIGRATION_PATH.is_file(), f"Missing migration file: {MIGRATION_PATH}"
    return MIGRATION_PATH.read_text(encoding="utf-8")


def test_migration_file_exists() -> None:
    sql = _read_migration()
    assert "CREATE EXTENSION IF NOT EXISTS vector" in sql


def test_append_only_triggers_for_approvals_and_provenance() -> None:
    sql = _read_migration()
    assert re.search(r"RAISE\s+EXCEPTION", sql, re.IGNORECASE)
    for table in ("approvals", "provenance"):
        pattern = rf"CREATE\s+TRIGGER\s+\w+\s+BEFORE\s+UPDATE\s+OR\s+DELETE\s+ON\s+{table}\b"
        assert re.search(pattern, sql, re.IGNORECASE), (
            f"Missing append-only UPDATE/DELETE trigger for {table}"
        )


def test_proposals_has_one_pending_per_artisan_unique_index() -> None:
    sql = _read_migration()
    assert re.search(r"\bpayload\s+JSONB\b", sql, re.IGNORECASE)
    assert re.search(r"\bpayload_hash\s+TEXT\s+NOT\s+NULL\b", sql, re.IGNORECASE)
    assert re.search(
        r"CREATE\s+UNIQUE\s+INDEX\s+\w+\s+ON\s+proposals\s*\(\s*artisan_id\s*\)\s*"
        r"WHERE\s+status\s*=\s*'pending'",
        sql,
        re.IGNORECASE,
    )


def test_every_table_except_artisans_and_comparables_scopes_artisan_id() -> None:
    sql = _read_migration()
    tables = dict(TABLE_BLOCK_RE.findall(sql))
    assert "artisans" in tables
    assert "comparables" in tables
    assert not re.search(r"\bartisan_id\b", tables["comparables"], re.IGNORECASE)

    for table_name, body in tables.items():
        if table_name in {"artisans", "comparables"}:
            continue
        assert re.search(
            r"\bartisan_id\s+UUID\s+NOT\s+NULL\s+REFERENCES\s+artisans\s*\(\s*id\s*\)",
            body,
            re.IGNORECASE,
        ), f"Table {table_name} must define artisan_id UUID NOT NULL REFERENCES artisans(id)"
        assert re.search(
            rf"CREATE\s+(?:UNIQUE\s+)?INDEX\s+\w+\s+ON\s+{table_name}\s*\(\s*artisan_id\b",
            sql,
            re.IGNORECASE,
        ), f"Table {table_name} must index artisan_id"
