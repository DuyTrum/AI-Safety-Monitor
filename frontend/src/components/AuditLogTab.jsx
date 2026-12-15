import React, { useState, useEffect, useCallback } from "react";
import { apiFetch, downloadAuthFile } from "../services/apiClient";
import {
  IconRefresh,
  IconShield,
  IconExport,
  IconSearch,
  IconEye,
  IconClose,
  IconCheckCircle,
  IconAlertTriangle,
} from "./Icons";

const PAGE_SIZE = 25;

const RESOURCE_OPTIONS = [
  { value: "all", label: "Mọi tài nguyên" },
  { value: "auth", label: "Xác thực (auth)" },
  { value: "user", label: "Người dùng (user)" },
  { value: "violation", label: "Vi phạm (violation)" },
  { value: "setting", label: "Cấu hình (setting)" },
  { value: "zone", label: "Vùng cấm (zone)" },
  { value: "report", label: "Báo cáo (report)" },
  { value: "audit_log", label: "Kiểm toán (audit_log)" },
  { value: "endpoint", label: "Truy cập API (endpoint)" },
];

function formatTimestamp(isoStr) {
  if (!isoStr) return "—";
  try {
    return new Date(isoStr).toLocaleString("vi-VN");
  } catch {
    return isoStr;
  }
}

