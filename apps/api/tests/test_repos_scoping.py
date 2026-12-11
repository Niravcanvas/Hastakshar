import ast
import inspect
import re
from datetime import UTC, datetime
from pathlib import Path
from types import ModuleType
from typing import Any
from uuid import uuid4

import pytest
from psycopg.types.json import Jsonb

from app.db.repos import (
    admin,
    agent_events,
    approvals,
    checkouts,
    inquiries,
    orders,
    pieces,
    proposals,
    provenance,
    sessions,
    whatsapp,
)
from app.domain.approval import payload_hash

SCOPED_MODULES: tuple[ModuleType, ...] = (
    pieces,
    proposals,
    approvals,
    inquiries,
    orders,
    checkouts,
    agent_events,
    provenance,
    sessions,
)

REPOS_DIR = Path(__file__).resolve().parents[1] / "app" / "db" / "repos"
MIGRATION_0002_PATH = Path(__file__).resolve().parents[1] / "migrations" / "0002_integrity.sql"
MIGRATION_0004_PATH = Path(__file__).resolve().parents[1] / "migrations" / "0004_checkout.sql"
MIGRATION_0005_PATH = Path(__file__).resolve().parents[1] / "migrations" / "0005_whatsapp.sql"

SENTINEL_STRINGS = (
    "SENTINEL_TITLE",
    "SENTINEL_STORY_NATIVE",
    "SENTINEL_STORY_EN",
    "SENTINEL_HASH",
    "SENTINEL_SUMMARY",
    "SENTINEL_UTTERANCE",
    "SENTINEL_AUDIO_KEY",
    "SENTINEL_BUYER",
    "SENTINEL_INPUT",
    "SENTINEL_OUTPUT",
    "SENTINEL_SIG",
    "SENTINEL_KEY_ID",
    "SENTINEL_CONTENT_NATIVE",
    "SENTINEL_CONTENT_EN",
)


class _FakeCursor:
    def __init__(self, row: dict[str, Any] | None, rows: list[dict[str, Any]]) -> None:
        self._row = row
        self._rows = rows

    def fetchone(self) -> dict[str, Any] | None:
        return self._row

    def fetchall(self) -> list[dict[str, Any]]:
        return list(self._rows)


class _FakeConn:
    def __init__(self, queued_rows: list[dict[str, Any] | None] | None = None) -> None:
        self.calls: list[tuple[str, tuple[Any, ...] | None]] = []
        self._queued_rows = list(queued_rows) if queued_rows is not None else []
        self.default_row: dict[str, Any] = {"id": uuid4(), "status": "PENDING"}

    def execute(self, sql: str, params: tuple[Any, ...] | None = None) -> _FakeCursor:
        self.calls.append((sql, params))
        if self._queued_rows:
            row = self._queued_rows.pop(0)
        else:
            row = self.default_row
        rows = [row] if row is not None else []
        return _FakeCursor(row=row, rows=rows)


def _public_functions(module: ModuleType) -> list[tuple[str, Any]]:
    return [
        (name, fn)
        for name, fn in inspect.getmembers(module, inspect.isfunction)
        if not name.startswith("_") and fn.__module__ == module.__name__
    ]


def _assert_all_calls_scoped(conn: _FakeConn, artisan_id: Any) -> None:
    assert conn.calls, "Expected at least one SQL execution"
    for sql, params in conn.calls:
        assert "artisan_id" in sql.lower(), f"SQL missing artisan_id filter: {sql}"
        assert "%s" in sql, f"SQL must use parameterized placeholders: {sql}"
        assert "{" not in sql and "}" not in sql, f"Suspicious braces in SQL: {sql}"
        assert params is not None and artisan_id in params, (
            f"artisan_id missing from SQL params: {params!r} for SQL: {sql}"
        )
        assert str(artisan_id) not in sql, f"artisan_id interpolated into SQL text: {sql}"
        for sentinel in SENTINEL_STRINGS:
            assert sentinel not in sql, f"Value {sentinel} interpolated into SQL text: {sql}"


