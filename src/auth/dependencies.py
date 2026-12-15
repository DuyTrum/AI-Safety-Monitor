"""FastAPI Dependencies kiểm tra xác thực JWT, phân quyền RBAC và vé WebSocket."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Callable, Optional

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from src.audit.models import AuditAction, AuditStatus
from src.audit.service import AuditService, get_audit_service
from src.auth.models import ROLE_LABELS, Role, UserOut
from src.auth.repository import UserRepository, get_user_repository, row_to_user_out
from src.auth.security import decode_access_token, is_auth_required, ws_ticket_store

bearer_scheme = HTTPBearer(auto_error=False)


def get_client_ip(request: Request) -> str:
    """Trích xuất địa chỉ IP client (ưu tiên X-Forwarded-For nếu đi qua Nginx proxy)."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()[:64]
    if request.client and request.client.host:
        return str(request.client.host)[:64]
    return ""


def get_user_agent(request: Request) -> str:
    """Trích xuất chuỗi User-Agent của trình duyệt / client."""
    return (request.headers.get("user-agent") or "")[:250]


def _synthetic_dev_admin() -> UserOut:
    """Người dùng mặc định chỉ sử dụng khi quản trị viên chủ động tắt AUTH_REQUIRED=false."""
    now_iso = datetime.now(timezone.utc).isoformat()
    return UserOut(
        id="USR-DEV-BYPASS",
        username="dev_admin",
        full_name="Dev Mode Admin (AUTH_REQUIRED=false)",
        email="",
        role=Role.ADMIN,
        role_label=ROLE_LABELS[Role.ADMIN.value],
        is_active=True,
        created_at=now_iso,
        updated_at=now_iso,
    )


def get_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    user_repo: UserRepository = Depends(get_user_repository),
) -> UserOut:
    """Xác thực Access Token (Bearer JWT) và tải trạng thái mới nhất của người dùng."""
    if not is_auth_required():
        return _synthetic_dev_admin()

    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Vui lòng đăng nhập để truy cập tài nguyên này.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        payload = decode_access_token(credentials.credentials)
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Phiên đăng nhập đã hết hạn. Vui lòng làm mới phiên hoặc đăng nhập lại.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token xác thực không hợp lệ.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_row = user_repo.get_by_id(str(payload["sub"]))
    if not user_row:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Tài khoản không còn tồn tại.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user_row.get("is_active", True):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tài khoản đã bị vô hiệu hóa. Vui lòng liên hệ Quản trị viên.",
        )

    return row_to_user_out(user_row)


def require_roles(*allowed_roles: Role) -> Callable[..., UserOut]:
    """Tạo FastAPI Dependency kiểm tra quyền RBAC và tự động ghi Audit Log khi từ chối (403)."""
    allowed_set = set(allowed_roles)

    def _role_checker(
        request: Request,
        current_user: UserOut = Depends(get_current_user),
        audit_service: AuditService = Depends(get_audit_service),
    ) -> UserOut:
        if current_user.role not in allowed_set:
            audit_service.record(
                action=AuditAction.AUTHZ_FORBIDDEN,
                resource_type="endpoint",
                resource_id=f"{request.method} {request.url.path}",
                actor_id=current_user.id,
                actor_username=current_user.username,
                actor_role=current_user.role.value,
                status=AuditStatus.DENIED,
                ip_address=get_client_ip(request),
                user_agent=get_user_agent(request),
                new_value={"required_roles": sorted([r.value for r in allowed_set])},
                details=(
                    f"Từ chối quyền truy cập {request.method} {request.url.path} "
                    f"(vai trò hiện tại: {current_user.role.value})."
                ),
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Bạn không có quyền thực hiện thao tác này.",
            )
        return current_user

    return _role_checker


def verify_websocket_ticket(
    ticket: Optional[str],
    user_repo: Optional[UserRepository] = None,
) -> Optional[UserOut]:
    """Xác thực vé WebSocket dùng 1 lần (TTL 30 giây) trước khi thiết lập luồng camera."""
    if not is_auth_required():
        return _synthetic_dev_admin()

    ticket_data = ws_ticket_store.consume(ticket)
    if not ticket_data or not ticket_data.get("user_id"):
        return None

    repo = user_repo or get_user_repository()
    user_row = repo.get_by_id(str(ticket_data["user_id"]))
    if not user_row or not user_row.get("is_active", True):
        return None
    return row_to_user_out(user_row)
