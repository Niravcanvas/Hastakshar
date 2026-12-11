from __future__ import annotations

import copy
import hashlib
import secrets
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

import psycopg.errors

from app.domain.canonical import to_utc_iso
from app.services.storage.base import ObjectInfo, PresignedPut, validate_artisan_key


class FakeRedis:
    """In-memory async Redis fake implementing INCR, EXPIRE, TTL, PING, and KV helpers."""

    def __init__(self, *, ping_ok: bool = True) -> None:
        self.ping_ok = ping_ok
        self._counts: dict[str, int] = {}
        self._kv: dict[str, str] = {}
        self._ttls: dict[str, int] = {}

    async def ping(self) -> bool:
        if not self.ping_ok:
            raise ConnectionError("FakeRedis ping failed")
        return True

    async def incr(self, key: str) -> int:
        val = self._counts.get(key, 0) + 1
        self._counts[key] = val
        return val

    async def expire(self, key: str, seconds: int) -> bool:
        self._ttls[key] = seconds
        return True

    async def ttl(self, key: str) -> int:
        return self._ttls.get(key, -1)

    async def get(self, key: str) -> str | None:
        return self._kv.get(key)

    async def set(self, key: str, value: str, ex: int | None = None) -> bool:
        self._kv[key] = value
        if ex is not None:
            self._ttls[key] = ex
        return True

    async def delete(self, key: str) -> int:
        existed = key in self._kv or key in self._counts
        self._kv.pop(key, None)
        self._counts.pop(key, None)
        self._ttls.pop(key, None)
        return 1 if existed else 0

    async def aclose(self) -> None:
        return None


FakePresignedPut = PresignedPut
FakeObjectInfo = ObjectInfo


class FakeStorage:
    """In-memory S3-compatible storage fake matching S3Storage signatures."""

    def __init__(self, *, fail_head: bool = False) -> None:
        self.fail_head = fail_head
        self.objects: dict[str, tuple[bytes, str]] = {}

    def presign_put(
        self,
        artisan_id: UUID | str,
        key: str,
        *,
        content_type: str,
        max_bytes: int,
        expires: int = 300,
    ) -> PresignedPut:
        validated = validate_artisan_key(artisan_id, key)
        return PresignedPut(
            url=f"https://fake-s3.local/put/{validated}?expires={expires}",
            method="PUT",
            headers={"Content-Type": content_type},
            key=validated,
            max_bytes=max_bytes,
            expires_in=expires,
        )

    def presign_get(
        self,
        artisan_id: UUID | str,
        key: str,
        *,
        expires: int = 300,
    ) -> str:
        validated = validate_artisan_key(artisan_id, key)
        return f"https://fake-s3.local/get/{validated}?expires={expires}"

    async def head(self, artisan_id: UUID | str, key: str) -> ObjectInfo | None:
        if self.fail_head:
            raise ConnectionError("FakeStorage head failed")
        validated = validate_artisan_key(artisan_id, key)
        item = self.objects.get(validated)
        if item is None:
            return None
        data, content_type = item
        etag = hashlib.md5(data).hexdigest()
        return ObjectInfo(size=len(data), content_type=content_type, etag=etag)

    async def put_bytes(
        self,
        artisan_id: UUID | str,
        key: str,
        data: bytes,
        *,
        content_type: str,
    ) -> None:
        validated = validate_artisan_key(artisan_id, key)
        self.objects[validated] = (data, content_type)

    async def get_bytes(self, artisan_id: UUID | str, key: str) -> bytes:
        validated = validate_artisan_key(artisan_id, key)
        item = self.objects.get(validated)
        if item is None:
            raise FileNotFoundError(validated)
        return item[0]


class FakeOTP:
    """DemoModeOTP-compatible fake that records sent codes in memory."""

    def __init__(self, *, mock: bool = True, should_fail: bool = False) -> None:
        self.mock = mock
        self.is_mock = mock
        self.should_fail = should_fail
        self.sent: list[tuple[str, str]] = []

    async def send(self, phone: str, code: str) -> None:
        if self.should_fail:
            raise RuntimeError("FakeOTP delivery failed")
        self.sent.append((phone, code))


class InMemoryDB:
    """Lightweight in-memory store backing FakeConn for API tests without Postgres."""

    def __init__(self) -> None:
        self.artisans: dict[UUID, dict[str, Any]] = {}
        self.otp_challenges: dict[UUID, dict[str, Any]] = {}
        self.auth_sessions: dict[UUID, dict[str, Any]] = {}
        self.pieces: dict[UUID, dict[str, Any]] = {}
        self.inquiries: dict[UUID, dict[str, Any]] = {}
        self.orders: dict[UUID, dict[str, Any]] = {}
        self.checkout_orders: dict[UUID, dict[str, Any]] = {}
        self.comparables: list[dict[str, Any]] = []
        self.provenance: list[dict[str, Any]] = []
        self.proposals: dict[UUID, dict[str, Any]] = {}
        self.approvals: list[dict[str, Any]] = []
        self.sessions: dict[UUID, dict[str, Any]] = {}
        self.messages: list[dict[str, Any]] = []
        self.agent_events: list[dict[str, Any]] = []
        self.qr_scans: list[dict[str, Any]] = []
        self.state_wages: dict[str, dict[str, Any]] = {}
        self.whatsapp_inbound_messages: dict[str, dict[str, Any]] = {}
        self.whatsapp_proposal_deliveries: dict[tuple[UUID, UUID, str], dict[str, Any]] = {}

    def add_comparable(
        self,
        *,
        craft: str,
        material: str,
        price_inr: Decimal,
        size: str | None = None,
        source: str = "ondc-seed",
        source_url: str | None = None,
        observed_at: date | None = None,
        imported_by: UUID | None = None,
        is_fixture: bool = False,
    ) -> dict[str, Any]:
        row = {
            "id": uuid4(),
            "craft": craft,
            "material": material,
            "size": size,
            "price_inr": price_inr,
            "source": source,
            "source_url": source_url,
            "observed_at": observed_at,
            "imported_by": imported_by,
            "is_fixture": is_fixture,
            "created_at": datetime.now(UTC),
        }
        self.comparables.append(row)
        return row


class FakeCursor:
    """Cursor returned by FakeConn.execute."""

    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self._rows = rows

    def fetchone(self) -> dict[str, Any] | None:
        return dict(self._rows[0]) if self._rows else None

    def fetchall(self) -> list[dict[str, Any]]:
        return [dict(row) for row in self._rows]


def _unwrap_param(val: Any) -> Any:
    if hasattr(val, "obj"):
        return val.obj
    return val


def _apply_artisan_update(row: dict[str, Any], sql: str, params: tuple[Any, ...]) -> None:
    set_part = sql.split("SET ", 1)[1].split(" WHERE ", 1)[0]
    assignments = [part.strip() for part in set_part.split(",")]
    idx = 0
    for item in assignments:
        col = item.split("=", 1)[0].strip()
        rhs = item.split("=", 1)[1].strip()
        if rhs == "%s":
            row[col] = _unwrap_param(params[idx])
            idx += 1
        elif "now()" in rhs.lower():
            row[col] = datetime.now(UTC)


def _apply_piece_update(row: dict[str, Any], sql: str, params: tuple[Any, ...]) -> None:
    set_part = sql.split("SET ", 1)[1].split(" WHERE ", 1)[0]
    assignments = [part.strip() for part in set_part.split(",")]
    idx = 0
    for item in assignments:
        col = item.split("=", 1)[0].strip()
        rhs = item.split("=", 1)[1].strip()
        if rhs == "%s":
            row[col] = _unwrap_param(params[idx])
            idx += 1
        elif "now()" in rhs.lower():
            row[col] = datetime.now(UTC)