def test_every_scoped_repo_function_has_conn_and_artisan_id_first() -> None:
    for module in SCOPED_MODULES:
        classes = [
            name
            for name, obj in inspect.getmembers(module, inspect.isclass)
            if obj.__module__ == module.__name__
        ]
        assert not classes, f"Repos must be plain functions without classes: {module.__name__}"

        funcs = _public_functions(module)
        assert funcs, f"Expected public functions in {module.__name__}"
        for name, fn in funcs:
            params = list(inspect.signature(fn).parameters.values())
            assert len(params) >= 2, f"{module.__name__}.{name} must accept (conn, artisan_id, ...)"
            assert params[0].name == "conn", f"{module.__name__}.{name} first param must be conn"
            assert params[1].name == "artisan_id", (
                f"{module.__name__}.{name} second param must be artisan_id"
            )
            assert params[0].kind in (
                inspect.Parameter.POSITIONAL_ONLY,
                inspect.Parameter.POSITIONAL_OR_KEYWORD,
            )
            assert params[1].kind in (
                inspect.Parameter.POSITIONAL_ONLY,
                inspect.Parameter.POSITIONAL_OR_KEYWORD,
            )


def test_admin_module_contract() -> None:
    assert admin.__doc__ is not None
    assert len(admin.__doc__.strip().splitlines()) == 1
    classes = [
        name
        for name, obj in inspect.getmembers(admin, inspect.isclass)
        if obj.__module__ == admin.__name__
    ]
    assert not classes

    funcs = _public_functions(admin)
    assert funcs
    conn = _FakeConn()
    for name, fn in funcs:
        assert name.startswith("admin_"), f"Admin function must start with admin_: {name}"
        params = list(inspect.signature(fn).parameters.values())
        assert params and params[0].name == "conn"
        assert all(p.name != "artisan_id" for p in params)
        fn(conn)

    for sql, _ in conn.calls:
        upper = sql.upper()
        assert "SELECT" in upper
        for write_kw in ("INSERT", "UPDATE", "DELETE", "TRUNCATE"):
            assert not re.search(rf"\b{write_kw}\b", upper), f"Admin SQL must be read-only: {sql}"


def test_no_fstring_sql_in_repos_ast() -> None:
    for py_file in sorted(REPOS_DIR.glob("*.py")):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                if node.func.attr == "execute":
                    for arg in node.args:
                        assert not isinstance(arg, ast.JoinedStr), (
                            f"f-string SQL passed to execute() in {py_file.name}"
                        )
        # Ensure JoinedStr is only ever used for exception messages, never SQL/query strings.
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name) and (
                        "sql" in target.id.lower() or "query" in target.id.lower()
                    ):
                        assert not any(
                            isinstance(sub, ast.JoinedStr) for sub in ast.walk(node.value)
                        ), f"f-string used to build SQL in {py_file.name}"


