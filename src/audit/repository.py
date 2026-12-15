"""Kho lưu trữ Audit Log (PostgreSQL + In-Memory Fallback) kèm chuỗi băm SHA-256."""

from __future__ import annotations

import hashlib
import json
import logging
import threading
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from psycopg2.extras import Json, RealDictCursor

from src.audit.models import AUDIT_ACTION_LABELS
from src.db.connection import DatabaseManager

logger = logging.getLogger("AuditLogRepository")

GENESIS_HASH = "0" * 64


def _format_utc_iso(dt: datetime) -> str:
    """Chuẩn hóa mốc thời gian sang chuỗi ISO UTC ổn định để tính hash."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    return dt.strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _parse_iso_dt(value: Any) -> Optional[datetime]:
    """Chuyển chuỗi ISO hoặc datetime thành datetime UTC."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)
    text = str(value).strip()
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    except ValueError:
        return None


def compute_audit_entry_hash(
    timestamp_iso: str,
    actor_id: Optional[str],
    actor_username: str,
    actor_role: str,
    action: str,
    resource_type: str,
    resource_id: Optional[str],
    status: str,
    old_value: Optional[Dict[str, Any]],
    new_value: Optional[Dict[str, Any]],
    details: str,
    prev_hash: str,
) -> str:
    """Tính mã băm SHA-256 liên kết bản ghi kiểm toán hiện tại với bản ghi liền trước."""
    canonical_obj = {
        "timestamp": timestamp_iso,
        "actor_id": actor_id or "",
        "actor_username": actor_username,
        "actor_role": actor_role,
        "action": action,
        "resource_type": resource_type,
        "resource_id": resource_id or "",
        "status": status,
        "old_value": old_value,
        "new_value": new_value,
        "details": details or "",
        "prev_hash": prev_hash,
    }
    serialized = json.dumps(canonical_obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


class AuditLogRepository:
    """Quản lý truy xuất append-only cho bảng `audit_logs` (PostgreSQL + RAM fallback)."""

    def __init__(self, db_manager: DatabaseManager, max_memory_items: int = 5000) -> None:
        """Khởi tạo schema `audit_logs` và các chỉ mục B-Tree.

        Args:
            db_manager: Thực thể `DatabaseManager` dùng chung.
            max_memory_items: Số lượng bản ghi tối đa giữ trên RAM ở chế độ fallback.
        """
        self.db_manager = db_manager
        self.max_memory_items = max_memory_items
        self._lock = threading.Lock()
        self._mem_logs: List[Dict[str, Any]] = []
        self._mem_seq: int = 0
        self._init_schema()

    def _init_schema(self) -> None:
        """Tạo bảng `audit_logs` và 4 chỉ mục tối ưu tra cứu nếu kết nối được Postgres."""
        if not self.db_manager.use_db:
            return
        try:
            with self.db_manager.connection_scope() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        CREATE TABLE IF NOT EXISTS audit_logs (
                            id BIGSERIAL PRIMARY KEY,
                            timestamp TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
                            actor_id VARCHAR(50),
                            actor_username VARCHAR(80) NOT NULL,
                            actor_role VARCHAR(30) NOT NULL,
                            action VARCHAR(64) NOT NULL,
                            resource_type VARCHAR(50) NOT NULL,
                            resource_id VARCHAR(120),
                            status VARCHAR(20) NOT NULL DEFAULT 'SUCCESS',
                            ip_address VARCHAR(64) DEFAULT '',
                            user_agent VARCHAR(255) DEFAULT '',
                            old_value JSONB,
                            new_value JSONB,
                            details TEXT DEFAULT '',
                            prev_hash VARCHAR(64) NOT NULL DEFAULT '',
                            entry_hash VARCHAR(64) NOT NULL DEFAULT ''
                        );
                        """
                    )
                    cur.execute(
                        "CREATE INDEX IF NOT EXISTS idx_audit_timestamp ON audit_logs (timestamp DESC);"
                    )
                    cur.execute(
                        "CREATE INDEX IF NOT EXISTS idx_audit_actor_ts ON audit_logs (actor_username, timestamp DESC);"
                    )
                    cur.execute(
                        "CREATE INDEX IF NOT EXISTS idx_audit_action_ts ON audit_logs (action, timestamp DESC);"
                    )
                    cur.execute(
                        "CREATE INDEX IF NOT EXISTS idx_audit_resource ON audit_logs (resource_type, resource_id);"
                    )
                    conn.commit()
            logger.info("Đã khởi tạo thành công bảng audit_logs và 4 chỉ mục B-Tree.")
        except Exception as exc:
            logger.error("Lỗi khởi tạo bảng audit_logs trong PostgreSQL: %s", exc)

    def _format_row(self, row: Dict[str, Any]) -> Dict[str, Any]:
        """Chuẩn hóa bản ghi kiểm toán trả về cho tầng Service/API."""
        ts_val = row.get("timestamp")
        ts_iso = _format_utc_iso(ts_val) if isinstance(ts_val, datetime) else str(ts_val or "")
        action_code = str(row.get("action", ""))
        return {
            "id": int(row["id"]),
            "timestamp": ts_iso,
            "actor_id": row.get("actor_id"),
            "actor_username": row.get("actor_username") or "system",
            "actor_role": row.get("actor_role") or "system",
            "action": action_code,
            "action_label": AUDIT_ACTION_LABELS.get(action_code, action_code),
            "resource_type": row.get("resource_type") or "system",
            "resource_id": row.get("resource_id"),
            "status": row.get("status") or "SUCCESS",
            "ip_address": row.get("ip_address") or "",
            "user_agent": row.get("user_agent") or "",
            "old_value": row.get("old_value"),
            "new_value": row.get("new_value"),
            "details": row.get("details") or "",
            "prev_hash": row.get("prev_hash") or "",
            "entry_hash": row.get("entry_hash") or "",
        }

    def append(
        self,
        actor_id: Optional[str],
        actor_username: str,
        actor_role: str,
        action: str,
        resource_type: str,
        resource_id: Optional[str] = None,
        status: str = "SUCCESS",
        ip_address: str = "",
        user_agent: str = "",
        old_value: Optional[Dict[str, Any]] = None,
        new_value: Optional[Dict[str, Any]] = None,
        details: str = "",
    ) -> Dict[str, Any]:
        """Ghi mới một bản ghi kiểm toán append-only kèm chuỗi băm SHA-256."""
        now_utc = datetime.now(timezone.utc)
        ts_iso = _format_utc_iso(now_utc)
        safe_ua = (user_agent or "")[:250]
        safe_ip = (ip_address or "")[:64]

        with self._lock:
            if self.db_manager.use_db:
                try:
                    with self.db_manager.connection_scope() as conn:
                        with conn.cursor(cursor_factory=RealDictCursor) as cur:
                            cur.execute(
                                "SELECT entry_hash FROM audit_logs ORDER BY id DESC LIMIT 1;"
                            )
                            prev_row = cur.fetchone()
                            prev_hash = (
                                prev_row["entry_hash"]
                                if prev_row and prev_row.get("entry_hash")
                                else GENESIS_HASH
                            )
                            entry_hash = compute_audit_entry_hash(
                                timestamp_iso=ts_iso,
                                actor_id=actor_id,
                                actor_username=actor_username,
                                actor_role=actor_role,
                                action=action,
                                resource_type=resource_type,
                                resource_id=resource_id,
                                status=status,
                                old_value=old_value,
                                new_value=new_value,
                                details=details,
                                prev_hash=prev_hash,
                            )
                            cur.execute(
                                """
                                INSERT INTO audit_logs (
                                    timestamp, actor_id, actor_username, actor_role,
                                    action, resource_type, resource_id, status,
                                    ip_address, user_agent, old_value, new_value,
                                    details, prev_hash, entry_hash
                                )
                                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                                RETURNING *;
                                """,
                                (
                                    now_utc,
                                    actor_id,
                                    actor_username,
                                    actor_role,
                                    action,
                                    resource_type,
                                    resource_id,
                                    status,
                                    safe_ip,
                                    safe_ua,
                                    Json(old_value) if old_value is not None else None,
                                    Json(new_value) if new_value is not None else None,
                                    details,
                                    prev_hash,
                                    entry_hash,
                                ),
                            )
                            inserted = cur.fetchone()
                            conn.commit()
                            return self._format_row(dict(inserted))
                except Exception as exc:
                    logger.error("Lỗi ghi audit_logs vào PostgreSQL (chuyển sang RAM): %s", exc)

            # In-memory fallback (cũng duy trì chuỗi băm liên kết đầy đủ)
            prev_hash = self._mem_logs[-1]["entry_hash"] if self._mem_logs else GENESIS_HASH
            entry_hash = compute_audit_entry_hash(
                timestamp_iso=ts_iso,
                actor_id=actor_id,
                actor_username=actor_username,
                actor_role=actor_role,
                action=action,
                resource_type=resource_type,
                resource_id=resource_id,
                status=status,
                old_value=old_value,
                new_value=new_value,
                details=details,
                prev_hash=prev_hash,
            )
            self._mem_seq += 1
            record = {
                "id": self._mem_seq,
                "timestamp": now_utc,
                "actor_id": actor_id,
                "actor_username": actor_username,
                "actor_role": actor_role,
                "action": action,
                "resource_type": resource_type,
                "resource_id": resource_id,
                "status": status,
                "ip_address": safe_ip,
                "user_agent": safe_ua,
                "old_value": old_value,
                "new_value": new_value,
                "details": details,
                "prev_hash": prev_hash,
                "entry_hash": entry_hash,
            }
            self._mem_logs.append(record)
            if len(self._mem_logs) > self.max_memory_items:
                self._mem_logs.pop(0)
            return self._format_row(record)

    def query(
        self,
        actor: Optional[str] = None,
        action: Optional[str] = None,
        resource_type: Optional[str] = None,
        resource_id: Optional[str] = None,
        status: Optional[str] = None,
        from_date: Optional[str] = None,
        to_date: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Tuple[int, List[Dict[str, Any]]]:
        """Truy vấn danh sách nhật ký kiểm toán hỗ trợ lọc đa tiêu chí và phân trang."""
        safe_limit = max(1, min(int(limit), 500))
        safe_offset = max(0, int(offset))
        from_dt = _parse_iso_dt(from_date)
        to_dt = _parse_iso_dt(to_date)

        if self.db_manager.use_db:
            try:
                with self.db_manager.connection_scope() as conn:
                    with conn.cursor(cursor_factory=RealDictCursor) as cur:
                        clauses: List[str] = []
                        params: List[Any] = []

                        if actor and actor.lower() != "all":
                            clauses.append("actor_username ILIKE %s")
                            params.append(f"%{actor.strip()}%")
                        if action and action.lower() != "all":
                            clauses.append("action = %s")
                            params.append(action.strip())
                        if resource_type and resource_type.lower() != "all":
                            clauses.append("resource_type = %s")
                            params.append(resource_type.strip())
                        if resource_id:
                            clauses.append("resource_id ILIKE %s")
                            params.append(f"%{resource_id.strip()}%")
                        if status and status.lower() != "all":
                            clauses.append("status = %s")
                            params.append(status.strip().upper())
                        if from_dt is not None:
                            clauses.append("timestamp >= %s")
                            params.append(from_dt)
                        if to_dt is not None:
                            clauses.append("timestamp <= %s")
                            params.append(to_dt)
                        if search:
                            like_pat = f"%{search.strip()}%"
                            clauses.append(
                                "(details ILIKE %s OR actor_username ILIKE %s OR COALESCE(resource_id, '') ILIKE %s OR action ILIKE %s)"
                            )
                            params.extend([like_pat, like_pat, like_pat, like_pat])

                        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
                        cur.execute(
                            f"SELECT COUNT(*) AS cnt FROM audit_logs {where_sql};",
                            tuple(params),
                        )
                        total = int(cur.fetchone()["cnt"])

                        cur.execute(
                            f"""
                            SELECT * FROM audit_logs
                            {where_sql}
                            ORDER BY id DESC
                            LIMIT %s OFFSET %s;
                            """,
                            tuple(params + [safe_limit, safe_offset]),
                        )
                        rows = cur.fetchall()
                        return total, [self._format_row(dict(r)) for r in rows]
            except Exception as exc:
                logger.error("Lỗi truy vấn audit_logs từ PostgreSQL: %s", exc)

        with self._lock:
            items = list(reversed(self._mem_logs))

        filtered: List[Dict[str, Any]] = []
        search_low = search.strip().lower() if search else ""
        actor_low = actor.strip().lower() if actor and actor.lower() != "all" else ""
        res_id_low = resource_id.strip().lower() if resource_id else ""

        for rec in items:
            if actor_low and actor_low not in str(rec.get("actor_username", "")).lower():
                continue
            if action and action.lower() != "all" and rec.get("action") != action.strip():
                continue
            if (
                resource_type
                and resource_type.lower() != "all"
                and rec.get("resource_type") != resource_type.strip()
            ):
                continue
            if res_id_low and res_id_low not in str(rec.get("resource_id") or "").lower():
                continue
            if status and status.lower() != "all" and rec.get("status") != status.strip().upper():
                continue
            rec_dt = _parse_iso_dt(rec.get("timestamp"))
            if from_dt is not None and rec_dt is not None and rec_dt < from_dt:
                continue
            if to_dt is not None and rec_dt is not None and rec_dt > to_dt:
                continue
            if search_low:
                haystack = " ".join(
                    [
                        str(rec.get("details", "")),
                        str(rec.get("actor_username", "")),
                        str(rec.get("resource_id") or ""),
                        str(rec.get("action", "")),
                    ]
                ).lower()
                if search_low not in haystack:
                    continue
            filtered.append(rec)

        total = len(filtered)
        sliced = filtered[safe_offset : safe_offset + safe_limit]
        return total, [self._format_row(r) for r in sliced]

    def verify_hash_chain(self, max_rows: int = 5000) -> Dict[str, Any]:
        """Xác minh tính toàn vẹn chuỗi băm SHA-256 trên bảng `audit_logs`."""
        rows: List[Dict[str, Any]] = []
        if self.db_manager.use_db:
            try:
                with self.db_manager.connection_scope() as conn:
                    with conn.cursor(cursor_factory=RealDictCursor) as cur:
                        cur.execute(
                            "SELECT * FROM audit_logs ORDER BY id ASC LIMIT %s;",
                            (max_rows,),
                        )
                        rows = [self._format_row(dict(r)) for r in cur.fetchall()]
            except Exception as exc:
                logger.error("Lỗi xác minh chuỗi băm audit_logs: %s", exc)
                return {
                    "valid": False,
                    "checked_count": 0,
                    "broken_at_id": None,
                    "message": f"Không thể truy vấn cơ sở dữ liệu kiểm toán: {exc}",
                }
        else:
            with self._lock:
                rows = [self._format_row(r) for r in self._mem_logs[:max_rows]]

        if not rows:
            return {
                "valid": True,
                "checked_count": 0,
                "broken_at_id": None,
                "message": "Chưa có bản ghi kiểm toán nào. Chuỗi băm hợp lệ.",
            }

        expected_prev = rows[0]["prev_hash"] if rows[0]["id"] > 1 else GENESIS_HASH
        for idx, row in enumerate(rows):
            if idx == 0 and row["id"] == 1 and row["prev_hash"] != GENESIS_HASH:
                return {
                    "valid": False,
                    "checked_count": idx + 1,
                    "broken_at_id": row["id"],
                    "message": f"Phát hiện sai lệch genesis hash tại bản ghi #{row['id']}.",
                }
            if idx > 0 and row["prev_hash"] != expected_prev:
                return {
                    "valid": False,
                    "checked_count": idx + 1,
                    "broken_at_id": row["id"],
                    "message": f"Chuỗi liên kết prev_hash bị đứt gãy tại bản ghi #{row['id']}.",
                }

            recomputed = compute_audit_entry_hash(
                timestamp_iso=row["timestamp"],
                actor_id=row["actor_id"],
                actor_username=row["actor_username"],
                actor_role=row["actor_role"],
                action=row["action"],
                resource_type=row["resource_type"],
                resource_id=row["resource_id"],
                status=row["status"],
                old_value=row["old_value"],
                new_value=row["new_value"],
                details=row["details"],
                prev_hash=row["prev_hash"],
            )
            if recomputed != row["entry_hash"]:
                return {
                    "valid": False,
                    "checked_count": idx + 1,
                    "broken_at_id": row["id"],
                    "message": f"Phát hiện dữ liệu bị chỉnh sửa trái phép tại bản ghi #{row['id']}.",
                }
            expected_prev = row["entry_hash"]

        return {
            "valid": True,
            "checked_count": len(rows),
            "broken_at_id": None,
            "message": f"Toàn bộ {len(rows)} bản ghi kiểm toán đều toàn vẹn (SHA-256 Hash Chain hợp lệ).",
        }