export default function AuditLogTab() {
  const [logs, setLogs] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(0);
  const [loading, setLoading] = useState(false);

  const [actionOptions, setActionOptions] = useState([]);
  const [search, setSearch] = useState("");
  const [actor, setActor] = useState("");
  const [actionFilter, setActionFilter] = useState("all");
  const [resourceFilter, setResourceFilter] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");
  const [fromDate, setFromDate] = useState("");
  const [toDate, setToDate] = useState("");

  const [integrityResult, setIntegrityResult] = useState(null);
  const [verifying, setVerifying] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [selectedEntry, setSelectedEntry] = useState(null);
  const [errorMsg, setErrorMsg] = useState("");

  useEffect(() => {
    async function loadActions() {
      try {
        const res = await apiFetch("/api/audit-logs/actions");
        if (res.ok) {
          const data = await res.json();
          setActionOptions(data.actions || []);
        }
      } catch {
        // ignore
      }
    }
    loadActions();
  }, []);

  const buildFilterParams = useCallback(
    (includePaging = true) => {
      const params = new URLSearchParams();
      if (actor.trim()) params.set("actor", actor.trim());
      if (actionFilter !== "all") params.set("action", actionFilter);
      if (resourceFilter !== "all") params.set("resource_type", resourceFilter);
      if (statusFilter !== "all") params.set("status", statusFilter);
      if (fromDate) params.set("from_date", `${fromDate}T00:00:00Z`);
      if (toDate) params.set("to_date", `${toDate}T23:59:59Z`);
      if (search.trim()) params.set("search", search.trim());
      if (includePaging) {
        params.set("limit", String(PAGE_SIZE));
        params.set("offset", String(page * PAGE_SIZE));
      }
      return params;
    },
    [actor, actionFilter, resourceFilter, statusFilter, fromDate, toDate, search, page]
  );

  const fetchLogs = useCallback(async () => {
    setLoading(true);
    setErrorMsg("");
    try {
      const params = buildFilterParams(true);
      const res = await apiFetch(`/api/audit-logs?${params.toString()}`);
      if (res.ok) {
        const data = await res.json();
        setLogs(data.items || []);
        setTotal(data.total || 0);
      } else {
        const err = await res.json().catch(() => ({}));
        setErrorMsg(err.detail || "Không thể tải nhật ký kiểm toán.");
      }
    } catch (err) {
      setErrorMsg(`Lỗi kết nối: ${err.message}`);
    } finally {
      setLoading(false);
    }
  }, [buildFilterParams]);

  useEffect(() => {
    fetchLogs();
  }, [fetchLogs]);

  const handleVerifyIntegrity = async () => {
    setVerifying(true);
    setIntegrityResult(null);
    try {
      const res = await apiFetch("/api/audit-logs/verify");
      if (res.ok) {
        setIntegrityResult(await res.json());
      }
    } catch (err) {
      setErrorMsg(`Lỗi xác minh chuỗi băm: ${err.message}`);
    } finally {
      setVerifying(false);
    }
  };

  const handleExportAudit = async (fmt) => {
    setExporting(true);
    setErrorMsg("");
    try {
      const params = buildFilterParams(false);
      params.set("format", fmt);
      params.set("limit", "500");
      await downloadAuthFile(
        `/api/audit-logs/export?${params.toString()}`,
        `nhat_ky_kiem_toan.${fmt === "excel" ? "xlsx" : "csv"}`
      );
      fetchLogs();
    } catch (err) {
      setErrorMsg(err.message || "Không thể xuất tệp kiểm toán.");
    } finally {
      setExporting(false);
    }
  };

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <div className="admin-tab-body">
      <div className="admin-filter-bar audit-filter-bar">
        <div className="admin-filter-left">
          <div className="admin-search-wrap">
            <IconSearch size={13} />
            <input
              type="text"
              className="c-input admin-search-input"
              placeholder="Tìm chi tiết, mã sự cố, hành động..."
              value={search}
              onChange={(e) => {
                setPage(0);
                setSearch(e.target.value);
              }}
            />
          </div>

          <input
            type="text"
            className="c-input"
            style={{ width: "120px" }}
            placeholder="Tài khoản..."
            value={actor}
            onChange={(e) => {
              setPage(0);
              setActor(e.target.value);
            }}
          />

          <select
            className="c-select"
            value={actionFilter}
            onChange={(e) => {
              setPage(0);
              setActionFilter(e.target.value);
            }}
            aria-label="Lọc theo hành động"
          >
            <option value="all">Mọi hành động</option>
            {actionOptions.map((a) => (
              <option key={a.code} value={a.code}>
                {a.label}
              </option>
            ))}
          </select>

          <select
            className="c-select"
            value={resourceFilter}
            onChange={(e) => {
              setPage(0);
              setResourceFilter(e.target.value);
            }}
            aria-label="Lọc theo tài nguyên"
          >
            {RESOURCE_OPTIONS.map((r) => (
              <option key={r.value} value={r.value}>
                {r.label}
              </option>
            ))}
          </select>

          <select
            className="c-select"
            value={statusFilter}
            onChange={(e) => {
              setPage(0);
              setStatusFilter(e.target.value);
            }}
            aria-label="Lọc theo kết quả"
          >
            <option value="all">Mọi kết quả</option>
            <option value="SUCCESS">Thành công (SUCCESS)</option>
            <option value="FAILED">Thất bại (FAILED)</option>
            <option value="DENIED">Từ chối (DENIED)</option>
          </select>

          <input
            type="date"
            className="c-input"
            value={fromDate}
            onChange={(e) => {
              setPage(0);
              setFromDate(e.target.value);
            }}
            title="Từ ngày"
          />
          <input
            type="date"
            className="c-input"
            value={toDate}
            onChange={(e) => {
              setPage(0);
              setToDate(e.target.value);
            }}
            title="Đến ngày"
          />
        </div>

        <div className="admin-filter-right">
          <button
            type="button"
            className="c-btn c-btn-ghost c-btn-xs"
            onClick={handleVerifyIntegrity}
            disabled={verifying}
            title="Kiểm tra toàn vẹn chuỗi băm SHA-256 chống giả mạo nhật ký"
          >
            <IconShield size={12} />
            <span>{verifying ? "Đang kiểm tra..." : "Xác minh SHA-256"}</span>
          </button>

          <button
            type="button"
            className="c-btn c-btn-ghost c-btn-xs"
            onClick={() => handleExportAudit("csv")}
            disabled={exporting}
          >
            <IconExport size={12} />
            <span>CSV</span>
          </button>

          <button
            type="button"
            className="c-btn c-btn-ghost c-btn-xs"
            onClick={() => handleExportAudit("excel")}
            disabled={exporting}
          >
            <IconExport size={12} />
            <span>Excel</span>
          </button>

          <button
            type="button"
            className="c-btn c-btn-primary c-btn-xs"
            onClick={fetchLogs}
            disabled={loading}
          >
            <IconRefresh size={12} />
            <span>Làm mới</span>
          </button>
        </div>
      </div>

      {errorMsg && (
        <div className="login-error-banner">
          <IconAlertTriangle size={14} />
          <span>{errorMsg}</span>
        </div>
      )}

      {integrityResult && (
        <div
          className={
            integrityResult.valid ? "admin-success-banner" : "login-error-banner"
          }
        >
          {integrityResult.valid ? (
            <IconCheckCircle size={15} />
          ) : (
            <IconAlertTriangle size={15} />
          )}
          <span>
            <strong>
              {integrityResult.valid ? "TOÀN VẸN HỢP LỆ:" : "CẢNH BÁO TOÀN VẸN:"}
            </strong>{" "}
            {integrityResult.message}
          </span>
        </div>
      )}

      <div className="analytics-card admin-table-card">
        <div className="scorecard-table-wrap">
          <table className="scorecard-table">
            <thead>
              <tr>
                <th>#</th>
                <th>Thời gian</th>
                <th>Người thao tác</th>
                <th>Hành động</th>
                <th>Tài nguyên</th>
                <th>Kết quả</th>
                <th>IP</th>
                <th>Chi tiết</th>
                <th style={{ textAlign: "right" }}>Đối chiếu</th>
              </tr>
            </thead>
            <tbody>
              {logs.length === 0 ? (
                <tr>
                  <td colSpan={9} style={{ textAlign: "center", padding: "24px", color: "var(--text-dim)" }}>
                    {loading ? "Đang tải nhật ký kiểm toán..." : "Chưa có bản ghi kiểm toán nào khớp bộ lọc."}
                  </td>
                </tr>
              ) : (
                logs.map((item) => (
                  <tr key={item.id}>
                    <td className="mono-cell" style={{ color: "var(--text-dim)" }}>
                      #{item.id}
                    </td>
                    <td className="mono-cell" style={{ fontSize: "11px", whiteSpace: "nowrap" }}>
                      {formatTimestamp(item.timestamp)}
                    </td>
                    <td>
                      <strong className="mono-cell">{item.actor_username}</strong>
                      <div>
                        <span className={`role-pill role-pill-${item.actor_role}`}>
                          {item.actor_role}
                        </span>
                      </div>
                    </td>
                    <td>
                      <div style={{ fontWeight: 600, color: "var(--text-head)" }}>
                        {item.action_label}
                      </div>
                      <div className="cell-sub-mono">{item.action}</div>
                    </td>
                    <td>
                      <span className="incident-cam-tag">{item.resource_type}</span>
                      {item.resource_id && (
                        <div className="cell-sub-mono">{item.resource_id}</div>
                      )}
                    </td>
                    <td>
                      <span
                        className={`audit-status-pill status-${String(
                          item.status || "SUCCESS"
                        ).toLowerCase()}`}
                      >
                        {item.status}
                      </span>
                    </td>
                    <td className="mono-cell" style={{ fontSize: "11px", color: "var(--text-dim)" }}>
                      {item.ip_address || "—"}
                    </td>
                    <td style={{ maxWidth: "280px", fontSize: "11.5px" }}>
                      {item.details || "—"}
                    </td>
                    <td style={{ textAlign: "right" }}>
                      <button
                        type="button"
                        className="c-btn c-btn-ghost c-btn-xs"
                        onClick={() => setSelectedEntry(item)}
                        title="Xem chi tiết thay đổi & mã băm SHA-256"
                      >
                        <IconEye size={12} />
                        <span>Chi tiết</span>
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        <div className="admin-pagination-bar">
          <span className="cell-sub-mono">
            Hiển thị {logs.length} / {total} bản ghi (Trang {page + 1}/{totalPages})
          </span>
          <div style={{ display: "flex", gap: "6px" }}>
            <button
              type="button"
              className="c-btn c-btn-ghost c-btn-xs"
              disabled={page === 0}
              onClick={() => setPage((p) => Math.max(0, p - 1))}
            >
              Trang trước
            </button>
            <button
              type="button"
              className="c-btn c-btn-ghost c-btn-xs"
              disabled={page + 1 >= totalPages}
              onClick={() => setPage((p) => Math.min(totalPages - 1, p + 1))}
            >
              Trang sau
            </button>
          </div>
        </div>
      </div>

      {/* MODAL CHI TIẾT BẢN GHI KIỂM TOÁN & JSON DIFF */}
      {selectedEntry && (
        <div className="modal-overlay" onClick={() => setSelectedEntry(null)}>
          <div
            className="modal-box audit-detail-modal"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="modal-head">
              <div className="modal-head-title">
                <IconShield size={15} />
                <span>
                  Chi Tiết Bản Ghi Kiểm Toán #{selectedEntry.id} —{" "}
                  {selectedEntry.action_label}
                </span>
              </div>
              <button
                type="button"
                className="c-btn c-btn-ghost c-btn-icon-xs"
                onClick={() => setSelectedEntry(null)}
              >
                <IconClose size={14} />
              </button>
            </div>

            <div className="modal-content">
              <div className="audit-meta-grid">
                <div>
                  <span className="field-label">Thời gian</span>
                  <div className="mono-cell">{formatTimestamp(selectedEntry.timestamp)}</div>
                </div>
                <div>
                  <span className="field-label">Người thực hiện</span>
                  <div className="mono-cell">
                    {selectedEntry.actor_username} ({selectedEntry.actor_role})
                  </div>
                </div>
                <div>
                  <span className="field-label">Tài nguyên</span>
                  <div className="mono-cell">
                    {selectedEntry.resource_type}
                    {selectedEntry.resource_id ? ` / ${selectedEntry.resource_id}` : ""}
                  </div>
                </div>
                <div>
                  <span className="field-label">Địa chỉ IP / Thiết bị</span>
                  <div className="mono-cell" style={{ fontSize: "11px" }}>
                    {selectedEntry.ip_address || "—"} • {selectedEntry.user_agent || "—"}
                  </div>
                </div>
              </div>

              <div className="audit-diff-grid">
                <div className="audit-json-pane">
                  <div className="field-label">Trạng thái trước (old_value)</div>
                  <pre className="audit-json-pre">
                    {selectedEntry.old_value
                      ? JSON.stringify(selectedEntry.old_value, null, 2)
                      : "(Không có dữ liệu trước thay đổi)"}
                  </pre>
                </div>
                <div className="audit-json-pane">
                  <div className="field-label">Trạng thái sau (new_value)</div>
                  <pre className="audit-json-pre">
                    {selectedEntry.new_value
                      ? JSON.stringify(selectedEntry.new_value, null, 2)
                      : "(Không có payload sau thay đổi)"}
                  </pre>
                </div>
              </div>

              <div className="audit-hash-box">
                <div>
                  <span className="field-label">SHA-256 Prev Hash:</span>
                  <code className="audit-hash-code">{selectedEntry.prev_hash || "—"}</code>
                </div>
                <div>
                  <span className="field-label">SHA-256 Entry Hash:</span>
                  <code className="audit-hash-code">{selectedEntry.entry_hash || "—"}</code>
                </div>
              </div>
            </div>

            <div className="modal-foot">
              <button
                type="button"
                className="c-btn c-btn-primary"
                onClick={() => setSelectedEntry(null)}
              >
                Đóng
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
