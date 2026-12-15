"""Dịch vụ lưu trữ, chuẩn hóa và render Mẫu Xuất Báo Cáo & Mẫu Tin Nhắn Telegram."""

from __future__ import annotations

import html
import json
import logging
import os
import re
import threading
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from src.templates.models import (
    DEFAULT_PERIOD_LABELS,
    DEFAULT_REPORT_COLUMNS,
    DEFAULT_STATUS_LABELS,
    ReportColumnConfig,
    ReportTemplateConfig,
    TelegramTemplateConfig,
    TemplatesBundle,
    VALID_REPORT_COLUMN_KEYS,
)
from src.utils.text_utils import get_violation_vietnamese_label, strip_accents

logger = logging.getLogger("TemplateConfigService")

PROJECT_ROOT = Path(__file__).resolve().parents[2]
_HEX_COLOR_RE = re.compile(r"^#?[0-9A-Fa-f]{6}$")
_EXCEL_FORBIDDEN_SHEET_CHARS_RE = re.compile(r"[\[\]\:\*\?\/\\]+")
_FILENAME_PREFIX_RE = re.compile(r"[^a-zA-Z0-9_-]+")
_PLACEHOLDER_RE = re.compile(r"\{([a-zA-Z0-9_]+)\}")


def sanitize_hex_color(value: str, fallback: str) -> str:
    """Chuẩn hóa mã màu Hex `#RRGGBB`, trả về fallback nếu không hợp lệ."""
    raw = str(value or "").strip()
    if not _HEX_COLOR_RE.match(raw):
        return fallback
    hex_body = raw[1:] if raw.startswith("#") else raw
    return f"#{hex_body.upper()}"


def sanitize_excel_sheet_name(name: str, fallback: str) -> str:
    """Làm sạch tên Sheet Excel (tối đa 31 ký tự, loại bỏ ký tự cấm của Excel)."""
    cleaned = _EXCEL_FORBIDDEN_SHEET_CHARS_RE.sub(" ", str(name or "")).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)[:31].strip()
    return cleaned or fallback


def sanitize_filename_prefix(prefix: str, fallback: str = "baocao_vipham") -> str:
    """Chuẩn hóa tiền tố tên tệp báo cáo thành chuỗi ASCII an toàn."""
    ascii_val = strip_accents(str(prefix or ""))
    slug = _FILENAME_PREFIX_RE.sub("_", ascii_val).strip("_-").lower()[:48]
    return slug or fallback


def safe_strftime(dt: datetime, fmt: str, fallback_fmt: str) -> str:
    """Định dạng thời gian an toàn, tự động dùng fallback nếu mẫu strftime lỗi."""
    clean_fmt = (fmt or "").strip()
    if not clean_fmt:
        return dt.strftime(fallback_fmt)
    try:
        rendered = dt.strftime(clean_fmt)
        return rendered if rendered else dt.strftime(fallback_fmt)
    except Exception:
        return dt.strftime(fallback_fmt)