def test_all_scoped_repo_functions_filter_by_artisan_id_and_parameterize() -> None:
    aid = uuid4()
    pid = uuid4()
    prop_id = uuid4()
    inq_id = uuid4()
    ord_id = uuid4()
    sid = uuid4()

    exercised: set[tuple[str, str]] = set()

    def record_call(mod: ModuleType, fn_name: str, conn: _FakeConn, fn_call: Any) -> Any:
        conn.calls.clear()
        result = fn_call()
        _assert_all_calls_scoped(conn, aid)
        exercised.add((mod.__name__, fn_name))
        return result

    conn = _FakeConn()
    record_call(pieces, "create", conn, lambda: pieces.create(conn, aid, title="SENTINEL_TITLE"))
    record_call(pieces, "get", conn, lambda: pieces.get(conn, aid, pid))
    record_call(pieces, "list_for_artisan", conn, lambda: pieces.list_for_artisan(conn, aid))
    record_call(
        pieces,
        "list_for_artisan",
        conn,
        lambda: pieces.list_for_artisan(conn, aid, stage="DRAFT"),
    )
    record_call(
        pieces,
        "update_fields",
        conn,
        lambda: pieces.update_fields(
            conn,
            aid,
            pid,
            title="SENTINEL_TITLE",
            attributes={"weave": "jamdani"},
            claims=[{"claim": "handspun"}],
            photos=[{"key": "p1"}],
            story_native="SENTINEL_STORY_NATIVE",
            story_en="SENTINEL_STORY_EN",
            craft_terms=["jamdani"],
            cost_inputs={"yarn": 500},
            cost_floor_inr=1200,
            market_band={"median": 2500},
            price_inr=2600,
            truth_lock_passed=True,
        ),
    )
    record_call(
        pieces,
        "set_stage_unapproved",
        conn,
        lambda: pieces.set_stage_unapproved(conn, aid, pid, "PRICED"),
    )
    record_call(
        pieces,
        "set_stage_from_approved_proposal",
        conn,
        lambda: pieces.set_stage_from_approved_proposal(conn, aid, pid, prop_id, "APPROVED"),
    )

    record_call(
        proposals,
        "create_pending",
        conn,
        lambda: proposals.create_pending(
            conn,
            aid,
            piece_id=pid,
            inquiry_id=None,
            kind="price",
            payload={"price_inr": 2600},
            payload_hash=payload_hash({"price_inr": 2600}),
            spoken_summary="SENTINEL_SUMMARY",
        ),
    )
    assert isinstance(conn.calls[-1][1][4], Jsonb)
    record_call(proposals, "get_pending", conn, lambda: proposals.get_pending(conn, aid))
    record_call(proposals, "get", conn, lambda: proposals.get(conn, aid, prop_id))
    record_call(
        proposals,
        "find_approved_order_accept",
        conn,
        lambda: proposals.find_approved_order_accept(conn, aid, ord_id),
    )
    record_call(
        proposals,
        "find_approved_counter_offer",
        conn,
        lambda: proposals.find_approved_counter_offer(conn, aid, inq_id),
    )
    record_call(
        proposals,
        "mark_decided",
        conn,
        lambda: proposals.mark_decided(conn, aid, prop_id, "approved"),
    )

    record_call(
        approvals,
        "append",
        conn,
        lambda: approvals.append(
            conn,
            aid,
            proposal_id=prop_id,
            payload_hash="SENTINEL_HASH",
            decision="HAAN",
            utterance_native="SENTINEL_UTTERANCE",
            audio_key="SENTINEL_AUDIO_KEY",
            channel="voice",
        ),
    )
    record_call(
        approvals,
        "list_for_proposal",
        conn,
        lambda: approvals.list_for_proposal(conn, aid, prop_id),
    )

    record_call(
        inquiries,
        "create",
        conn,
        lambda: inquiries.create(
            conn,
            aid,
            piece_id=pid,
            buyer="SENTINEL_BUYER",
            qty=10,
            offered_price_inr=1500,
            requested_days=14,
            capacity_audit={"free_days": 10},
        ),
    )
    record_call(inquiries, "get", conn, lambda: inquiries.get(conn, aid, inq_id))
    record_call(
        inquiries,
        "list_for_artisan",
        conn,
        lambda: inquiries.list_for_artisan(conn, aid, status="PENDING"),
    )
    record_call(
        inquiries,
        "set_status",
        conn,
        lambda: inquiries.set_status(conn, aid, inq_id, "COUNTER_PROPOSED"),
    )
    record_call(
        inquiries,
        "set_counter_offer",
        conn,
        lambda: inquiries.set_counter_offer(conn, aid, inq_id, {"price_inr": 1800}),
    )

    record_call(
        orders,
        "create",
        conn,
        lambda: orders.create(
            conn,
            aid,
            piece_id=pid,
            buyer="SENTINEL_BUYER",
            amount_inr=2600,
            channel="storefront",
            razorpay_order_id="order_test_1",
            razorpay_payment_id="pay_test_1",
        ),
    )
    record_call(orders, "has_paid_checkout", conn, lambda: orders.has_paid_checkout(conn, aid, pid))
    record_call(orders, "get", conn, lambda: orders.get(conn, aid, ord_id))
    record_call(orders, "list_for_artisan", conn, lambda: orders.list_for_artisan(conn, aid))
    order_conn = _FakeConn(
        queued_rows=[{"status": "PENDING"}, {"id": ord_id, "status": "ACCEPTED"}]
    )
    record_call(
        orders,
        "advance",
        order_conn,
        lambda: orders.advance(order_conn, aid, ord_id, "ACCEPTED"),
    )
    assert "FOR UPDATE" in order_conn.calls[0][0].upper()

    decline_conn = _FakeConn(
        queued_rows=[{"status": "PENDING"}, {"id": ord_id, "status": "DECLINED"}]
    )
    record_call(
        orders,
        "decline",
        decline_conn,
        lambda: orders.decline(
            decline_conn,
            aid,
            ord_id,
            reason="SENTINEL_REASON",
            razorpay_refund_id="rfnd_test_1",
        ),
    )
    assert "FOR UPDATE" in decline_conn.calls[0][0].upper()

    from decimal import Decimal

    chk_id = uuid4()
    record_call(
        checkouts,
        "create",
        conn,
        lambda: checkouts.create(
            conn,
            aid,
            piece_id=pid,
            razorpay_order_id="order_test_chk_1",
            buyer_name="SENTINEL_BUYER",
            buyer_contact="+919800000000",
            amount_inr=Decimal("2600"),
            amount_paise=260000,
        ),
    )
    record_call(
        checkouts,
        "has_paid_for_piece",
        conn,
        lambda: checkouts.has_paid_for_piece(conn, aid, pid),
    )
    record_call(
        checkouts,
        "mark_paid",
        conn,
        lambda: checkouts.mark_paid(
            conn,
            aid,
            chk_id,
            razorpay_payment_id="pay_test_chk_1",
            order_id=ord_id,
        ),
    )
    record_call(
        checkouts,
        "mark_refunded",
        conn,
        lambda: checkouts.mark_refunded(conn, aid, ord_id),
    )

    record_call(
        agent_events,
        "append",
        conn,
        lambda: agent_events.append(
            conn,
            aid,
            "mol",
            session_id=sid,
            piece_id=pid,
            latency_ms=45,
            tokens=120,
            input_text="SENTINEL_INPUT",
            output_text="SENTINEL_OUTPUT",
            metadata={"source": "test"},
        ),
    )
    record_call(agent_events, "recent", conn, lambda: agent_events.recent(conn, aid, limit=10))

    record_call(
        provenance,
        "append",
        conn,
        lambda: provenance.append(
            conn,
            aid,
            piece_id=pid,
            record={"piece_id": str(pid)},
            signature="SENTINEL_SIG",
            key_id="SENTINEL_KEY_ID",
        ),
    )
    record_call(
        provenance,
        "get_for_piece",
        conn,
        lambda: provenance.get_for_piece(conn, aid, pid),
    )

    record_call(
        sessions,
        "create",
        conn,
        lambda: sessions.create(conn, aid, active_piece_id=pid, locale="mr-IN", channel="pwa"),
    )
    record_call(sessions, "get", conn, lambda: sessions.get(conn, aid, sid))
    record_call(
        sessions,
        "get_latest_for_channel",
        conn,
        lambda: sessions.get_latest_for_channel(conn, aid, "whatsapp"),
    )
    record_call(
        sessions,
        "add_message",
        conn,
        lambda: sessions.add_message(
            conn,
            aid,
            sid,
            role="user",
            content_native="SENTINEL_CONTENT_NATIVE",
            content_en="SENTINEL_CONTENT_EN",
            locale="mr-IN",
            agent_name=None,
        ),
    )
    record_call(
        sessions,
        "recent_messages",
        conn,
        lambda: sessions.recent_messages(conn, aid, sid, limit=5),
    )

    expected = {
        (module.__name__, name)
        for module in SCOPED_MODULES
        for name, _ in _public_functions(module)
    }
    assert exercised == expected


