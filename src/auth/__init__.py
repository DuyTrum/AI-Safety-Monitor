"""Authentication & Role-Based Access Control (RBAC) package (UC-11)."""

from src.auth.models import (
    ROLE_LABELS,
    AdminResetPasswordRequest,
    ChangePasswordRequest,
    LoginRequest,
    Role,
    TokenResponse,
    UserCreateRequest,
    UserListResponse,
    UserOut,
    UserStatusToggleRequest,
    UserUpdateRequest,
    WsTicketResponse,
)
from src.auth.repository import UserRepository, get_user_repository
from src.auth.dependencies import (
    get_client_ip,
    get_current_user,
    get_user_agent,
    require_roles,
    verify_websocket_ticket,
)

__all__ = [
    "ROLE_LABELS",
    "AdminResetPasswordRequest",
    "ChangePasswordRequest",
    "LoginRequest",
    "Role",
    "TokenResponse",
    "UserCreateRequest",
    "UserListResponse",
    "UserOut",
    "UserRepository",
    "UserStatusToggleRequest",
    "UserUpdateRequest",
    "WsTicketResponse",
    "get_client_ip",
    "get_current_user",
    "get_user_agent",
    "get_user_repository",
    "require_roles",
    "verify_websocket_ticket",
]
