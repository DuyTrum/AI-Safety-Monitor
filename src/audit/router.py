"""REST API Router cho UC-12: Tra cứu, xác minh toàn vẹn và xuất Nhật ký Kiểm toán."""

from __future__ import annotations

import os
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import FileResponse

from src.audit.models import (
    AUDIT_ACTION_LABELS,
    AuditAction,
    AuditIntegrityResponse,
    AuditLogListResponse,
    AuditStatus,
)
from src.audit.service import AuditService, get_audit_service
from src.auth.dependencies import get_client_ip, get_user_agent, require_roles
from src.auth.models import Role, UserOut

router = APIRouter(prefix="/api/audit-logs", tags=["Audit Log (UC-12)"])


@router.get("", response_model=AuditLogListResponse)
def list_audit_logs(
    actor: Optional[str] = Query(default=None, description="Lọc theo tên đăng nhập người thao tác"),
    action: Optional[str] = Query(default=None, description="Lọc theo mã hành động"),
    resource_type: Optional[str] = Query(default=None, description="Lọc theo loại tài nguyên"),
    resource_id: Optional[str] = Query(default=None, description="Lọc theo mã tài nguyên"),
    status: Optional[str] = Query(default=None, description="Lọc theo trạng thái (SUCCESS/FAILED/DENIED)"),
    from_date: Optional[str] = Query(default=None, description="Từ thời điểm (ISO 8601)"),
    to_date: Optional[str] = Query(default=None, description="Đến thời điểm (ISO 8601)"),
    search: Optional[str] = Query(default=None, description="Tìm kiếm tự do trong chi tiết / actor / resource"),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    _: UserOut = Depends(require_roles(Role.ADMIN)),
    audit_service: AuditService = Depends(get_audit_service),
) -> AuditLogListResponse:
    """Tra cứu nhật ký kiểm toán hệ thống đa tiêu chí kèm phân trang (Chỉ Admin)."""
    total, items = audit_service.query_logs(
        actor=actor,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        status=status,
        from_date=from_date,
        to_date=to_date,
        search=search,
        limit=limit,
        offset=offset,
    )
    return AuditLogListResponse(total=total, limit=limit, offset=offset, items=items)


@router.get("/actions")
def list_audit_actions(
    _: UserOut = Depends(require_roles(Role.ADMIN)),
) -> dict:
    """Trả về danh mục mã hành động kiểm toán và nhãn tiếng Việt phục vụ bộ lọc giao diện."""
    return {
        "status": "success",
        "actions": [
            {"code": code, "label": label} for code, label in AUDIT_ACTION_LABELS.items()
        ],
    }


@router.get("/verify", response_model=AuditIntegrityResponse)
def verify_audit_integrity(
    max_rows: int = Query(default=5000, ge=1, le=20000),
    _: UserOut = Depends(require_roles(Role.ADMIN)),
    audit_service: AuditService = Depends(get_audit_service),
) -> AuditIntegrityResponse:
    """Xác minh chuỗi băm SHA-256 của nhật ký kiểm toán nhằm phát hiện sửa/xóa trái phép."""
    result = audit_service.verify_integrity(max_rows=max_rows)
    return AuditIntegrityResponse(**result)


@router.get("/export")
def export_audit_logs(
    request: Request,
    format: str = Query(default="csv", description="Định dạng xuất: csv hoặc excel"),
    actor: Optional[str] = Query(default=None),
    action: Optional[str] = Query(default=None),
    resource_type: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    from_date: Optional[str] = Query(default=None),
    to_date: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    limit: int = Query(default=500, ge=1, le=500),
    admin_user: UserOut = Depends(require_roles(Role.ADMIN)),
    audit_service: AuditService = Depends(get_audit_service),
) -> FileResponse:
    """Xuất danh sách nhật ký kiểm toán đã lọc ra tệp CSV (UTF-8 BOM) hoặc Excel (.xlsx)."""
    fmt = format.strip().lower()
    if fmt not in ("csv", "excel", "xlsx"):
        raise HTTPException(status_code=400, detail="Định dạng chỉ hỗ trợ 'csv' hoặc 'excel'.")

    total, entries = audit_service.query_logs(
        actor=actor,
        action=action,
        resource_type=resource_type,
        status=status,
        from_date=from_date,
        to_date=to_date,
        search=search,
        limit=limit,
        offset=0,
    )
    export_info = audit_service.export_logs(entries=entries, file_format=fmt)
    file_path = export_info["file_path"]
    if not os.path.exists(file_path):
        raise HTTPException(status_code=500, detail="Không thể tạo tệp xuất nhật ký kiểm toán.")

    audit_service.record(
        action=AuditAction.AUDIT_LOG_EXPORTED,
        resource_type="audit_log",
        actor_id=admin_user.id,
        actor_username=admin_user.username,
        actor_role=admin_user.role.value,
        status=AuditStatus.SUCCESS,
        ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
        new_value={
            "format": fmt,
            "exported_count": len(entries),
            "total_matched": total,
            "filters": {
                "actor": actor,
                "action": action,
                "resource_type": resource_type,
                "status": status,
                "from_date": from_date,
                "to_date": to_date,
            },
        },
        details=f"Xuất {len(entries)} bản ghi nhật ký kiểm toán định dạng {fmt.upper()}.",
    )

    return FileResponse(
        file_path,
        filename=export_info["filename"],
        media_type=export_info["media_type"],
    )