def test_pieces_guardrails_and_allowlists() -> None:
    conn = _FakeConn()
    aid = uuid4()
    pid = uuid4()
    prop_id = uuid4()

    assert not hasattr(pieces, "set_stage")

    for forbidden_field in ("stage", "artisan_id", "id", "created_at", "updated_at", "unknown"):
        with pytest.raises(ValueError):
            pieces.update_fields(conn, aid, pid, **{forbidden_field: "x"})
    assert conn.calls == []

    for approved_stage in ("APPROVED", "PUBLISHED", "SOLD", "UNKNOWN"):
        with pytest.raises(ValueError):
            pieces.set_stage_unapproved(conn, aid, pid, approved_stage)
    assert conn.calls == []

    for unapproved_stage in ("DRAFT", "PHOTOS_OK", "STORY_OK", "LISTING_OK", "PRICED", "UNKNOWN"):
        with pytest.raises(ValueError):
            pieces.set_stage_from_approved_proposal(conn, aid, pid, prop_id, unapproved_stage)
    assert conn.calls == []

    empty_conn = _FakeConn(queued_rows=[None])
    with pytest.raises(PermissionError):
        pieces.set_stage_from_approved_proposal(empty_conn, aid, pid, prop_id, "APPROVED")


def test_approvals_and_provenance_have_no_mutation_functions() -> None:
    for mod in (approvals, provenance):
        names = [name for name, _ in _public_functions(mod)]
        assert not any("update" in name or "delete" in name for name in names)


