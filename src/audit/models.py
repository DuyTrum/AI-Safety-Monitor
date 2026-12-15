"""Mô hình dữ liệu Pydantic và danh mục hành động kiểm toán (UC-12)."""

from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel


class AuditStatus(str, Enum):
    """Trạng thái kết quả của một sự kiện kiểm toán."""

    SUCCESS = "SUCCESS"
    FAILED = "FAILED"
    DENIED = "DENIED"


class AuditAction(str, Enum):
    """Danh mục chuẩn hóa các hành động nhạy cảm được ghi nhận vào Audit Log."""

    # Nhóm xác thực & phân quyền
    AUTH_LOGIN_SUCCESS = "AUTH_LOGIN_SUCCESS"
    AUTH_LOGIN_FAILED = "AUTH_LOGIN_FAILED"
    AUTH_ACCOUNT_LOCKED = "AUTH_ACCOUNT_LOCKED"
    AUTH_LOGOUT = "AUTH_LOGOUT"
    AUTH_PASSWORD_CHANGED = "AUTH_PASSWORD_CHANGED"
    AUTHZ_FORBIDDEN = "AUTHZ_FORBIDDEN"

    # Nhóm quản trị tài khoản (UC-11)
    USER_CREATED = "USER_CREATED"
    USER_UPDATED = "USER_UPDATED"
    USER_ROLE_CHANGED = "USER_ROLE_CHANGED"
    USER_STATUS_TOGGLED = "USER_STATUS_TOGGLED"
    USER_PASSWORD_RESET = "USER_PASSWORD_RESET"

    # Nhóm xử lý vi phạm (UC-06 & Xóa dữ liệu)
    VIOLATION_STATUS_UPDATED = "VIOLATION_STATUS_UPDATED"
    VIOLATIONS_CLEARED = "VIOLATIONS_CLEARED"

    # Nhóm cấu hình hệ thống (UC-08, UC-09)
    PPE_RULES_UPDATED = "PPE_RULES_UPDATED"
    NOTIFICATION_SETTINGS_UPDATED = "NOTIFICATION_SETTINGS_UPDATED"
    TELEGRAM_TEST_SENT = "TELEGRAM_TEST_SENT"
    SIMULATION_CONFIG_UPDATED = "SIMULATION_CONFIG_UPDATED"
    RELATION_VOCAB_UPDATED = "RELATION_VOCAB_UPDATED"

    # Nhóm vùng nguy hiểm (Geofencing)
    ZONE_SAVED = "ZONE_SAVED"
    ZONE_TOGGLED = "ZONE_TOGGLED"
    ZONE_DELETED = "ZONE_DELETED"

    # Nhóm báo cáo & kiểm toán (UC-07, UC-12)
    REPORT_EXPORTED = "REPORT_EXPORTED"
    AUDIT_LOG_EXPORTED = "AUDIT_LOG_EXPORTED"

    # Nhóm thư viện video demo & mẫu báo cáo / cảnh báo
    VIDEO_UPLOADED = "VIDEO_UPLOADED"
    VIDEO_UPDATED = "VIDEO_UPDATED"
    VIDEO_DELETED = "VIDEO_DELETED"
    TEMPLATES_UPDATED = "TEMPLATES_UPDATED"
    TEMPLATES_RESET = "TEMPLATES_RESET"


AUDIT_ACTION_LABELS: Dict[str, str] = {
    AuditAction.AUTH_LOGIN_SUCCESS.value: "Đăng nhập thành công",
    AuditAction.AUTH_LOGIN_FAILED.value: "Đăng nhập thất bại",
    AuditAction.AUTH_ACCOUNT_LOCKED.value: "Khóa tạm thời tài khoản do sai mật khẩu",
    AuditAction.AUTH_LOGOUT.value: "Đăng xuất hệ thống",
    AuditAction.AUTH_PASSWORD_CHANGED.value: "Người dùng tự đổi mật khẩu",
    AuditAction.AUTHZ_FORBIDDEN.value: "Từ chối truy cập (Vượt quyền RBAC)",
    AuditAction.USER_CREATED.value: "Tạo tài khoản người dùng mới",
    AuditAction.USER_UPDATED.value: "Cập nhật thông tin tài khoản",
    AuditAction.USER_ROLE_CHANGED.value: "Thay đổi vai trò phân quyền (RBAC)",
    AuditAction.USER_STATUS_TOGGLED.value: "Khóa / Mở khóa tài khoản",
    AuditAction.USER_PASSWORD_RESET.value: "Quản trị viên đặt lại mật khẩu",
    AuditAction.VIOLATION_STATUS_UPDATED.value: "Cập nhật trạng thái xử lý vi phạm",
    AuditAction.VIOLATIONS_CLEARED.value: "Xóa toàn bộ lịch sử vi phạm",
    AuditAction.PPE_RULES_UPDATED.value: "Thay đổi quy tắc kiểm tra PPE",
    AuditAction.NOTIFICATION_SETTINGS_UPDATED.value: "Cập nhật cấu hình cảnh báo & AI",
    AuditAction.TELEGRAM_TEST_SENT.value: "Gửi tin nhắn thử nghiệm Telegram",
    AuditAction.SIMULATION_CONFIG_UPDATED.value: "Cập nhật cấu hình mô phỏng What-If",
    AuditAction.RELATION_VOCAB_UPDATED.value: "Cập nhật từ vựng quan hệ Scene Graph",
    AuditAction.ZONE_SAVED.value: "Thêm / Cập nhật vùng nguy hiểm",
    AuditAction.ZONE_TOGGLED.value: "Bật / Tắt giám sát vùng nguy hiểm",
    AuditAction.ZONE_DELETED.value: "Xóa vùng nguy hiểm",
    AuditAction.REPORT_EXPORTED.value: "Xuất báo cáo tuân thủ an toàn",
    AuditAction.AUDIT_LOG_EXPORTED.value: "Xuất nhật ký kiểm toán hệ thống",
    AuditAction.VIDEO_UPLOADED.value: "Tải lên video demo công trường",
    AuditAction.VIDEO_UPDATED.value: "Cập nhật thông tin video demo",
    AuditAction.VIDEO_DELETED.value: "Xóa video demo công trường",
    AuditAction.TEMPLATES_UPDATED.value: "Cập nhật mẫu xuất báo cáo & Telegram",
    AuditAction.TEMPLATES_RESET.value: "Khôi phục mẫu báo cáo / Telegram về mặc định",
}


class AuditLogEntry(BaseModel):
    """Một bản ghi kiểm toán hệ thống hoàn chỉnh."""

    id: int
    timestamp: str
    actor_id: Optional[str] = None
    actor_username: str
    actor_role: str
    action: str
    action_label: str
    resource_type: str
    resource_id: Optional[str] = None
    status: str = AuditStatus.SUCCESS.value
    ip_address: str = ""
    user_agent: str = ""
    old_value: Optional[Dict[str, Any]] = None
    new_value: Optional[Dict[str, Any]] = None
    details: str = ""
    prev_hash: str = ""
    entry_hash: str = ""


class AuditLogListResponse(BaseModel):
    """Phản hồi danh sách nhật ký kiểm toán có phân trang."""

    total: int
    limit: int
    offset: int
    items: List[AuditLogEntry]


class AuditIntegrityResponse(BaseModel):
    """Kết quả xác minh chuỗi băm SHA-256 chống giả mạo nhật ký kiểm toán."""

    valid: bool
    checked_count: int
    broken_at_id: Optional[int] = None
    message: str
