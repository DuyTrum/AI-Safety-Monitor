import React, { useState, useRef, useMemo } from "react";
import { IconSend, IconImage, IconAlertTriangle } from "./Icons";
import { formatViolationLabel } from "../constants/safetyConfig";

const SAMPLE_SCENARIOS = [
  {
    id: "violation",
    label: "Vi phạm trực tiếp (Không đội mũ)",
    mode: "violation",
    violation_type: "no-helmet",
    confidence: 0.942,
    camera_id: "CAM-01",
    camera_name: "Sàn Thi Công Khu A",
    track_id: 12,
  },
  {
    id: "hazard",
    label: "Nguy cơ tương tác (Va chạm xe)",
    mode: "violation",
    violation_type: "relation_imminent_collision_with_vehicle",
    confidence: 0.885,
    camera_id: "CAM-02",
    camera_name: "Cổng Kiểm Soát Khu B",
    track_id: 7,
  },
  {
    id: "notice",
    label: "Nhắc nhở PPE bổ trợ (Không đeo găng tay)",
    mode: "violation",
    violation_type: "no-gloves",
    confidence: 0.86,
    camera_id: "CAM-04",
    camera_name: "Khu Lắp Đặt Thiết Bị",
    track_id: 4,
  },
  {
    id: "test",
    label: "Tin nhắn kiểm tra kết nối Bot",
    mode: "test",
    violation_type: "no-helmet",
    confidence: 0.95,
    camera_id: "CAM-01",
    camera_name: "Sàn Thi Công Khu A",
    track_id: 1,
  },
];

function classifySampleSeverity(violationType, vnLabel) {
  const lowLabel = vnLabel.toLowerCase();
  const lowType = String(violationType || "").toLowerCase();
  if (
    lowType.startsWith("relation_") ||
    ["nguy cơ", "tiếp cận", "điểm mù", "cắt ngang", "dưới vật", "chưa chốt", "chưa móc", "điện thoại"].some(
      (k) => lowLabel.includes(k)
    )
  ) {
    return "hazard";
  }
  if (["găng tay", "ủng", "kính"].some((k) => lowLabel.includes(k))) {
    return "notice";
  }
  return "violation";
}

function safeSubstitute(tpl, vars) {
  return String(tpl || "").replace(/\{([a-zA-Z0-9_]+)\}/g, (match, key) =>
    Object.prototype.hasOwnProperty.call(vars, key) ? vars[key] : match
  );
}

/**
 * Safe subset HTML parser for Telegram preview (only <b>, <strong>, <i>, <em>, <code>, <u>, <s>).
 * Avoids dangerouslySetInnerHTML so arbitrary user text cannot execute scripts.
 */
function renderSafeTelegramNodes(inputText) {
  const tokens = [];
  const tagRe = /<(\/?)(b|strong|i|em|code|u|s)>/gi;
  let lastIdx = 0;
  let match;
  while ((match = tagRe.exec(inputText)) !== null) {
    if (match.index > lastIdx) {
      tokens.push({ type: "text", value: inputText.slice(lastIdx, match.index) });
    }
    tokens.push({
      type: match[1] ? "close" : "open",
      tag: match[2].toLowerCase(),
    });
    lastIdx = tagRe.lastIndex;
  }
  if (lastIdx < inputText.length) {
    tokens.push({ type: "text", value: inputText.slice(lastIdx) });
  }

  let cursor = 0;
  let keyCounter = 0;

  const parseSegment = (stopTag = null) => {
    const out = [];
    while (cursor < tokens.length) {
      const tok = tokens[cursor];
      if (tok.type === "close") {
        if (stopTag && tok.tag === stopTag) {
          cursor += 1;
          break;
        }
        cursor += 1;
        continue;
      }
      if (tok.type === "open") {
        cursor += 1;
        const children = parseSegment(tok.tag);
        const k = `tg-${keyCounter++}`;
        if (tok.tag === "b" || tok.tag === "strong") {
          out.push(<strong key={k}>{children}</strong>);
        } else if (tok.tag === "i" || tok.tag === "em") {
          out.push(<em key={k}>{children}</em>);
        } else if (tok.tag === "code") {
          out.push(
            <code key={k} className="tg-inline-code">
              {children}
            </code>
          );
        } else if (tok.tag === "u") {
          out.push(<u key={k}>{children}</u>);
        } else if (tok.tag === "s") {
          out.push(<s key={k}>{children}</s>);
        } else {
          out.push(...children);
        }
        continue;
      }
      cursor += 1;
      const lines = tok.value.split("\n");
      lines.forEach((line, idx) => {
        if (idx > 0) out.push(<br key={`br-${keyCounter++}`} />);
        if (line) out.push(line);
      });
    }
    return out;
  };

  return parseSegment(null);
}