def test_proposals_and_orders_validation() -> None:
    aid = uuid4()
    prop_id = uuid4()
    ord_id = uuid4()

    no_rows_conn = _FakeConn(queued_rows=[None])
    with pytest.raises(LookupError):
        proposals.mark_decided(no_rows_conn, aid, prop_id, "approved")

    with pytest.raises(ValueError):
        proposals.mark_decided(_FakeConn(), aid, prop_id, "pending")

    for current, target in (
        ("PENDING", "DISPATCHED"),
        ("PENDING", "DELIVERED"),
        ("PENDING", "PENDING"),
        ("ACCEPTED", "PENDING"),
        ("ACCEPTED", "DELIVERED"),
        ("DISPATCHED", "ACCEPTED"),
        ("DELIVERED", "DELIVERED"),
        ("DELIVERED", "PENDING"),
    ):
        bad_order_conn = _FakeConn(queued_rows=[{"status": current}])
        with pytest.raises(ValueError):
            orders.advance(bad_order_conn, aid, ord_id, target)


def test_migration_0002_integrity_static() -> None:
    assert MIGRATION_0002_PATH.is_file()
    sql = MIGRATION_0002_PATH.read_text(encoding="utf-8")

    assert re.search(
        r"CREATE\s+TRIGGER\s+\w+\s+BEFORE\s+UPDATE\s+OR\s+DELETE\s+ON\s+orders\b",
        sql,
        re.IGNORECASE,
    )
    for stage in ("PENDING", "ACCEPTED", "DISPATCHED", "DELIVERED"):
        assert stage in sql
    for immutable_col in ("piece_id", "artisan_id", "buyer", "amount_inr", "channel"):
        assert re.search(rf"\b{immutable_col}\b", sql)

    for table in ("approvals", "provenance"):
        assert re.search(
            rf"CREATE\s+TRIGGER\s+\w+\s+BEFORE\s+TRUNCATE\s+ON\s+{table}\s+FOR\s+EACH\s+STATEMENT",
            sql,
            re.IGNORECASE,
        )

    for table in ("pieces", "inquiries", "proposals", "sessions"):
        assert re.search(
            rf"ALTER\s+TABLE\s+{table}\b.*?UNIQUE\s*\(\s*id\s*,\s*artisan_id\s*\)",
            sql,
            re.IGNORECASE | re.DOTALL,
        )

    composite_fks = [
        ("inquiries", "piece_id", "pieces"),
        ("proposals", "piece_id", "pieces"),
        ("proposals", "inquiry_id", "inquiries"),
        ("approvals", "proposal_id", "proposals"),
        ("orders", "piece_id", "pieces"),
        ("provenance", "piece_id", "pieces"),
        ("messages", "session_id", "sessions"),
        ("agent_events", "session_id", "sessions"),
        ("agent_events", "piece_id", "pieces"),
        ("qr_scans", "piece_id", "pieces"),
        ("sessions", "active_piece_id", "pieces"),
        ("artisan_memories", "piece_id", "pieces"),
    ]
    for table, col, ref_table in composite_fks:
        assert re.search(
            rf"ALTER\s+TABLE\s+{table}\b.*?DROP\s+CONSTRAINT\s+{table}_{col}_fkey",
            sql,
            re.IGNORECASE | re.DOTALL,
        ), f"Missing DROP CONSTRAINT {table}_{col}_fkey"
        assert re.search(
            rf"ALTER\s+TABLE\s+{table}\b.*?FOREIGN\s+KEY\s*\(\s*{col}\s*,\s*artisan_id\s*\)\s*"
            rf"REFERENCES\s+{ref_table}\s*\(\s*id\s*,\s*artisan_id\s*\)",
            sql,
            re.IGNORECASE | re.DOTALL,
        ), f"Missing composite FK for {table}.{col} -> {ref_table}"


