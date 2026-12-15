"""Violation report generator module.

Hỗ trợ trích xuất báo cáo vi phạm an toàn lao động theo mẫu tùy biến của Quản trị viên:
- Excel (.xlsx) với tiêu đề đơn vị, màu chủ đạo, danh sách cột tùy biến và nhúng ảnh snapshot.
- Gói CSV + Ảnh (.zip) chứa tệp CSV UTF-8 và thư mục images/ ảnh minh chứng.
- CSV thuần (.csv) tương thích UTF-8 BOM.
"""

from __future__ import annotations

import io
import logging
import os
import zipfile
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
from openpyxl.drawing.image import Image as XLImage
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from PIL import Image as PILImage

from src.templates.models import ReportColumnConfig, ReportTemplateConfig
from src.templates.service import (
    get_template_service,
    normalize_report_template,
    safe_strftime,
)
from src.utils.snapshot import SNAPSHOT_BASE_DIR
from src.utils.text_utils import (
    VIOLATION_VIETNAMESE_LABELS,
    get_violation_vietnamese_label,
)

logger = logging.getLogger("ReportGenerator")

REPORTS_DIR = os.path.abspath("data/reports")

EXCEL_DETAIL_COLUMNS = [
    "Mã sự kiện",
    "Thời gian vi phạm",
    "Camera / Khu vực",
    "Loại vi phạm (Mã)",
    "Tên vi phạm",
    "Độ tin cậy (%)",
    "Trạng thái xử lý",
    "Ảnh Minh Chứng",
    "Đường dẫn ảnh",
]


def ensure_reports_dir() -> str:
    """Đảm bảo thư mục lưu báo cáo tồn tại."""
    os.makedirs(REPORTS_DIR, exist_ok=True)
    return REPORTS_DIR


def resolve_snapshot_filepath(snapshot_url: Optional[str]) -> Optional[str]:
    """Ánh xạ an toàn URL snapshot (/static/snapshots/...) sang đường dẫn tệp trên đĩa.

    Chặn hoàn toàn Path Traversal ngoài SNAPSHOT_BASE_DIR.
    """
    if not snapshot_url or str(snapshot_url).strip() in ("", "N/A", "None"):
        return None

    raw = str(snapshot_url).strip()
    real_base = os.path.realpath(SNAPSHOT_BASE_DIR)
    static_prefix = "/static/snapshots/"

    if raw.startswith(static_prefix):
        rel_path = raw[len(static_prefix):].lstrip("/\\")
        candidate = os.path.realpath(os.path.join(real_base, rel_path))
    else:
        candidate = os.path.realpath(raw)

    try:
        if os.path.commonpath([real_base, candidate]) != real_base:
            return None
    except ValueError:
        return None

    return candidate if os.path.isfile(candidate) else None


def _prepare_excel_thumbnail(
    image_path: str, max_size: Tuple[int, int] = (140, 86)
) -> Optional[Tuple[io.BytesIO, int, int]]:
    """Tạo ảnh thumbnail JPEG nhẹ trong RAM để nhúng vào ô Excel."""
    try:
        with PILImage.open(image_path) as img:
            rgb_img = img.convert("RGB")
            resampling = getattr(PILImage, "Resampling", PILImage).LANCZOS
            rgb_img.thumbnail(max_size, resampling)
            w, h = rgb_img.size
            buf = io.BytesIO()
            rgb_img.save(buf, format="JPEG", quality=85)
            buf.seek(0)
            return buf, w, h
    except Exception as exc:
        logger.warning("Không thể đọc ảnh snapshot '%s' để nhúng Excel: %s", image_path, exc)
        return None


def _hex_no_hash(color: str, fallback: str) -> str:
    """Loại bỏ ký tự `#` đầu mã màu hex cho OpenPyXL."""
    cleaned = str(color or "").strip().lstrip("#").upper()
    return cleaned if len(cleaned) == 6 else fallback


