"""Bộ lọc làm sạch và che mờ dữ liệu bí mật trước khi ghi vào Audit Log."""

from __future__ import annotations

import re
from typing import Any

REDACTED_PLACEHOLDER = "***REDACTED***"

_SENSITIVE_KEY_TOKENS = (
    "password",
    "passwd",
    "secret",
    "token",
    "api_key",
    "apikey",
    "authorization",
    "cookie",
    "credential",
    "private_key",
    "refresh_token",
    "access_token",
)

_URL_CREDENTIAL_PATTERN = re.compile(r"([a-zA-Z][a-zA-Z0-9+.-]*://)([^/\s:@]+):([^/\s@]+)@")
_MAX_STRING_LEN = 1500


def _is_sensitive_key(key: str) -> bool:
    """Kiểm tra tên khóa JSON có chứa thông tin nhạy cảm hay không."""
    low = key.lower().strip()
    return any(tok in low for tok in _SENSITIVE_KEY_TOKENS)


def _sanitize_string(value: str) -> str:
    """Che thông tin đăng nhập nằm trong URL (RTSP/HTTP) và cắt chuỗi quá dài."""
    cleaned = _URL_CREDENTIAL_PATTERN.sub(r"\1***:***@", value)
    if len(cleaned) > _MAX_STRING_LEN:
        return f"{cleaned[:_MAX_STRING_LEN]}... [truncated {len(cleaned)} chars]"
    return cleaned


def sanitize_audit_payload(data: Any, depth: int = 0) -> Any:
    """Làm sạch đệ quy payload `old_value`/`new_value` để tránh rò rỉ bí mật.

    Args:
        data: Dữ liệu đầu vào (dict, list, str, primitive hoặc None).
        depth: Độ sâu đệ quy hiện tại nhằm tránh vòng lặp vô hạn.

    Returns:
        Bản sao dữ liệu đã được che mờ khóa bí mật và rút gọn chuỗi quá dài.
    """
    if data is None or depth > 8:
        return None if data is None else str(data)[:200]

    if isinstance(data, dict):
        sanitized = {}
        for k, v in data.items():
            key_str = str(k)
            if _is_sensitive_key(key_str):
                sanitized[key_str] = REDACTED_PLACEHOLDER if v not in (None, "") else ""
            else:
                sanitized[key_str] = sanitize_audit_payload(v, depth=depth + 1)
        return sanitized

    if isinstance(data, (list, tuple)):
        return [sanitize_audit_payload(item, depth=depth + 1) for item in data[:100]]

    if isinstance(data, str):
        return _sanitize_string(data)

    if isinstance(data, (int, float, bool)):
        return data

    return _sanitize_string(str(data))
