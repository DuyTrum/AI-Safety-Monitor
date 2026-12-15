"""Kho lưu trữ tài khoản người dùng & phiên Refresh Token (PostgreSQL + In-Memory Fallback)."""

from __future__ import annotations

import logging
import os
import threading
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from psycopg2.extras import RealDictCursor

from src.auth.models import ROLE_LABELS, Role, UserOut
from src.auth.security import hash_password
from src.db.connection import DatabaseManager, get_database_manager

logger = logging.getLogger("UserRepository")


def _to_iso(value: Any) -> Optional[str]:
    """Chuyển đổi datetime sang chuỗi ISO 8601 UTC."""
    if value is None:
        return None
    if isinstance(value, datetime):
        dt = value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)
        return dt.isoformat()
    return str(value)


def _to_utc_dt(value: Any) -> Optional[datetime]:
    """Chuyển đổi datetime hoặc chuỗi ISO sang datetime UTC."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed.astimezone(timezone.utc)
    except ValueError:
        return None


def row_to_user_out(row: Dict[str, Any]) -> UserOut:
    """Chuyển bản ghi CSDL/RAM sang mô hình phản hồi an toàn `UserOut`."""
    role_val = str(row.get("role") or Role.SAFETY_OFFICER.value)
    try:
        role_enum = Role(role_val)
    except ValueError:
        role_enum = Role.SAFETY_OFFICER
    return UserOut(
        id=str(row["id"]),
        username=str(row["username"]),
        full_name=str(row.get("full_name") or row["username"]),
        email=str(row.get("email") or ""),
        role=role_enum,
        role_label=ROLE_LABELS.get(role_enum.value, role_enum.value),
        is_active=bool(row.get("is_active", True)),
        last_login_at=_to_iso(row.get("last_login_at")),
        locked_until=_to_iso(row.get("locked_until")),
        created_at=_to_iso(row.get("created_at")) or datetime.now(timezone.utc).isoformat(),
        updated_at=_to_iso(row.get("updated_at")) or datetime.now(timezone.utc).isoformat(),
    )


class UserRepository:
    """Quản lý bảng `users` và `refresh_tokens` trên PostgreSQL kèm In-Memory Fallback."""

    def __init__(self, db_manager: DatabaseManager, seed_defaults: bool = True) -> None:
        self.db_manager = db_manager
        self._lock = threading.Lock()
        self._mem_users: Dict[str, Dict[str, Any]] = {}
        self._mem_tokens: Dict[str, Dict[str, Any]] = {}
        self._init_schema()
        if seed_defaults:
            self._seed_initial_users()

    def _init_schema(self) -> None:
        """Tạo bảng `users`, `refresh_tokens` và các chỉ mục nếu có kết nối PostgreSQL."""
        if not self.db_manager.use_db:
            return
        try:
            with self.db_manager.connection_scope() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        CREATE TABLE IF NOT EXISTS users (
                            id VARCHAR(50) PRIMARY KEY,
                            username VARCHAR(50) UNIQUE NOT NULL,
                            password_hash VARCHAR(255) NOT NULL,
                            full_name VARCHAR(120) NOT NULL,
                            email VARCHAR(120) DEFAULT '',
                            role VARCHAR(30) NOT NULL DEFAULT 'safety_officer',
                            is_active BOOLEAN NOT NULL DEFAULT TRUE,
                            failed_login_attempts INTEGER NOT NULL DEFAULT 0,
                            locked_until TIMESTAMP WITH TIME ZONE,
                            last_login_at TIMESTAMP WITH TIME ZONE,
                            created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
                            updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
                        );
                        """
                    )
                    cur.execute("CREATE INDEX IF NOT EXISTS idx_users_role ON users (role);")
                    cur.execute("CREATE INDEX IF NOT EXISTS idx_users_active ON users (is_active);")
                    cur.execute(
                        """
                        CREATE TABLE IF NOT EXISTS refresh_tokens (
                            id VARCHAR(50) PRIMARY KEY,
                            user_id VARCHAR(50) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                            token_hash VARCHAR(64) UNIQUE NOT NULL,
                            ip_address VARCHAR(64) DEFAULT '',
                            user_agent VARCHAR(255) DEFAULT '',
                            expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
                            revoked_at TIMESTAMP WITH TIME ZONE,
                            created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
                        );
                        """
                    )
                    cur.execute(
                        "CREATE INDEX IF NOT EXISTS idx_refresh_tokens_user ON refresh_tokens (user_id, revoked_at);"
                    )
                    conn.commit()
            logger.info("Đã khởi tạo thành công bảng users và refresh_tokens trong PostgreSQL.")
        except Exception as exc:
            logger.error("Lỗi khởi tạo bảng users/refresh_tokens: %s", exc)

    def _seed_initial_users(self) -> None:
        """Khởi tạo tài khoản quản trị mặc định (và tài khoản mẫu nếu bật SEED_DEMO_USERS) khi bảng rỗng."""
        total, _ = self.list_users(limit=1, offset=0)
        if total > 0:
            return

        admin_username = os.getenv("INIT_ADMIN_USERNAME", "admin").strip().lower() or "admin"
        admin_password = os.getenv("INIT_ADMIN_PASSWORD", "Admin@123").strip() or "Admin@123"
        admin_fullname = os.getenv("INIT_ADMIN_FULLNAME", "Quản Trị Viên Hệ Thống").strip()

        self.create_user(
            username=admin_username,
            password=admin_password,
            full_name=admin_fullname,
            email="admin@aisafetymonitor.local",
            role=Role.ADMIN,
            is_active=True,
        )
        logger.info("Đã khởi tạo tài khoản Quản trị viên mặc định: username='%s'.", admin_username)

        seed_demo = os.getenv("SEED_DEMO_USERS", "true").strip().lower() in ("1", "true", "yes")
        if seed_demo:
            officer_user = os.getenv("INIT_OFFICER_USERNAME", "officer").strip().lower()
            officer_pass = os.getenv("INIT_OFFICER_PASSWORD", "Officer@123").strip()
            viewer_user = os.getenv("INIT_VIEWER_USERNAME", "viewer").strip().lower()
            viewer_pass = os.getenv("INIT_VIEWER_PASSWORD", "Viewer@123").strip()

            if officer_user and officer_user != admin_username:
                self.create_user(
                    username=officer_user,
                    password=officer_pass,
                    full_name="Kỹ sư An toàn HSE (Ca Sáng)",
                    email="officer@aisafetymonitor.local",
                    role=Role.SAFETY_OFFICER,
                    is_active=True,
                )
            if viewer_user and viewer_user not in (admin_username, officer_user):
                self.create_user(
                    username=viewer_user,
                    password=viewer_pass,
                    full_name="Quản lý Công trường (Chỉ xem)",
                    email="viewer@aisafetymonitor.local",
                    role=Role.VIEWER,
                    is_active=True,
                )
            logger.info(
                "Đã khởi tạo tài khoản mẫu RBAC (SEED_DEMO_USERS=true): '%s' (safety_officer), '%s' (viewer).",
                officer_user,
                viewer_user,
            )

    def create_user(
        self,
        username: str,
        password: str,
        full_name: str,
        email: str = "",
        role: Role = Role.SAFETY_OFFICER,
        is_active: bool = True,
    ) -> Dict[str, Any]:
        """Tạo tài khoản mới với mật khẩu được băm bcrypt."""
        norm_username = username.strip().lower()
        now_utc = datetime.now(timezone.utc)
        user_id = f"USR-{uuid.uuid4().hex[:12].upper()}"
        pwd_hash = hash_password(password)
        role_val = role.value if isinstance(role, Role) else str(role)

        if self.db_manager.use_db:
            with self.db_manager.connection_scope() as conn:
                with conn.cursor(cursor_factory=RealDictCursor) as cur:
                    cur.execute(
                        """
                        INSERT INTO users (
                            id, username, password_hash, full_name, email,
                            role, is_active, failed_login_attempts, created_at, updated_at
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s, 0, %s, %s)
                        RETURNING *;
                        """,
                        (
                            user_id,
                            norm_username,
                            pwd_hash,
                            full_name.strip(),
                            (email or "").strip(),
                            role_val,
                            bool(is_active),
                            now_utc,
                            now_utc,
                        ),
                    )
                    row = dict(cur.fetchone())
                    conn.commit()
                    return row

        with self._lock:
            for existing in self._mem_users.values():
                if existing["username"] == norm_username:
                    raise ValueError(f"Tên đăng nhập '{norm_username}' đã tồn tại.")
            record = {
                "id": user_id,
                "username": norm_username,
                "password_hash": pwd_hash,
                "full_name": full_name.strip(),
                "email": (email or "").strip(),
                "role": role_val,
                "is_active": bool(is_active),
                "failed_login_attempts": 0,
                "locked_until": None,
                "last_login_at": None,
                "created_at": now_utc,
                "updated_at": now_utc,
            }
            self._mem_users[user_id] = record
            return dict(record)

    def get_by_username(self, username: str) -> Optional[Dict[str, Any]]:
        """Tìm bản ghi người dùng đầy đủ (gồm password_hash) theo username."""
        norm = username.strip().lower()
        if self.db_manager.use_db:
            with self.db_manager.connection_scope() as conn:
                with conn.cursor(cursor_factory=RealDictCursor) as cur:
                    cur.execute("SELECT * FROM users WHERE username = %s LIMIT 1;", (norm,))
                    row = cur.fetchone()
                    return dict(row) if row else None

        with self._lock:
            for u in self._mem_users.values():
                if u["username"] == norm:
                    return dict(u)
            return None

    def get_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Tìm bản ghi người dùng theo ID."""
        if self.db_manager.use_db:
            with self.db_manager.connection_scope() as conn:
                with conn.cursor(cursor_factory=RealDictCursor) as cur:
                    cur.execute("SELECT * FROM users WHERE id = %s LIMIT 1;", (user_id,))
                    row = cur.fetchone()
                    return dict(row) if row else None

        with self._lock:
            u = self._mem_users.get(user_id)
            return dict(u) if u else None

    def list_users(
        self,
        search: Optional[str] = None,
        role: Optional[str] = None,
        is_active: Optional[bool] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Tuple[int, List[Dict[str, Any]]]:
        """Liệt kê tài khoản người dùng hỗ trợ tìm kiếm, lọc theo role/trạng thái và phân trang."""
        safe_limit = max(1, min(int(limit), 200))
        safe_offset = max(0, int(offset))

        if self.db_manager.use_db:
            with self.db_manager.connection_scope() as conn:
                with conn.cursor(cursor_factory=RealDictCursor) as cur:
                    clauses: List[str] = []
                    params: List[Any] = []
                    if search:
                        pat = f"%{search.strip()}%"
                        clauses.append("(username ILIKE %s OR full_name ILIKE %s OR email ILIKE %s)")
                        params.extend([pat, pat, pat])
                    if role and role.lower() != "all":
                        clauses.append("role = %s")
                        params.append(role.strip())
                    if is_active is not None:
                        clauses.append("is_active = %s")
                        params.append(bool(is_active))

                    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
                    cur.execute(f"SELECT COUNT(*) AS cnt FROM users {where_sql};", tuple(params))
                    total = int(cur.fetchone()["cnt"])

                    cur.execute(
                        f"SELECT * FROM users {where_sql} ORDER BY created_at ASC LIMIT %s OFFSET %s;",
                        tuple(params + [safe_limit, safe_offset]),
                    )
                    rows = [dict(r) for r in cur.fetchall()]
                    return total, rows

        with self._lock:
            items = sorted(self._mem_users.values(), key=lambda x: x["created_at"])

        filtered: List[Dict[str, Any]] = []
        s_low = search.strip().lower() if search else ""
        for u in items:
            if s_low:
                hay = f"{u['username']} {u['full_name']} {u.get('email', '')}".lower()
                if s_low not in hay:
                    continue
            if role and role.lower() != "all" and u["role"] != role.strip():
                continue
            if is_active is not None and bool(u["is_active"]) != bool(is_active):
                continue
            filtered.append(dict(u))

        return len(filtered), filtered[safe_offset : safe_offset + safe_limit]

    def count_active_admins(self) -> int:
        """Đếm số tài khoản Quản trị viên đang hoạt động (bảo vệ chống mất quyền Admin cuối cùng)."""
        if self.db_manager.use_db:
            with self.db_manager.connection_scope() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "SELECT COUNT(*) FROM users WHERE role = %s AND is_active = TRUE;",
                        (Role.ADMIN.value,),
                    )
                    return int(cur.fetchone()[0])

        with self._lock:
            return sum(
                1
                for u in self._mem_users.values()
                if u["role"] == Role.ADMIN.value and u.get("is_active", True)
            )

    def update_user(
        self,
        user_id: str,
        full_name: Optional[str] = None,
        email: Optional[str] = None,
        role: Optional[Role] = None,
        is_active: Optional[bool] = None,
    ) -> Optional[Dict[str, Any]]:
        """Cập nhật thông tin tài khoản người dùng."""
        now_utc = datetime.now(timezone.utc)
        role_val = role.value if isinstance(role, Role) else role

        if self.db_manager.use_db:
            sets: List[str] = ["updated_at = %s"]
            params: List[Any] = [now_utc]
            if full_name is not None:
                sets.append("full_name = %s")
                params.append(full_name.strip())
            if email is not None:
                sets.append("email = %s")
                params.append(email.strip())
            if role_val is not None:
                sets.append("role = %s")
                params.append(role_val)
            if is_active is not None:
                sets.append("is_active = %s")
                params.append(bool(is_active))
                if is_active:
                    sets.append("failed_login_attempts = 0")
                    sets.append("locked_until = NULL")
            params.append(user_id)

            with self.db_manager.connection_scope() as conn:
                with conn.cursor(cursor_factory=RealDictCursor) as cur:
                    cur.execute(
                        f"UPDATE users SET {', '.join(sets)} WHERE id = %s RETURNING *;",
                        tuple(params),
                    )
                    row = cur.fetchone()
                    conn.commit()
                    return dict(row) if row else None

        with self._lock:
            u = self._mem_users.get(user_id)
            if not u:
                return None
            if full_name is not None:
                u["full_name"] = full_name.strip()
            if email is not None:
                u["email"] = email.strip()
            if role_val is not None:
                u["role"] = role_val
            if is_active is not None:
                u["is_active"] = bool(is_active)
                if is_active:
                    u["failed_login_attempts"] = 0
                    u["locked_until"] = None
            u["updated_at"] = now_utc
            return dict(u)

    def update_password(self, user_id: str, new_password: str) -> bool:
        """Cập nhật mật khẩu mới (bcrypt) và gỡ trạng thái khóa tạm thời."""
        now_utc = datetime.now(timezone.utc)
        new_hash = hash_password(new_password)

        if self.db_manager.use_db:
            with self.db_manager.connection_scope() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        UPDATE users
                        SET password_hash = %s,
                            failed_login_attempts = 0,
                            locked_until = NULL,
                            updated_at = %s
                        WHERE id = %s;
                        """,
                        (new_hash, now_utc, user_id),
                    )
                    updated = cur.rowcount > 0
                    conn.commit()
                    return updated

        with self._lock:
            u = self._mem_users.get(user_id)
            if not u:
                return False
            u["password_hash"] = new_hash
            u["failed_login_attempts"] = 0
            u["locked_until"] = None
            u["updated_at"] = now_utc
            return True

    def record_login_failure(
        self,
        user_id: str,
        max_attempts: int = 5,
        lock_minutes: int = 5,
    ) -> Tuple[int, Optional[datetime]]:
        """Tăng bộ đếm đăng nhập sai và khóa tạm thời khi vượt ngưỡng `max_attempts`."""
        now_utc = datetime.now(timezone.utc)

        if self.db_manager.use_db:
            with self.db_manager.connection_scope() as conn:
                with conn.cursor(cursor_factory=RealDictCursor) as cur:
                    cur.execute(
                        "SELECT failed_login_attempts FROM users WHERE id = %s FOR UPDATE;",
                        (user_id,),
                    )
                    row = cur.fetchone()
                    if not row:
                        return 0, None
                    attempts = int(row["failed_login_attempts"] or 0) + 1
                    locked_until = (
                        now_utc + timedelta(minutes=lock_minutes)
                        if attempts >= max_attempts
                        else None
                    )
                    cur.execute(
                        """
                        UPDATE users
                        SET failed_login_attempts = %s, locked_until = %s, updated_at = %s
                        WHERE id = %s;
                        """,
                        (attempts, locked_until, now_utc, user_id),
                    )
                    conn.commit()
                    return attempts, locked_until

        with self._lock:
            u = self._mem_users.get(user_id)
            if not u:
                return 0, None
            attempts = int(u.get("failed_login_attempts") or 0) + 1
            locked_until = (
                now_utc + timedelta(minutes=lock_minutes) if attempts >= max_attempts else None
            )
            u["failed_login_attempts"] = attempts
            u["locked_until"] = locked_until
            u["updated_at"] = now_utc
            return attempts, locked_until

    def record_login_success(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Đặt lại bộ đếm lỗi và ghi nhận mốc thời gian đăng nhập cuối cùng."""
        now_utc = datetime.now(timezone.utc)

        if self.db_manager.use_db:
            with self.db_manager.connection_scope() as conn:
                with conn.cursor(cursor_factory=RealDictCursor) as cur:
                    cur.execute(
                        """
                        UPDATE users
                        SET failed_login_attempts = 0,
                            locked_until = NULL,
                            last_login_at = %s,
                            updated_at = %s
                        WHERE id = %s
                        RETURNING *;
                        """,
                        (now_utc, now_utc, user_id),
                    )
                    row = cur.fetchone()
                    conn.commit()
                    return dict(row) if row else None

        with self._lock:
            u = self._mem_users.get(user_id)
            if not u:
                return None
            u["failed_login_attempts"] = 0
            u["locked_until"] = None
            u["last_login_at"] = now_utc
            u["updated_at"] = now_utc
            return dict(u)

    def store_refresh_token(
        self,
        user_id: str,
        token_hash: str,
        expires_at: datetime,
        ip_address: str = "",
        user_agent: str = "",
    ) -> None:
        """Lưu mã băm SHA-256 của Refresh Token vào CSDL/RAM."""
        token_id = f"RTK-{uuid.uuid4().hex[:12].upper()}"
        now_utc = datetime.now(timezone.utc)
        safe_ip = (ip_address or "")[:64]
        safe_ua = (user_agent or "")[:250]

        if self.db_manager.use_db:
            with self.db_manager.connection_scope() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        INSERT INTO refresh_tokens (
                            id, user_id, token_hash, ip_address, user_agent, expires_at, created_at
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s);
                        """,
                        (token_id, user_id, token_hash, safe_ip, safe_ua, expires_at, now_utc),
                    )
                    conn.commit()
            return

        with self._lock:
            self._mem_tokens[token_hash] = {
                "id": token_id,
                "user_id": user_id,
                "token_hash": token_hash,
                "ip_address": safe_ip,
                "user_agent": safe_ua,
                "expires_at": expires_at,
                "revoked_at": None,
                "created_at": now_utc,
            }

    def get_valid_refresh_token(self, token_hash: str) -> Optional[Dict[str, Any]]:
        """Kiểm tra Refresh Token còn hiệu lực và chưa bị thu hồi."""
        now_utc = datetime.now(timezone.utc)

        if self.db_manager.use_db:
            with self.db_manager.connection_scope() as conn:
                with conn.cursor(cursor_factory=RealDictCursor) as cur:
                    cur.execute(
                        """
                        SELECT * FROM refresh_tokens
                        WHERE token_hash = %s
                          AND revoked_at IS NULL
                          AND expires_at > %s
                        LIMIT 1;
                        """,
                        (token_hash, now_utc),
                    )
                    row = cur.fetchone()
                    return dict(row) if row else None

        with self._lock:
            tok = self._mem_tokens.get(token_hash)
            if not tok or tok.get("revoked_at") is not None:
                return None
            exp_dt = _to_utc_dt(tok.get("expires_at"))
            if exp_dt is None or exp_dt <= now_utc:
                return None
            return dict(tok)

    def revoke_refresh_token(self, token_hash: str) -> None:
        """Thu hồi một Refresh Token cụ thể (khi đăng xuất hoặc xoay vòng token)."""
        now_utc = datetime.now(timezone.utc)
        if self.db_manager.use_db:
            with self.db_manager.connection_scope() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "UPDATE refresh_tokens SET revoked_at = %s WHERE token_hash = %s AND revoked_at IS NULL;",
                        (now_utc, token_hash),
                    )
                    conn.commit()
            return

        with self._lock:
            tok = self._mem_tokens.get(token_hash)
            if tok and tok.get("revoked_at") is None:
                tok["revoked_at"] = now_utc

    def revoke_all_user_tokens(self, user_id: str) -> None:
        """Thu hồi toàn bộ phiên Refresh Token của một người dùng (khi khóa tài khoản/đổi MK)."""
        now_utc = datetime.now(timezone.utc)
        if self.db_manager.use_db:
            with self.db_manager.connection_scope() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "UPDATE refresh_tokens SET revoked_at = %s WHERE user_id = %s AND revoked_at IS NULL;",
                        (now_utc, user_id),
                    )
                    conn.commit()
            return

        with self._lock:
            for tok in self._mem_tokens.values():
                if tok.get("user_id") == user_id and tok.get("revoked_at") is None:
                    tok["revoked_at"] = now_utc


_DEFAULT_USER_REPO: Optional[UserRepository] = None
_REPO_LOCK = threading.Lock()


def init_user_repository(db_manager: Optional[DatabaseManager] = None) -> UserRepository:
    """Khởi tạo hoặc trả về thực thể singleton UserRepository với DatabaseManager chỉ định."""
    global _DEFAULT_USER_REPO
    if _DEFAULT_USER_REPO is None:
        with _REPO_LOCK:
            if _DEFAULT_USER_REPO is None:
                mgr = db_manager or get_database_manager()
                _DEFAULT_USER_REPO = UserRepository(mgr)
    return _DEFAULT_USER_REPO


def get_user_repository() -> UserRepository:
    """FastAPI Dependency trả về thực thể singleton UserRepository (không nhận query param)."""
    return init_user_repository()
