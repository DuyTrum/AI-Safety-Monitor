import React, { useState } from "react";
import {
  IconExport,
  IconChevronUp,
  IconChevronDown,
  IconImage,
} from "./Icons";

const COLOR_SWATCHES = [
  { hex: "#1E3A8A", name: "Xanh Cobalt HSE" },
  { hex: "#0F172A", name: "Đen Than Công Nghiệp" },
  { hex: "#065F46", name: "Xanh An Toàn ISO" },
  { hex: "#9F1239", name: "Đỏ Cảnh Báo HSE" },
];

const TIMESTAMP_PRESETS = [
  { value: "%Y-%m-%d %H:%M:%S", label: "2026-12-14 22:30:00 (ISO)" },
  { value: "%d/%m/%Y %H:%M:%S", label: "14/12/2026 22:30:00 (VN)" },
  { value: "%H:%M:%S %d/%m/%Y", label: "22:30:00 14/12/2026" },
];

const SAMPLE_PREVIEW_ROWS = [
  {
    id: "VIO-17657201-A9B2",
    timestamp: "14/12/2026 09:15:24",
    camera: "Sàn Thi Công Khu A (CAM-01)",
    type_code: "no-helmet",
    label: "Không đội mũ bảo hộ",
    confidence: "94.2",
    statusKey: "Pending",
    notes: "Nhắc nhở đội mũ ngay tại hiện trường",
    updated_by: "hse_an",
    snapshot_url: "/static/snapshots/2026-12-14/vio_01.jpg",
  },
  {
    id: "VIO-17657208-C4D1",
    timestamp: "14/12/2026 09:42:11",
    camera: "Cổng Kiểm Soát Khu B (CAM-02)",
    type_code: "no-vest",
    label: "Không mặc áo phản quang",
    confidence: "89.5",
    statusKey: "Reminded",
    notes: "Đã phát bổ sung áo phản quang",
    updated_by: "admin",
    snapshot_url: "/static/snapshots/2026-12-14/vio_02.jpg",
  },
];

const STATUS_META = [
  { key: "Pending", defaultLabel: "Chờ xử lý" },
  { key: "Reminded", defaultLabel: "Đã nhắc nhở" },
  { key: "Penalized", defaultLabel: "Đã lập biên bản" },
  { key: "False Positive", defaultLabel: "Báo giả" },
];

const PERIOD_META = [
  { key: "today", name: "Hôm nay (today)" },
  { key: "week", name: "7 ngày (week)" },
  { key: "month", name: "30 ngày (month)" },
  { key: "all", name: "Toàn bộ (all)" },
];

