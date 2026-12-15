"""Dịch vụ ghi nhận, truy vấn và xuất tệp nhật ký kiểm toán hệ thống (UC-12)."""

from __future__ import annotations

import csv
import json
import logging
import os
import threading
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple, Union

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from src.audit.models import AuditAction, AuditStatus
from src.audit.repository import AuditLogRepository
from src.audit.sanitizer import sanitize_audit_payload
from src.db.connection import DatabaseManager, get_database_manager

logger = logging.getLogger("AuditService")

REPORTS_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "data", "reports")
)


class AuditService:
    """Điều phối việc ghi Audit Log an toàn (không làm gián đoạn nghiệp vụ) và xuất báo cáo."""

    def __init__(self, repository: AuditLogRepository) -> None:
        self.repository = repository

    def record(
        self,
        action: Union[AuditAction, str],
        resource_type: str,
        actor_username: str = "system",
        actor_role: str = "system",
        actor_id: Optional[str] = None,
        resource_id: Optional[str] = None,
        status: Union[AuditStatus, str] = AuditStatus.SUCCESS,
        ip_address: str = "",
        user_agent: str = "",
        old_value: Optional[Dict[str, Any]] = None,
        new_value: Optional[Dict[str, Any]] = None,
        details: str = "",
    ) -> Optional[Dict[str, Any]]:
        """Ghi nhận một sự kiện kiểm toán sau khi tự động che mờ dữ liệu nhạy cảm.

        Không ném ngoại lệ ra ngoài nếu tầng lưu trữ gặp trục trặc để tránh ảnh hưởng
        luồng giám sát an toàn thời gian thực.
        """
        action_val = action.value if isinstance(action, AuditAction) else str(action)
        status_val = status.value if isinstance(status, AuditStatus) else str(status)

        clean_old = sanitize_audit_payload(old_value) if old_value is not None else None
        clean_new = sanitize_audit_payload(new_value) if new_value is not None else None

        try:
            return self.repository.append(
                actor_id=actor_id,
                actor_username=actor_username or "anonymous",
                actor_role=actor_role or "anonymous",
                action=action_val,
                resource_type=resource_type,
                resource_id=resource_id,
                status=status_val,
                ip_address=ip_address,
                user_agent=user_agent,
                old_value=clean_old,
                new_value=clean_new,
                details=details,
            )
        except Exception as exc:
            logger.error("Không thể ghi nhật ký kiểm toán (%s): %s", action_val, exc)
            return None

    def query_logs(
        self,
        actor: Optional[str] = None,
        action: Optional[str] = None,
        resource_type: Optional[str] = None,
        resource_id: Optional[str] = None,
        status: Optional[str] = None,
        from_date: Optional[str] = None,
        to_date: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Tuple[int, List[Dict[str, Any]]]:
        """Truy vấn danh sách Audit Log kèm tổng số bản ghi khớp bộ lọc."""
        return self.repository.query(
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

    def verify_integrity(self, max_rows: int = 5000) -> Dict[str, Any]:
        """Kiểm tra tính toàn vẹn chuỗi băm SHA-256 của nhật ký kiểm toán."""
        return self.repository.verify_hash_chain(max_rows=max_rows)

    def export_logs(
        self,
        entries: List[Dict[str, Any]],
        file_format: str = "csv",
    ) -> Dict[str, str]:
        """Kết xuất danh sách nhật ký kiểm toán ra tệp CSV (UTF-8 BOM) hoặc Excel (.xlsx)."""
        os.makedirs(REPORTS_DIR, exist_ok=True)
        ts_slug = datetime.now().strftime("%Y%m%d_%H%M%S")
        fmt = (file_format or "csv").strip().lower()

        headers = [
            "ID",
            "Thời gian (UTC)",
            "Tài khoản",
            "Vai trò",
            "Mã hành động",
            "Mô tả hành động",
            "Tài nguyên",
            "Mã tài nguyên",
            "Kết quả",
            "Địa chỉ IP",
            "Chi tiết",
            "Giá trị cũ (JSON)",
            "Giá trị mới (JSON)",
            "Mã băm SHA-256",
        ]

        def _row_values(item: Dict[str, Any]) -> List[Any]:
            return [
                item.get("id", ""),
                item.get("timestamp", ""),
                item.get("actor_username", ""),
                item.get("actor_role", ""),
                item.get("action", ""),
                item.get("action_label", ""),
                item.get("resource_type", ""),
                item.get("resource_id") or "",
                item.get("status", ""),
                item.get("ip_address", ""),
                item.get("details", ""),
                json.dumps(item["old_value"], ensure_ascii=False) if item.get("old_value") else "",
                json.dumps(item["new_value"], ensure_ascii=False) if item.get("new_value") else "",
                item.get("entry_hash", ""),
            ]

        if fmt in ("excel", "xlsx"):
            filename = f"nhat_ky_kiem_toan_{ts_slug}.xlsx"
            file_path = os.path.join(REPORTS_DIR, filename)
            wb = Workbook()
            ws = wb.active
            ws.title = "Audit Log"

            header_fill = PatternFill(start_color="1D4ED8", end_color="1D4ED8", fill_type="solid")
            header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")

            ws.append(headers)
            for col_idx in range(1, len(headers) + 1):
                cell = ws.cell(row=1, column=col_idx)
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal="center", vertical="center")

            for entry in entries:
                ws.append(_row_values(entry))

            col_widths = [8, 26, 16, 15, 28, 32, 14, 20, 12, 16, 40, 32, 32, 22]
            for idx, width in enumerate(col_widths, start=1):
                col_letter = ws.cell(row=1, column=idx).column_letter
                ws.column_dimensions[col_letter].width = width

            ws.freeze_panes = "A2"
            wb.save(file_path)
            return {
                "file_path": file_path,
                "filename": filename,
                "media_type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            }

        filename = f"nhat_ky_kiem_toan_{ts_slug}.csv"
        file_path = os.path.join(REPORTS_DIR, filename)
        with open(file_path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(headers)
            for entry in entries:
                writer.writerow(_row_values(entry))
        return {
            "file_path": file_path,
            "filename": filename,
            "media_type": "text/csv; charset=utf-8",
        }


_DEFAULT_AUDIT_SERVICE: Optional[AuditService] = None
_AUDIT_LOCK = threading.Lock()


def init_audit_service(db_manager: Optional[DatabaseManager] = None) -> AuditService:
    """Khởi tạo hoặc trả về thực thể singleton AuditService với DatabaseManager chỉ định."""
    global _DEFAULT_AUDIT_SERVICE
    if _DEFAULT_AUDIT_SERVICE is None:
        with _AUDIT_LOCK:
            if _DEFAULT_AUDIT_SERVICE is None:
                mgr = db_manager or get_database_manager()
                _DEFAULT_AUDIT_SERVICE = AuditService(AuditLogRepository(mgr))
    return _DEFAULT_AUDIT_SERVICE


def get_audit_service() -> AuditService:
    """FastAPI Dependency trả về thực thể singleton AuditService (không nhận query param)."""
    return init_audit_service()
