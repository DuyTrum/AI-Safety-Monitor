"""REST API Router cho UC-11: Xác thực phiên (Auth) và Quản trị Người dùng & RBAC."""

from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from typing import Optional

import psycopg2
from fastapi import APIRouter, Cookie, Depends, HTTPException, Query, Request, Response, status

from src.audit.models import AuditAction, AuditStatus
from src.audit.service import AuditService, get_audit_service
from src.auth.dependencies import (
    get_client_ip,
    get_current_user,
    get_user_agent,
    require_roles,
)
from src.auth.models import (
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
from src.auth.repository import UserRepository, _to_utc_dt, get_user_repository, row_to_user_out
from src.auth.security import (
    REFRESH_COOKIE_NAME,
    create_access_token,
    generate_refresh_token,
    get_refresh_expire_days,
    hash_token,
    is_cookie_secure,
    verify_password,
    ws_ticket_store,
)

router = APIRouter(tags=["Auth & RBAC (UC-11)"])

MAX_FAILED_LOGIN_ATTEMPTS = 5
LOCK_DURATION_MINUTES = 5


def _set_refresh_cookie(response: Response, raw_token: str, days: int) -> None:
    """Gắn Refresh Token vào HttpOnly cookie giới hạn đường dẫn `/api/auth`."""
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=raw_token,
        httponly=True,
        samesite="lax",
        secure=is_cookie_secure(),
        path="/api/auth",
        max_age=days * 86400,
    )


def _clear_refresh_cookie(response: Response) -> None:
    """Xóa Refresh Token cookie khi đăng xuất hoặc phiên không hợp lệ."""
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        path="/api/auth",
        httponly=True,
        samesite="lax",
        secure=is_cookie_secure(),
    )