class FakeConn:
    """SQL-recording fake psycopg connection backed by InMemoryDB."""

    def __init__(self, db: InMemoryDB | None = None, *, fail_select_1: bool = False) -> None:
        self.db = db if db is not None else InMemoryDB()
        self.fail_select_1 = fail_select_1
        self.calls: list[tuple[str, tuple[Any, ...] | None]] = []
        self.in_transaction = 0
        self.committed_tx_count = 0
        self.rolled_back_tx_count = 0

    @contextmanager
    def transaction(self) -> Iterator[FakeConn]:
        snapshot = (
            copy.deepcopy(self.db.artisans),
            copy.deepcopy(self.db.otp_challenges),
            copy.deepcopy(self.db.auth_sessions),
            copy.deepcopy(self.db.pieces),
            copy.deepcopy(self.db.inquiries),
            copy.deepcopy(self.db.orders),
            copy.deepcopy(self.db.checkout_orders),
            copy.deepcopy(self.db.comparables),
            copy.deepcopy(self.db.provenance),
            copy.deepcopy(self.db.proposals),
            copy.deepcopy(self.db.approvals),
            copy.deepcopy(self.db.sessions),
            copy.deepcopy(self.db.messages),
            copy.deepcopy(self.db.agent_events),
            copy.deepcopy(self.db.orders),
            copy.deepcopy(self.db.inquiries),
            copy.deepcopy(self.db.qr_scans),
            copy.deepcopy(self.db.state_wages),
            copy.deepcopy(self.db.whatsapp_inbound_messages),
            copy.deepcopy(self.db.whatsapp_proposal_deliveries),
        )
        self.in_transaction += 1
        try:
            yield self
        except Exception:
            (
                self.db.artisans,
                self.db.otp_challenges,
                self.db.auth_sessions,
                self.db.pieces,
                self.db.inquiries,
                self.db.orders,
                self.db.checkout_orders,
                self.db.comparables,
                self.db.provenance,
                self.db.proposals,
                self.db.approvals,
                self.db.sessions,
                self.db.messages,
                self.db.agent_events,
                self.db.orders,
                self.db.inquiries,
                self.db.qr_scans,
                self.db.state_wages,
                self.db.whatsapp_inbound_messages,
                self.db.whatsapp_proposal_deliveries,
            ) = snapshot
            self.rolled_back_tx_count += 1
            raise
        else:
            if self.in_transaction == 1:
                self.committed_tx_count += 1
        finally:
            self.in_transaction -= 1

    def execute(self, sql: str, params: tuple[Any, ...] | None = None) -> FakeCursor:
        self.calls.append((sql, params))
        normalized = " ".join(sql.split())
        args = tuple(_unwrap_param(p) for p in (params or ()))

        if normalized == "SELECT 1":
            if self.fail_select_1:
                raise ConnectionError("FakeConn DB down")
            return FakeCursor([{"?column?": 1}])

        if normalized.startswith("INSERT INTO otp_challenges"):
            if "(id, phone, code_hash, expires_at)" in normalized:
                cid, phone, code_hash, expires_at = args
            else:
                cid = uuid4()
                phone, code_hash, expires_at = args
            row = {
                "id": cid,
                "phone": phone,
                "code_hash": code_hash,
                "expires_at": expires_at,
                "attempts": 0,
                "consumed_at": None,
                "created_at": datetime.now(UTC),
            }
            self.db.otp_challenges[row["id"]] = row
            return FakeCursor([row])

        if normalized.startswith("SELECT * FROM otp_challenges WHERE id = %s"):
            row = self.db.otp_challenges.get(args[0])
            return FakeCursor([row] if row is not None else [])

        if normalized.startswith("UPDATE otp_challenges SET attempts = attempts + 1"):
            row = self.db.otp_challenges.get(args[0])
            if row is not None and row["consumed_at"] is None:
                row["attempts"] += 1
                return FakeCursor([row])
            return FakeCursor([])

        if normalized.startswith("UPDATE otp_challenges SET consumed_at = now()"):
            cid, max_attempts, code_hash = args
            row = self.db.otp_challenges.get(cid)
            now = datetime.now(UTC)
            if (
                row is not None
                and row["consumed_at"] is None
                and row["expires_at"] > now
                and row["attempts"] < max_attempts
                and row["code_hash"] == code_hash
            ):
                row["consumed_at"] = now
                row["attempts"] += 1
                return FakeCursor([row])
            return FakeCursor([])

        if normalized.startswith("INSERT INTO artisans (phone)"):
            phone = args[0]
            if any(a["phone"] == phone for a in self.db.artisans.values()):
                return FakeCursor([])
            now = datetime.now(UTC)
            row = {
                "id": uuid4(),
                "phone": phone,
                "name_native": None,
                "name_en": None,
                "locale": "hi-IN",
                "village": None,
                "cluster": None,
                "cluster_native": None,
                "craft": None,
                "looms": 1,
                "days_per_piece_default": 5,
                "wage_rate_inr_hr": Decimal("75.00"),
                "is_fixture": False,
                "created_at": now,
                "updated_at": now,
            }
            self.db.artisans[row["id"]] = row
            return FakeCursor([row])

        if normalized.startswith("SELECT * FROM artisans WHERE phone = %s"):
            phone = args[0]
            matches = [a for a in self.db.artisans.values() if a["phone"] == phone]
            return FakeCursor(matches[:1])

        if normalized.startswith("SELECT * FROM artisans WHERE id = %s"):
            row = self.db.artisans.get(args[0])
            return FakeCursor([row] if row is not None else [])

        if normalized.startswith("UPDATE artisans SET "):
            aid = args[-1]
            row = self.db.artisans.get(aid)
            if row is None:
                return FakeCursor([])
            _apply_artisan_update(row, normalized, args)
            return FakeCursor([row])

        if normalized.startswith("INSERT INTO auth_sessions"):
            aid, token_hash, expires_at = args
            row = {
                "id": uuid4(),
                "artisan_id": aid,
                "token_hash": token_hash,
                "expires_at": expires_at,
                "created_at": datetime.now(UTC),
                "revoked_at": None,
            }
            self.db.auth_sessions[row["id"]] = row
            return FakeCursor([row])

        if "FROM auth_sessions AS s JOIN artisans AS a ON a.id = s.artisan_id" in normalized:
            token_hash = args[0]
            now = datetime.now(UTC)
            for sess in self.db.auth_sessions.values():
                if (
                    sess["token_hash"] == token_hash
                    and sess["revoked_at"] is None
                    and sess["expires_at"] > now
                ):
                    art = self.db.artisans.get(sess["artisan_id"])
                    if art is not None:
                        merged = dict(art)
                        merged["session_id"] = sess["id"]
                        merged["session_expires_at"] = sess["expires_at"]
                        return FakeCursor([merged])
            return FakeCursor([])

        if normalized.startswith("UPDATE auth_sessions SET revoked_at = now()"):
            aid, token_hash = args
            for sess in self.db.auth_sessions.values():
                if (
                    sess["artisan_id"] == aid
                    and sess["token_hash"] == token_hash
                    and sess["revoked_at"] is None
                ):
                    sess["revoked_at"] = datetime.now(UTC)
                    return FakeCursor([sess])
            return FakeCursor([])

        if normalized.startswith("INSERT INTO pieces"):
            aid, title = args
            now = datetime.now(UTC)
            row = {
                "id": uuid4(),
                "artisan_id": aid,
                "stage": "DRAFT",
                "title": title,
                "attributes": {},
                "claims": [],
                "truth_lock_passed": False,
                "photos": [],
                "story_native": None,
                "story_en": None,
                "craft_terms": [],
                "cost_inputs": {},
                "cost_floor_inr": None,
                "market_band": {},
                "price_inr": None,
                "is_fixture": False,
                "created_at": now,
                "updated_at": now,
            }
            self.db.pieces[row["id"]] = row
            return FakeCursor([row])

        if normalized.startswith("SELECT * FROM pieces WHERE id = %s AND artisan_id = %s"):
            pid, aid = args
            row = self.db.pieces.get(pid)
            if row is not None and row["artisan_id"] == aid:
                return FakeCursor([row])
            return FakeCursor([])

        if normalized.startswith("SELECT * FROM pieces WHERE artisan_id = %s"):
            aid = args[0]
            stage = args[1] if len(args) > 1 else None
            rows = [
                p
                for p in self.db.pieces.values()
                if p["artisan_id"] == aid and (stage is None or p["stage"] == stage)
            ]
            rows.sort(key=lambda r: r["created_at"], reverse=True)
            return FakeCursor(rows)

        if normalized.startswith("UPDATE pieces SET stage = %s"):
            if "FROM proposals AS p" in normalized:
                stage, pid, aid, prop_id, p_aid, kind, a_aid = args
                piece = self.db.pieces.get(pid)
                prop = self.db.proposals.get(prop_id)
                has_haan = any(
                    app["proposal_id"] == prop_id
                    and app["artisan_id"] == a_aid
                    and app["decision"] == "HAAN"
                    and prop is not None
                    and app["payload_hash"] == prop["payload_hash"]
                    for app in self.db.approvals
                )
                if (
                    piece is not None
                    and piece["artisan_id"] == aid
                    and prop is not None
                    and prop["artisan_id"] == p_aid
                    and prop["piece_id"] == pid
                    and prop["kind"] == kind
                    and prop["status"] == "approved"
                    and has_haan
                ):
                    piece["stage"] = stage
                    piece["updated_at"] = datetime.now(UTC)
                    return FakeCursor([piece])
                return FakeCursor([])
            stage, pid, aid = args
            piece = self.db.pieces.get(pid)
            if piece is not None and piece["artisan_id"] == aid:
                piece["stage"] = stage
                piece["updated_at"] = datetime.now(UTC)
                return FakeCursor([piece])
            return FakeCursor([])

        if normalized.startswith("UPDATE pieces SET "):
            pid, aid = args[-2], args[-1]
            row = self.db.pieces.get(pid)
            if row is None or row["artisan_id"] != aid:
                return FakeCursor([])
            _apply_piece_update(row, normalized, args)
            return FakeCursor([row])

        if normalized.startswith("INSERT INTO proposals"):
            aid, pid, inq_id, kind, payload, p_hash, summary = args
            for existing in self.db.proposals.values():
                if existing["artisan_id"] == aid and existing["status"] == "pending":
                    raise psycopg.errors.UniqueViolation(
                        "duplicate key value violates unique constraint "
                        "idx_proposals_one_pending_per_artisan"
                    )
            prop_id = uuid4()
            row = {
                "id": prop_id,
                "artisan_id": aid,
                "piece_id": pid,
                "inquiry_id": inq_id,
                "kind": kind,
                "payload": copy.deepcopy(payload),
                "payload_hash": p_hash,
                "spoken_summary": summary,
                "status": "pending",
                "created_at": datetime.now(UTC),
                "decided_at": None,
            }
            self.db.proposals[prop_id] = row
            return FakeCursor([row])

        if "FROM proposals WHERE artisan_id = %s AND status = 'pending'" in normalized:
            (aid,) = args
            match = next(
                (
                    p
                    for p in self.db.proposals.values()
                    if p["artisan_id"] == aid and p["status"] == "pending"
                ),
                None,
            )
            return FakeCursor([match] if match is not None else [])

        if "FROM proposals WHERE id = %s AND artisan_id = %s" in normalized:
            prop_id, aid = args
            row = self.db.proposals.get(prop_id)
            if row is not None and row["artisan_id"] == aid:
                return FakeCursor([row])
            return FakeCursor([])

        if "FROM proposals AS p WHERE p.artisan_id = %s AND p.kind = 'counter_offer'" in normalized:
            aid, inquiry_id_str = args
            matches = [
                p
                for p in self.db.proposals.values()
                if p["artisan_id"] == aid
                and p["kind"] == "counter_offer"
                and p["status"] == "approved"
                and str((p.get("payload") or {}).get("inquiry_id") or "") == str(inquiry_id_str)
                and any(
                    app["proposal_id"] == p["id"]
                    and app["artisan_id"] == aid
                    and app["decision"] == "HAAN"
                    and app["payload_hash"] == p["payload_hash"]
                    for app in self.db.approvals
                )
            ]
            matches.sort(
                key=lambda r: (r.get("decided_at") or r["created_at"], r["created_at"]),
                reverse=True,
            )
            return FakeCursor(matches[:1])

        if "FROM proposals AS p WHERE p.artisan_id = %s AND p.kind = 'order_accept'" in normalized:
            aid, order_id_str = args
            matches = [
                p
                for p in self.db.proposals.values()
                if p["artisan_id"] == aid
                and p["kind"] == "order_accept"
                and p["status"] == "approved"
                and str((p.get("payload") or {}).get("order_id") or "") == str(order_id_str)
                and any(
                    app["proposal_id"] == p["id"]
                    and app["artisan_id"] == aid
                    and app["decision"] == "HAAN"
                    and app["payload_hash"] == p["payload_hash"]
                    for app in self.db.approvals
                )
            ]
            matches.sort(
                key=lambda r: (r.get("decided_at") or r["created_at"], r["created_at"]),
                reverse=True,
            )
            return FakeCursor(matches[:1])

        if normalized.startswith("INSERT INTO inquiries"):
            aid, pid, buyer, qty, offered_price_inr, requested_days, audit = args
            piece = self.db.pieces.get(pid)
            if piece is None or piece["artisan_id"] != aid:
                raise psycopg.errors.ForeignKeyViolation(
                    "inquiries_piece_id_artisan_fkey violation"
                )
            now = datetime.now(UTC)
            row = {
                "id": uuid4(),
                "piece_id": pid,
                "artisan_id": aid,
                "buyer": buyer,
                "qty": qty,
                "offered_price_inr": Decimal(str(offered_price_inr)),
                "requested_days": requested_days,
                "capacity_audit": copy.deepcopy(audit),
                "counter_offer": None,
                "status": "PENDING",
                "created_at": now,
                "updated_at": now,
            }
            self.db.inquiries[row["id"]] = row
            return FakeCursor([row])

        if "FROM inquiries WHERE id = %s AND artisan_id = %s" in normalized:
            inq_id, aid = args
            row = self.db.inquiries.get(inq_id)
            if row is not None and row["artisan_id"] == aid:
                return FakeCursor([row])
            return FakeCursor([])

        if "FROM inquiries WHERE artisan_id = %s" in normalized:
            aid = args[0]
            status_val = args[1] if len(args) > 1 else None
            rows = [
                inq
                for inq in self.db.inquiries.values()
                if inq["artisan_id"] == aid
                and (status_val is None or inq["status"] == status_val)
            ]
            rows.sort(key=lambda r: r["created_at"], reverse=True)
            return FakeCursor(rows)

        if normalized.startswith("UPDATE inquiries SET status = %s"):
            status_val, inq_id, aid = args
            row = self.db.inquiries.get(inq_id)
            if row is None or row["artisan_id"] != aid:
                return FakeCursor([])
            row["status"] = status_val
            row["updated_at"] = datetime.now(UTC)
            return FakeCursor([row])

        if normalized.startswith("UPDATE inquiries SET counter_offer = %s"):
            if "capacity_audit = %s" in normalized:
                offer, audit, inq_id, aid = args
            else:
                offer, inq_id, aid = args
                audit = None
            row = self.db.inquiries.get(inq_id)
            if row is None or row["artisan_id"] != aid:
                return FakeCursor([])
            row["counter_offer"] = copy.deepcopy(offer)
            if audit is not None:
                row["capacity_audit"] = copy.deepcopy(audit)
            row["updated_at"] = datetime.now(UTC)
            return FakeCursor([row])

        if normalized.startswith("INSERT INTO orders"):
            if len(args) == 7:
                aid, pid, buyer, amount_inr, channel, rzp_ord, rzp_pay = args
            else:
                aid, pid, buyer, amount_inr, channel = args
                rzp_ord, rzp_pay = None, None
            piece = self.db.pieces.get(pid)
            if piece is None or piece["artisan_id"] != aid:
                raise psycopg.errors.ForeignKeyViolation(
                    "orders_piece_id_artisan_fkey violation"
                )
            if rzp_ord is not None:
                for existing in self.db.orders.values():
                    if existing.get("razorpay_order_id") == rzp_ord:
                        raise psycopg.errors.UniqueViolation("idx_orders_razorpay_order_id")
                    if (
                        existing["piece_id"] == pid
                        and existing.get("razorpay_order_id") is not None
                    ):
                        raise psycopg.errors.UniqueViolation(
                            "idx_orders_one_paid_checkout_per_piece"
                        )
            if rzp_pay is not None:
                for existing in self.db.orders.values():
                    if existing.get("razorpay_payment_id") == rzp_pay:
                        raise psycopg.errors.UniqueViolation("idx_orders_razorpay_payment_id")
            now = datetime.now(UTC)
            row = {
                "id": uuid4(),
                "piece_id": pid,
                "artisan_id": aid,
                "buyer": buyer,
                "amount_inr": Decimal(str(amount_inr)),
                "channel": channel,
                "razorpay_order_id": rzp_ord,
                "razorpay_payment_id": rzp_pay,
                "status": "PENDING",
                "created_at": now,
                "updated_at": now,
            }
            self.db.orders[row["id"]] = row
            return FakeCursor([row])

        if (
            "FROM orders WHERE artisan_id = %s AND piece_id = %s AND razorpay_order_id IS NOT NULL"
            in normalized
        ):
            aid, pid = args
            match = next(
                (
                    o
                    for o in self.db.orders.values()
                    if o["artisan_id"] == aid
                    and o["piece_id"] == pid
                    and o.get("razorpay_order_id") is not None
                    and o.get("status") != "DECLINED"
                ),
                None,
            )
            return FakeCursor([{"id": match["id"]}] if match is not None else [])

        if normalized.startswith("INSERT INTO checkout_orders"):
            aid, pid, rzp_ord, buyer_name, buyer_contact, amount_inr, amount_paise, currency = args
            piece = self.db.pieces.get(pid)
            if piece is None or piece["artisan_id"] != aid:
                raise psycopg.errors.ForeignKeyViolation(
                    "checkout_orders_piece_id_artisan_fkey violation"
                )
            for existing in self.db.checkout_orders.values():
                if existing["razorpay_order_id"] == rzp_ord:
                    raise psycopg.errors.UniqueViolation("checkout_orders_razorpay_order_id_key")
            now = datetime.now(UTC)
            row = {
                "id": uuid4(),
                "artisan_id": aid,
                "piece_id": pid,
                "razorpay_order_id": rzp_ord,
                "razorpay_payment_id": None,
                "buyer_name": buyer_name,
                "buyer_contact": buyer_contact,
                "amount_inr": Decimal(str(amount_inr)),
                "amount_paise": int(amount_paise),
                "currency": currency,
                "status": "CREATED",
                "order_id": None,
                "paid_at": None,
                "created_at": now,
                "updated_at": now,
            }
            self.db.checkout_orders[row["id"]] = row
            return FakeCursor([row])

        if (
            "FROM checkout_orders WHERE artisan_id = %s AND piece_id = %s AND status = 'PAID'"
            in normalized
        ):
            aid, pid = args
            match = next(
                (
                    c
                    for c in self.db.checkout_orders.values()
                    if c["artisan_id"] == aid and c["piece_id"] == pid and c["status"] == "PAID"
                ),
                None,
            )
            return FakeCursor([{"id": match["id"]}] if match is not None else [])

        if "FROM checkout_orders WHERE razorpay_order_id = %s" in normalized:
            (rzp_ord,) = args
            match = next(
                (
                    c
                    for c in self.db.checkout_orders.values()
                    if c["razorpay_order_id"] == rzp_ord
                ),
                None,
            )
            return FakeCursor([match] if match is not None else [])

        if normalized.startswith("UPDATE checkout_orders SET status = 'PAID'"):
            rzp_pay, order_id, cid, aid = args
            row = self.db.checkout_orders.get(cid)
            if row is None or row["artisan_id"] != aid or row["status"] != "CREATED":
                return FakeCursor([])
            for existing in self.db.checkout_orders.values():
                if existing["id"] != cid and existing.get("razorpay_payment_id") == rzp_pay:
                    raise psycopg.errors.UniqueViolation(
                        "checkout_orders_razorpay_payment_id_key"
                    )
                if (
                    existing["id"] != cid
                    and existing["piece_id"] == row["piece_id"]
                    and existing["status"] == "PAID"
                ):
                    raise psycopg.errors.UniqueViolation(
                        "idx_checkout_orders_one_paid_per_piece"
                    )
            now = datetime.now(UTC)
            row["status"] = "PAID"
            row["razorpay_payment_id"] = rzp_pay
            row["order_id"] = order_id
            row["paid_at"] = now
            row["updated_at"] = now
            return FakeCursor([row])

        if normalized.startswith("UPDATE checkout_orders SET status = 'REFUNDED'"):
            order_id, aid = args
            match = next(
                (
                    c
                    for c in self.db.checkout_orders.values()
                    if c.get("order_id") == order_id
                    and c["artisan_id"] == aid
                    and c["status"] == "PAID"
                ),
                None,
            )
            if match is None:
                return FakeCursor([])
            match["status"] = "REFUNDED"
            match["updated_at"] = datetime.now(UTC)
            return FakeCursor([match])

        if "FROM orders WHERE id = %s AND artisan_id = %s" in normalized:
            ord_id, aid = args
            row = self.db.orders.get(ord_id)
            if row is not None and row["artisan_id"] == aid:
                if normalized.startswith("SELECT status FROM orders"):
                    return FakeCursor([{"status": row["status"]}])
                return FakeCursor([row])
            return FakeCursor([])

        if "FROM orders WHERE artisan_id = %s" in normalized:
            aid = args[0]
            status_val = args[1] if len(args) > 1 else None
            rows = [
                ord_row
                for ord_row in self.db.orders.values()
                if ord_row["artisan_id"] == aid
                and (status_val is None or ord_row["status"] == status_val)
            ]
            rows.sort(key=lambda r: r["created_at"], reverse=True)
            return FakeCursor(rows)

        if normalized.startswith("UPDATE orders SET status = %s"):
            to_status, ord_id, aid, expected_current = args
            row = self.db.orders.get(ord_id)
            if row is None or row["artisan_id"] != aid or row["status"] != expected_current:
                return FakeCursor([])
            ranks = {"PENDING": 0, "ACCEPTED": 1, "DISPATCHED": 2, "DELIVERED": 3}
            old_rank = ranks.get(row["status"], -1)
            new_rank = ranks.get(to_status, -1)
            if old_rank == 3 or old_rank < 0 or new_rank != old_rank + 1:
                raise psycopg.errors.RaiseException(
                    "orders: backward or skipped status change is not permitted "
                    f"({row['status']} -> {to_status})"
                )
            row["status"] = to_status
            row["updated_at"] = datetime.now(UTC)
            return FakeCursor([row])

        if normalized.startswith("UPDATE orders SET status = 'DECLINED'"):
            reason, refund_id, refunded_at, ord_id, aid = args
            row = self.db.orders.get(ord_id)
            if row is None or row["artisan_id"] != aid or row["status"] != "PENDING":
                return FakeCursor([])
            row["status"] = "DECLINED"
            row["decline_reason"] = reason
            row["razorpay_refund_id"] = refund_id
            row["refunded_at"] = refunded_at
            row["updated_at"] = datetime.now(UTC)
            return FakeCursor([row])

        if normalized.startswith("UPDATE proposals SET status = %s"):
            status_val, prop_id, aid, _ = args
            prop = self.db.proposals.get(prop_id)
            if prop is None or prop["artisan_id"] != aid or prop["status"] != "pending":
                return FakeCursor([])
            if status_val == "approved":
                has_haan = any(
                    app["proposal_id"] == prop_id
                    and app["artisan_id"] == aid
                    and app["decision"] == "HAAN"
                    and app["payload_hash"] == prop["payload_hash"]
                    for app in self.db.approvals
                )
                if not has_haan:
                    return FakeCursor([])
            prop["status"] = status_val
            prop["decided_at"] = datetime.now(UTC)
            return FakeCursor([prop])

        if normalized.startswith("INSERT INTO approvals"):
            aid, prop_id, p_hash, decision, utt, audio_key, channel = args
            row = {
                "id": uuid4(),
                "artisan_id": aid,
                "proposal_id": prop_id,
                "payload_hash": p_hash,
                "decision": decision,
                "utterance_native": utt,
                "audio_key": audio_key,
                "channel": channel,
                "created_at": datetime.now(UTC),
            }
            self.db.approvals.append(row)
            return FakeCursor([row])

        if "FROM approvals WHERE artisan_id = %s AND proposal_id = %s" in normalized:
            aid, prop_id = args
            rows = [
                app
                for app in self.db.approvals
                if app["artisan_id"] == aid and app["proposal_id"] == prop_id
            ]
            return FakeCursor(rows)

        if normalized.startswith("INSERT INTO sessions"):
            aid, active_piece_id, locale, channel = args
            now = datetime.now(UTC)
            row = {
                "id": uuid4(),
                "artisan_id": aid,
                "active_piece_id": active_piece_id,
                "locale": locale,
                "channel": channel,
                "created_at": now,
                "updated_at": now,
            }
            self.db.sessions[row["id"]] = row
            return FakeCursor([row])

        if "FROM sessions WHERE id = %s AND artisan_id = %s" in normalized:
            sid, aid = args
            row = self.db.sessions.get(sid)
            if row is not None and row["artisan_id"] == aid:
                return FakeCursor([row])
            return FakeCursor([])

        if "FROM sessions WHERE artisan_id = %s AND channel = %s" in normalized:
            aid, channel = args
            matches = [
                sess
                for sess in self.db.sessions.values()
                if sess["artisan_id"] == aid and sess["channel"] == channel
            ]
            matches.sort(key=lambda r: r["created_at"], reverse=True)
            return FakeCursor(matches[:1])

        if normalized.startswith("INSERT INTO whatsapp_inbound_messages"):
            message_id, aid = args
            if message_id in self.db.whatsapp_inbound_messages:
                return FakeCursor([])
            row = {
                "message_id": message_id,
                "artisan_id": aid,
                "created_at": datetime.now(UTC),
            }
            self.db.whatsapp_inbound_messages[message_id] = row
            return FakeCursor([{"message_id": message_id}])

        if normalized.startswith("DELETE FROM whatsapp_inbound_messages"):
            (message_id,) = args
            self.db.whatsapp_inbound_messages.pop(message_id, None)
            return FakeCursor([])

        if "FROM whatsapp_proposal_deliveries WHERE artisan_id = %s" in normalized:
            aid, prop_id, p_hash, sent_at = args
            row = self.db.whatsapp_proposal_deliveries.get((aid, prop_id, p_hash))
            if row is not None and row["delivered_at"] > sent_at:
                row = None
            return FakeCursor([{"?column?": 1}] if row is not None else [])

        if normalized.startswith("INSERT INTO whatsapp_proposal_deliveries"):
            aid, prop_id, p_hash, wa_msg_id = args
            key = (aid, prop_id, p_hash)
            existing = self.db.whatsapp_proposal_deliveries.get(key)
            if existing is not None:
                if wa_msg_id is not None:
                    existing["wa_message_id"] = wa_msg_id
                return FakeCursor([existing])
            row = {
                "id": uuid4(),
                "artisan_id": aid,
                "proposal_id": prop_id,
                "payload_hash": p_hash,
                "wa_message_id": wa_msg_id,
                "delivered_at": datetime.now(UTC),
            }
            self.db.whatsapp_proposal_deliveries[key] = row
            return FakeCursor([row])

        if normalized.startswith("INSERT INTO messages"):
            aid, sid, role, content_native, content_en, locale, agent_name = args
            row = {
                "id": uuid4(),
                "artisan_id": aid,
                "session_id": sid,
                "role": role,
                "content_native": content_native,
                "content_en": content_en,
                "locale": locale,
                "agent_name": agent_name,
                "created_at": datetime.now(UTC),
            }
            self.db.messages.append(row)
            return FakeCursor([row])

        if normalized.startswith("INSERT INTO agent_events"):
            aid, sid, pid, agent_name, latency_ms, tokens, in_txt, out_txt, meta = args
            row = {
                "id": uuid4(),
                "artisan_id": aid,
                "session_id": sid,
                "piece_id": pid,
                "agent_name": agent_name,
                "latency_ms": latency_ms,
                "tokens": tokens,
                "input_text": in_txt,
                "output_text": out_txt,
                "metadata": copy.deepcopy(meta),
                "created_at": datetime.now(UTC),
            }
            self.db.agent_events.append(row)
            return FakeCursor([row])

        if "FROM comparables WHERE" in normalized:
            if "GROUP BY craft" in normalized:
                hide_fx = bool(args[0])
                counts: dict[str, int] = {}
                for c in self.db.comparables:
                    if hide_fx and c.get("is_fixture"):
                        continue
                    counts[c["craft"]] = counts.get(c["craft"], 0) + 1
                rows = [{"craft": k, "count": v} for k, v in counts.items()]
                rows.sort(key=lambda r: (-r["count"], r["craft"]))
                return FakeCursor(rows)
            if "ORDER BY created_at DESC, id DESC LIMIT %s" in normalized:
                return self._query_admin_comparables(normalized, args)
            return self._query_comparables(normalized, args)

        if normalized.startswith("INSERT INTO comparables"):
            (
                craft,
                material,
                size,
                price_inr,
                source,
                source_url,
                observed_at,
                imported_by,
                is_fx,
            ) = args
            row = {
                "id": uuid4(),
                "craft": craft,
                "material": material,
                "size": size,
                "price_inr": price_inr,
                "source": source,
                "source_url": source_url,
                "observed_at": observed_at,
                "imported_by": imported_by,
                "is_fixture": is_fx,
                "created_at": datetime.now(UTC),
            }
            self.db.comparables.append(row)
            return FakeCursor([row])

        if "FROM pieces AS p JOIN artisans AS a ON a.id = p.artisan_id" in normalized:
            return self._query_public_pieces(normalized, args)

        if "FROM provenance WHERE piece_id = %s AND artisan_id = %s" in normalized:
            pid, aid = args
            matches = [
                p
                for p in self.db.provenance
                if p["piece_id"] == pid and p["artisan_id"] == aid
            ]
            matches.sort(key=lambda r: r["created_at"], reverse=True)
            return FakeCursor(matches[:1])

        if "executions_without_matching_haan" in normalized:
            return FakeCursor([self._compute_admin_overview(bool(args[0]))])

        if "FROM approvals AS a JOIN proposals AS p" in normalized:
            return self._query_admin_approvals(normalized, args)

        if "FROM artisans AS art LEFT JOIN pieces AS pc" in normalized:
            return self._query_admin_artisans(normalized, args)

        if "FROM agent_events AS ev" in normalized:
            return self._query_admin_trace(normalized, args)

        if "FROM artisans AS art WHERE art.id = %s" in normalized:
            return self._query_admin_artisan_detail(args[0])

        if (
            "SELECT id, title, stage, price_inr, updated_at FROM pieces WHERE artisan_id = %s"
            in normalized
        ):
            aid, lim = args[0], int(args[1])
            rows = [dict(p) for p in self.db.pieces.values() if p["artisan_id"] == aid]
            rows.sort(key=lambda r: (r["updated_at"], str(r["id"])), reverse=True)
            return FakeCursor(rows[:lim])

        if (
            "SELECT id, agent_name, latency_ms, input_text, output_text, created_at "
            "FROM agent_events" in normalized
        ):
            aid, lim = args[0], int(args[1])
            rows = [dict(e) for e in self.db.agent_events if e["artisan_id"] == aid]
            rows.sort(key=lambda r: (r["created_at"], str(r["id"])), reverse=True)
            return FakeCursor(rows[:lim])

        if "FROM pieces AS pc JOIN artisans AS art ON art.id = pc.artisan_id" in normalized:
            if "pc.claims <> '[]'::jsonb" in normalized:
                return self._query_admin_pieces_with_claims(normalized)
            if "WHERE pc.id = %s" in normalized:
                return self._query_admin_piece_detail(args[0])
            return self._query_admin_pieces(normalized, args)

        if "FROM proposals AS pr WHERE pr.piece_id = %s" in normalized:
            return self._query_admin_piece_proposals(args[0])

        if "FROM provenance WHERE piece_id = %s ORDER BY created_at DESC" in normalized:
            pid = args[0]
            matches = [dict(p) for p in self.db.provenance if p["piece_id"] == pid]
            matches.sort(key=lambda r: (r["created_at"], str(r["id"])), reverse=True)
            return FakeCursor(matches[:1])

        if "FROM provenance AS pv JOIN pieces AS pc" in normalized:
            return self._query_admin_provenance(normalized, args)

        if "FROM qr_scans AS qs" in normalized:
            return self._query_admin_qr_scans_4d(bool(args[0]))

        if "FROM orders AS ord JOIN pieces AS pc" in normalized:
            return self._query_admin_orders(normalized, args)

        if "FROM inquiries AS inq JOIN pieces AS pc" in normalized:
            return self._query_admin_inquiries(normalized, args)

        if "FROM state_wages ORDER BY state ASC" in normalized:
            rows = [dict(w) for w in self.db.state_wages.values()]
            rows.sort(key=lambda r: r["state"])
            return FakeCursor(rows)

        if normalized.startswith("INSERT INTO state_wages"):
            state, rate, source, observed_at = args
            row = {
                "state": state,
                "skilled_min_wage_inr_hr": rate,
                "source": source,
                "observed_at": observed_at,
            }
            self.db.state_wages[state] = row
            return FakeCursor([row])

        raise AssertionError(f"Unhandled SQL in FakeConn: {normalized}")

    def _query_comparables(self, sql: str, args: tuple[Any, ...]) -> FakeCursor:
        rows = list(self.db.comparables)
        idx = 0
        if "is_fixture = FALSE" in sql:
            rows = [r for r in rows if not r["is_fixture"]]
        if "LOWER(craft) = LOWER(%s)" in sql:
            craft = str(args[idx]).lower()
            idx += 1
            rows = [r for r in rows if str(r["craft"]).lower() == craft]
        if "LOWER(material) = LOWER(%s)" in sql:
            material = str(args[idx]).lower()
            idx += 1
            rows = [r for r in rows if str(r["material"]).lower() == material]
        if "LOWER(size) = LOWER(%s)" in sql:
            size = str(args[idx]).lower()
            idx += 1
            rows = [r for r in rows if str(r.get("size") or "").lower() == size]
        rows.sort(
            key=lambda r: (r.get("observed_at") or date.min, r["created_at"]),
            reverse=True,
        )
        return FakeCursor(rows)

    def _query_public_pieces(self, sql: str, args: tuple[Any, ...]) -> FakeCursor:
        idx = 0
        rows: list[dict[str, Any]] = []
        if "WHERE p.id = %s" in sql:
            target_id = args[0]
            piece = self.db.pieces.get(target_id)
            candidates = [piece] if piece is not None else []
        else:
            candidates = list(self.db.pieces.values())

        hide_fx = "p.is_fixture = FALSE" in sql
        craft_filter = None
        cluster_filter = None
        q_filter = None
        cursor_pair = None

        if "WHERE p.id = %s" in sql:
            idx = 1
        if "LOWER(a.craft) = LOWER(%s)" in sql:
            craft_filter = str(args[idx]).lower()
            idx += 1
        if "LOWER(a.cluster) = LOWER(%s)" in sql:
            cluster_filter = str(args[idx]).lower()
            idx += 1
        if "ILIKE %s" in sql:
            raw_pattern = str(args[idx])
            q_filter = raw_pattern.strip("%").replace("\\%", "%").replace("\\_", "_").lower()
            idx += 7
        if "(p.created_at, p.id) < (%s, %s)" in sql:
            cursor_pair = (args[idx], args[idx + 1])
            idx += 2
        limit = int(args[idx]) if "LIMIT %s" in sql else 100

        stages = {"PUBLISHED", "SOLD"} if "IN ('PUBLISHED', 'SOLD')" in sql else {"PUBLISHED"}
        for piece in candidates:
            if piece["stage"] not in stages:
                continue
            art = self.db.artisans.get(piece["artisan_id"])
            if art is None:
                continue
            if hide_fx and (piece.get("is_fixture") or art.get("is_fixture")):
                continue
            if craft_filter and str(art.get("craft") or "").lower() != craft_filter:
                continue
            if cluster_filter and str(art.get("cluster") or "").lower() != cluster_filter:
                continue
            if q_filter:
                haystack = " ".join(
                    str(v or "")
                    for v in (
                        piece.get("title"),
                        piece.get("story_en"),
                        piece.get("story_native"),
                        art.get("craft"),
                        art.get("cluster"),
                        art.get("name_en"),
                        art.get("name_native"),
                    )
                ).lower()
                if q_filter not in haystack:
                    continue
            if cursor_pair is not None:
                if (piece["created_at"], str(piece["id"])) >= (
                    cursor_pair[0],
                    str(cursor_pair[1]),
                ):
                    continue
            joined = dict(piece)
            joined["maker_name_native"] = art.get("name_native")
            joined["maker_name_en"] = art.get("name_en")
            joined["maker_locale"] = art.get("locale")
            joined["maker_village"] = art.get("village")
            joined["maker_cluster"] = art.get("cluster")
            joined["maker_cluster_native"] = art.get("cluster_native")
            joined["maker_craft"] = art.get("craft")
            rows.append(joined)

        rows.sort(key=lambda r: (r["created_at"], str(r["id"])), reverse=True)
        return FakeCursor(rows[:limit])

    def _compute_admin_overview(self, hide_fixtures: bool) -> dict[str, Any]:
        proposals = [
            pr
            for pr in self.db.proposals.values()
            if not hide_fixtures
            or (
                not self.db.artisans[pr["artisan_id"]].get("is_fixture")
                and not (
                    pr.get("piece_id")
                    and self.db.pieces[pr["piece_id"]].get("is_fixture")
                )
            )
        ]
        approved_before = 0
        for pr in proposals:
            if pr["status"] != "approved":
                continue
            decided_at = pr.get("decided_at") or datetime.now(UTC)
            if any(
                ap["proposal_id"] == pr["id"]
                and ap["artisan_id"] == pr["artisan_id"]
                and ap["decision"] == "HAAN"
                and ap["payload_hash"] == pr["payload_hash"]
                and ap["created_at"] <= decided_at
                for ap in self.db.approvals
            ):
                approved_before += 1

        kind_for_stage = {"APPROVED": "price", "PUBLISHED": "publish", "SOLD": "order_accept"}
        unmatched = 0
        for pc in self.db.pieces.values():
            if pc["stage"] not in kind_for_stage:
                continue
            art = self.db.artisans[pc["artisan_id"]]
            if hide_fixtures and (pc.get("is_fixture") or art.get("is_fixture")):
                continue
            needed_kind = kind_for_stage[pc["stage"]]
            has_match = any(
                pr.get("piece_id") == pc["id"]
                and pr["artisan_id"] == pc["artisan_id"]
                and pr["status"] == "approved"
                and pr["kind"] == needed_kind
                and any(
                    ap["proposal_id"] == pr["id"]
                    and ap["artisan_id"] == pr["artisan_id"]
                    and ap["decision"] == "HAAN"
                    and ap["payload_hash"] == pr["payload_hash"]
                    for ap in self.db.approvals
                )
                for pr in self.db.proposals.values()
            )
            if not has_match:
                unmatched += 1

        events = [
            ev
            for ev in self.db.agent_events
            if not hide_fixtures or not self.db.artisans[ev["artisan_id"]].get("is_fixture")
        ]
        below_floor = sum(
            1 for ev in events if (ev.get("metadata") or {}).get("blocked") == "below_floor"
        )
        latencies = sorted(
            float(ev["latency_ms"]) for ev in events if ev.get("latency_ms") is not None
        )
        if not latencies:
            median_ms: float | None = None
        elif len(latencies) % 2 == 1:
            median_ms = latencies[len(latencies) // 2]
        else:
            mid = len(latencies) // 2
            median_ms = (latencies[mid - 1] + latencies[mid]) / 2.0

        return {
            "proposals_total": len(proposals),
            "proposals_approved_before_execution": approved_before,
            "executions_without_matching_haan": unmatched,
            "below_floor_blocked": below_floor,
            "median_reply_ms": median_ms,
        }

    def _query_admin_approvals(self, sql: str, args: tuple[Any, ...]) -> FakeCursor:
        hide_fx = "art.is_fixture = FALSE" in sql
        cursor_pair = (args[0], args[1]) if "(a.created_at, a.id) < (%s, %s)" in sql else None
        limit = int(args[-1])
        rows: list[dict[str, Any]] = []
        for ap in self.db.approvals:
            pr = self.db.proposals.get(ap["proposal_id"])
            art = self.db.artisans.get(ap["artisan_id"])
            if pr is None or art is None:
                continue
            pc = self.db.pieces.get(pr["piece_id"]) if pr.get("piece_id") else None
            if hide_fx and (art.get("is_fixture") or (pc and pc.get("is_fixture"))):
                continue
            if cursor_pair is not None and (ap["created_at"], str(ap["id"])) >= (
                cursor_pair[0],
                str(cursor_pair[1]),
            ):
                continue
            rows.append(
                {
                    **ap,
                    "piece_id": pr.get("piece_id"),
                    "kind": pr["kind"],
                    "payload": pr["payload"],
                    "proposal_status": pr["status"],
                    "spoken_summary": pr["spoken_summary"],
                    "artisan_name_en": art.get("name_en"),
                    "artisan_name_native": art.get("name_native"),
                    "artisan_phone": art["phone"],
                    "piece_title": pc.get("title") if pc else None,
                }
            )
        rows.sort(key=lambda r: (r["created_at"], str(r["id"])), reverse=True)
        return FakeCursor(rows[:limit])

    def _query_admin_artisans(self, sql: str, args: tuple[Any, ...]) -> FakeCursor:
        hide_fx = "art.is_fixture = FALSE" in sql
        cursor_pair = (args[0], args[1]) if "(art.created_at, art.id) < (%s, %s)" in sql else None
        limit = int(args[-1])
        rows: list[dict[str, Any]] = []
        for art in self.db.artisans.values():
            if hide_fx and art.get("is_fixture"):
                continue
            if cursor_pair is not None and (art["created_at"], str(art["id"])) >= (
                cursor_pair[0],
                str(cursor_pair[1]),
            ):
                continue
            art_pieces = [p for p in self.db.pieces.values() if p["artisan_id"] == art["id"]]
            rows.append(
                {
                    **art,
                    "pieces_count": len(art_pieces),
                    "published_count": sum(1 for p in art_pieces if p["stage"] == "PUBLISHED"),
                }
            )
        rows.sort(key=lambda r: (r["created_at"], str(r["id"])), reverse=True)
        return FakeCursor(rows[:limit])

    def _query_admin_trace(self, sql: str, args: tuple[Any, ...]) -> FakeCursor:
        idx = 0
        turn_id = None
        cursor_pair = None
        if "ev.metadata->>'turn_id' = %s" in sql:
            turn_id = args[idx]
            idx += 1
        if "(ev.created_at, ev.id) < (%s, %s)" in sql:
            cursor_pair = (args[idx], args[idx + 1])
            idx += 2
        limit = int(args[idx])
        rows: list[dict[str, Any]] = []
        for ev in self.db.agent_events:
            if turn_id is not None and (ev.get("metadata") or {}).get("turn_id") != turn_id:
                continue
            if cursor_pair is not None and (ev["created_at"], str(ev["id"])) >= (
                cursor_pair[0],
                str(cursor_pair[1]),
            ):
                continue
            rows.append(ev)
        rows.sort(key=lambda r: (r["created_at"], str(r["id"])), reverse=True)
        return FakeCursor(rows[:limit])

    def _query_admin_artisan_detail(self, target_id: UUID) -> FakeCursor:
        art = self.db.artisans.get(target_id)
        if art is None:
            return FakeCursor([])
        art_pieces = [p for p in self.db.pieces.values() if p["artisan_id"] == target_id]
        art_props = [p for p in self.db.proposals.values() if p["artisan_id"] == target_id]
        art_orders = [o for o in self.db.orders.values() if o["artisan_id"] == target_id]
        art_scans = [s for s in self.db.qr_scans if s["artisan_id"] == target_id]
        row = {
            **art,
            "pieces_count": len(art_pieces),
            "published_count": sum(1 for p in art_pieces if p["stage"] == "PUBLISHED"),
            "proposals_total": len(art_props),
            "proposals_answered": sum(
                1 for p in art_props if p["status"] in ("approved", "rejected")
            ),
            "orders_count": len(art_orders),
            "card_scans_count": len(art_scans),
        }
        return FakeCursor([row])

    def _query_admin_pieces(self, sql: str, args: tuple[Any, ...]) -> FakeCursor:
        hide_fx = "pc.is_fixture = FALSE" in sql
        idx = 0
        stage_filter = None
        q_filter = None
        cursor_pair = None
        if "pc.stage = %s" in sql:
            stage_filter = str(args[idx])
            idx += 1
        if "ILIKE %s" in sql:
            raw_pattern = str(args[idx])
            q_filter = raw_pattern.strip("%").replace("\\%", "%").replace("\\_", "_").lower()
            idx += 4
        if "(pc.updated_at, pc.id) < (%s, %s)" in sql:
            cursor_pair = (args[idx], args[idx + 1])
            idx += 2
        limit = int(args[idx])

        rows: list[dict[str, Any]] = []
        for pc in self.db.pieces.values():
            art = self.db.artisans.get(pc["artisan_id"])
            if art is None:
                continue
            if hide_fx and (pc.get("is_fixture") or art.get("is_fixture")):
                continue
            if stage_filter and pc["stage"] != stage_filter:
                continue
            if q_filter:
                hay = " ".join(
                    str(v or "")
                    for v in (
                        pc.get("title"),
                        art.get("name_en"),
                        art.get("name_native"),
                        art.get("craft"),
                    )
                ).lower()
                if q_filter not in hay:
                    continue
            if cursor_pair is not None and (pc["updated_at"], str(pc["id"])) >= (
                cursor_pair[0],
                str(cursor_pair[1]),
            ):
                continue
            rows.append(
                {
                    **pc,
                    "artisan_name_en": art.get("name_en"),
                    "artisan_name_native": art.get("name_native"),
                }
            )
        rows.sort(key=lambda r: (r["updated_at"], str(r["id"])), reverse=True)
        return FakeCursor(rows[:limit])

    def _query_admin_piece_detail(self, piece_id: UUID) -> FakeCursor:
        pc = self.db.pieces.get(piece_id)
        if pc is None:
            return FakeCursor([])
        art = self.db.artisans.get(pc["artisan_id"])
        if art is None:
            return FakeCursor([])
        return FakeCursor(
            [
                {
                    **pc,
                    "artisan_name_en": art.get("name_en"),
                    "artisan_name_native": art.get("name_native"),
                    "artisan_wage_rate_inr_hr": art.get("wage_rate_inr_hr"),
                }
            ]
        )

    def _query_admin_piece_proposals(self, piece_id: UUID) -> FakeCursor:
        rows: list[dict[str, Any]] = []
        for pr in self.db.proposals.values():
            if pr.get("piece_id") != piece_id:
                continue
            aps = [
                a
                for a in self.db.approvals
                if a["proposal_id"] == pr["id"] and a["artisan_id"] == pr["artisan_id"]
            ]
            aps.sort(key=lambda a: a["created_at"], reverse=True)
            rows.append(
                {
                    **pr,
                    "latest_decision": aps[0]["decision"] if aps else None,
                }
            )
        rows.sort(key=lambda r: (r["created_at"], str(r["id"])), reverse=True)
        return FakeCursor(rows)

    def _query_admin_pieces_with_claims(self, sql: str) -> FakeCursor:
        hide_fx = "pc.is_fixture = FALSE" in sql
        rows: list[dict[str, Any]] = []
        for pc in self.db.pieces.values():
            if not pc.get("claims"):
                continue
            art = self.db.artisans.get(pc["artisan_id"])
            if art is None:
                continue
            if hide_fx and (pc.get("is_fixture") or art.get("is_fixture")):
                continue
            rows.append(
                {
                    **pc,
                    "artisan_name_en": art.get("name_en"),
                    "artisan_name_native": art.get("name_native"),
                }
            )
        rows.sort(key=lambda r: (r["updated_at"], str(r["id"])), reverse=True)
        return FakeCursor(rows)

    def _query_admin_provenance(self, sql: str, args: tuple[Any, ...]) -> FakeCursor:
        hide_fx = "pc.is_fixture = FALSE" in sql
        cursor_pair = (args[0], args[1]) if "(pv.created_at, pv.id) < (%s, %s)" in sql else None
        limit = int(args[-1])
        rows: list[dict[str, Any]] = []
        for pv in self.db.provenance:
            pc = self.db.pieces.get(pv["piece_id"])
            art = self.db.artisans.get(pv["artisan_id"])
            if pc is None or art is None:
                continue
            if hide_fx and (pc.get("is_fixture") or art.get("is_fixture")):
                continue
            if cursor_pair is not None and (pv["created_at"], str(pv["id"])) >= (
                cursor_pair[0],
                str(cursor_pair[1]),
            ):
                continue
            scans = sum(1 for s in self.db.qr_scans if s["piece_id"] == pv["piece_id"])
            rows.append(
                {
                    **pv,
                    "piece_title": pc.get("title"),
                    "artisan_name_en": art.get("name_en"),
                    "artisan_name_native": art.get("name_native"),
                    "scans": scans,
                }
            )
        rows.sort(key=lambda r: (r["created_at"], str(r["id"])), reverse=True)
        return FakeCursor(rows[:limit])

    def _query_admin_qr_scans_4d(self, hide_fx: bool) -> FakeCursor:
        cutoff = datetime.now(UTC) - timedelta(days=4)
        counts: dict[date, int] = {}
        for s in self.db.qr_scans:
            if s["scanned_at"] < cutoff:
                continue
            pc = self.db.pieces.get(s["piece_id"])
            art = self.db.artisans.get(s["artisan_id"])
            if pc is None or art is None:
                continue
            if hide_fx and (pc.get("is_fixture") or art.get("is_fixture")):
                continue
            d = s["scanned_at"].astimezone(UTC).date()
            counts[d] = counts.get(d, 0) + 1
        rows = [{"day": d, "count": c} for d, c in sorted(counts.items())]
        return FakeCursor(rows)

    def _query_admin_orders(self, sql: str, args: tuple[Any, ...]) -> FakeCursor:
        hide_fx = "pc.is_fixture = FALSE" in sql
        idx = 0
        status_filter = None
        q_filter = None
        cursor_pair = None
        if "ord.status = %s" in sql:
            status_filter = str(args[idx])
            idx += 1
        if "ILIKE %s" in sql:
            raw_pattern = str(args[idx])
            q_filter = raw_pattern.strip("%").replace("\\%", "%").replace("\\_", "_").lower()
            idx += 3
        if "(ord.created_at, ord.id) < (%s, %s)" in sql:
            cursor_pair = (args[idx], args[idx + 1])
            idx += 2
        limit = int(args[idx])

        rows: list[dict[str, Any]] = []
        for ord_row in self.db.orders.values():
            pc = self.db.pieces.get(ord_row["piece_id"])
            art = self.db.artisans.get(ord_row["artisan_id"])
            if pc is None or art is None:
                continue
            if hide_fx and (pc.get("is_fixture") or art.get("is_fixture")):
                continue
            if status_filter and ord_row["status"] != status_filter:
                continue
            if q_filter:
                hay = " ".join(
                    str(v or "")
                    for v in (pc.get("title"), art.get("name_en"), ord_row.get("buyer"))
                ).lower()
                if q_filter not in hay:
                    continue
            if cursor_pair is not None and (ord_row["created_at"], str(ord_row["id"])) >= (
                cursor_pair[0],
                str(cursor_pair[1]),
            ):
                continue
            rows.append(
                {
                    **ord_row,
                    "piece_title": pc.get("title"),
                    "artisan_name_en": art.get("name_en"),
                    "artisan_name_native": art.get("name_native"),
                }
            )
        rows.sort(key=lambda r: (r["created_at"], str(r["id"])), reverse=True)
        return FakeCursor(rows[:limit])

    def _query_admin_inquiries(self, sql: str, args: tuple[Any, ...]) -> FakeCursor:
        hide_fx = "pc.is_fixture = FALSE" in sql
        idx = 0
        status_filter = None
        cursor_pair = None
        if "inq.status = %s" in sql:
            status_filter = str(args[idx])
            idx += 1
        if "(inq.created_at, inq.id) < (%s, %s)" in sql:
            cursor_pair = (args[idx], args[idx + 1])
            idx += 2
        limit = int(args[idx])

        rows: list[dict[str, Any]] = []
        for inq in self.db.inquiries.values():
            pc = self.db.pieces.get(inq["piece_id"])
            art = self.db.artisans.get(inq["artisan_id"])
            if pc is None or art is None:
                continue
            if hide_fx and (pc.get("is_fixture") or art.get("is_fixture")):
                continue
            if status_filter and inq["status"] != status_filter:
                continue
            if cursor_pair is not None and (inq["created_at"], str(inq["id"])) >= (
                cursor_pair[0],
                str(cursor_pair[1]),
            ):
                continue
            rows.append(
                {
                    **inq,
                    "piece_title": pc.get("title"),
                    "cost_floor_inr": pc.get("cost_floor_inr"),
                    "looms": art.get("looms"),
                    "days_per_piece_default": art.get("days_per_piece_default"),
                }
            )
        rows.sort(key=lambda r: (r["created_at"], str(r["id"])), reverse=True)
        return FakeCursor(rows[:limit])

    def _query_admin_comparables(self, sql: str, args: tuple[Any, ...]) -> FakeCursor:
        hide_fx = "is_fixture = FALSE" in sql
        idx = 0
        craft_filter = None
        q_filter = None
        cursor_pair = None
        if "LOWER(craft) = LOWER(%s)" in sql:
            craft_filter = str(args[idx]).lower()
            idx += 1
        if "ILIKE %s" in sql:
            raw_pattern = str(args[idx])
            q_filter = raw_pattern.strip("%").replace("\\%", "%").replace("\\_", "_").lower()
            idx += 4
        if "(created_at, id) < (%s, %s)" in sql:
            cursor_pair = (args[idx], args[idx + 1])
            idx += 2
        limit = int(args[idx])

        rows: list[dict[str, Any]] = []
        for c in self.db.comparables:
            if hide_fx and c.get("is_fixture"):
                continue
            if craft_filter and str(c["craft"]).lower() != craft_filter:
                continue
            if q_filter:
                hay = " ".join(
                    str(v or "")
                    for v in (c.get("craft"), c.get("material"), c.get("size"), c.get("source"))
                ).lower()
                if q_filter not in hay:
                    continue
            if cursor_pair is not None and (c["created_at"], str(c["id"])) >= (
                cursor_pair[0],
                str(cursor_pair[1]),
            ):
                continue
            rows.append(dict(c))
        rows.sort(key=lambda r: (r["created_at"], str(r["id"])), reverse=True)
        return FakeCursor(rows[:limit])


def seed_artisan_with_session(
    db: InMemoryDB,
    *,
    phone: str = "+919876543210",
    name_en: str | None = "Meera Devi",
    locale: str = "hi-IN",
    craft: str | None = "Ikat",
    cluster: str | None = "Sambalpur",
    is_fixture: bool = False,
) -> tuple[dict[str, Any], str]:
    """Helper for tests to insert an artisan and active bearer token into InMemoryDB."""
    now = datetime.now(UTC)
    artisan = {
        "id": uuid4(),
        "phone": phone,
        "name_native": name_en,
        "name_en": name_en,
        "locale": locale,
        "village": "Bargarh",
        "cluster": cluster,
        "cluster_native": cluster,
        "craft": craft,
        "looms": 1,
        "days_per_piece_default": 4,
        "wage_rate_inr_hr": Decimal("90.00"),
        "is_fixture": is_fixture,
        "created_at": now,
        "updated_at": now,
    }
    db.artisans[artisan["id"]] = artisan
    token = secrets.token_urlsafe(24)
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    sess = {
        "id": uuid4(),
        "artisan_id": artisan["id"],
        "token_hash": token_hash,
        "expires_at": now + timedelta(days=7),
        "created_at": now,
        "revoked_at": None,
    }
    db.auth_sessions[sess["id"]] = sess
    return artisan, token


def utc_iso_now() -> str:
    """Return current UTC ISO timestamp string."""
    return to_utc_iso(datetime.now(UTC))
