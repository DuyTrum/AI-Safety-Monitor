"""Mô hình dữ liệu Pydantic và định nghĩa vai trò RBAC (UC-11)."""

from __future__ import annotations

import re
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field, field_validator


class Role(str, Enum):
    """Các vai trò phân quyền (RBAC) trong hệ thống AI Safety Monitor."""

    ADMIN = "admin"
    SAFETY_OFFICER = "safety_officer"
    VIEWER = "viewer"


ROLE_LABELS = {
    Role.ADMIN.value: "Quản trị viên Hệ thống",
    Role.SAFETY_OFFICER.value: "Cán bộ An toàn (HSE)",
    Role.VIEWER.value: "Quản lý / Chỉ xem",
}

_USERNAME_RE = re.compile(r"^[a-zA-Z0-9._-]{3,50}$")


def validate_password_policy(password: str) -> str:
    """Kiểm tra chính sách độ mạnh mật khẩu và giới hạn 72 byte của bcrypt."""
    if not isinstance(password, str) or len(password) < 8:
        raise ValueError("Mật khẩu phải có ít nhất 8 ký tự.")
    if len(password.encode("utf-8")) > 72:
        raise ValueError("Mật khẩu không được vượt quá 72 byte.")
    has_alpha = any(ch.isalpha() for ch in password)
    has_digit = any(ch.isdigit() for ch in password)
    if not (has_alpha and has_digit):
        raise ValueError("Mật khẩu phải bao gồm cả chữ cái và chữ số.")
    return password


class LoginRequest(BaseModel):
    """Yêu cầu đăng nhập hệ thống."""

    username: str = Field(..., min_length=1, max_length=50)
    password: str = Field(..., min_length=1, max_length=128)


class ChangePasswordRequest(BaseModel):
    """Yêu cầu người dùng tự đổi mật khẩu cá nhân."""

    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=72)

    @field_validator("new_password")
    @classmethod
    def _check_new_password(cls, value: str) -> str:
        return validate_password_policy(value)


class AdminResetPasswordRequest(BaseModel):
    """Yêu cầu quản trị viên đặt lại mật khẩu cho người dùng."""

    new_password: str = Field(..., min_length=8, max_length=72)

    @field_validator("new_password")
    @classmethod
    def _check_new_password(cls, value: str) -> str:
        return validate_password_policy(value)


class UserCreateRequest(BaseModel):
    """Yêu cầu tạo tài khoản người dùng mới (chỉ Admin)."""

    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=8, max_length=72)
    full_name: str = Field(..., min_length=1, max_length=120)
    email: Optional[str] = Field(default="", max_length=120)
    role: Role = Role.SAFETY_OFFICER
    is_active: bool = True

    @field_validator("username")
    @classmethod
    def _check_username(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if not _USERNAME_RE.match(cleaned):
            raise ValueError(
                "Tên đăng nhập phải dài 3-50 ký tự, chỉ gồm chữ cái, số, dấu chấm, gạch dưới hoặc gạch ngang."
            )
        return cleaned

    @field_validator("password")
    @classmethod
    def _check_password(cls, value: str) -> str:
        return validate_password_policy(value)


class UserUpdateRequest(BaseModel):
    """Yêu cầu cập nhật thông tin hoặc vai trò người dùng (chỉ Admin)."""

    full_name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    email: Optional[str] = Field(default=None, max_length=120)
    role: Optional[Role] = None
    is_active: Optional[bool] = None


class UserStatusToggleRequest(BaseModel):
    """Yêu cầu khóa hoặc mở khóa tài khoản người dùng."""

    is_active: bool


class UserOut(BaseModel):
    """Thông tin công khai của người dùng (tuyệt đối không chứa password_hash)."""

    id: str
    username: str
    full_name: str
    email: str = ""
    role: Role
    role_label: str
    is_active: bool
    last_login_at: Optional[str] = None
    locked_until: Optional[str] = None
    created_at: str
    updated_at: str


class UserListResponse(BaseModel):
    """Danh sách người dùng kèm tổng số bản ghi."""

    total: int
    limit: int
    offset: int
    items: List[UserOut]


class TokenResponse(BaseModel):
    """Phản hồi đăng nhập / làm mới Access Token."""

    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserOut


class WsTicketResponse(BaseModel):
    """Vé kết nối WebSocket ngắn hạn dùng 1 lần."""

    ticket: str
    expires_in: int