@router.post("/api/auth/login", response_model=TokenResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    user_repo: UserRepository = Depends(get_user_repository),
    audit_service: AuditService = Depends(get_audit_service),
) -> TokenResponse:
    """Đăng nhập bằng tên đăng nhập & mật khẩu, trả Access JWT và HttpOnly Refresh Cookie."""
    username_clean = payload.username.strip().lower()
    client_ip = get_client_ip(request)
    user_agent = get_user_agent(request)
    now_utc = datetime.now(timezone.utc)

    user_row = user_repo.get_by_username(username_clean)
    if not user_row:
        audit_service.record(
            action=AuditAction.AUTH_LOGIN_FAILED,
            resource_type="auth",
            resource_id=username_clean,
            actor_username=username_clean,
            actor_role="anonymous",
            status=AuditStatus.FAILED,
            ip_address=client_ip,
            user_agent=user_agent,
            details="Đăng nhập thất bại: Không tìm thấy tài khoản.",
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Tên đăng nhập hoặc mật khẩu không chính xác.",
        )

    if not user_row.get("is_active", True):
        audit_service.record(
            action=AuditAction.AUTH_LOGIN_FAILED,
            resource_type="auth",
            resource_id=user_row["id"],
            actor_id=user_row["id"],
            actor_username=user_row["username"],
            actor_role=user_row["role"],
            status=AuditStatus.DENIED,
            ip_address=client_ip,
            user_agent=user_agent,
            details="Đăng nhập bị từ chối: Tài khoản đang bị vô hiệu hóa.",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tài khoản đã bị vô hiệu hóa. Vui lòng liên hệ Quản trị viên.",
        )

    locked_until = _to_utc_dt(user_row.get("locked_until"))
    if locked_until and locked_until > now_utc:
        remain_min = max(1, math.ceil((locked_until - now_utc).total_seconds() / 60.0))
        audit_service.record(
            action=AuditAction.AUTH_LOGIN_FAILED,
            resource_type="auth",
            resource_id=user_row["id"],
            actor_id=user_row["id"],
            actor_username=user_row["username"],
            actor_role=user_row["role"],
            status=AuditStatus.DENIED,
            ip_address=client_ip,
            user_agent=user_agent,
            details=f"Tài khoản đang bị khóa tạm thời (còn ~{remain_min} phút).",
        )
        raise HTTPException(
            status_code=status.HTTP_423_LOCKED,
            detail=f"Tài khoản đang bị tạm khóa do nhập sai mật khẩu nhiều lần. Vui lòng thử lại sau {remain_min} phút.",
        )

    if not verify_password(payload.password, str(user_row.get("password_hash", ""))):
        attempts, new_locked_until = user_repo.record_login_failure(
            user_id=user_row["id"],
            max_attempts=MAX_FAILED_LOGIN_ATTEMPTS,
            lock_minutes=LOCK_DURATION_MINUTES,
        )
        if new_locked_until is not None:
            audit_service.record(
                action=AuditAction.AUTH_ACCOUNT_LOCKED,
                resource_type="auth",
                resource_id=user_row["id"],
                actor_id=user_row["id"],
                actor_username=user_row["username"],
                actor_role=user_row["role"],
                status=AuditStatus.FAILED,
                ip_address=client_ip,
                user_agent=user_agent,
                new_value={"failed_attempts": attempts, "lock_minutes": LOCK_DURATION_MINUTES},
                details=f"Tạm khóa tài khoản {LOCK_DURATION_MINUTES} phút sau {attempts} lần sai mật khẩu.",
            )
            raise HTTPException(
                status_code=status.HTTP_423_LOCKED,
                detail=f"Bạn đã nhập sai mật khẩu {attempts} lần. Tài khoản bị tạm khóa trong {LOCK_DURATION_MINUTES} phút.",
            )

        audit_service.record(
            action=AuditAction.AUTH_LOGIN_FAILED,
            resource_type="auth",
            resource_id=user_row["id"],
            actor_id=user_row["id"],
            actor_username=user_row["username"],
            actor_role=user_row["role"],
            status=AuditStatus.FAILED,
            ip_address=client_ip,
            user_agent=user_agent,
            new_value={"failed_attempts": attempts},
            details=f"Đăng nhập thất bại: Sai mật khẩu (lần {attempts}/{MAX_FAILED_LOGIN_ATTEMPTS}).",
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Tên đăng nhập hoặc mật khẩu không chính xác.",
        )

    updated_user = user_repo.record_login_success(user_row["id"]) or user_row
    user_out = row_to_user_out(updated_user)

    access_token, expires_in = create_access_token(
        user_id=user_out.id,
        username=user_out.username,
        role=user_out.role.value,
        full_name=user_out.full_name,
    )
    raw_refresh, refresh_hash = generate_refresh_token()
    refresh_days = get_refresh_expire_days()
    user_repo.store_refresh_token(
        user_id=user_out.id,
        token_hash=refresh_hash,
        expires_at=now_utc + timedelta(days=refresh_days),
        ip_address=client_ip,
        user_agent=user_agent,
    )
    _set_refresh_cookie(response, raw_refresh, refresh_days)

    audit_service.record(
        action=AuditAction.AUTH_LOGIN_SUCCESS,
        resource_type="auth",
        resource_id=user_out.id,
        actor_id=user_out.id,
        actor_username=user_out.username,
        actor_role=user_out.role.value,
        status=AuditStatus.SUCCESS,
        ip_address=client_ip,
        user_agent=user_agent,
        details=f"Đăng nhập thành công với vai trò {user_out.role_label}.",
    )

    return TokenResponse(
        access_token=access_token,
        expires_in=expires_in,
        user=user_out,
    )


@router.post("/api/auth/refresh", response_model=TokenResponse)
def refresh_session(
    request: Request,
    response: Response,
    asm_refresh_token: Optional[str] = Cookie(default=None, alias=REFRESH_COOKIE_NAME),
    user_repo: UserRepository = Depends(get_user_repository),
) -> TokenResponse:
    """Xoay vòng Refresh Token trong HttpOnly cookie và cấp Access Token mới."""
    if not asm_refresh_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Chưa có phiên đăng nhập hợp lệ.",
        )

    old_hash = hash_token(asm_refresh_token)
    token_row = user_repo.get_valid_refresh_token(old_hash)
    if not token_row:
        _clear_refresh_cookie(response)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Phiên đăng nhập đã hết hạn hoặc đã bị thu hồi.",
        )

    user_row = user_repo.get_by_id(str(token_row["user_id"]))
    if not user_row or not user_row.get("is_active", True):
        user_repo.revoke_refresh_token(old_hash)
        _clear_refresh_cookie(response)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Tài khoản không khả dụng.",
        )

    # Xoay vòng Refresh Token (Refresh Token Rotation)
    user_repo.revoke_refresh_token(old_hash)
    raw_refresh, new_hash = generate_refresh_token()
    refresh_days = get_refresh_expire_days()
    user_repo.store_refresh_token(
        user_id=user_row["id"],
        token_hash=new_hash,
        expires_at=datetime.now(timezone.utc) + timedelta(days=refresh_days),
        ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
    )
    _set_refresh_cookie(response, raw_refresh, refresh_days)

    user_out = row_to_user_out(user_row)
    access_token, expires_in = create_access_token(
        user_id=user_out.id,
        username=user_out.username,
        role=user_out.role.value,
        full_name=user_out.full_name,
    )
    return TokenResponse(
        access_token=access_token,
        expires_in=expires_in,
        user=user_out,
    )