def normalize_report_template(cfg: ReportTemplateConfig) -> ReportTemplateConfig:
    """Chuẩn hóa và đảm bảo toàn vẹn cho cấu hình mẫu xuất báo cáo."""
    default_col_map = {str(c["key"]): c for c in DEFAULT_REPORT_COLUMNS}
    seen_keys = set()
    normalized_cols: List[ReportColumnConfig] = []

    for col in cfg.columns:
        key = str(col.key).strip()
        if key not in VALID_REPORT_COLUMN_KEYS or key in seen_keys:
            continue
        seen_keys.add(key)
        clean_label = str(col.label or "").strip()[:64] or str(default_col_map[key]["label"])
        normalized_cols.append(
            ReportColumnConfig(key=key, label=clean_label, enabled=bool(col.enabled))
        )

    # Bổ sung các cột chuẩn chưa xuất hiện (ở trạng thái tắt) để không bao giờ mất cột
    for raw_default in DEFAULT_REPORT_COLUMNS:
        key = str(raw_default["key"])
        if key not in seen_keys:
            normalized_cols.append(
                ReportColumnConfig(
                    key=key,
                    label=str(raw_default["label"]),
                    enabled=False,
                )
            )

    if not any(c.enabled for c in normalized_cols):
        normalized_cols[0].enabled = True

    # Tránh trùng tên 3 sheet Excel
    sheet_summary = sanitize_excel_sheet_name(cfg.sheet_summary_name, "Tổng Quan")
    sheet_details = sanitize_excel_sheet_name(cfg.sheet_details_name, "Chi Tiết Vi Phạm")
    sheet_stats = sanitize_excel_sheet_name(cfg.sheet_stats_name, "Thống Kê Theo Lỗi")
    if sheet_details.lower() == sheet_summary.lower():
        sheet_details = "Chi Tiết Vi Phạm"
    if sheet_stats.lower() in (sheet_summary.lower(), sheet_details.lower()):
        sheet_stats = "Thống Kê Theo Lỗi"

    merged_periods = {
        **DEFAULT_PERIOD_LABELS,
        **{
            k: str(v).strip()[:80]
            for k, v in (cfg.period_labels or {}).items()
            if k in DEFAULT_PERIOD_LABELS and str(v).strip()
        },
    }
    merged_statuses = {
        **DEFAULT_STATUS_LABELS,
        **{
            k: str(v).strip()[:60]
            for k, v in (cfg.status_labels or {}).items()
            if k in DEFAULT_STATUS_LABELS and str(v).strip()
        },
    }

    return ReportTemplateConfig(
        report_title=cfg.report_title.strip()[:140] or "BÁO CÁO GIÁM SÁT AN TOÀN LAO ĐỘNG (HSE)",
        organization_name=(cfg.organization_name or "").strip()[:140],
        site_name=(cfg.site_name or "").strip()[:140],
        prepared_by=(cfg.prepared_by or "").strip()[:100],
        footer_note=(cfg.footer_note or "").strip()[:300],
        filename_prefix=sanitize_filename_prefix(cfg.filename_prefix),
        header_bg_color=sanitize_hex_color(cfg.header_bg_color, "#1E3A8A"),
        header_text_color=sanitize_hex_color(cfg.header_text_color, "#FFFFFF"),
        sheet_summary_name=sheet_summary,
        sheet_details_name=sheet_details,
        sheet_stats_name=sheet_stats,
        include_summary_sheet=bool(cfg.include_summary_sheet),
        include_stats_sheet=bool(cfg.include_stats_sheet),
        include_images=bool(cfg.include_images),
        thumbnail_max_width=max(60, min(int(cfg.thumbnail_max_width), 320)),
        thumbnail_max_height=max(40, min(int(cfg.thumbnail_max_height), 240)),
        timestamp_format=(cfg.timestamp_format or "%Y-%m-%d %H:%M:%S").strip()[:40],
        period_labels=merged_periods,
        status_labels=merged_statuses,
        columns=normalized_cols,
    )


def normalize_telegram_template(cfg: TelegramTemplateConfig) -> TelegramTemplateConfig:
    """Chuẩn hóa cấu hình mẫu tin nhắn cảnh báo Telegram."""
    defaults = TelegramTemplateConfig()
    return TelegramTemplateConfig(
        system_name=cfg.system_name.strip()[:100] or defaults.system_name,
        timestamp_format=(cfg.timestamp_format or defaults.timestamp_format).strip()[:40],
        violation_template=(cfg.violation_template or "").strip() or defaults.violation_template,
        test_message_template=(cfg.test_message_template or "").strip()
        or defaults.test_message_template,
        severity_violation_header=(cfg.severity_violation_header or "").strip()
        or defaults.severity_violation_header,
        severity_violation_badge=(cfg.severity_violation_badge or "").strip()
        or defaults.severity_violation_badge,
        severity_violation_note=(cfg.severity_violation_note or "").strip()
        or defaults.severity_violation_note,
        severity_hazard_header=(cfg.severity_hazard_header or "").strip()
        or defaults.severity_hazard_header,
        severity_hazard_badge=(cfg.severity_hazard_badge or "").strip()
        or defaults.severity_hazard_badge,
        severity_hazard_note=(cfg.severity_hazard_note or "").strip()
        or defaults.severity_hazard_note,
        severity_notice_header=(cfg.severity_notice_header or "").strip()
        or defaults.severity_notice_header,
        severity_notice_badge=(cfg.severity_notice_badge or "").strip()
        or defaults.severity_notice_badge,
        severity_notice_note=(cfg.severity_notice_note or "").strip()
        or defaults.severity_notice_note,
        track_line_format=cfg.track_line_format
        if cfg.track_line_format is not None
        else defaults.track_line_format,
    )


def _safe_substitute(template: str, variables: Dict[str, str]) -> str:
    """Thay thế các biến `{key}` an toàn bằng regex, không bao giờ gây KeyError/ValueError."""
    def _replace(match: re.Match[str]) -> str:
        key = match.group(1)
        if key in variables:
            return variables[key]
        return match.group(0)

    return _PLACEHOLDER_RE.sub(_replace, template)