export default function ReportTemplateEditor({
  report,
  onChange,
  onPreviewExport,
  exportingPreview,
}) {
  const [previewFormat, setPreviewFormat] = useState("excel");

  if (!report) return null;

  const updateField = (key, value) => {
    onChange({ ...report, [key]: value });
  };

  const updateNestedMap = (mapKey, itemKey, value) => {
    onChange({
      ...report,
      [mapKey]: {
        ...(report[mapKey] || {}),
        [itemKey]: value,
      },
    });
  };

  const columns = Array.isArray(report.columns) ? report.columns : [];
  const activeColumns = columns.filter((c) => c.enabled);

  const handleToggleColumn = (index) => {
    const enabledCount = activeColumns.length;
    if (columns[index].enabled && enabledCount <= 1) return;
    const next = columns.map((col, idx) =>
      idx === index ? { ...col, enabled: !col.enabled } : col
    );
    updateField("columns", next);
  };

  const handleRenameColumn = (index, nextLabel) => {
    const next = columns.map((col, idx) =>
      idx === index ? { ...col, label: nextLabel } : col
    );
    updateField("columns", next);
  };

  const handleMoveColumn = (index, direction) => {
    const targetIdx = index + direction;
    if (targetIdx < 0 || targetIdx >= columns.length) return;
    const next = [...columns];
    const [moved] = next.splice(index, 1);
    next.splice(targetIdx, 0, moved);
    updateField("columns", next);
  };

  const previewExt =
    previewFormat === "excel" ? "xlsx" : previewFormat === "zip" ? "zip" : "csv";
  const safePrefix = (report.filename_prefix || "baocao_vipham")
    .trim()
    .replace(/[^a-zA-Z0-9_-]+/g, "_")
    .toLowerCase();

  const visibleSheets = [
    report.include_summary_sheet && (report.sheet_summary_name || "Tổng Quan"),
    report.sheet_details_name || "Chi Tiết Vi Phạm",
    report.include_stats_sheet && (report.sheet_stats_name || "Thống Kê Theo Lỗi"),
  ].filter(Boolean);

  return (
    <div className="template-workbench">
      {/* CỘT TRÁI: TRÌNH CẤU HÌNH MẪU XUẤT BÁO CÁO */}
      <div className="template-editor-col">
        <div className="template-section">
          <div className="template-section-head">
            <h3>Thông Tin Tiêu Đề & Nhận Diện Báo Cáo</h3>
            <span>Áp dụng trên băng tiêu đề đầu sheet Excel và trang Tổng Quan</span>
          </div>

          <div className="field-group">
            <label className="field-label" htmlFor="tpl-report-title">
              Tiêu đề chính báo cáo
            </label>
            <input
              id="tpl-report-title"
              type="text"
              className="c-input"
              style={{ width: "100%" }}
              value={report.report_title || ""}
              onChange={(e) => updateField("report_title", e.target.value)}
              maxLength={140}
            />
          </div>

          <div className="template-two-col">
            <div className="field-group">
              <label className="field-label" htmlFor="tpl-org-name">
                Tên đơn vị / Dự án
              </label>
              <input
                id="tpl-org-name"
                type="text"
                className="c-input"
                style={{ width: "100%" }}
                value={report.organization_name || ""}
                onChange={(e) => updateField("organization_name", e.target.value)}
                maxLength={140}
              />
            </div>

            <div className="field-group">
              <label className="field-label" htmlFor="tpl-site-name">
                Công trường / Khu vực
              </label>
              <input
                id="tpl-site-name"
                type="text"
                className="c-input"
                style={{ width: "100%" }}
                value={report.site_name || ""}
                onChange={(e) => updateField("site_name", e.target.value)}
                maxLength={140}
              />
            </div>
          </div>

          <div className="template-two-col">
            <div className="field-group">
              <label className="field-label" htmlFor="tpl-prepared-by">
                Bộ phận / Người lập báo cáo
              </label>
              <input
                id="tpl-prepared-by"
                type="text"
                className="c-input"
                style={{ width: "100%" }}
                value={report.prepared_by || ""}
                onChange={(e) => updateField("prepared_by", e.target.value)}
                maxLength={100}
              />
            </div>

            <div className="field-group">
              <label className="field-label" htmlFor="tpl-file-prefix">
                Tiền tố tên tệp xuất (ASCII)
              </label>
              <input
                id="tpl-file-prefix"
                type="text"
                className="c-input mono-cell"
                style={{ width: "100%" }}
                value={report.filename_prefix || ""}
                onChange={(e) => updateField("filename_prefix", e.target.value)}
                maxLength={48}
                placeholder="baocao_vipham"
              />
            </div>
          </div>

          <div className="field-group">
            <label className="field-label" htmlFor="tpl-footer-note">
              Ghi chú chân trang (Footer)
            </label>
            <input
              id="tpl-footer-note"
              type="text"
              className="c-input"
              style={{ width: "100%" }}
              value={report.footer_note || ""}
              onChange={(e) => updateField("footer_note", e.target.value)}
              maxLength={300}
            />
          </div>
        </div>

        <div className="template-section">
          <div className="template-section-head">
            <h3>Màu Sắc, Tên Sheet & Tùy Chọn Ảnh Minh Chứng</h3>
            <span>Tùy chỉnh cấu trúc tệp Microsoft Excel (.xlsx) và gói nén (.zip)</span>
          </div>

          <div className="template-two-col">
            <div className="field-group">
              <label className="field-label">Màu nền tiêu đề bảng</label>
              <div className="color-picker-row">
                <input
                  type="color"
                  className="color-swatch-input"
                  value={report.header_bg_color || "#1E3A8A"}
                  onChange={(e) => updateField("header_bg_color", e.target.value.toUpperCase())}
                  aria-label="Chọn màu nền tiêu đề Excel"
                />
                <input
                  type="text"
                  className="c-input mono-cell"
                  style={{ width: "92px" }}
                  value={report.header_bg_color || "#1E3A8A"}
                  onChange={(e) => updateField("header_bg_color", e.target.value)}
                  maxLength={7}
                />
                <div className="color-preset-dots">
                  {COLOR_SWATCHES.map((sw) => (
                    <button
                      key={sw.hex}
                      type="button"
                      className={`color-dot-btn ${
                        String(report.header_bg_color || "").toUpperCase() === sw.hex
                          ? "active"
                          : ""
                      }`}
                      style={{ backgroundColor: sw.hex }}
                      onClick={() => updateField("header_bg_color", sw.hex)}
                      title={sw.name}
                      aria-label={sw.name}
                    />
                  ))}
                </div>
              </div>
            </div>

            <div className="field-group">
              <label className="field-label" htmlFor="tpl-ts-format">
                Định dạng cột thời gian
              </label>
              <select
                id="tpl-ts-format"
                className="c-select"
                style={{ width: "100%" }}
                value={
                  TIMESTAMP_PRESETS.some((p) => p.value === report.timestamp_format)
                    ? report.timestamp_format
                    : "%Y-%m-%d %H:%M:%S"
                }
                onChange={(e) => updateField("timestamp_format", e.target.value)}
              >
                {TIMESTAMP_PRESETS.map((p) => (
                  <option key={p.value} value={p.value}>
                    {p.label}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="template-three-col">
            <div className="field-group">
              <label className="field-label">Tên Sheet Tổng Quan</label>
              <input
                type="text"
                className="c-input"
                style={{ width: "100%" }}
                value={report.sheet_summary_name || ""}
                onChange={(e) => updateField("sheet_summary_name", e.target.value)}
                maxLength={31}
                disabled={!report.include_summary_sheet}
              />
            </div>
            <div className="field-group">
              <label className="field-label">Tên Sheet Chi Tiết</label>
              <input
                type="text"
                className="c-input"
                style={{ width: "100%" }}
                value={report.sheet_details_name || ""}
                onChange={(e) => updateField("sheet_details_name", e.target.value)}
                maxLength={31}
              />
            </div>
            <div className="field-group">
              <label className="field-label">Tên Sheet Thống Kê Lỗi</label>
              <input
                type="text"
                className="c-input"
                style={{ width: "100%" }}
                value={report.sheet_stats_name || ""}
                onChange={(e) => updateField("sheet_stats_name", e.target.value)}
                maxLength={31}
                disabled={!report.include_stats_sheet}
              />
            </div>
          </div>

          <div className="template-toggle-grid">
            <label className="template-check-pill">
              <input
                type="checkbox"
                checked={Boolean(report.include_summary_sheet)}
                onChange={(e) => updateField("include_summary_sheet", e.target.checked)}
              />
              <span>Bao gồm Sheet Tổng Quan</span>
            </label>
            <label className="template-check-pill">
              <input
                type="checkbox"
                checked={Boolean(report.include_stats_sheet)}
                onChange={(e) => updateField("include_stats_sheet", e.target.checked)}
              />
              <span>Bao gồm Sheet Thống Kê Lỗi</span>
            </label>
            <label className="template-check-pill">
              <input
                type="checkbox"
                checked={Boolean(report.include_images)}
                onChange={(e) => updateField("include_images", e.target.checked)}
              />
              <span>Nhúng ảnh snapshot (.xlsx / .zip)</span>
            </label>
          </div>

          {report.include_images && (
            <div className="template-two-col">
              <div className="field-group">
                <label className="field-label">Chiều rộng ảnh nhúng tối đa (px)</label>
                <input
                  type="number"
                  min={60}
                  max={320}
                  className="c-input mono-cell"
                  style={{ width: "100%" }}
                  value={report.thumbnail_max_width ?? 140}
                  onChange={(e) =>
                    updateField(
                      "thumbnail_max_width",
                      Math.max(60, Math.min(320, parseInt(e.target.value || "140", 10)))
                    )
                  }
                />
              </div>
              <div className="field-group">
                <label className="field-label">Chiều cao ảnh nhúng tối đa (px)</label>
                <input
                  type="number"
                  min={40}
                  max={240}
                  className="c-input mono-cell"
                  style={{ width: "100%" }}
                  value={report.thumbnail_max_height ?? 86}
                  onChange={(e) =>
                    updateField(
                      "thumbnail_max_height",
                      Math.max(40, Math.min(240, parseInt(e.target.value || "86", 10)))
                    )
                  }
                />
              </div>
            </div>
          )}
        </div>

        <div className="template-section">
          <div className="template-section-head">
            <h3>
              Cấu Hình Cột Dữ Liệu ({activeColumns.length}/{columns.length} cột bật)
            </h3>
            <span>Bật/tắt, đổi tiêu đề cột hoặc sắp xếp lại thứ tự hiển thị trong Excel/CSV</span>
          </div>

          <div className="template-columns-list">
            {columns.map((col, idx) => (
              <div
                key={col.key}
                className={`template-col-row ${col.enabled ? "" : "is-disabled"}`}
              >
                <input
                  type="checkbox"
                  checked={Boolean(col.enabled)}
                  onChange={() => handleToggleColumn(idx)}
                  aria-label={`Bật cột ${col.label}`}
                />
                <input
                  type="text"
                  className="c-input template-col-label-input"
                  value={col.label}
                  onChange={(e) => handleRenameColumn(idx, e.target.value)}
                  maxLength={64}
                  disabled={!col.enabled}
                />
                <span className="mono-cell template-col-key">{col.key}</span>
                <div className="template-col-move">
                  <button
                    type="button"
                    className="c-btn c-btn-ghost c-btn-icon-xs"
                    onClick={() => handleMoveColumn(idx, -1)}
                    disabled={idx === 0}
                    title="Đẩy cột lên trước"
                    aria-label={`Đẩy cột ${col.label} lên`}
                  >
                    <IconChevronUp size={12} />
                  </button>
                  <button
                    type="button"
                    className="c-btn c-btn-ghost c-btn-icon-xs"
                    onClick={() => handleMoveColumn(idx, 1)}
                    disabled={idx === columns.length - 1}
                    title="Đẩy cột xuống sau"
                    aria-label={`Đẩy cột ${col.label} xuống`}
                  >
                    <IconChevronDown size={12} />
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="template-section">
          <div className="template-section-head">
            <h3>Nhãn Trạng Thái & Kỳ Báo Cáo</h3>
            <span>Chuẩn hóa thuật ngữ nghiệp vụ hiển thị trong tệp xuất ra</span>
          </div>
          <div className="template-two-col">
            {STATUS_META.map((st) => (
              <div key={st.key} className="field-group">
                <label className="field-label">
                  Trạng thái <span className="mono-cell">{st.key}</span>
                </label>
                <input
                  type="text"
                  className="c-input"
                  style={{ width: "100%" }}
                  value={report.status_labels?.[st.key] ?? st.defaultLabel}
                  onChange={(e) =>
                    updateNestedMap("status_labels", st.key, e.target.value)
                  }
                  maxLength={60}
                />
              </div>
            ))}
          </div>
          <div className="template-two-col">
            {PERIOD_META.map((pd) => (
              <div key={pd.key} className="field-group">
                <label className="field-label">Nhãn kỳ {pd.name}</label>
                <input
                  type="text"
                  className="c-input"
                  style={{ width: "100%" }}
                  value={report.period_labels?.[pd.key] ?? ""}
                  onChange={(e) =>
                    updateNestedMap("period_labels", pd.key, e.target.value)
                  }
                  maxLength={80}
                />
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* CỘT PHẢI: XEM TRƯỚC TRỰC QUAN & XUẤT THỬ MẪU BÁO CÁO */}
      <aside className="template-preview-col">
        <div className="template-preview-card">
          <div className="template-preview-head">
            <div>
              <strong>Xem Trước Cấu Trúc Báo Cáo</strong>
              <div className="cell-sub-mono">
                {safePrefix}_today_20261214.{previewExt}
              </div>
            </div>
            <div style={{ display: "flex", gap: "6px", alignItems: "center" }}>
              <select
                className="c-select"
                value={previewFormat}
                onChange={(e) => setPreviewFormat(e.target.value)}
                aria-label="Định dạng xuất thử"
              >
                <option value="excel">.xlsx</option>
                <option value="zip">.zip</option>
                <option value="csv">.csv</option>
              </select>
              <button
                type="button"
                className="c-btn c-btn-primary-soft c-btn-xs"
                onClick={() => onPreviewExport?.(previewFormat)}
                disabled={exportingPreview}
              >
                <IconExport size={12} />
                <span>{exportingPreview ? "Đang xuất..." : "Xuất Thử"}</span>
              </button>
            </div>
          </div>

          <div className="excel-preview-sheet">
            <div
              className="excel-preview-banner"
              style={{
                backgroundColor: report.header_bg_color || "#1E3A8A",
                color: report.header_text_color || "#FFFFFF",
              }}
            >
              {report.report_title || "BÁO CÁO GIÁM SÁT AN TOÀN LAO ĐỘNG (HSE)"}
            </div>
            <div className="excel-preview-subbanner">
              {[
                report.organization_name,
                report.site_name,
                `Người lập: ${report.prepared_by || "—"}`,
              ]
                .filter(Boolean)
                .join("  |  ")}
            </div>

            <div className="excel-preview-table-wrap">
              <table className="excel-preview-table">
                <thead>
                  <tr>
                    {activeColumns.map((col) => (
                      <th
                        key={col.key}
                        style={{
                          backgroundColor: report.header_bg_color || "#1E3A8A",
                          color: report.header_text_color || "#FFFFFF",
                        }}
                      >
                        {col.label}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {SAMPLE_PREVIEW_ROWS.map((row) => (
                    <tr key={row.id}>
                      {activeColumns.map((col) => {
                        if (col.key === "snapshot_image") {
                          return (
                            <td key={col.key}>
                              {report.include_images ? (
                                <span className="excel-img-chip">
                                  <IconImage size={11} />
                                  <span>
                                    {report.thumbnail_max_width}×{report.thumbnail_max_height}
                                  </span>
                                </span>
                              ) : (
                                "Không nhúng ảnh"
                              )}
                            </td>
                          );
                        }
                        if (col.key === "status") {
                          return (
                            <td key={col.key}>
                              {report.status_labels?.[row.statusKey] || row.statusKey}
                            </td>
                          );
                        }
                        return <td key={col.key}>{row[col.key] ?? "—"}</td>;
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {report.footer_note && (
              <div className="excel-preview-footer">{report.footer_note}</div>
            )}

            <div className="excel-sheet-tabs">
              {visibleSheets.map((name, idx) => (
                <span
                  key={`${name}-${idx}`}
                  className={`excel-sheet-tab ${
                    name === (report.sheet_details_name || "Chi Tiết Vi Phạm")
                      ? "active"
                      : ""
                  }`}
                >
                  {name}
                </span>
              ))}
            </div>
          </div>
        </div>
      </aside>
    </div>
  );
}