@router.post("/api/auth/logout")
def logout(
    request: Request,
    response: Response,
    asm_refresh_token: Optional[str] = Cookie(default=None, alias=REFRESH_COOKIE_NAME),
    current_user: UserOut = Depends(get_current_user),
    user_repo: UserRepository = Depends(get_user_repository),
    audit_service: AuditService = Depends(get_audit_service),
) -> dict:
    """Đăng xuất, thu hồi Refresh Token và xóa cookie phiên."""
    if asm_refresh_token:
        user_repo.revoke_refresh_token(hash_token(asm_refresh_token))
    _clear_refresh_cookie(response)

    audit_service.record(
        action=AuditAction.AUTH_LOGOUT,
        resource_type="auth",
        resource_id=current_user.id,
        actor_id=current_user.id,
        actor_username=current_user.username,
        actor_role=current_user.role.value,
        status=AuditStatus.SUCCESS,
        ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
        details="Người dùng chủ động đăng xuất khỏi hệ thống.",
    )
    return {"status": "success", "message": "Đã đăng xuất thành công."}


@router.get("/api/auth/me", response_model=UserOut)
def get_me(current_user: UserOut = Depends(get_current_user)) -> UserOut:
    """Lấy hồ sơ và vai trò của người dùng đang đăng nhập."""
    return current_user


@router.post("/api/auth/ws-ticket", response_model=WsTicketResponse)
def issue_ws_ticket(
    current_user: UserOut = Depends(get_current_user),
) -> WsTicketResponse:
    """Cấp vé kết nối WebSocket dùng 1 lần (hết hạn sau 30 giây) để tránh truyền JWT qua URL."""
    ticket, expires_in = ws_ticket_store.issue(
        {"user_id": current_user.id, "username": current_user.username, "role": current_user.role.value},
        ttl_seconds=30,
    )
    return WsTicketResponse(ticket=ticket, expires_in=expires_in)


@router.post("/api/auth/change-password")
def change_own_password(
    payload: ChangePasswordRequest,
    request: Request,
    response: Response,
    current_user: UserOut = Depends(get_current_user),
    user_repo: UserRepository = Depends(get_user_repository),
    audit_service: AuditService = Depends(get_audit_service),
) -> dict:
    """Cho phép người dùng tự đổi mật khẩu của chính mình và xoay vòng phiên."""
    user_row = user_repo.get_by_id(current_user.id)
    if not user_row:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài khoản.")
    if not verify_password(payload.current_password, str(user_row.get("password_hash", ""))):
        raise HTTPException(status_code=400, detail="Mật khẩu hiện tại không chính xác.")
    if payload.current_password == payload.new_password:
        raise HTTPException(status_code=400, detail="Mật khẩu mới phải khác mật khẩu hiện tại.")

    user_repo.update_password(current_user.id, payload.new_password)
    user_repo.revoke_all_user_tokens(current_user.id)

    # Cấp lại Refresh Cookie mới cho phiên hiện tại để người dùng không bị văng đột ngột
    raw_refresh, new_hash = generate_refresh_token()
    refresh_days = get_refresh_expire_days()
    user_repo.store_refresh_token(
        user_id=current_user.id,
        token_hash=new_hash,
        expires_at=datetime.now(timezone.utc) + timedelta(days=refresh_days),
        ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
    )
    _set_refresh_cookie(response, raw_refresh, refresh_days)

    audit_service.record(
        action=AuditAction.AUTH_PASSWORD_CHANGED,
        resource_type="user",
        resource_id=current_user.id,
        actor_id=current_user.id,
        actor_username=current_user.username,
        actor_role=current_user.role.value,
        status=AuditStatus.SUCCESS,
        ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
        details="Người dùng tự thay đổi mật khẩu cá nhân và thu hồi các phiên cũ.",
    )
    return {"status": "success", "message": "Đã đổi mật khẩu thành công."}