def classify_violation_severity(violation_type: str, vn_label: str) -> str:
    """Phân loại mức độ nghiêm trọng của sự cố ('violation', 'hazard', hoặc 'notice')."""
    low_label = vn_label.lower()
    low_type = str(violation_type or "").lower()
    if low_type.startswith("relation_") or any(
        k in low_label
        for k in [
            "nguy cơ",
            "tiếp cận",
            "điểm mù",
            "cắt ngang",
            "dưới vật",
            "chưa chốt",
            "chưa móc",
            "điện thoại",
        ]
    ):
        return "hazard"
    if any(k in low_label for k in ["găng tay", "ủng", "kính"]):
        return "notice"
    return "violation"


def render_telegram_violation_message(
    template_cfg: TelegramTemplateConfig,
    violation_type: str,
    confidence: float,
    camera_id: str = "CAM-01",
    camera_name: str = "Khu vực chính",
    track_id: Optional[int] = None,
    now: Optional[datetime] = None,
) -> str:
    """Render nội dung tin nhắn HTML Telegram cảnh báo vi phạm từ cấu hình mẫu."""
    cfg = normalize_telegram_template(template_cfg)
    vn_label = get_violation_vietnamese_label(violation_type)
    severity = classify_violation_severity(violation_type, vn_label)

    if severity == "hazard":
        header = cfg.severity_hazard_header
        badge = cfg.severity_hazard_badge
        action_note = cfg.severity_hazard_note
    elif severity == "notice":
        header = cfg.severity_notice_header
        badge = cfg.severity_notice_badge
        action_note = cfg.severity_notice_note
    else:
        header = cfg.severity_violation_header
        badge = cfg.severity_violation_badge
        action_note = cfg.severity_violation_note

    safe_vn_label = html.escape(vn_label)
    safe_code = html.escape(str(violation_type or ""))
    safe_cam_id = html.escape(str(camera_id or "CAM-01"))
    safe_cam_name = html.escape(str(camera_name or "Khu vực chính"))
    safe_system = html.escape(cfg.system_name)
    conf_str = f"{float(confidence) * 100:.1f}%"
    ts_str = safe_strftime(now or datetime.now(), cfg.timestamp_format, "%d/%m/%Y %H:%M:%S")

    track_id_str = f"#{track_id}" if track_id is not None else "N/A"
    track_line = (
        _safe_substitute(cfg.track_line_format, {"track_id": html.escape(str(track_id))})
        if track_id is not None
        else ""
    )

    variables = {
        "header": header,
        "severity_badge": badge,
        "violation_title": f"{badge} {safe_vn_label.upper()}".strip(),
        "violation_label": safe_vn_label,
        "violation_code": safe_code,
        "camera_id": safe_cam_id,
        "camera_name": safe_cam_name,
        "confidence": conf_str,
        "track_id": html.escape(track_id_str),
        "track_line": track_line,
        "timestamp": html.escape(ts_str),
        "system_name": safe_system,
        "action_note": action_note,
    }
    return _safe_substitute(cfg.violation_template, variables)


def render_telegram_test_message(
    template_cfg: TelegramTemplateConfig,
    now: Optional[datetime] = None,
) -> str:
    """Render nội dung tin nhắn HTML Telegram kiểm tra kết nối từ cấu hình mẫu."""
    cfg = normalize_telegram_template(template_cfg)
    ts_str = safe_strftime(now or datetime.now(), cfg.timestamp_format, "%d/%m/%Y %H:%M:%S")
    variables = {
        "system_name": html.escape(cfg.system_name),
        "timestamp": html.escape(ts_str),
    }
    return _safe_substitute(cfg.test_message_template, variables)


