"""Pydantic models cho cấu hình Mẫu Xuất Báo Cáo & Mẫu Tin Nhắn Cảnh Báo Telegram."""

from __future__ import annotations

from typing import Dict, List, Optional

from pydantic import BaseModel, Field


DEFAULT_REPORT_COLUMNS: List[Dict[str, object]] = [
    {"key": "id", "label": "Mã sự kiện", "enabled": True},
    {"key": "timestamp", "label": "Thời gian vi phạm", "enabled": True},
    {"key": "camera", "label": "Camera / Khu vực", "enabled": True},
    {"key": "type_code", "label": "Loại vi phạm (Mã)", "enabled": True},
    {"key": "label", "label": "Tên vi phạm", "enabled": True},
    {"key": "confidence", "label": "Độ tin cậy (%)", "enabled": True},
    {"key": "status", "label": "Trạng thái xử lý", "enabled": True},
    {"key": "notes", "label": "Ghi chú xử lý", "enabled": False},
    {"key": "updated_by", "label": "Người xử lý", "enabled": False},
    {"key": "snapshot_image", "label": "Ảnh Minh Chứng", "enabled": True},
    {"key": "snapshot_url", "label": "Đường dẫn ảnh", "enabled": True},
]

VALID_REPORT_COLUMN_KEYS = {str(col["key"]) for col in DEFAULT_REPORT_COLUMNS}

DEFAULT_PERIOD_LABELS: Dict[str, str] = {
    "today": "Ca trực hôm nay (24h)",
    "week": "Tuần hiện tại (7 ngày)",
    "month": "Báo cáo tháng (30 ngày)",
    "all": "Toàn bộ nhật ký",
}

DEFAULT_STATUS_LABELS: Dict[str, str] = {
    "Pending": "Chờ xử lý",
    "Reminded": "Đã nhắc nhở",
    "Penalized": "Đã lập biên bản",
    "False Positive": "Báo giả",
}

DEFAULT_TELEGRAM_VIOLATION_TEMPLATE = (
    "{header}\n"
    "━━━━━━━━━━━━━━━━━━━━━━\n"
    "📌 <b>Nội dung:</b> {violation_title}\n"
    "📍 <b>Khu vực:</b> {camera_name} (<code>{camera_id}</code>)\n"
    "🎯 <b>Độ tin cậy:</b> <code>{confidence}</code>{track_line}\n"
    "⏰ <b>Thời gian:</b> <code>{timestamp}</code>\n"
    "🏢 <b>Hệ thống:</b> {system_name}\n"
    "━━━━━━━━━━━━━━━━━━━━━━\n"
    "{action_note}"
)

DEFAULT_TELEGRAM_TEST_TEMPLATE = (
    "🔔 <b>{system_name} - KIỂM TRA KẾT NỐI</b>\n"
    "━━━━━━━━━━━━━━━━━━━━━━\n"
    "✅ <b>Trạng thái:</b> Kết nối Telegram Bot thành công!\n"
    "⏰ <b>Thời gian:</b> <code>{timestamp}</code>\n"
    "🏢 <b>Hệ thống:</b> {system_name}\n"
    "━━━━━━━━━━━━━━━━━━━━━━\n"
    "👉 <i>Hệ thống đã sẵn sàng gửi cảnh báo vi phạm PPE tự động kèm ảnh chụp camera!</i>"
)