def test_create_pending_rejects_hash_that_does_not_match_payload() -> None:
    with pytest.raises(ValueError, match="payload_hash"):
        proposals.create_pending(
            None,  # type: ignore[arg-type]
            uuid4(),
            kind="price",
            payload={"price_inr": 2600},
            payload_hash=payload_hash({"price_inr": 2601}),
            spoken_summary="x",
        )


def test_orders_create_rejects_float_amount() -> None:
    with pytest.raises(TypeError):
        orders.create(
            None,  # type: ignore[arg-type]
            uuid4(),
            piece_id=uuid4(),
            buyer="b",
            amount_inr=2600.5,  # type: ignore[arg-type]
        )


def test_stage_from_proposal_requires_matching_kind_and_exact_piece() -> None:
    src = inspect.getsource(pieces.set_stage_from_approved_proposal)
    assert "p.piece_id = pieces.id" in src
    assert "p.piece_id IS NULL" not in src
    assert "p.kind = %s" in src
    assert pieces._KIND_FOR_STAGE == {
        "APPROVED": "price",
        "PUBLISHED": "publish",
        "SOLD": "order_accept",
    }


def test_mark_decided_approved_requires_haan_row() -> None:
    src = inspect.getsource(proposals.mark_decided)
    assert "a.decision = 'HAAN'" in src
    assert "a.payload_hash = proposals.payload_hash" in src


def test_migration_0004_checkout_uniqueness_and_scoping_static() -> None:
    assert MIGRATION_0004_PATH.is_file()
    sql = MIGRATION_0004_PATH.read_text(encoding="utf-8")
    assert re.search(
        r"artisan_id\s+UUID\s+NOT\s+NULL\s+REFERENCES\s+artisans\s*\(\s*id\s*\)",
        sql,
        re.IGNORECASE,
    )
    assert re.search(
        r"FOREIGN\s+KEY\s*\(\s*piece_id\s*,\s*artisan_id\s*\)\s*"
        r"REFERENCES\s+pieces\s*\(\s*id\s*,\s*artisan_id\s*\)",
        sql,
        re.IGNORECASE,
    )
    assert "idx_orders_razorpay_order_id" in sql
    assert "idx_orders_razorpay_payment_id" in sql
    assert "idx_orders_one_paid_checkout_per_piece" in sql
    assert "idx_checkout_orders_one_paid_per_piece" in sql


def test_whatsapp_repo_delivery_functions_are_scoped_and_migration_0005_is_static() -> None:
    aid = uuid4()
    prop_id = uuid4()
    conn = _FakeConn()

    whatsapp.is_proposal_delivered(
        conn, aid, prop_id, "SENTINEL_HASH", sent_at=datetime.now(UTC)
    )
    _assert_all_calls_scoped(conn, aid)

    conn.calls.clear()
    whatsapp.record_proposal_delivery(
        conn,
        aid,
        proposal_id=prop_id,
        payload_hash="SENTINEL_HASH",
        wa_message_id="wamid.out.1",
    )
    _assert_all_calls_scoped(conn, aid)

    assert MIGRATION_0005_PATH.is_file()
    sql = MIGRATION_0005_PATH.read_text(encoding="utf-8")
    assert "whatsapp_inbound_messages" in sql
    assert "whatsapp_proposal_deliveries" in sql
    assert re.search(
        r"FOREIGN\s+KEY\s*\(\s*proposal_id\s*,\s*artisan_id\s*\)\s*"
        r"REFERENCES\s+proposals\s*\(\s*id\s*,\s*artisan_id\s*\)",
        sql,
        re.IGNORECASE,
    )
    assert re.search(
        r"UNIQUE\s*\(\s*artisan_id\s*,\s*proposal_id\s*,\s*payload_hash\s*\)",
        sql,
        re.IGNORECASE,
    )