# ==============================================================================
# QUẢN TRỊ TÀI KHOẢN & PHÂN QUYỀN (CHỈ QUẢN TRỊ VIÊN - ADMIN)
# ==============================================================================
@router.get("/api/users", response_model=UserListResponse)
def list_users_endpoint(
    search: Optional[str] = Query(default=None),
    role: Optional[str] = Query(default=None),
    is_active: Optional[bool] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _: UserOut = Depends(require_roles(Role.ADMIN)),
    user_repo: UserRepository = Depends(get_user_repository),
) -> UserListResponse:
    """Liệt kê toàn bộ tài khoản người dùng (Chỉ Admin)."""
    total, rows = user_repo.list_users(
        search=search,
        role=role,
        is_active=is_active,
        limit=limit,
        offset=offset,
    )
    return UserListResponse(
        total=total,
        limit=limit,
        offset=offset,
        items=[row_to_user_out(r) for r in rows],
    )


@router.post("/api/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user_endpoint(
    payload: UserCreateRequest,
    request: Request,
    admin_user: UserOut = Depends(require_roles(Role.ADMIN)),
    user_repo: UserRepository = Depends(get_user_repository),
    audit_service: AuditService = Depends(get_audit_service),
) -> UserOut:
    """Tạo tài khoản mới và gán vai trò phân quyền RBAC (Chỉ Admin)."""
    if user_repo.get_by_username(payload.username) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Tên đăng nhập '{payload.username}' đã tồn tại.",
        )

    try:
        created = user_repo.create_user(
            username=payload.username,
            password=payload.password,
            full_name=payload.full_name,
            email=payload.email or "",
            role=payload.role,
            is_active=payload.is_active,
        )
    except (ValueError, psycopg2.IntegrityError) as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))

    user_out = row_to_user_out(created)
    audit_service.record(
        action=AuditAction.USER_CREATED,
        resource_type="user",
        resource_id=user_out.id,
        actor_id=admin_user.id,
        actor_username=admin_user.username,
        actor_role=admin_user.role.value,
        status=AuditStatus.SUCCESS,
        ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
        new_value={
            "username": user_out.username,
            "full_name": user_out.full_name,
            "email": user_out.email,
            "role": user_out.role.value,
            "is_active": user_out.is_active,
        },
        details=f"Tạo tài khoản '{user_out.username}' với vai trò {user_out.role_label}.",
    )
    return user_out


@router.patch("/api/users/{user_id}", response_model=UserOut)
def update_user_endpoint(
    user_id: str,
    payload: UserUpdateRequest,
    request: Request,
    admin_user: UserOut = Depends(require_roles(Role.ADMIN)),
    user_repo: UserRepository = Depends(get_user_repository),
    audit_service: AuditService = Depends(get_audit_service),
) -> UserOut:
    """Cập nhật thông tin hồ sơ, vai trò RBAC hoặc trạng thái kích hoạt của tài khoản."""
    target = user_repo.get_by_id(user_id)
    if not target:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy tài khoản {user_id}.")

    target_is_admin = target["role"] == Role.ADMIN.value
    changing_away_from_admin = payload.role is not None and payload.role != Role.ADMIN
    disabling_user = payload.is_active is False

    if user_id == admin_user.id and (changing_away_from_admin or disabling_user):
        raise HTTPException(
            status_code=400,
            detail="Không thể tự hạ quyền hoặc vô hiệu hóa tài khoản Quản trị viên đang đăng nhập.",
        )

    if target_is_admin and target.get("is_active", True) and (changing_away_from_admin or disabling_user):
        if user_repo.count_active_admins() <= 1:
            raise HTTPException(
                status_code=400,
                detail="Hệ thống phải duy trì ít nhất 01 Quản trị viên đang hoạt động.",
            )

    old_snapshot = {
        "full_name": target.get("full_name"),
        "email": target.get("email"),
        "role": target.get("role"),
        "is_active": target.get("is_active"),
    }

    updated = user_repo.update_user(
        user_id=user_id,
        full_name=payload.full_name,
        email=payload.email,
        role=payload.role,
        is_active=payload.is_active,
    )
    if not updated:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy tài khoản {user_id}.")

    role_changed = payload.role is not None and payload.role.value != old_snapshot["role"]
    if disabling_user or role_changed:
        user_repo.revoke_all_user_tokens(user_id)

    user_out = row_to_user_out(updated)
    action = AuditAction.USER_ROLE_CHANGED if role_changed else AuditAction.USER_UPDATED
    audit_service.record(
        action=action,
        resource_type="user",
        resource_id=user_out.id,
        actor_id=admin_user.id,
        actor_username=admin_user.username,
        actor_role=admin_user.role.value,
        status=AuditStatus.SUCCESS,
        ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
        old_value=old_snapshot,
        new_value={
            "full_name": user_out.full_name,
            "email": user_out.email,
            "role": user_out.role.value,
            "is_active": user_out.is_active,
        },
        details=(
            f"Thay đổi vai trò tài khoản '{user_out.username}' từ {old_snapshot['role']} sang {user_out.role.value}."
            if role_changed
            else f"Cập nhật thông tin tài khoản '{user_out.username}'."
        ),
    )
    return user_out