TELEGRAM_PLACEHOLDERS_SPEC: List[Dict[str, str]] = [
    {
        "token": "{header}",
        "label": "Tiêu đề theo mức độ",
        "example": "🔴 PHÁT HIỆN VI PHẠM QUY ĐỊNH AN TOÀN",
    },
    {
        "token": "{severity_badge}",
        "label": "Nhãn mức độ",
        "example": "🚨 [VI PHẠM]",
    },
    {
        "token": "{violation_title}",
        "label": "Nhãn + Tên vi phạm (IN HOA)",
        "example": "🚨 [VI PHẠM] KHÔNG ĐỘI MŨ BẢO HỘ",
    },
    {
        "token": "{violation_label}",
        "label": "Tên vi phạm (Tiếng Việt)",
        "example": "Không đội mũ bảo hộ",
    },
    {
        "token": "{violation_code}",
        "label": "Mã kỹ thuật vi phạm",
        "example": "no-helmet",
    },
    {
        "token": "{camera_id}",
        "label": "Mã kênh Camera",
        "example": "CAM-01",
    },
    {
        "token": "{camera_name}",
        "label": "Tên khu vực / Camera",
        "example": "Sàn Thi Công Khu A",
    },
    {
        "token": "{confidence}",
        "label": "Độ tin cậy (%)",
        "example": "92.5%",
    },
    {
        "token": "{track_id}",
        "label": "Mã đối tượng (Track ID)",
        "example": "#12",
    },
    {
        "token": "{track_line}",
        "label": "Dòng đối tượng (tự ẩn nếu không có)",
        "example": "🔹 Đối tượng: #12",
    },
    {
        "token": "{timestamp}",
        "label": "Thời điểm phát hiện",
        "example": "14/12/2026 22:30:15",
    },
    {
        "token": "{system_name}",
        "label": "Tên hệ thống / Công trường",
        "example": "AI Safety Monitor (YOLO11s)",
    },
    {
        "token": "{action_note}",
        "label": "Khuyến nghị xử lý theo mức độ",
        "example": "👉 Yêu cầu dừng thao tác ngay lập tức...",
    },
]


class ReportColumnConfig(BaseModel):
    """Cấu hình một cột dữ liệu trong bảng báo cáo vi phạm."""

    key: str = Field(..., min_length=1, max_length=40)
    label: str = Field(..., min_length=1, max_length=64)
    enabled: bool = True


class ReportTemplateConfig(BaseModel):
    """Cấu hình toàn diện mẫu xuất báo cáo (Excel .xlsx, gói .zip và .csv)."""

    report_title: str = Field(
        default="BÁO CÁO GIÁM SÁT AN TOÀN LAO ĐỘNG (HSE)",
        min_length=1,
        max_length=140,
    )
    organization_name: str = Field(
        default="AI Safety Monitor — Ban An Toàn Lao Động",
        max_length=140,
    )
    site_name: str = Field(
        default="Công Trường Thi Công Chính",
        max_length=140,
    )
    prepared_by: str = Field(
        default="Phòng Quản Lý An Toàn (HSE)",
        max_length=100,
    )
    footer_note: str = Field(
        default="Báo cáo được tổng hợp tự động từ hệ thống giám sát AI Safety Monitor (YOLO11 Real-time).",
        max_length=300,
    )
    filename_prefix: str = Field(default="baocao_vipham", min_length=1, max_length=48)
    header_bg_color: str = Field(default="#1E3A8A", max_length=16)
    header_text_color: str = Field(default="#FFFFFF", max_length=16)
    sheet_summary_name: str = Field(default="Tổng Quan", min_length=1, max_length=31)
    sheet_details_name: str = Field(default="Chi Tiết Vi Phạm", min_length=1, max_length=31)
    sheet_stats_name: str = Field(default="Thống Kê Theo Lỗi", min_length=1, max_length=31)
    include_summary_sheet: bool = True
    include_stats_sheet: bool = True
    include_images: bool = True
    thumbnail_max_width: int = Field(default=140, ge=60, le=320)
    thumbnail_max_height: int = Field(default=86, ge=40, le=240)
    timestamp_format: str = Field(default="%Y-%m-%d %H:%M:%S", min_length=2, max_length=40)
    period_labels: Dict[str, str] = Field(default_factory=lambda: dict(DEFAULT_PERIOD_LABELS))
    status_labels: Dict[str, str] = Field(default_factory=lambda: dict(DEFAULT_STATUS_LABELS))
    columns: List[ReportColumnConfig] = Field(
        default_factory=lambda: [ReportColumnConfig(**c) for c in DEFAULT_REPORT_COLUMNS]
    )


