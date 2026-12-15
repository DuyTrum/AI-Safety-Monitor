import React, { useState, useEffect, useCallback } from "react";
import { apiFetch, downloadAuthFilePost } from "../services/apiClient";
import {
  IconFileText,
  IconSend,
  IconRotateCcw,
  IconCheckCircle,
  IconAlertTriangle,
} from "./Icons";
import ReportTemplateEditor from "./ReportTemplateEditor";
import TelegramTemplateEditor from "./TelegramTemplateEditor";

export default function TemplatesTab({ initialSection = "report" }) {
  const [subTab, setSubTab] = useState(
    initialSection === "telegram" ? "telegram" : "report"
  );
  const [draft, setDraft] = useState(null);
  const [savedSnapshot, setSavedSnapshot] = useState("");
  const [placeholders, setPlaceholders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [resetting, setResetting] = useState(false);
  const [exportingPreview, setExportingPreview] = useState(false);
  const [testingTelegram, setTestingTelegram] = useState(false);
  const [testFeedback, setTestFeedback] = useState(null);
  const [banner, setBanner] = useState({ type: "", text: "" });

  useEffect(() => {
    if (initialSection === "telegram" || initialSection === "report") {
      setSubTab(initialSection);
    }
  }, [initialSection]);

  const showFeedback = (type, text) => {
    setBanner({ type, text });
    if (type === "success") {
      setTimeout(() => {
        setBanner((prev) => (prev.text === text ? { type: "", text: "" } : prev));
      }, 4000);
    }
  };

  const fetchTemplates = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiFetch("/api/templates");
      if (res.ok) {
        const data = await res.json();
        setDraft(data.templates);
        setSavedSnapshot(JSON.stringify(data.templates));
        setPlaceholders(data.telegram_placeholders || []);
      } else {
        const err = await res.json().catch(() => ({}));
        showFeedback("error", err.detail || "Không thể tải cấu hình mẫu.");
      }
    } catch (err) {
      showFeedback("error", `Lỗi kết nối: ${err.message}`);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchTemplates();
  }, [fetchTemplates]);

  const isDirty = draft ? JSON.stringify(draft) !== savedSnapshot : false;

  const handleSave = async () => {
    if (!draft) return;
    setSaving(true);
    setBanner({ type: "", text: "" });
    try {
      const res = await apiFetch("/api/templates", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          report: draft.report,
          telegram: draft.telegram,
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        showFeedback("error", data.detail || "Không thể lưu cấu hình mẫu.");
      } else {
        if (data.templates) {
          setDraft(data.templates);
          setSavedSnapshot(JSON.stringify(data.templates));
        }
        showFeedback("success", data.message || "Đã lưu mẫu báo cáo & Telegram thành công.");
      }
    } catch (err) {
      showFeedback("error", err.message);
    } finally {
      setSaving(false);
    }
  };

  const handleResetCurrentSection = async () => {
    const label =
      subTab === "report" ? "Mẫu Xuất Báo Cáo" : "Mẫu Tin Nhắn Telegram";
    if (
      !window.confirm(
        `Khôi phục '${label}' về cấu hình mặc định ban đầu của hệ thống?`
      )
    ) {
      return;
    }
    setResetting(true);
    try {
      const res = await apiFetch("/api/templates/reset", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ section: subTab }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        showFeedback("error", data.detail || "Không thể khôi phục mẫu mặc định.");
      } else {
        if (data.templates) {
          setDraft(data.templates);
          setSavedSnapshot(JSON.stringify(data.templates));
        }
        showFeedback("success", `Đã khôi phục '${label}' về mặc định.`);
      }
    } catch (err) {
      showFeedback("error", err.message);
    } finally {
      setResetting(false);
    }
  };

  const handlePreviewExportReport = async (format) => {
    if (!draft?.report) return;
    setExportingPreview(true);
    const ext = format === "excel" ? "xlsx" : format === "zip" ? "zip" : "csv";
    try {
      const downloadedName = await downloadAuthFilePost(
        "/api/templates/report/preview-export",
        {
          report: draft.report,
          period: "all",
          format,
        },
        `${draft.report.filename_prefix || "baocao_vipham"}_preview.${ext}`
      );
      showFeedback("success", `Đã xuất thử tệp '${downloadedName}'.`);
    } catch (err) {
      showFeedback("error", err.message || "Không thể xuất thử mẫu báo cáo.");
    } finally {
      setExportingPreview(false);
    }
  };

  const handleSendTestTelegram = async (sample) => {
    if (!draft?.telegram) return;
    setTestingTelegram(true);
    setTestFeedback(null);
    try {
      const res = await apiFetch("/api/templates/telegram/test", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          telegram: draft.telegram,
          mode: sample.mode,
          violation_type: sample.violation_type,
          confidence: sample.confidence,
          camera_id: sample.camera_id,
          camera_name: sample.camera_name,
          track_id: sample.track_id,
        }),
      });
      const data = await res.json().catch(() => ({}));
      const ok = res.ok && data.status === "success";
      setTestFeedback({
        ok,
        text: data.message || data.detail || (ok ? "Đã gửi thành công!" : "Gửi thử thất bại."),
      });
    } catch (err) {
      setTestFeedback({ ok: false, text: `Lỗi kết nối: ${err.message}` });
    } finally {
      setTestingTelegram(false);
    }
  };

  return (
    <div className="admin-tab-body">
      {/* THANH CÔNG CỤ CHUYỂN MẪU & LƯU */}
      <div className="admin-filter-bar">
        <div className="admin-filter-left">
          <div className="layout-switcher" role="tablist" aria-label="Loại mẫu tùy biến">
            <button
              type="button"
              role="tab"
              aria-selected={subTab === "report"}
              className={`layout-btn ${subTab === "report" ? "active" : ""}`}
              onClick={() => setSubTab("report")}
            >
              <IconFileText size={13} />
              <span>Mẫu Xuất Báo Cáo (Excel / ZIP / CSV)</span>
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={subTab === "telegram"}
              className={`layout-btn ${subTab === "telegram" ? "active" : ""}`}
              onClick={() => setSubTab("telegram")}
            >
              <IconSend size={13} />
              <span>Mẫu Tin Nhắn Cảnh Báo Telegram</span>
            </button>
          </div>

          {isDirty && (
            <span className="audit-status-pill status-failed">
              Chưa lưu thay đổi
            </span>
          )}
        </div>

        <div className="admin-filter-right">
          <button
            type="button"
            className="c-btn c-btn-ghost c-btn-xs"
            onClick={handleResetCurrentSection}
            disabled={loading || resetting || saving}
          >
            <IconRotateCcw size={12} />
            <span>{resetting ? "Đang khôi phục..." : "Khôi phục mặc định"}</span>
          </button>
          <button
            type="button"
            className="c-btn c-btn-primary c-btn-xs"
            onClick={handleSave}
            disabled={loading || saving || !draft}
          >
            <IconCheckCircle size={12} />
            <span>{saving ? "Đang lưu..." : "Lưu Cấu Hình Mẫu"}</span>
          </button>
        </div>
      </div>

      {banner.text && (
        <div
          className={
            banner.type === "error"
              ? "login-error-banner"
              : "admin-success-banner"
          }
        >
          {banner.type === "error" ? (
            <IconAlertTriangle size={14} />
          ) : (
            <IconCheckCircle size={14} />
          )}
          <span>{banner.text}</span>
        </div>
      )}

      {loading || !draft ? (
        <div className="analytics-card" style={{ padding: "32px", textAlign: "center", color: "var(--text-dim)" }}>
          Đang tải cấu hình mẫu báo cáo và tin nhắn Telegram...
        </div>
      ) : subTab === "report" ? (
        <ReportTemplateEditor
          report={draft.report}
          onChange={(nextReport) => setDraft((prev) => ({ ...prev, report: nextReport }))}
          onPreviewExport={handlePreviewExportReport}
          exportingPreview={exportingPreview}
        />
      ) : (
        <TelegramTemplateEditor
          telegram={draft.telegram}
          placeholders={placeholders}
          onChange={(nextTelegram) =>
            setDraft((prev) => ({ ...prev, telegram: nextTelegram }))
          }
          onSendTest={handleSendTestTelegram}
          testingTelegram={testingTelegram}
          testFeedback={testFeedback}
        />
      )}
    </div>
  );
}