@router.patch("/api/users/{user_id}/status", response_model=UserOut)
def toggle_user_status_endpoint(
    user_id: str,
    payload: UserStatusToggleRequest,
    request: Request,
    admin_user: UserOut = Depends(require_roles(Role.ADMIN)),
    user_repo: UserRepository = Depends(get_user_repository),
    audit_service: AuditService = Depends(get_audit_service),
) -> UserOut:
    """Khóa hoặc mở khóa nhanh một tài khoản người dùng."""
    target = user_repo.get_by_id(user_id)
    if not target:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy tài khoản {user_id}.")

    if user_id == admin_user.id and not payload.is_active:
        raise HTTPException(
            status_code=400,
            detail="Không thể tự vô hiệu hóa tài khoản đang đăng nhập.",
        )

    if target["role"] == Role.ADMIN.value and target.get("is_active", True) and not payload.is_active:
        if user_repo.count_active_admins() <= 1:
            raise HTTPException(
                status_code=400,
                detail="Không thể khóa tài khoản Quản trị viên hoạt động cuối cùng.",
            )

    old_active = bool(target.get("is_active", True))
    updated = user_repo.update_user(user_id=user_id, is_active=payload.is_active)
    if not updated:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy tài khoản {user_id}.")

    if not payload.is_active:
        user_repo.revoke_all_user_tokens(user_id)

    user_out = row_to_user_out(updated)
    audit_service.record(
        action=AuditAction.USER_STATUS_TOGGLED,
        resource_type="user",
        resource_id=user_out.id,
        actor_id=admin_user.id,
        actor_username=admin_user.username,
        actor_role=admin_user.role.value,
        status=AuditStatus.SUCCESS,
        ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
        old_value={"is_active": old_active},
        new_value={"is_active": user_out.is_active},
        details=(
            f"Kích hoạt tài khoản '{user_out.username}'."
            if user_out.is_active
            else f"Vô hiệu hóa tài khoản '{user_out.username}' và thu hồi toàn bộ phiên."
        ),
    )
    return user_out


@router.post("/api/users/{user_id}/reset-password")
def admin_reset_password_endpoint(
    user_id: str,
    payload: AdminResetPasswordRequest,
    request: Request,
    admin_user: UserOut = Depends(require_roles(Role.ADMIN)),
    user_repo: UserRepository = Depends(get_user_repository),
    audit_service: AuditService = Depends(get_audit_service),
) -> dict:
    """Quản trị viên đặt lại mật khẩu và mở khóa tạm thời cho tài khoản người dùng."""
    target = user_repo.get_by_id(user_id)
    if not target:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy tài khoản {user_id}.")

    user_repo.update_password(user_id, payload.new_password)
    user_repo.revoke_all_user_tokens(user_id)

    audit_service.record(
        action=AuditAction.USER_PASSWORD_RESET,
        resource_type="user",
        resource_id=user_id,
        actor_id=admin_user.id,
        actor_username=admin_user.username,
        actor_role=admin_user.role.value,
        status=AuditStatus.SUCCESS,
        ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
        details=f"Quản trị viên đặt lại mật khẩu cho tài khoản '{target['username']}' và thu hồi phiên cũ.",
    )
    return {"status": "success", "message": f"Đã đặt lại mật khẩu cho tài khoản {target['username']}."}
