from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from app.domain.canonical import to_utc_iso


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


@dataclass(frozen=True, slots=True)
class FakePresignedPut:
    """Presigned PUT descriptor matching Storage Protocol."""

    url: str
    expires_in: int


@dataclass(frozen=True, slots=True)
class FakeObjectInfo:
    """Object metadata returned by FakeStorage.head."""

    size: int
    content_type: str
    etag: str


class FakeStorage:
    """In-memory S3-compatible storage fake for tests."""

    def __init__(self, *, fail_head: bool = False) -> None:
        self.fail_head = fail_head
        self.objects: dict[str, tuple[bytes, str]] = {}

    @staticmethod
    def _ensure_scoped_key(key: str) -> None:
        if not key.startswith("artisans/") or ".." in key:
            raise ValueError(f"Unscoped storage key refused: {key!r}")

    def presign_put(
        self,
        key: str,
        *,
        content_type: str,
        max_bytes: int,
        expires: int = 300,
    ) -> FakePresignedPut:
        self._ensure_scoped_key(key)
        _ = (content_type, max_bytes)
        return FakePresignedPut(
            url=f"https://fake-s3.local/put/{key}?expires={expires}",
            expires_in=expires,
        )

    def presign_get(self, key: str, *, expires: int = 300) -> str:
        self._ensure_scoped_key(key)
        return f"https://fake-s3.local/get/{key}?expires={expires}"

    async def head(self, key: str) -> FakeObjectInfo | None:
        if self.fail_head:
            raise ConnectionError("FakeStorage head failed")
        self._ensure_scoped_key(key)
        item = self.objects.get(key)
        if item is None:
            return None
        data, content_type = item
        etag = hashlib.md5(data).hexdigest()
        return FakeObjectInfo(size=len(data), content_type=content_type, etag=etag)

    async def put_bytes(self, key: str, data: bytes, *, content_type: str) -> None:
        self._ensure_scoped_key(key)
        self.objects[key] = (data, content_type)

    async def get_bytes(self, key: str) -> bytes:
        self._ensure_scoped_key(key)
        item = self.objects.get(key)
        if item is None:
            raise FileNotFoundError(key)
        return item[0]


class FakeOTP:
    """DemoModeOTP-compatible fake that records sent codes in memory."""

    def __init__(self, *, mock: bool = True, should_fail: bool = False) -> None:
        self.mock = mock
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
        self.comparables: list[dict[str, Any]] = []
        self.provenance: list[dict[str, Any]] = []
        self.proposals: dict[UUID, dict[str, Any]] = {}
        self.approvals: list[dict[str, Any]] = []
        self.agent_events: list[dict[str, Any]] = []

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

    def execute(self, sql: str, params: tuple[Any, ...] | None = None) -> FakeCursor:
        self.calls.append((sql, params))
        normalized = " ".join(sql.split())
        args = tuple(_unwrap_param(p) for p in (params or ()))

        if normalized == "SELECT 1":
            if self.fail_select_1:
                raise ConnectionError("FakeConn DB down")
            return FakeCursor([{"?column?": 1}])

        if normalized.startswith("INSERT INTO otp_challenges"):
            phone, code_hash, expires_at = args
            row = {
                "id": uuid4(),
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

        if normalized.startswith("UPDATE pieces SET "):
            pid, aid = args[-2], args[-1]
            row = self.db.pieces.get(pid)
            if row is None or row["artisan_id"] != aid:
                return FakeCursor([])
            _apply_piece_update(row, normalized, args)
            return FakeCursor([row])

        if "FROM comparables WHERE" in normalized:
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

        for piece in candidates:
            if piece["stage"] != "PUBLISHED":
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