def _style_table_region(
    ws,
    header_row: int,
    last_data_row: int,
    num_cols: int,
    header_bg_hex: str,
    header_text_hex: str,
    min_col_widths: Optional[Dict[int, float]] = None,
) -> None:
    """Định dạng tiêu đề bảng, viền mỏng và căn chỉnh độ rộng cột cho sheet Excel."""
    header_fill = PatternFill(
        start_color=header_bg_hex, end_color=header_bg_hex, fill_type="solid"
    )
    header_font = Font(name="Calibri", size=11, bold=True, color=header_text_hex)
    body_font = Font(name="Calibri", size=10, color="0F172A")
    thin_side = Side(style="thin", color="CBD5E1")
    cell_border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)

    ws.freeze_panes = f"A{header_row + 1}"
    ws.row_dimensions[header_row].height = 26

    for row_idx in range(header_row, max(header_row, last_data_row) + 1):
        for col_idx in range(1, num_cols + 1):
            cell = ws.cell(row=row_idx, column=col_idx)
            cell.border = cell_border
            if row_idx == header_row:
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            else:
                cell.font = body_font
                cell.alignment = Alignment(vertical="center", wrap_text=True)

    for col_idx in range(1, num_cols + 1):
        col_letter = get_column_letter(col_idx)
        max_len = 12.0
        for row_idx in range(header_row, max(header_row, last_data_row) + 1):
            val = ws.cell(row=row_idx, column=col_idx).value
            if val is not None:
                max_len = max(max_len, min(float(len(str(val)) + 3), 42.0))
        if min_col_widths and col_idx in min_col_widths:
            max_len = max(max_len, min_col_widths[col_idx])
        ws.column_dimensions[col_letter].width = max_len


def _apply_sheet_banner(
    ws,
    title: str,
    subtitle: str,
    num_cols: int,
    header_bg_hex: str,
    header_text_hex: str,
) -> int:
    """Vẽ băng tiêu đề báo cáo đầu sheet và trả về chỉ số dòng header bảng dữ liệu (1-based)."""
    span_cols = max(2, num_cols)
    end_col_letter = get_column_letter(span_cols)

    ws.merge_cells(f"A1:{end_col_letter}1")
    title_cell = ws["A1"]
    title_cell.value = title
    title_cell.fill = PatternFill(
        start_color=header_bg_hex, end_color=header_bg_hex, fill_type="solid"
    )
    title_cell.font = Font(name="Calibri", size=13, bold=True, color=header_text_hex)
    title_cell.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 30

    ws.merge_cells(f"A2:{end_col_letter}2")
    sub_cell = ws["A2"]
    sub_cell.value = subtitle
    sub_cell.fill = PatternFill(start_color="F1F5F9", end_color="F1F5F9", fill_type="solid")
    sub_cell.font = Font(name="Calibri", size=10, italic=True, color="334155")
    sub_cell.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[2].height = 22

    # Dòng 3 trống nhẹ, dòng 4 là header bảng
    ws.row_dimensions[3].height = 8
    return 4


def _append_footer_note(ws, footer_note: str, after_row: int, num_cols: int) -> None:
    """Ghi chú thích chân trang cuối sheet Excel nếu được cấu hình."""
    clean_note = (footer_note or "").strip()
    if not clean_note:
        return
    note_row = after_row + 2
    span_cols = max(2, num_cols)
    end_col_letter = get_column_letter(span_cols)
    ws.merge_cells(f"A{note_row}:{end_col_letter}{note_row}")
    cell = ws.cell(row=note_row, column=1, value=clean_note)
    cell.font = Font(name="Calibri", size=9, italic=True, color="475569")
    cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
    ws.row_dimensions[note_row].height = 22


def _build_row_by_columns(
    canonical_record: Dict[str, Any],
    active_columns: List[ReportColumnConfig],
) -> Dict[str, Any]:
    """Ánh xạ bản ghi vi phạm chuẩn sang các cột đã bật kèm tiêu đề tùy biến."""
    return {col.label: canonical_record.get(col.key, "") for col in active_columns}