class TelegramTemplateConfig(BaseModel):
    """Cấu hình mẫu tin nhắn cảnh báo & kiểm tra kết nối qua Telegram Bot."""

    system_name: str = Field(
        default="AI Safety Monitor (YOLO11s)",
        min_length=1,
        max_length=100,
    )
    timestamp_format: str = Field(default="%d/%m/%Y %H:%M:%S", min_length=2, max_length=40)
    violation_template: str = Field(
        default=DEFAULT_TELEGRAM_VIOLATION_TEMPLATE,
        min_length=5,
        max_length=2000,
    )
    test_message_template: str = Field(
        default=DEFAULT_TELEGRAM_TEST_TEMPLATE,
        min_length=5,
        max_length=2000,
    )
    severity_violation_header: str = Field(
        default="🔴 <b>PHÁT HIỆN VI PHẠM QUY ĐỊNH AN TOÀN</b>",
        max_length=200,
    )
    severity_violation_badge: str = Field(default="🚨 [VI PHẠM]", max_length=60)
    severity_violation_note: str = Field(
        default="👉 <i>Yêu cầu dừng thao tác ngay lập tức và chấn chỉnh an toàn lao động!</i>",
        max_length=300,
    )
    severity_hazard_header: str = Field(
        default="🟠 <b>CẢNH BÁO NGUY CƠ AN TOÀN LAO ĐỘNG</b>",
        max_length=200,
    )
    severity_hazard_badge: str = Field(default="⚠️ [NGUY CƠ]", max_length=60)
    severity_hazard_note: str = Field(
        default="👉 <i>Cảnh báo rủi ro tương tác! Điều tiết giao thông hoặc cảnh giới công trường ngay!</i>",
        max_length=300,
    )
    severity_notice_header: str = Field(
        default="🔵 <b>NHẮC NHỞ TRANG BỊ BẢO HỘ</b>",
        max_length=200,
    )
    severity_notice_badge: str = Field(default="ℹ️ [NHẮC NHỞ]", max_length=60)
    severity_notice_note: str = Field(
        default="👉 <i>Vui lòng nhắc nhở công nhân trang bị đầy đủ PPE bổ trợ!</i>",
        max_length=300,
    )
    track_line_format: str = Field(
        default="\n🔹 <b>Đối tượng:</b> #{track_id}",
        max_length=120,
    )


class TemplatesBundle(BaseModel):
    """Gói cấu hình đồng bộ gồm mẫu xuất báo cáo và mẫu tin nhắn Telegram."""

    report: ReportTemplateConfig = Field(default_factory=ReportTemplateConfig)
    telegram: TelegramTemplateConfig = Field(default_factory=TelegramTemplateConfig)


class TemplatesUpdateRequest(BaseModel):
    """Yêu cầu cập nhật một phần hoặc toàn bộ mẫu báo cáo & mẫu Telegram."""

    report: Optional[ReportTemplateConfig] = None
    telegram: Optional[TelegramTemplateConfig] = None


class TemplatesResetRequest(BaseModel):
    """Yêu cầu khôi phục mẫu về cấu hình mặc định."""

    section: str = Field(default="all", description="'all', 'report' hoặc 'telegram'")


class TelegramPreviewRequest(BaseModel):
    """Yêu cầu xem trước hoặc gửi thử tin nhắn Telegram theo mẫu đang chỉnh sửa."""

    telegram: Optional[TelegramTemplateConfig] = None
    mode: str = Field(default="violation", description="'violation' hoặc 'test'")
    violation_type: str = Field(default="no-helmet")
    confidence: float = Field(default=0.925, ge=0.0, le=1.0)
    camera_id: str = Field(default="CAM-01")
    camera_name: str = Field(default="Sàn Thi Công Khu A")
    track_id: Optional[int] = Field(default=12)


class ReportPreviewExportRequest(BaseModel):
    """Yêu cầu xuất thử tệp báo cáo bằng cấu hình mẫu đang chỉnh sửa."""

    report: Optional[ReportTemplateConfig] = None
    period: str = Field(default="all")
    format: str = Field(default="excel")