export default function TelegramTemplateEditor({
  telegram,
  placeholders,
  onChange,
  onSendTest,
  testingTelegram,
  testFeedback,
}) {
  const [sampleId, setSampleId] = useState("violation");
  const violationAreaRef = useRef(null);
  const testAreaRef = useRef(null);

  const selectedSample =
    SAMPLE_SCENARIOS.find((s) => s.id === sampleId) || SAMPLE_SCENARIOS[0];

  const updateField = (key, value) => {
    onChange({ ...telegram, [key]: value });
  };

  const insertAtCursor = (fieldKey, areaRef, snippet) => {
    const el = areaRef.current;
    const currentVal = String(telegram?.[fieldKey] || "");
    if (!el) {
      updateField(fieldKey, currentVal + snippet);
      return;
    }
    const start = el.selectionStart ?? currentVal.length;
    const end = el.selectionEnd ?? currentVal.length;
    const nextVal =
      currentVal.slice(0, start) + snippet + currentVal.slice(end);
    updateField(fieldKey, nextVal);
    requestAnimationFrame(() => {
      el.focus();
      const nextPos = start + snippet.length;
      el.setSelectionRange(nextPos, nextPos);
    });
  };

  const wrapSelectionWithTag = (fieldKey, areaRef, tag) => {
    const el = areaRef.current;
    const currentVal = String(telegram?.[fieldKey] || "");
    if (!el) return;
    const start = el.selectionStart ?? currentVal.length;
    const end = el.selectionEnd ?? currentVal.length;
    const selected = currentVal.slice(start, end) || "nội dung";
    const wrapped = `<${tag}>${selected}</${tag}>`;
    const nextVal = currentVal.slice(0, start) + wrapped + currentVal.slice(end);
    updateField(fieldKey, nextVal);
    requestAnimationFrame(() => {
      el.focus();
      el.setSelectionRange(start + tag.length + 2, start + tag.length + 2 + selected.length);
    });
  };

  const renderedPreview = useMemo(() => {
    if (!telegram) return "";
    const nowStr = new Date().toLocaleString("vi-VN");
    if (selectedSample.mode === "test") {
      return safeSubstitute(telegram.test_message_template, {
        system_name: telegram.system_name || "AI Safety Monitor (YOLO11s)",
        timestamp: nowStr,
      });
    }

    const vnLabel = formatViolationLabel(selectedSample.violation_type);
    const sev = classifySampleSeverity(selectedSample.violation_type, vnLabel);
    const header =
      sev === "hazard"
        ? telegram.severity_hazard_header
        : sev === "notice"
        ? telegram.severity_notice_header
        : telegram.severity_violation_header;
    const badge =
      sev === "hazard"
        ? telegram.severity_hazard_badge
        : sev === "notice"
        ? telegram.severity_notice_badge
        : telegram.severity_violation_badge;
    const actionNote =
      sev === "hazard"
        ? telegram.severity_hazard_note
        : sev === "notice"
        ? telegram.severity_notice_note
        : telegram.severity_violation_note;

    const trackLine =
      selectedSample.track_id !== null
        ? safeSubstitute(telegram.track_line_format || "", {
            track_id: String(selectedSample.track_id),
          })
        : "";

    return safeSubstitute(telegram.violation_template, {
      header: header || "",
      severity_badge: badge || "",
      violation_title: `${badge || ""} ${vnLabel.toUpperCase()}`.trim(),
      violation_label: vnLabel,
      violation_code: selectedSample.violation_type,
      camera_id: selectedSample.camera_id,
      camera_name: selectedSample.camera_name,
      confidence: `${(selectedSample.confidence * 100).toFixed(1)}%`,
      track_id: `#${selectedSample.track_id}`,
      track_line: trackLine,
      timestamp: nowStr,
      system_name: telegram.system_name || "AI Safety Monitor (YOLO11s)",
      action_note: actionNote || "",
    });
  }, [telegram, selectedSample]);

  if (!telegram) return null;

  const charCount = renderedPreview.length;
  const exceedsCaptionLimit = selectedSample.mode === "violation" && charCount > 1024;

  return (
    <div className="template-workbench">
      {/* CỘT TRÁI: TRÌNH SOẠN MẪU TIN NHẮN TELEGRAM */}
      <div className="template-editor-col">
        <div className="template-section">
          <div className="template-section-head">
            <h3>Thiết Lập Chung Tin Nhắn Telegram</h3>
            <span>Hỗ trợ thẻ HTML cơ bản của Telegram: &lt;b&gt;, &lt;i&gt;, &lt;code&gt;, &lt;u&gt;</span>
          </div>

          <div className="template-two-col">
            <div className="field-group">
              <label className="field-label" htmlFor="tg-system-name">
                Tên hệ thống / Công trường (&#123;system_name&#125;)
              </label>
              <input
                id="tg-system-name"
                type="text"
                className="c-input"
                style={{ width: "100%" }}
                value={telegram.system_name || ""}
                onChange={(e) => updateField("system_name", e.target.value)}
                maxLength={100}
              />
            </div>

            <div className="field-group">
              <label className="field-label" htmlFor="tg-ts-fmt">
                Định dạng thời gian (&#123;timestamp&#125;)
              </label>
              <input
                id="tg-ts-fmt"
                type="text"
                className="c-input mono-cell"
                style={{ width: "100%" }}
                value={telegram.timestamp_format || "%d/%m/%Y %H:%M:%S"}
                onChange={(e) => updateField("timestamp_format", e.target.value)}
                maxLength={40}
              />
            </div>
          </div>

          <div className="field-group">
            <label className="field-label" htmlFor="tg-track-line">
              Định dạng dòng đối tượng (&#123;track_line&#125; — tự ẩn khi không có Track ID)
            </label>
            <input
              id="tg-track-line"
              type="text"
              className="c-input mono-cell"
              style={{ width: "100%" }}
              value={telegram.track_line_format ?? ""}
              onChange={(e) => updateField("track_line_format", e.target.value)}
              maxLength={120}
            />
          </div>
        </div>

        <div className="template-section">
          <div className="template-section-head">
            <h3>Mẫu Tin Nhắn Cảnh Báo Vi Phạm (Kèm Ảnh Snapshot)</h3>
            <div className="tg-format-toolbar">
              <button
                type="button"
                className="c-btn c-btn-ghost c-btn-xs"
                onClick={() => wrapSelectionWithTag("violation_template", violationAreaRef, "b")}
                title="In đậm vùng đang chọn"
              >
                <strong>B</strong>
              </button>
              <button
                type="button"
                className="c-btn c-btn-ghost c-btn-xs"
                onClick={() => wrapSelectionWithTag("violation_template", violationAreaRef, "i")}
                title="In nghiêng vùng đang chọn"
              >
                <em>I</em>
              </button>
              <button
                type="button"
                className="c-btn c-btn-ghost c-btn-xs"
                onClick={() => wrapSelectionWithTag("violation_template", violationAreaRef, "code")}
                title="Định dạng mã monospace"
              >
                <span className="mono-cell">&lt;/&gt;</span>
              </button>
            </div>
          </div>

          <div className="tg-placeholder-bar" role="group" aria-label="Chèn biến động">
            {(placeholders || []).map((ph) => (
              <button
                key={ph.token}
                type="button"
                className="tg-placeholder-chip"
                onClick={() =>
                  insertAtCursor("violation_template", violationAreaRef, ph.token)
                }
                title={`${ph.label} — VD: ${ph.example}`}
              >
                <span className="mono-cell">{ph.token}</span>
              </button>
            ))}
          </div>

          <textarea
            ref={violationAreaRef}
            className="c-input template-textarea mono-cell"
            rows={10}
            style={{ width: "100%" }}
            value={telegram.violation_template || ""}
            onChange={(e) => updateField("violation_template", e.target.value)}
            maxLength={2000}
          />
        </div>

        <div className="template-section">
          <div className="template-section-head">
            <h3>Tiêu Đề & Khuyến Nghị Theo Mức Độ Sự Cố</h3>
            <span>Tự động điền vào các biến &#123;header&#125;, &#123;severity_badge&#125;, &#123;action_note&#125;</span>
          </div>

          <div className="tg-severity-grid">
            <div className="tg-severity-block">
              <div className="tg-severity-title text-danger">1. Vi phạm trực tiếp (Mũ, Áo, Té ngã, Vùng cấm)</div>
              <div className="template-two-col">
                <div className="field-group">
                  <label className="field-label">Tiêu đề (&#123;header&#125;)</label>
                  <input
                    type="text"
                    className="c-input"
                    style={{ width: "100%" }}
                    value={telegram.severity_violation_header || ""}
                    onChange={(e) => updateField("severity_violation_header", e.target.value)}
                  />
                </div>
                <div className="field-group">
                  <label className="field-label">Nhãn (&#123;severity_badge&#125;)</label>
                  <input
                    type="text"
                    className="c-input"
                    style={{ width: "100%" }}
                    value={telegram.severity_violation_badge || ""}
                    onChange={(e) => updateField("severity_violation_badge", e.target.value)}
                  />
                </div>
              </div>
              <div className="field-group">
                <label className="field-label">Khuyến nghị xử lý (&#123;action_note&#125;)</label>
                <input
                  type="text"
                  className="c-input"
                  style={{ width: "100%" }}
                  value={telegram.severity_violation_note || ""}
                  onChange={(e) => updateField("severity_violation_note", e.target.value)}
                />
              </div>
            </div>

            <div className="tg-severity-block">
              <div className="tg-severity-title text-warning">2. Nguy cơ tương tác (Va chạm xe, Điểm mù, Giàn giáo)</div>
              <div className="template-two-col">
                <div className="field-group">
                  <label className="field-label">Tiêu đề (&#123;header&#125;)</label>
                  <input
                    type="text"
                    className="c-input"
                    style={{ width: "100%" }}
                    value={telegram.severity_hazard_header || ""}
                    onChange={(e) => updateField("severity_hazard_header", e.target.value)}
                  />
                </div>
                <div className="field-group">
                  <label className="field-label">Nhãn (&#123;severity_badge&#125;)</label>
                  <input
                    type="text"
                    className="c-input"
                    style={{ width: "100%" }}
                    value={telegram.severity_hazard_badge || ""}
                    onChange={(e) => updateField("severity_hazard_badge", e.target.value)}
                  />
                </div>
              </div>
              <div className="field-group">
                <label className="field-label">Khuyến nghị xử lý (&#123;action_note&#125;)</label>
                <input
                  type="text"
                  className="c-input"
                  style={{ width: "100%" }}
                  value={telegram.severity_hazard_note || ""}
                  onChange={(e) => updateField("severity_hazard_note", e.target.value)}
                />
              </div>
            </div>

            <div className="tg-severity-block">
              <div className="tg-severity-title" style={{ color: "var(--status-info-text)" }}>
                3. Nhắc nhở PPE bổ trợ (Găng tay, Ủng, Kính)
              </div>
              <div className="template-two-col">
                <div className="field-group">
                  <label className="field-label">Tiêu đề (&#123;header&#125;)</label>
                  <input
                    type="text"
                    className="c-input"
                    style={{ width: "100%" }}
                    value={telegram.severity_notice_header || ""}
                    onChange={(e) => updateField("severity_notice_header", e.target.value)}
                  />
                </div>
                <div className="field-group">
                  <label className="field-label">Nhãn (&#123;severity_badge&#125;)</label>
                  <input
                    type="text"
                    className="c-input"
                    style={{ width: "100%" }}
                    value={telegram.severity_notice_badge || ""}
                    onChange={(e) => updateField("severity_notice_badge", e.target.value)}
                  />
                </div>
              </div>
              <div className="field-group">
                <label className="field-label">Khuyến nghị xử lý (&#123;action_note&#125;)</label>
                <input
                  type="text"
                  className="c-input"
                  style={{ width: "100%" }}
                  value={telegram.severity_notice_note || ""}
                  onChange={(e) => updateField("severity_notice_note", e.target.value)}
                />
              </div>
            </div>
          </div>
        </div>

        <div className="template-section">
          <div className="template-section-head">
            <h3>Mẫu Tin Nhắn Kiểm Tra Kết Nối Bot</h3>
            <div className="tg-placeholder-inline">
              <button
                type="button"
                className="tg-placeholder-chip"
                onClick={() =>
                  insertAtCursor("test_message_template", testAreaRef, "{system_name}")
                }
              >
                <span className="mono-cell">&#123;system_name&#125;</span>
              </button>
              <button
                type="button"
                className="tg-placeholder-chip"
                onClick={() =>
                  insertAtCursor("test_message_template", testAreaRef, "{timestamp}")
                }
              >
                <span className="mono-cell">&#123;timestamp&#125;</span>
              </button>
            </div>
          </div>
          <textarea
            ref={testAreaRef}
            className="c-input template-textarea mono-cell"
            rows={6}
            style={{ width: "100%" }}
            value={telegram.test_message_template || ""}
            onChange={(e) => updateField("test_message_template", e.target.value)}
            maxLength={2000}
          />
        </div>
      </div>

      {/* CỘT PHẢI: XEM TRƯỚC BONG BÓNG TELEGRAM & GỬI THỬ */}
      <aside className="template-preview-col">
        <div className="template-preview-card">
          <div className="template-preview-head">
            <div>
              <strong>Xem Trước Tin Nhắn Telegram</strong>
              <div className="cell-sub-mono">
                {charCount} / 1024 ký tự caption ảnh
              </div>
            </div>
          </div>

          <div className="field-group" style={{ padding: "0 12px" }}>
            <label className="field-label" htmlFor="tg-sample-select">
              Kịch bản dữ liệu mẫu để xem trước
            </label>
            <select
              id="tg-sample-select"
              className="c-select"
              style={{ width: "100%" }}
              value={sampleId}
              onChange={(e) => setSampleId(e.target.value)}
            >
              {SAMPLE_SCENARIOS.map((sc) => (
                <option key={sc.id} value={sc.id}>
                  {sc.label}
                </option>
              ))}
            </select>
          </div>

          <div className="tg-preview-stage">
            <div className="tg-bubble">
              {selectedSample.mode === "violation" && (
                <div className="tg-bubble-photo-mock">
                  <IconImage size={18} />
                  <span>
                    Ảnh snapshot tự động · {selectedSample.camera_id} ({selectedSample.camera_name})
                  </span>
                </div>
              )}
              <div className="tg-bubble-body">
                {renderSafeTelegramNodes(renderedPreview)}
              </div>
              <div className="tg-bubble-meta">
                <span>AI Safety Bot</span>
                <span className="mono-cell">
                  {new Date().toLocaleTimeString("vi-VN", {
                    hour: "2-digit",
                    minute: "2-digit",
                  })}
                </span>
              </div>
            </div>
          </div>

          {exceedsCaptionLimit && (
            <div className="tg-limit-warn">
              <IconAlertTriangle size={13} />
              <span>
                Nội dung vượt 1024 ký tự caption của Telegram: hệ thống sẽ tự động gửi ảnh trước rồi gửi toàn văn HTML ngay sau đó.
              </span>
            </div>
          )}

          <div className="tg-preview-foot">
            <button
              type="button"
              className="c-btn c-btn-primary-soft"
              style={{ width: "100%", justifyContent: "center" }}
              onClick={() => onSendTest?.(selectedSample)}
              disabled={testingTelegram}
            >
              <IconSend size={13} />
              <span>
                {testingTelegram
                  ? "Đang gửi tin nhắn thử..."
                  : "Gửi Thử Mẫu Này Qua Telegram"}
              </span>
            </button>
            {testFeedback && (
              <div
                className={`tg-test-status ${
                  testFeedback.ok ? "is-ok" : "is-err"
                }`}
              >
                {testFeedback.text}
              </div>
            )}
          </div>
        </div>
      </aside>
    </div>
  );
}
