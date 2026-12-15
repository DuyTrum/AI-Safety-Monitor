"""Tiện ích mật mã học cho UC-11: bcrypt, PyJWT, SHA-256 token hash và WS Ticket."""

from __future__ import annotations

import hashlib
import logging
import os
import secrets
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional, Tuple

import bcrypt
import jwt

logger = logging.getLogger("AuthSecurity")

JWT_ALGORITHM = "HS256"
REFRESH_COOKIE_NAME = "asm_refresh_token"
_DEFAULT_DEV_SECRET = "dev-only-unsafe-jwt-secret-change-in-production-32bytes"
_WARNED_DEFAULT_SECRET = False


def is_auth_required() -> bool:
    """Đọc cấu hình bắt buộc xác thực từ biến môi trường `AUTH_REQUIRED` (mặc định True)."""
    return os.getenv("AUTH_REQUIRED", "true").strip().lower() not in ("0", "false", "no", "off")


def is_cookie_secure() -> bool:
    """Bật cờ Secure cho cookie trên môi trường HTTPS."""
    return os.getenv("COOKIE_SECURE", "false").strip().lower() in ("1", "true", "yes", "on")


def get_jwt_secret() -> str:
    """Lấy khóa bí mật ký JWT từ biến môi trường `JWT_SECRET_KEY`."""
    global _WARNED_DEFAULT_SECRET
    secret = os.getenv("JWT_SECRET_KEY", "").strip()
    if not secret or secret == "change-this-to-a-strong-32-char-random-secret-key":
        if not _WARNED_DEFAULT_SECRET:
            logger.warning(
                "Đang sử dụng JWT_SECRET_KEY mặc định cho môi trường phát triển. "
                "Vui lòng thiết lập JWT_SECRET_KEY ngẫu nhiên (>=32 ký tự) trong tệp .env trước khi triển khai thực tế."
            )
            _WARNED_DEFAULT_SECRET = True
        return _DEFAULT_DEV_SECRET
    return secret


def get_access_expire_minutes() -> int:
    """Thời gian sống của Access Token (phút)."""
    try:
        return max(5, min(1440, int(os.getenv("JWT_ACCESS_EXPIRE_MINUTES", "30"))))
    except ValueError:
        return 30


def get_refresh_expire_days() -> int:
    """Thời gian sống của Refresh Token (ngày)."""
    try:
        return max(1, min(90, int(os.getenv("JWT_REFRESH_EXPIRE_DAYS", "7"))))
    except ValueError:
        return 7


def hash_password(plain_password: str) -> str:
    """Băm mật khẩu bằng bcrypt (12 rounds)."""
    encoded = plain_password.encode("utf-8")
    if len(encoded) > 72:
        raise ValueError("Mật khẩu không được vượt quá 72 byte.")
    hashed = bcrypt.hashpw(encoded, bcrypt.gensalt(rounds=12))
    return hashed.decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Đối chiếu mật khẩu người dùng với chuỗi băm bcrypt an toàn thời gian hằng."""
    if not plain_password or not password_hash:
        return False
    encoded = plain_password.encode("utf-8")
    if len(encoded) > 72:
        return False
    try:
        return bcrypt.checkpw(encoded, password_hash.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def create_access_token(
    user_id: str,
    username: str,
    role: str,
    full_name: str,
) -> Tuple[str, int]:
    """Khởi tạo JWT Access Token (HS256) kèm thời gian sống tính theo giây."""
    expire_minutes = get_access_expire_minutes()
    now = datetime.now(timezone.utc)
    exp = now + timedelta(minutes=expire_minutes)
    payload: Dict[str, Any] = {
        "sub": user_id,
        "username": username,
        "role": role,
        "full_name": full_name,
        "type": "access",
        "jti": uuid.uuid4().hex,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    token = jwt.encode(payload, get_jwt_secret(), algorithm=JWT_ALGORITHM)
    return token, expire_minutes * 60


def decode_access_token(token: str) -> Dict[str, Any]:
    """Giải mã và xác thực JWT Access Token.

    Raises:
        jwt.InvalidTokenError: Khi token sai chữ ký, hết hạn hoặc sai định dạng.
    """
    payload = jwt.decode(token, get_jwt_secret(), algorithms=[JWT_ALGORITHM])
    if payload.get("type") != "access" or not payload.get("sub"):
        raise jwt.InvalidTokenError("Loại token không hợp lệ.")
    return payload


def hash_token(raw_token: str) -> str:
    """Băm SHA-256 cho Refresh Token trước khi lưu CSDL."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_refresh_token() -> Tuple[str, str]:
    """Sinh cặp `(raw_refresh_token, sha256_hash)` ngẫu nhiên bảo mật cao."""
    raw = secrets.token_urlsafe(48)
    return raw, hash_token(raw)


class WsTicketStore:
    """Kho lưu trữ vé kết nối WebSocket ngắn hạn (TTL 30 giây, dùng 1 lần)."""

    def __init__(self, default_ttl: int = 30) -> None:
        self.default_ttl = default_ttl
        self._lock = threading.Lock()
        self._tickets: Dict[str, Tuple[float, Dict[str, Any]]] = {}

    def _purge_expired_locked(self, now: float) -> None:
        expired = [key for key, (exp_ts, _) in self._tickets.items() if exp_ts <= now]
        for key in expired:
            self._tickets.pop(key, None)

    def issue(self, user_info: Dict[str, Any], ttl_seconds: Optional[int] = None) -> Tuple[str, int]:
        """Cấp một vé WebSocket dùng 1 lần cho người dùng đã xác thực."""
        ttl = max(5, min(120, int(ttl_seconds or self.default_ttl)))
        now = time.time()
        ticket = secrets.token_urlsafe(32)
        with self._lock:
            self._purge_expired_locked(now)
            self._tickets[ticket] = (now + ttl, dict(user_info))
        return ticket, ttl

    def consume(self, ticket: Optional[str]) -> Optional[Dict[str, Any]]:
        """Xác thực và tiêu hủy ngay vé WebSocket (chống dùng lại)."""
        if not ticket:
            return None
        now = time.time()
        with self._lock:
            self._purge_expired_locked(now)
            entry = self._tickets.pop(ticket.strip(), None)
        if not entry:
            return None
        exp_ts, payload = entry
        if exp_ts <= now:
            return None
        return payload


ws_ticket_store = WsTicketStore(default_ttl=30)
