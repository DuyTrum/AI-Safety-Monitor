"""REST API Router quản lý Mẫu Xuất Báo Cáo & Mẫu Tin Nhắn Cảnh Báo Telegram."""

from __future__ import annotations

import os
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional, Tuple

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse

from src.audit.models import AuditAction, AuditStatus
from src.audit.service import AuditService, get_audit_service
from src.auth.dependencies import (
    get_client_ip,
    get_current_user,
    get_user_agent,
    require_roles,
)
from src.auth.models import Role, UserOut
from src.templates.models import (
    ReportPreviewExportRequest,
    TELEGRAM_PLACEHOLDERS_SPEC,
    TelegramPreviewRequest,
    TemplatesResetRequest,
    TemplatesUpdateRequest,
)
from src.templates.service import (
    TemplateConfigService,
    get_template_service,
    normalize_report_template,
    normalize_telegram_template,
    render_telegram_test_message,
    render_telegram_violation_message,
)
from src.utils.notifier import send_test_telegram
from src.utils.reporter import generate_violation_report

router = APIRouter(prefix="/api/templates", tags=["Report & Telegram Templates"])

# Provider nhẹ cho dữ liệu xem trước báo cáo (được gán trong src/main.py để tránh circular import)
_preview_data_provider: Optional[Callable[[], Tuple[List[Dict[str, Any]], Dict[str, Any]]]] = None


def set_report_preview_data_provider(
    provider: Callable[[], Tuple[List[Dict[str, Any]], Dict[str, Any]]]
) -> None:
    """Đăng ký hàm cung cấp dữ liệu vi phạm & thống kê cho tính năng xuất thử mẫu báo cáo."""
    global _preview_data_provider
    _preview_data_provider = provider