def generate_violation_report(
    violations_data: List[Dict[str, Any]],
    stats_data: Dict[str, Any],
    period: str = "today",
    file_format: str = "excel",
    template_config: Optional[ReportTemplateConfig] = None,
) -> Dict[str, str]:
    """Tạo báo cáo vi phạm an toàn kèm ảnh minh chứng dựa trên mẫu xuất báo cáo đang áp dụng.

    Args:
        violations_data: Danh sách các dict vi phạm từ Database.
        stats_data: Thống kê tổng quan từ Database.
        period: Thời gian lọc ('today', 'week', 'month', 'all').
        file_format: Định dạng tệp ('excel', 'zip'/'csv_zip', hoặc 'csv').
        template_config: Cấu hình mẫu báo cáo tùy chọn (nếu None sẽ đọc mẫu đã lưu).

    Returns:
        Dict chứa 'file_path' và 'filename'.
    """
    ensure_reports_dir()
    cfg = normalize_report_template(
        template_config
        if template_config is not None
        else get_template_service().get_templates().report
    )
    active_columns = [c for c in cfg.columns if c.enabled]
    column_labels = [c.label for c in active_columns]
    image_col_cfg = next((c for c in active_columns if c.key == "snapshot_image"), None)

    now = datetime.now()
    timestamp_str = now.strftime("%Y%m%d_%H%M%S")
    fmt = (file_format or "excel").lower().strip()
    period_label = cfg.period_labels.get(period, period.upper())
    prefix = cfg.filename_prefix

    # Lọc dữ liệu theo period (chuẩn hóa timezone về naive local time)
    canonical_rows: List[Dict[str, Any]] = []
    resolved_paths: List[Optional[str]] = []

    for item in violations_data:
        try:
            item_dt = datetime.fromisoformat(str(item["timestamp"]).replace("Z", "+00:00"))
            if item_dt.tzinfo is not None:
                item_dt = item_dt.astimezone().replace(tzinfo=None)
        except Exception:
            item_dt = now

        if period == "today" and item_dt.date() != now.date():
            continue
        elif period == "week" and (now - item_dt).days > 7:
            continue
        elif period == "month" and (now - item_dt).days > 30:
            continue

        cam_name = item.get("camera_name", "Camera 01")
        cam_id = item.get("camera_id", "CAM-01")
        snap_url = item.get("snapshot_url") or "N/A"
        snap_file = resolve_snapshot_filepath(snap_url)
        resolved_paths.append(snap_file)

        raw_status = str(item.get("status") or "Pending")
        display_status = cfg.status_labels.get(raw_status, raw_status)
        v_type = str(item.get("type") or "")

        canonical_rows.append(
            {
                "id": item.get("id", ""),
                "timestamp": safe_strftime(item_dt, cfg.timestamp_format, "%Y-%m-%d %H:%M:%S"),
                "camera": f"{cam_name} ({cam_id})",
                "type_code": v_type,
                "label": get_violation_vietnamese_label(v_type),
                "confidence": round(float(item.get("confidence", 0)) * 100, 1),
                "status": display_status,
                "notes": str(item.get("notes") or ""),
                "updated_by": str(item.get("updated_by_username") or ""),
                "snapshot_image": (
                    "Có ảnh đính kèm"
                    if (snap_file and cfg.include_images)
                    else ("Không nhúng ảnh" if snap_file else "Không có ảnh")
                ),
                "snapshot_url": snap_url,
            }
        )

    mapped_rows = [_build_row_by_columns(rec, active_columns) for rec in canonical_rows]
    df_details = (
        pd.DataFrame(mapped_rows, columns=column_labels)
        if mapped_rows
        else pd.DataFrame(columns=column_labels)
    )

    if fmt == "csv":
        filename = f"{prefix}_{period}_{timestamp_str}.csv"
        file_path = os.path.join(REPORTS_DIR, filename)
        df_details.to_csv(file_path, index=False, encoding="utf-8-sig")
        logger.info("Đã xuất báo cáo CSV: %s", file_path)
        return {"file_path": file_path, "filename": filename}

    if fmt in ("zip", "csv_zip"):
        filename = f"{prefix}_{period}_{timestamp_str}.zip"
        file_path = os.path.join(REPORTS_DIR, filename)
        zip_rows: List[Dict[str, Any]] = []
        image_entries: Dict[str, str] = {}
        try:
            for rec, snap_file in zip(canonical_rows, resolved_paths):
                rec_copy = dict(rec)
                if snap_file and cfg.include_images:
                    safe_id = "".join(
                        ch if ch.isalnum() or ch in ("-", "_") else "_"
                        for ch in str(rec_copy.get("id") or "evt")
                    )
                    arc_name = f"images/{safe_id}_{os.path.basename(snap_file)}"
                    image_entries[arc_name] = snap_file
                    rec_copy["snapshot_image"] = arc_name
                zip_rows.append(_build_row_by_columns(rec_copy, active_columns))

            df_zip = (
                pd.DataFrame(zip_rows, columns=column_labels)
                if zip_rows
                else pd.DataFrame(columns=column_labels)
            )
            csv_bytes = df_zip.to_csv(index=False, encoding="utf-8-sig").encode("utf-8-sig")

            with zipfile.ZipFile(file_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                zf.writestr(f"{prefix}_{period}.csv", csv_bytes)
                for arc_name, src_img_path in image_entries.items():
                    zf.write(src_img_path, arcname=arc_name)

            logger.info(
                "Đã xuất gói báo cáo CSV + %d ảnh (.zip): %s",
                len(image_entries),
                file_path,
            )
            return {"file_path": file_path, "filename": filename}
        except Exception as exc:
            if os.path.exists(file_path):
                try:
                    os.remove(file_path)
                except OSError:
                    pass
            logger.error("Lỗi xuất gói ZIP kèm ảnh (%s), chuyển sang CSV.", exc)
            filename_csv = f"{prefix}_{period}_{timestamp_str}.csv"
            file_path_csv = os.path.join(REPORTS_DIR, filename_csv)
            df_details.to_csv(file_path_csv, index=False, encoding="utf-8-sig")
            return {"file_path": file_path_csv, "filename": filename_csv}

    # Export Excel (.xlsx) theo mẫu tùy biến & nhúng ảnh snapshot vào Sheet chi tiết
    filename = f"{prefix}_{period}_{timestamp_str}.xlsx"
    file_path = os.path.join(REPORTS_DIR, filename)
    image_buffers: List[io.BytesIO] = []
    header_bg_hex = _hex_no_hash(cfg.header_bg_color, "1E3A8A")
    header_text_hex = _hex_no_hash(cfg.header_text_color, "FFFFFF")
    now_display = safe_strftime(now, cfg.timestamp_format, "%Y-%m-%d %H:%M:%S")
    subtitle_parts = [
        p
        for p in [
            cfg.organization_name,
            cfg.site_name,
            f"Kỳ: {period_label}",
            f"Xuất lúc: {now_display}",
        ]
        if p
    ]
    banner_subtitle = "  |  ".join(subtitle_parts)

    try:
        total_accumulated = stats_data.get(
            "alert_count", stats_data.get("total_violations", len(violations_data))
        )
        embedded_count = sum(1 for p in resolved_paths if p is not None)

        with pd.ExcelWriter(file_path, engine="openpyxl") as writer:
            # Sheet 1: Tổng quan Thống kê (tùy chọn bật/tắt)
            if cfg.include_summary_sheet:
                summary_info = [
                    {"Chỉ số": "Tiêu đề báo cáo", "Giá trị": cfg.report_title},
                    {"Chỉ số": "Đơn vị / Dự án", "Giá trị": cfg.organization_name or "—"},
                    {"Chỉ số": "Công trường / Khu vực", "Giá trị": cfg.site_name or "—"},
                    {"Chỉ số": "Bộ phận / Người lập", "Giá trị": cfg.prepared_by or "—"},
                    {"Chỉ số": "Ngày xuất báo cáo", "Giá trị": now_display},
                    {"Chỉ số": "Kỳ báo cáo", "Giá trị": period_label},
                    {"Chỉ số": "Tổng số vi phạm trong kỳ", "Giá trị": len(canonical_rows)},
                    {"Chỉ số": "Số sự cố có ảnh đính kèm", "Giá trị": embedded_count},
                    {
                        "Chỉ số": "Tỷ lệ tuân thủ hiện tại",
                        "Giá trị": f"{stats_data.get('compliance_rate', 100)}%",
                    },
                    {"Chỉ số": "Tổng số vi phạm tích lũy", "Giá trị": total_accumulated},
                ]
                df_summary = pd.DataFrame(summary_info)
                df_summary.to_excel(
                    writer,
                    sheet_name=cfg.sheet_summary_name,
                    index=False,
                    startrow=3,
                )
                ws_summary = writer.sheets[cfg.sheet_summary_name]
                hdr_row = _apply_sheet_banner(
                    ws_summary,
                    title=cfg.report_title,
                    subtitle=banner_subtitle,
                    num_cols=2,
                    header_bg_hex=header_bg_hex,
                    header_text_hex=header_text_hex,
                )
                last_sum_row = hdr_row + len(summary_info)
                _style_table_region(
                    ws_summary,
                    header_row=hdr_row,
                    last_data_row=last_sum_row,
                    num_cols=2,
                    header_bg_hex=header_bg_hex,
                    header_text_hex=header_text_hex,
                    min_col_widths={1: 34.0, 2: 46.0},
                )
                _append_footer_note(ws_summary, cfg.footer_note, last_sum_row, 2)

            # Sheet 2: Danh sách chi tiết vi phạm + Ảnh minh chứng nhúng trực tiếp
            df_export_details = df_details.copy()
            if image_col_cfg is not None and cfg.include_images:
                img_label = image_col_cfg.label
                for idx, snap_file in enumerate(resolved_paths):
                    if snap_file:
                        df_export_details.at[idx, img_label] = ""

            df_export_details.to_excel(
                writer,
                sheet_name=cfg.sheet_details_name,
                index=False,
                startrow=3,
            )
            ws_details = writer.sheets[cfg.sheet_details_name]
            det_hdr_row = _apply_sheet_banner(
                ws_details,
                title=f"{cfg.report_title} — {cfg.sheet_details_name}",
                subtitle=banner_subtitle,
                num_cols=len(column_labels),
                header_bg_hex=header_bg_hex,
                header_text_hex=header_text_hex,
            )
            last_det_row = det_hdr_row + len(df_export_details)

            min_widths: Dict[int, float] = {}
            img_col_idx: Optional[int] = None
            img_col_letter: Optional[str] = None
            if image_col_cfg is not None:
                img_col_idx = column_labels.index(image_col_cfg.label) + 1
                img_col_letter = get_column_letter(img_col_idx)
                min_widths[img_col_idx] = max(22.0, round(cfg.thumbnail_max_width / 6.5, 1))

            _style_table_region(
                ws_details,
                header_row=det_hdr_row,
                last_data_row=last_det_row,
                num_cols=len(column_labels),
                header_bg_hex=header_bg_hex,
                header_text_hex=header_text_hex,
                min_col_widths=min_widths,
            )

            thumb_max_size = (cfg.thumbnail_max_width, cfg.thumbnail_max_height)
            for row_offset, snap_file in enumerate(resolved_paths):
                excel_row = det_hdr_row + 1 + row_offset
                if (
                    snap_file
                    and cfg.include_images
                    and img_col_idx is not None
                    and img_col_letter is not None
                ):
                    thumb = _prepare_excel_thumbnail(snap_file, max_size=thumb_max_size)
                    if thumb is not None:
                        buf, w, h = thumb
                        image_buffers.append(buf)
                        xl_img = XLImage(buf)
                        xl_img.width = w
                        xl_img.height = h
                        ws_details.row_dimensions[excel_row].height = max(
                            70, int(h * 0.8) + 8
                        )
                        ws_details.add_image(xl_img, f"{img_col_letter}{excel_row}")
                    else:
                        ws_details.cell(
                            row=excel_row, column=img_col_idx
                        ).value = "Lỗi đọc ảnh"
                else:
                    ws_details.row_dimensions[excel_row].height = 24

            _append_footer_note(ws_details, cfg.footer_note, last_det_row, len(column_labels))

            # Sheet 3: Phân bổ theo loại lỗi (tùy chọn bật/tắt)
            if cfg.include_stats_sheet:
                all_codes = dict(VIOLATION_VIETNAMESE_LABELS)
                for rec in canonical_rows:
                    code = rec["type_code"]
                    if code and code not in all_codes:
                        all_codes[code] = get_violation_vietnamese_label(code)

                class_counts = []
                for code, name in all_codes.items():
                    count = sum(1 for rec in canonical_rows if rec["type_code"] == code)
                    class_counts.append(
                        {"Mã lỗi": code, "Tên lỗi vi phạm": name, "Số lượng": count}
                    )
                df_class = pd.DataFrame(class_counts)
                df_class.to_excel(
                    writer,
                    sheet_name=cfg.sheet_stats_name,
                    index=False,
                    startrow=3,
                )
                ws_class = writer.sheets[cfg.sheet_stats_name]
                cls_hdr_row = _apply_sheet_banner(
                    ws_class,
                    title=f"{cfg.report_title} — {cfg.sheet_stats_name}",
                    subtitle=banner_subtitle,
                    num_cols=3,
                    header_bg_hex=header_bg_hex,
                    header_text_hex=header_text_hex,
                )
                last_cls_row = cls_hdr_row + len(class_counts)
                _style_table_region(
                    ws_class,
                    header_row=cls_hdr_row,
                    last_data_row=last_cls_row,
                    num_cols=3,
                    header_bg_hex=header_bg_hex,
                    header_text_hex=header_text_hex,
                    min_col_widths={1: 28.0, 2: 40.0, 3: 14.0},
                )
                _append_footer_note(ws_class, cfg.footer_note, last_cls_row, 3)

        logger.info(
            "Đã xuất báo cáo Excel kèm %d ảnh vi phạm: %s",
            len(image_buffers),
            file_path,
        )
        return {"file_path": file_path, "filename": filename}
    except Exception as exc:
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
            except OSError:
                pass
        logger.warning("Xuất Excel không khả dụng (%s), chuyển sang định dạng CSV.", exc)
        filename_csv = f"{prefix}_{period}_{timestamp_str}.csv"
        file_path_csv = os.path.join(REPORTS_DIR, filename_csv)
        df_details.to_csv(file_path_csv, index=False, encoding="utf-8-sig")
        return {"file_path": file_path_csv, "filename": filename_csv}
    finally:
        for buf in image_buffers:
            try:
                buf.close()
            except Exception:
                pass