class TemplateConfigService:
    """Quản lý đọc/ghi cấu hình mẫu báo cáo và mẫu Telegram trong `configs/templates.json`."""

    def __init__(self, config_path: Optional[Path] = None) -> None:
        env_path = os.getenv("TEMPLATES_CONFIG_PATH", "").strip()
        self.config_path = Path(
            config_path
            if config_path is not None
            else (
                Path(env_path)
                if env_path
                else PROJECT_ROOT / "configs" / "templates.json"
            )
        ).resolve()
        self._lock = threading.Lock()
        self._cached_bundle: Optional[TemplatesBundle] = None
        self._cached_mtime: float = -1.0

    def get_defaults(self) -> TemplatesBundle:
        """Trả về bộ mẫu mặc định nguyên bản của hệ thống."""
        return TemplatesBundle()

    def get_templates(self) -> TemplatesBundle:
        """Đọc cấu hình mẫu hiện hành (có bộ nhớ đệm kiểm tra mtime để tránh đọc đĩa liên tục)."""
        with self._lock:
            if not self.config_path.exists():
                return self.get_defaults()
            try:
                mtime = self.config_path.stat().st_mtime
                if self._cached_bundle is not None and mtime == self._cached_mtime:
                    return self._cached_bundle.model_copy(deep=True)
                with self.config_path.open("r", encoding="utf-8") as fh:
                    raw = json.load(fh)
                bundle = TemplatesBundle(
                    report=normalize_report_template(
                        ReportTemplateConfig(**(raw.get("report") or {}))
                    ),
                    telegram=normalize_telegram_template(
                        TelegramTemplateConfig(**(raw.get("telegram") or {}))
                    ),
                )
                self._cached_bundle = bundle
                self._cached_mtime = mtime
                return bundle.model_copy(deep=True)
            except Exception as exc:
                logger.error("Lỗi khi đọc tệp mẫu %s: %s", self.config_path, exc)
                return self.get_defaults()

    def _write_bundle(self, bundle: TemplatesBundle) -> None:
        """Ghi nguyên tử bộ cấu hình mẫu ra tệp JSON."""
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self.config_path.with_suffix(".json.tmp")
        with tmp_path.open("w", encoding="utf-8") as fh:
            json.dump(bundle.model_dump(), fh, ensure_ascii=False, indent=2)
        os.replace(tmp_path, self.config_path)
        self._cached_bundle = bundle.model_copy(deep=True)
        self._cached_mtime = self.config_path.stat().st_mtime

    def update_templates(
        self,
        report: Optional[ReportTemplateConfig] = None,
        telegram: Optional[TelegramTemplateConfig] = None,
    ) -> Tuple[TemplatesBundle, TemplatesBundle]:
        """Cập nhật một phần hoặc toàn bộ bộ mẫu (trả về `(updated, previous)`)."""
        with self._lock:
            previous = self._load_unlocked()
            next_report = (
                normalize_report_template(report)
                if report is not None
                else previous.report.model_copy(deep=True)
            )
            next_telegram = (
                normalize_telegram_template(telegram)
                if telegram is not None
                else previous.telegram.model_copy(deep=True)
            )
            updated = TemplatesBundle(report=next_report, telegram=next_telegram)
            self._write_bundle(updated)
            logger.info("Đã cập nhật cấu hình mẫu báo cáo & Telegram tại %s.", self.config_path)
            return updated.model_copy(deep=True), previous.model_copy(deep=True)

    def reset_templates(self, section: str = "all") -> Tuple[TemplatesBundle, TemplatesBundle]:
        """Khôi phục mẫu báo cáo, mẫu Telegram hoặc cả hai về mặc định."""
        sec = (section or "all").strip().lower()
        defaults = self.get_defaults()
        with self._lock:
            previous = self._load_unlocked()
            if sec == "report":
                updated = TemplatesBundle(
                    report=defaults.report,
                    telegram=previous.telegram.model_copy(deep=True),
                )
            elif sec == "telegram":
                updated = TemplatesBundle(
                    report=previous.report.model_copy(deep=True),
                    telegram=defaults.telegram,
                )
            else:
                updated = defaults
            self._write_bundle(updated)
            logger.info("Đã khôi phục cấu hình mẫu (%s) về mặc định.", sec)
            return updated.model_copy(deep=True), previous.model_copy(deep=True)

    def _load_unlocked(self) -> TemplatesBundle:
        """Đọc cấu hình mẫu khi đã giữ `_lock`."""
        if not self.config_path.exists():
            return self.get_defaults()
        try:
            with self.config_path.open("r", encoding="utf-8") as fh:
                raw = json.load(fh)
            return TemplatesBundle(
                report=normalize_report_template(
                    ReportTemplateConfig(**(raw.get("report") or {}))
                ),
                telegram=normalize_telegram_template(
                    TelegramTemplateConfig(**(raw.get("telegram") or {}))
                ),
            )
        except Exception:
            return self.get_defaults()


_template_service: Optional[TemplateConfigService] = None


def get_template_service() -> TemplateConfigService:
    """Trả về singleton TemplateConfigService dùng chung toàn ứng dụng."""
    global _template_service
    if _template_service is None:
        _template_service = TemplateConfigService()
    return _template_service