def _sample_preview_violations() -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Sinh bộ dữ liệu mẫu minh họa khi CSDL chưa có vi phạm nào để Admin vẫn xuất thử mẫu được."""
    now_iso = datetime.now().isoformat()
    sample_rows = [
        {
            "id": "VIO-SAMPLE-001",
            "timestamp": now_iso,
            "camera_id": "CAM-01",
            "camera_name": "Sàn Thi Công Khu A",
            "type": "no-helmet",
            "confidence": 0.94,
            "status": "Pending",
            "notes": "Đã phát loa nhắc nhở công nhân đội mũ bảo hộ.",
            "updated_by_username": "admin",
            "snapshot_url": "",
        },
        {
            "id": "VIO-SAMPLE-002",
            "timestamp": now_iso,
            "camera_id": "CAM-02",
            "camera_name": "Cổng Kiểm Soát Khu B",
            "type": "no-vest",
            "confidence": 0.89,
            "status": "Reminded",
            "notes": "Cấp bổ sung áo phản quang tại cổng.",
            "updated_by_username": "officer",
            "snapshot_url": "",
        },
    ]
    sample_stats = {
        "total_violations": 2,
        "alert_count": 2,
        "compliance_rate": 96.5,
        "violations_today": 2,
    }
    return sample_rows, sample_stats


@router.get("")
def get_templates(
    _: UserOut = Depends(get_current_user),
    template_service: TemplateConfigService = Depends(get_template_service),
) -> dict:
    """Lấy cấu hình mẫu báo cáo, mẫu tin nhắn Telegram và danh sách biến hỗ trợ."""
    bundle = template_service.get_templates()
    return {
        "status": "success",
        "templates": bundle.model_dump(),
        "defaults": template_service.get_defaults().model_dump(),
        "telegram_placeholders": TELEGRAM_PLACEHOLDERS_SPEC,
    }


@router.put("")
def update_templates(
    payload: TemplatesUpdateRequest,
    request: Request,
    admin_user: UserOut = Depends(require_roles(Role.ADMIN)),
    template_service: TemplateConfigService = Depends(get_template_service),
    audit_service: AuditService = Depends(get_audit_service),
) -> dict:
    """Cập nhật mẫu xuất báo cáo và/hoặc mẫu tin nhắn cảnh báo Telegram (Chỉ Admin)."""
    if payload.report is None and payload.telegram is None:
        raise HTTPException(
            status_code=400,
            detail="Vui lòng truyền ít nhất một nhóm mẫu ('report' hoặc 'telegram') cần cập nhật.",
        )

    updated, previous = template_service.update_templates(
        report=payload.report,
        telegram=payload.telegram,
    )

    changed_parts = []
    if payload.report is not None:
        changed_parts.append("mẫu xuất báo cáo")
    if payload.telegram is not None:
        changed_parts.append("mẫu tin nhắn Telegram")

    audit_service.record(
        action=AuditAction.TEMPLATES_UPDATED,
        resource_type="template",
        resource_id="configs/templates.json",
        actor_id=admin_user.id,
        actor_username=admin_user.username,
        actor_role=admin_user.role.value,
        status=AuditStatus.SUCCESS,
        ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
        old_value=previous.model_dump(),
        new_value=updated.model_dump(),
        details=f"Cập nhật {' và '.join(changed_parts)}.",
    )

    return {
        "status": "success",
        "message": f"Đã lưu {' và '.join(changed_parts)} thành công.",
        "templates": updated.model_dump(),
    }


@router.post("/reset")
def reset_templates(
    payload: TemplatesResetRequest,
    request: Request,
    admin_user: UserOut = Depends(require_roles(Role.ADMIN)),
    template_service: TemplateConfigService = Depends(get_template_service),
    audit_service: AuditService = Depends(get_audit_service),
) -> dict:
    """Khôi phục mẫu báo cáo và/hoặc mẫu Telegram về mặc định hệ thống (Chỉ Admin)."""
    section = (payload.section or "all").strip().lower()
    if section not in ("all", "report", "telegram"):
        raise HTTPException(
            status_code=400,
            detail="Tham số section chỉ chấp nhận: 'all', 'report' hoặc 'telegram'.",
        )

    updated, previous = template_service.reset_templates(section=section)

    audit_service.record(
        action=AuditAction.TEMPLATES_RESET,
        resource_type="template",
        resource_id=f"configs/templates.json:{section}",
        actor_id=admin_user.id,
        actor_username=admin_user.username,
        actor_role=admin_user.role.value,
        status=AuditStatus.SUCCESS,
        ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
        old_value=previous.model_dump(),
        new_value=updated.model_dump(),
        details=f"Khôi phục cấu hình mẫu ({section}) về mặc định.",
    )

    return {
        "status": "success",
        "message": "Đã khôi phục mẫu về mặc định hệ thống.",
        "templates": updated.model_dump(),
    }


@router.post("/telegram/preview")
def preview_telegram_template(
    payload: TelegramPreviewRequest,
    _: UserOut = Depends(require_roles(Role.ADMIN)),
    template_service: TemplateConfigService = Depends(get_template_service),
) -> dict:
    """Xem trước nội dung tin nhắn Telegram đã thay thế biến (không cần lưu trước)."""
    cfg = (
        normalize_telegram_template(payload.telegram)
        if payload.telegram is not None
        else template_service.get_templates().telegram
    )
    if (payload.mode or "violation").lower() == "test":
        rendered = render_telegram_test_message(cfg)
    else:
        rendered = render_telegram_violation_message(
            template_cfg=cfg,
            violation_type=payload.violation_type,
            confidence=payload.confidence,
            camera_id=payload.camera_id,
            camera_name=payload.camera_name,
            track_id=payload.track_id,
        )

    return {
        "status": "success",
        "rendered_html": rendered,
        "char_count": len(rendered),
        "exceeds_photo_caption_limit": len(rendered) > 1024,
    }


@router.post("/telegram/test")
def send_telegram_template_test(
    payload: TelegramPreviewRequest,
    request: Request,
    admin_user: UserOut = Depends(require_roles(Role.ADMIN)),
    template_service: TemplateConfigService = Depends(get_template_service),
    audit_service: AuditService = Depends(get_audit_service),
) -> dict:
    """Gửi thử tin nhắn Telegram thật bằng mẫu đang chỉnh sửa (dùng Bot Token & Chat ID đã lưu)."""
    cfg = (
        normalize_telegram_template(payload.telegram)
        if payload.telegram is not None
        else template_service.get_templates().telegram
    )
    if (payload.mode or "violation").lower() == "test":
        rendered = render_telegram_test_message(cfg)
    else:
        rendered = render_telegram_violation_message(
            template_cfg=cfg,
            violation_type=payload.violation_type,
            confidence=payload.confidence,
            camera_id=payload.camera_id,
            camera_name=payload.camera_name,
            track_id=payload.track_id,
        )

    success, message = send_test_telegram(custom_message=rendered)

    audit_service.record(
        action=AuditAction.TELEGRAM_TEST_SENT,
        resource_type="template",
        resource_id="telegram_template_test",
        actor_id=admin_user.id,
        actor_username=admin_user.username,
        actor_role=admin_user.role.value,
        status=AuditStatus.SUCCESS if success else AuditStatus.FAILED,
        ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
        new_value={"mode": payload.mode, "result": message},
        details=f"Gửi thử mẫu tin nhắn Telegram ({payload.mode}): {message}",
    )
    return {
        "status": "success" if success else "error",
        "message": message,
        "rendered_html": rendered,
    }


@router.post("/report/preview-export")
def preview_export_report(
    payload: ReportPreviewExportRequest,
    _: UserOut = Depends(require_roles(Role.ADMIN)),
    template_service: TemplateConfigService = Depends(get_template_service),
) -> FileResponse:
    """Xuất thử tệp báo cáo theo bản nháp mẫu hiện tại để Quản trị viên kiểm tra trực quan."""
    safe_period = payload.period if payload.period in {"today", "week", "month", "all"} else "all"
    safe_format = payload.format if payload.format in {"excel", "zip", "csv"} else "excel"

    report_cfg = (
        normalize_report_template(payload.report)
        if payload.report is not None
        else template_service.get_templates().report
    )

    if _preview_data_provider is not None:
        violations, stats = _preview_data_provider()
    else:
        violations, stats = [], {}

    if not violations:
        violations, stats = _sample_preview_violations()
        safe_period = "all"

    result = generate_violation_report(
        violations_data=violations,
        stats_data=stats,
        period=safe_period,
        file_format=safe_format,
        template_config=report_cfg,
    )
    file_path = result["file_path"]
    filename = result["filename"]

    if not os.path.exists(file_path):
        raise HTTPException(status_code=500, detail="Không thể tạo tệp báo cáo xem trước.")

    lower_name = filename.lower()
    if lower_name.endswith(".xlsx"):
        media_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    elif lower_name.endswith(".zip"):
        media_type = "application/zip"
    else:
        media_type = "text/csv"
    return FileResponse(file_path, filename=filename, media_type=media_type)
