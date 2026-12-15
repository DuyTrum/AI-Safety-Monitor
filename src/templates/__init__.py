"""Module Quản lý Mẫu Xuất Báo Cáo & Mẫu Tin Nhắn Cảnh Báo Telegram."""

from src.templates.models import (
    DEFAULT_REPORT_COLUMNS,
    ReportColumnConfig,
    ReportTemplateConfig,
    TELEGRAM_PLACEHOLDERS_SPEC,
    TelegramTemplateConfig,
    TemplatesBundle,
)
from src.templates.router import router, set_report_preview_data_provider
from src.templates.service import (
    TemplateConfigService,
    get_template_service,
    render_telegram_test_message,
    render_telegram_violation_message,
)

__all__ = [
    "DEFAULT_REPORT_COLUMNS",
    "ReportColumnConfig",
    "ReportTemplateConfig",
    "TELEGRAM_PLACEHOLDERS_SPEC",
    "TelegramTemplateConfig",
    "TemplatesBundle",
    "TemplateConfigService",
    "get_template_service",
    "render_telegram_test_message",
    "render_telegram_violation_message",
    "router",
    "set_report_preview_data_provider",
]
