import React, { useState, useEffect } from "react";
import {
  IconClose,
  IconSparkles,
  IconRefresh,
  IconCamera,
  IconPlus,
  IconAlertTriangle,
  IconCheckCircle,
  IconExport,
  IconDownload,
  IconGear,
  IconImage,
  IconVideoClip,
  IconBell,
  IconShield,
  IconLayers,
  IconUpload,
  IconFileText,
} from "./Icons";
import {
  CURATED_VIDEO_SOURCES,
  PPE_RULES_LIST,
  WHATIF_QUICK_SCENARIOS,
  formatViolationLabel,
} from "../constants/safetyConfig";

export function AddCameraModal({
  isOpen,
  onClose,
  onAddCamera,
  onLoad4CamPreset,
  availableVideos,
  nextCamNumber,
  canManageVideos = false,
  onOpenVideoLibrary,
}) {
  const defaultId = `CAM-${String(nextCamNumber).padStart(2, "0")}`;
  const [camName, setCamName] = useState(`Khu Vực Giám Sát #${nextCamNumber}`);
  const [source, setSource] = useState("data/videos/42926-434300944.mp4");
  const [customPath, setCustomPath] = useState("");

  if (!isOpen) return null;

  const videoOptions =
    availableVideos && availableVideos.length > 0
      ? availableVideos
      : CURATED_VIDEO_SOURCES;

  const handleSubmit = (e) => {
    e.preventDefault();
    onAddCamera({
      id: defaultId,
      name: camName.trim() || `Khu Vực #${nextCamNumber}`,
      source,
      customPath: customPath.trim(),
    });
    onClose();
  };

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-box" onClick={(e) => e.stopPropagation()}>
        <div className="modal-head">
          <div className="modal-head-title">
            <IconCamera size={16} />
            <span>Thêm Kênh Camera ({defaultId})</span>
          </div>
          <button
            type="button"
            className="c-btn c-btn-ghost c-btn-icon-xs"
            onClick={onClose}
            aria-label="Đóng"
          >
            <IconClose size={14} />
          </button>
        </div>

        <form onSubmit={handleSubmit}>
          <div className="modal-content">
            <div className="field-group">
              <label className="field-label">Mã Kênh & Tên Khu Vực</label>
              <div style={{ display: "flex", gap: "8px" }}>
                <input
                  type="text"
                  className="c-input"
                  value={defaultId}
                  disabled
                  style={{ width: "92px", fontFamily: "var(--font-mono)", fontWeight: 700 }}
                />
                <input
                  type="text"
                  className="c-input"
                  style={{ flex: 1 }}
                  placeholder="VD: Sàn Thi Công Tầng 3, Cổng Phụ..."
                  value={camName}
                  onChange={(e) => setCamName(e.target.value)}
                  required
                />
              </div>
            </div>

            <div className="field-group">
              <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: "8px" }}>
                <label className="field-label">Nguồn Tín Hiệu Hình Ảnh</label>
                {canManageVideos && onOpenVideoLibrary && (
                  <button
                    type="button"
                    className="c-btn c-btn-ghost c-btn-xs"
                    onClick={() => {
                      onClose();
                      onOpenVideoLibrary();
                    }}
                  >
                    <IconUpload size={11} />
                    <span>Tải video từ máy</span>
                  </button>
                )}
              </div>
              <select
                className="c-select"
                style={{ width: "100%" }}
                value={source}
                onChange={(e) => setSource(e.target.value)}
              >
                <optgroup label="Khu Vực Công Trường (Demo HD)">
                  {videoOptions.map((v) => (
                    <option key={v.path} value={v.path}>
                      {v.label}
                    </option>
                  ))}
                </optgroup>
                <optgroup label="Camera Thời Gian Thực">
                  <option value="0">Camera Trực Tiếp (Webcam USB / Laptop)</option>
                  <option value="1">Camera Trực Tiếp #2 (USB Phụ)</option>
                  <option value="custom">Camera IP Công Trường (RTSP / HTTP)</option>
                </optgroup>
              </select>
            </div>

            {source === "custom" && (
              <div className="field-group">
                <label className="field-label">Địa Chỉ Luồng RTSP / HTTP</label>
                <input
                  type="text"
                  className="c-input"
                  style={{ width: "100%" }}
                  placeholder="rtsp://admin:password@192.168.1.100:554/stream1"
                  value={customPath}
                  onChange={(e) => setCustomPath(e.target.value)}
                />
              </div>
            )}
          </div>

          <div className="modal-foot" style={{ justifyContent: "space-between" }}>
            {onLoad4CamPreset ? (
              <button
                type="button"
                className="c-btn c-btn-ghost"
                onClick={() => {
                  onLoad4CamPreset();
                  onClose();
                }}
              >
                <IconLayers size={13} />
                <span>Nạp Bộ 4 Kênh Mẫu</span>
              </button>
            ) : (
              <span />
            )}
            <div style={{ display: "flex", gap: "8px" }}>
              <button type="button" className="c-btn c-btn-ghost" onClick={onClose}>
                Hủy
              </button>
              <button type="submit" className="c-btn c-btn-primary">
                <IconPlus size={13} />
                <span>Thêm Kênh</span>
              </button>
            </div>
          </div>
        </form>
      </div>
    </div>
  );
}

export function ReportModal({
  isOpen,
  onClose,
  onExport,
  canEditTemplates = false,
  onOpenReportTemplates,
}) {
  const [reportFormat, setReportFormat] = useState("excel");

  if (!isOpen) return null;

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-box" onClick={(e) => e.stopPropagation()}>
        <div className="modal-head">
          <div className="modal-head-title">
            <IconExport size={16} />
            <span>Xuất Báo Cáo Tuân Thủ Kèm Ảnh Vi Phạm</span>
          </div>
          <button
            type="button"
            className="c-btn c-btn-ghost c-btn-icon-xs"
            onClick={onClose}
            aria-label="Đóng"
          >
            <IconClose size={14} />
          </button>
        </div>
        <div className="modal-content">
          <div className="field-group">
            <label className="field-label" htmlFor="report-format-select">
              Định dạng tệp báo cáo
            </label>
            <select
              id="report-format-select"
              name="reportFormat"
              className="c-select"
              style={{ width: "100%" }}
              value={reportFormat}
              onChange={(e) => setReportFormat(e.target.value)}
            >
              <option value="excel">Microsoft Excel Kèm Ảnh Nhúng Trực Tiếp (.xlsx)</option>
              <option value="zip">Gói Dữ Liệu CSV + Thư Mục Ảnh Vi Phạm (.zip)</option>
              <option value="csv">Bảng dữ liệu thuần UTF-8 (.csv)</option>
            </select>
          </div>

          <div className="report-evidence-note">
            <IconImage size={15} />
            <span>
              {reportFormat === "excel"
                ? "Tệp .xlsx tự động nhúng ảnh snapshot bằng chứng vào từng dòng trong sheet Chi Tiết Vi Phạm."
                : reportFormat === "zip"
                ? "Tệp .zip đóng gói bảng CSV UTF-8 cùng toàn bộ ảnh vi phạm gốc trong thư mục images/."
                : "Xuất bảng dữ liệu văn bản thuần (chỉ gồm đường dẫn ảnh)."}
            </span>
          </div>

          <p className="modal-desc">
            Chọn kỳ dữ liệu để trích xuất bảng tổng hợp vi phạm đa luồng:
          </p>
          <div className="report-grid">
            <button
              type="button"
              className="c-btn c-btn-ghost report-period-btn"
              onClick={() => onExport("today", reportFormat)}
            >
              <span>Ca Trực Hôm Nay</span>
              <small>24 giờ qua</small>
            </button>
            <button
              type="button"
              className="c-btn c-btn-ghost report-period-btn"
              onClick={() => onExport("week", reportFormat)}
            >
              <span>Tuần Hiện Tại</span>
              <small>7 ngày gần nhất</small>
            </button>
            <button
              type="button"
              className="c-btn c-btn-ghost report-period-btn"
              onClick={() => onExport("month", reportFormat)}
            >
              <span>Báo Cáo Tháng</span>
              <small>30 ngày gần nhất</small>
            </button>
            <button
              type="button"
              className="c-btn c-btn-ghost report-period-btn"
              onClick={() => onExport("all", reportFormat)}
            >
              <span>Toàn Bộ Nhật Ký</span>
              <small>Tất cả bản ghi</small>
            </button>
          </div>
        </div>
        <div className="modal-foot" style={{ justifyContent: "space-between" }}>
          {canEditTemplates && onOpenReportTemplates ? (
            <button
              type="button"
              className="c-btn c-btn-ghost c-btn-xs"
              onClick={() => {
                onClose();
                onOpenReportTemplates();
              }}
            >
              <IconFileText size={12} />
              <span>Chỉnh sửa mẫu báo cáo</span>
            </button>
          ) : (
            <span />
          )}
          <button type="button" className="c-btn c-btn-ghost" onClick={onClose}>
            Đóng
          </button>
        </div>
      </div>
    </div>
  );
}

const AI_MODULES_SPEC = [
  {
    key: "danger_zones_enabled",
    title: "Vùng Cấm Đa Giác (Geofencing)",
    desc: "Cảnh báo xâm nhập khu vực hố móng, khu vực nguy hiểm đã khoanh vùng.",
  },
  {
    key: "fall_detection_enabled",
    title: "Phát Hiện Té Ngã (YOLO11-Pose)",
    desc: "Ước lượng 17 khớp xương cơ thể phát hiện té ngã và tư thế cúi gập nguy hiểm.",
  },
  {
    key: "scaffold_harness_enabled",
    title: "Giàn Giáo & Dây Đai An Toàn",
    desc: "Kiểm soát công nhân làm việc trên cao, móc dây đai và dụng cụ sát mép sàn.",
  },
  {
    key: "physics_simulation_enabled",
    title: "Mô Phỏng Vật Lý Tai Nạn",
    desc: "Chiếu nón vật rơi (Drop Cone) và mô phỏng động năng quỹ đạo trượt ngã.",
  },
  {
    key: "fire_smoke_enabled",
    title: "Phát Hiện Khói & Lửa",
    desc: "Cảnh báo sớm đám cháy bằng phân tích quang phổ, lọc nhiễu áo phản quang.",
  },
  {
    key: "zone_occupancy_enabled",
    title: "Kiểm Soát Quân Số Vùng",
    desc: "Đếm số công nhân trong vùng giới hạn và cảnh báo quá tải nhân sự.",
  },
  {
    key: "distraction_detection_enabled",
    title: "Phát Hiện Dùng Điện Thoại",
    desc: "Nhận diện công nhân mất tập trung khi đang vận hành hoặc đứng tại vùng rủi ro.",
  },
];

function ToggleSwitch({ checked, onChange, ariaLabel }) {
  return (
    <label className="hse-switch" aria-label={ariaLabel}>
      <input
        type="checkbox"
        checked={Boolean(checked)}
        onChange={(e) => onChange(e.target.checked)}
      />
      <span className="hse-switch-track">
        <span className="hse-switch-thumb" />
      </span>
    </label>
  );
}

export function SettingsModal({
  isOpen,
  onClose,
  notifySettings,
  setNotifySettings,
  onSaveSettings,
  onTestTelegram,
  isTestingTelegram,
  testTelegramStatus,
  saveStatus,
  onOpenTelegramTemplates,
}) {
  const [activeTab, setActiveTab] = useState("ai_ppe");

  if (!isOpen) return null;

  const activeRules = notifySettings.active_rules || {
    helmet: true,
    vest: true,
    boots: false,
    gloves: false,
    goggles: false,
  };

  const advFeatures = notifySettings.advanced_features || {
    danger_zones_enabled: true,
    fall_detection_enabled: true,
    scaffold_harness_enabled: true,
    risk_prediction_enabled: true,
    physics_simulation_enabled: true,
    clean_view_enabled: false,
    draw_relation_arrows: true,
    fire_smoke_enabled: true,
    zone_occupancy_enabled: true,
    distraction_detection_enabled: true,
  };

  const enabledPpeCount = PPE_RULES_LIST.filter((r) => activeRules[r.key]).length;
  const enabledAiCount = AI_MODULES_SPEC.filter(
    (m) => advFeatures[m.key] !== false
  ).length;

  const handleToggleRule = (ruleKey) => {
    setNotifySettings({
      ...notifySettings,
      active_rules: {
        ...activeRules,
        [ruleKey]: !activeRules[ruleKey],
      },
    });
  };

  const handleToggleAdvFeature = (key, nextVal) => {
    setNotifySettings({
      ...notifySettings,
      advanced_features: {
        ...advFeatures,
        [key]: nextVal,
      },
    });
  };

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div
        className="settings-modal-card"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="modal-head settings-modal-head">
          <div className="modal-head-title">
            <IconGear size={16} />
            <span>Cấu Hình Hệ Thống & AI</span>
            <span className="settings-hotreload-badge">HOT-RELOAD</span>
          </div>
          <button
            type="button"
            className="c-btn c-btn-ghost c-btn-icon-xs"
            onClick={onClose}
            aria-label="Đóng"
          >
            <IconClose size={14} />
          </button>
        </div>

        <form onSubmit={onSaveSettings} className="settings-modal-form">
          <div className="settings-modal-body">
            {/* CỘT TRÁI: THANH ĐIỀU HƯỚNG 3 NHÓM CẤU HÌNH */}
            <aside className="settings-rail" role="tablist" aria-label="Nhóm cấu hình">
              <button
                type="button"
                role="tab"
                aria-selected={activeTab === "ai_ppe"}
                className={`settings-rail-btn ${activeTab === "ai_ppe" ? "active" : ""}`}
                onClick={() => setActiveTab("ai_ppe")}
              >
                <IconShield size={14} />
                <span>Mô-đun AI & PPE</span>
                <span className="settings-rail-count">{enabledAiCount}/7</span>
              </button>

              <button
                type="button"
                role="tab"
                aria-selected={activeTab === "alerts"}
                className={`settings-rail-btn ${activeTab === "alerts" ? "active" : ""}`}
                onClick={() => setActiveTab("alerts")}
              >
                <IconBell size={14} />
                <span>Cảnh Báo & Kết Nối</span>
              </button>

              <button
                type="button"
                role="tab"
                aria-selected={activeTab === "vlm"}
                className={`settings-rail-btn ${activeTab === "vlm" ? "active" : ""}`}
                onClick={() => setActiveTab("vlm")}
              >
                <IconSparkles size={14} />
                <span>Trợ Lý What-If (VLM)</span>
              </button>

              <div className="settings-rail-summary">
                <div className="settings-rail-stat">
                  <span>Quy tắc PPE</span>
                  <strong>{enabledPpeCount}/{PPE_RULES_LIST.length}</strong>
                </div>
                <div className="settings-rail-stat">
                  <span>Mô-đun AI</span>
                  <strong>{enabledAiCount}/{AI_MODULES_SPEC.length}</strong>
                </div>
                <div className="settings-rail-stat">
                  <span>Cooldown</span>
                  <strong>{notifySettings.snapshot_cooldown ?? 15}s</strong>
                </div>
              </div>
            </aside>

            {/* CỘT PHẢI: NỘI DUNG CHI TIẾT ĐỒNG BỘ DAYLIGHT LIGHT */}
            <div className="settings-panel-content">
              {activeTab === "ai_ppe" && (
                <>
                  <div className="settings-group-block">
                    <div className="settings-panel-heading">
                      Quy Tắc Trang Bị Bảo Hộ (PPE)
                    </div>
                    <p className="settings-panel-sub">
                      Chọn các loại trang bị bắt buộc kiểm tra trên toàn bộ luồng camera giám sát.
                    </p>
                    <div className="settings-ppe-grid">
                      {PPE_RULES_LIST.map((rule) => {
                        const isOn = Boolean(activeRules[rule.key]);
                        return (
                          <button
                            key={rule.key}
                            type="button"
                            className={`settings-ppe-toggle ${isOn ? "on" : "off"}`}
                            onClick={() => handleToggleRule(rule.key)}
                          >
                            <span className="settings-ppe-dot" />
                            <span>{rule.name}</span>
                          </button>
                        );
                      })}
                    </div>
                  </div>

                  <div className="settings-group-block">
                    <div className="settings-panel-heading">
                      Mô-đun Phân Tích Thị Giác AI Nâng Cao ({enabledAiCount}/7 bật)
                    </div>
                    <div className="settings-switch-list">
                      {AI_MODULES_SPEC.map((mod) => {
                        const isChecked = advFeatures[mod.key] !== false;
                        return (
                          <div key={mod.key} className="settings-switch-row">
                            <div className="settings-switch-copy">
                              <div className="settings-switch-title">{mod.title}</div>
                              <div className="settings-switch-desc">{mod.desc}</div>
                            </div>
                            <ToggleSwitch
                              checked={isChecked}
                              onChange={(val) => handleToggleAdvFeature(mod.key, val)}
                              ariaLabel={mod.title}
                            />
                          </div>
                        );
                      })}
                    </div>
                  </div>
                </>
              )}

              {activeTab === "alerts" && (
                <>
                  <div className="settings-card-panel">
                    <div className="settings-card-top">
                      <div className="settings-switch-copy">
                        <div className="settings-switch-title">
                          Telegram Bot Cảnh Báo Tức Thời
                        </div>
                        <div className="settings-switch-desc">
                          Gửi ảnh chụp bằng chứng và thông tin sự cố ngay tới nhóm Telegram công trường.
                        </div>
                      </div>
                      <ToggleSwitch
                        checked={Boolean(notifySettings.telegram_enabled)}
                        onChange={(val) =>
                          setNotifySettings({
                            ...notifySettings,
                            telegram_enabled: val,
                          })
                        }
                        ariaLabel="Kích hoạt Telegram Bot"
                      />
                    </div>

                    {notifySettings.telegram_enabled && (
                      <div className="settings-card-expand">
                        <div className="settings-two-col">
                          <div className="field-group">
                            <label className="field-label">Telegram Bot Token</label>
                            <input
                              type="password"
                              className="c-input mono-cell"
                              style={{ width: "100%" }}
                              placeholder="7123456789:AA..."
                              value={notifySettings.telegram_bot_token || ""}
                              onChange={(e) =>
                                setNotifySettings({
                                  ...notifySettings,
                                  telegram_bot_token: e.target.value,
                                })
                              }
                            />
                          </div>
                          <div className="field-group">
                            <label className="field-label">Telegram Chat ID</label>
                            <input
                              type="text"
                              className="c-input mono-cell"
                              style={{ width: "100%" }}
                              placeholder="-100123456789"
                              value={notifySettings.telegram_chat_id || ""}
                              onChange={(e) =>
                                setNotifySettings({
                                  ...notifySettings,
                                  telegram_chat_id: e.target.value,
                                })
                              }
                            />
                          </div>
                        </div>

                        <div style={{ display: "flex", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
                          <button
                            type="button"
                            className="c-btn c-btn-ghost c-btn-xs"
                            onClick={onTestTelegram}
                            disabled={isTestingTelegram}
                          >
                            {isTestingTelegram ? "Đang gửi thử..." : "Thử Gửi Tin Nhắn"}
                          </button>
                          {onOpenTelegramTemplates && (
                            <button
                              type="button"
                              className="c-btn c-btn-ghost c-btn-xs"
                              onClick={() => {
                                onClose();
                                onOpenTelegramTemplates();
                              }}
                            >
                              <IconFileText size={11} />
                              <span>Sửa mẫu tin nhắn Telegram</span>
                            </button>
                          )}
                          {testTelegramStatus && (
                            <span
                              className={`audit-status-pill ${
                                testTelegramStatus.startsWith("OK")
                                  ? "status-success"
                                  : "status-denied"
                              }`}
                            >
                              {testTelegramStatus}
                            </span>
                          )}
                        </div>
                      </div>
                    )}
                  </div>

                  <div className="settings-card-panel">
                    <div className="settings-card-top">
                      <div className="settings-switch-copy">
                        <div className="settings-switch-title">
                          HTTP POST Webhook
                        </div>
                        <div className="settings-switch-desc">
                          Đẩy gói tin JSON sự cố vi phạm tới phần mềm quản lý HSE hoặc ERP bên ngoài.
                        </div>
                      </div>
                      <ToggleSwitch
                        checked={Boolean(notifySettings.webhook_enabled)}
                        onChange={(val) =>
                          setNotifySettings({
                            ...notifySettings,
                            webhook_enabled: val,
                          })
                        }
                        ariaLabel="Kích hoạt HTTP Webhook"
                      />
                    </div>

                    {notifySettings.webhook_enabled && (
                      <div className="settings-card-expand">
                        <div className="field-group">
                          <label className="field-label">Webhook Endpoint URL</label>
                          <input
                            type="url"
                            className="c-input mono-cell"
                            style={{ width: "100%" }}
                            placeholder="https://events.example.com/safety-webhook"
                            value={notifySettings.webhook_url || ""}
                            onChange={(e) =>
                              setNotifySettings({
                                ...notifySettings,
                                webhook_url: e.target.value,
                              })
                            }
                          />
                        </div>
                      </div>
                    )}
                  </div>

                  <div className="settings-card-panel">
                    <div className="settings-card-top">
                      <div className="settings-switch-copy">
                        <div className="settings-switch-title">
                          Giãn Cách Chống Spam (Cooldown)
                        </div>
                        <div className="settings-switch-desc">
                          Thời gian chờ tối thiểu giữa 2 lần chụp ảnh và gửi cảnh báo cho cùng 1 đối tượng.
                        </div>
                      </div>
                      <div className="settings-unit-input">
                        <input
                          type="number"
                          min={3}
                          max={300}
                          className="c-input mono-cell"
                          style={{ width: "76px", textAlign: "right", fontWeight: 700 }}
                          value={notifySettings.snapshot_cooldown ?? 15}
                          onChange={(e) =>
                            setNotifySettings({
                              ...notifySettings,
                              snapshot_cooldown: Math.max(
                                3,
                                parseInt(e.target.value || "15", 10)
                              ),
                            })
                          }
                        />
                        <span className="settings-unit-label">giây</span>
                      </div>
                    </div>
                  </div>
                </>
              )}

              {activeTab === "vlm" && (
                <div className="settings-group-block">
                  <div className="settings-panel-heading">
                    Trợ Lý Phân Tích Kịch Bản Tai Nạn What-If (VLM)
                  </div>
                  <p className="settings-panel-sub">
                    Đối chiếu vi phạm hiện trường với tiêu chuẩn OSHA 1926 & QCVN 18:2021/BXD.
                  </p>

                  <div className="settings-mode-grid">
                    <button
                      type="button"
                      className={`settings-mode-card ${
                        (notifySettings.vlm_provider || "offline_expert") ===
                        "offline_expert"
                          ? "active"
                          : ""
                      }`}
                      onClick={() =>
                        setNotifySettings({
                          ...notifySettings,
                          vlm_provider: "offline_expert",
                        })
                      }
                    >
                      <div className="settings-mode-head">
                        <strong>Offline Expert System</strong>
                        <span className="role-pill role-pill-safety_officer">MẶC ĐỊNH</span>
                      </div>
                      <span>
                        Chạy cục bộ không cần Internet, suy luận FMEA & mô phỏng động năng tức thì.
                      </span>
                    </button>

                    <button
                      type="button"
                      className={`settings-mode-card ${
                        notifySettings.vlm_provider === "gemini" ? "active" : ""
                      }`}
                      onClick={() =>
                        setNotifySettings({
                          ...notifySettings,
                          vlm_provider: "gemini",
                        })
                      }
                    >
                      <div className="settings-mode-head">
                        <strong>Google Gemini Vision</strong>
                        <span className="role-pill role-pill-admin">CLOUD VLM</span>
                      </div>
                      <span>
                        Phân tích trực tiếp ngữ cảnh ảnh khung hình camera bằng mô hình Gemini.
                      </span>
                    </button>
                  </div>

                  <div className="settings-card-panel" style={{ marginTop: "8px" }}>
                    <div className="field-group">
                      <label className="field-label">Google Gemini API Key</label>
                      <input
                        type="password"
                        className="c-input mono-cell"
                        style={{ width: "100%" }}
                        placeholder="AIzaSy..."
                        value={notifySettings.gemini_api_key || ""}
                        onChange={(e) =>
                          setNotifySettings({
                            ...notifySettings,
                            gemini_api_key: e.target.value,
                          })
                        }
                      />
                      <span className="settings-switch-desc">
                        Khóa API luôn được che mờ khi đọc lại và tự động ẩn hoàn toàn khỏi Nhật ký Kiểm toán.
                      </span>
                    </div>
                  </div>
                </div>
              )}
            </div>
          </div>

          <div className="modal-foot settings-modal-foot">
            <div className="settings-foot-status">
              {saveStatus ? (
                <span className="status-feedback">{saveStatus}</span>
              ) : (
                <span>Áp dụng tức thì vào toàn bộ luồng camera đang chạy</span>
              )}
            </div>
            <div style={{ display: "flex", gap: "8px" }}>
              <button type="button" className="c-btn c-btn-ghost" onClick={onClose}>
                Đóng
              </button>
              <button type="submit" className="c-btn c-btn-primary">
                Lưu Cấu Hình
              </button>
            </div>
          </div>
        </form>
      </div>
    </div>
  );
}

export function WhatIfModal({
  isOpen,
  onClose,
  loading,
  scenario,
  selectedType,
  cameraContext,
  onSelectScenarioType,
}) {
  if (!isOpen) return null;

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="whatif-modal-card" onClick={(e) => e.stopPropagation()}>
        <div className="modal-head">
          <div className="modal-head-title">
            <IconSparkles size={15} />
            <span>
              TRỢ LÝ AI: PHÂN TÍCH KỊCH BẢN TAI NẠN (WHAT-IF AUDITOR)
              {cameraContext?.id ? ` • ${cameraContext.id} (${cameraContext.name})` : ""}
            </span>
          </div>
          <button
            type="button"
            className="c-btn c-btn-ghost c-btn-icon-xs"
            onClick={onClose}
            aria-label="Đóng"
          >
            <IconClose size={14} />
          </button>
        </div>

        <div className="modal-content whatif-body">
          <div className="whatif-selector-block">
            <span className="field-label">Chọn kịch bản rủi ro cần kiểm toán:</span>
            <div className="whatif-quick-selector">
              {WHATIF_QUICK_SCENARIOS.map((item) => (
                <button
                  key={item.type}
                  type="button"
                  className={`whatif-chip-btn ${
                    selectedType === item.type ? "whatif-chip-active" : ""
                  }`}
                  onClick={() => onSelectScenarioType(item.type)}
                  disabled={loading}
                >
                  {item.label}
                </button>
              ))}
            </div>
          </div>

          {loading ? (
            <div className="whatif-loading-box">
              <div className="whatif-loading-title">
                Đang suy luận chuỗi nhân quả & mô phỏng động học tai nạn...
              </div>
              <div className="whatif-loading-sub">
                Đối chiếu tiêu chuẩn OSHA 1926 & QCVN 18:2021/BXD
              </div>
            </div>
          ) : scenario ? (
            <div className="whatif-result-stack">
              <div className="whatif-banner">
                <div>
                  <div className="whatif-banner-title">
                    <IconAlertTriangle size={16} />
                    <span>{scenario.title}</span>
                  </div>
                  <div className="whatif-banner-meta">
                    Loại nguy cơ:{" "}
                    <strong>{formatViolationLabel(scenario.hazard_type)}</strong>{" "}
                    <span>({scenario.hazard_type})</span> • Tiêu chuẩn:{" "}
                    <strong>{scenario.osha_standard}</strong>
                  </div>
                  {scenario.statistical_basis && (
                    <div className="whatif-banner-stat">
                      Cơ sở định lượng: {scenario.statistical_basis}
                    </div>
                  )}
                </div>
                <div className="whatif-banner-right">
                  <span className="whatif-badge-mode">{scenario.source_mode}</span>
                  <span className="whatif-prob-text">
                    Xác suất: {scenario.probability_pct}% ({scenario.probability_level})
                  </span>
                </div>
              </div>

              {scenario.impact_energy_joules && (
                <div className="whatif-physics-callout">
                  <div className="whatif-metric-card">
                    <div className="whatif-metric-label">Động Năng Va Đập</div>
                    <div className="whatif-metric-val text-danger">
                      {scenario.impact_energy_joules} J
                    </div>
                  </div>
                  <div className="whatif-metric-card">
                    <div className="whatif-metric-label">Ngưỡng Chấn Thương Sọ Não</div>
                    <div className="whatif-metric-val text-warning">~50 J</div>
                  </div>
                  <div className="whatif-metric-card">
                    <div className="whatif-metric-label">Cấp Độ Nghiêm Trọng</div>
                    <div className="whatif-metric-val text-danger">
                      {scenario.severity_level}
                    </div>
                  </div>
                </div>
              )}

              <div>
                <h4 className="whatif-section-heading">
                  Chuỗi Rủi Ro & Cơ Chế Tai Nạn (Hazard Chain)
                </h4>
                <div className="whatif-chain-container">
                  {scenario.root_cause_chain.map((step) => (
                    <div key={step.step} className="whatif-chain-step">
                      <div className="whatif-step-num">{step.step}</div>
                      <div style={{ flex: 1 }}>
                        <div className="whatif-step-head">
                          <span className="whatif-step-title">{step.title}</span>
                          <span className="whatif-step-time">{step.time_offset}</span>
                        </div>
                        <p className="whatif-step-desc">{step.description}</p>
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              <div className="whatif-consequences-box">
                <h4 className="whatif-section-heading text-danger">
                  Hậu Quả & Chấn Thương Mô Phỏng
                </h4>
                <ul className="whatif-list">
                  {scenario.simulated_consequences.map((cons, cIdx) => (
                    <li key={cIdx}>{cons}</li>
                  ))}
                </ul>
              </div>

              <div className="whatif-actions-box">
                <div className="whatif-actions-title">
                  <IconCheckCircle size={15} />
                  <span>Danh Mục Hành Động Khắc Phục Khẩn Cấp (HSE Action Checklist)</span>
                </div>
                <div className="whatif-actions-list">
                  {scenario.immediate_actions.map((act, aIdx) => (
                    <div key={aIdx} className="whatif-action-row">
                      <span>{act}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          ) : null}
        </div>

        <div className="modal-foot">
          <button
            type="button"
            className="c-btn c-btn-ghost"
            onClick={() => onSelectScenarioType(selectedType)}
            disabled={loading}
          >
            <IconRefresh size={13} />
            <span>Phân Tích Lại</span>
          </button>
          <button type="button" className="c-btn c-btn-primary" onClick={onClose}>
            Đóng
          </button>
        </div>
      </div>
    </div>
  );
}

export function SnapshotModal({ snapshotUrl, onClose }) {
  const [imgError, setImgError] = useState(false);
  const [activeTab, setActiveTab] = useState("dvr");

  useEffect(() => {
    setImgError(false);
    setActiveTab("dvr");
  }, [snapshotUrl]);

  if (!snapshotUrl) return null;

  // Hỗ trợ cả truyền chuỗi URL đơn thuần lẫn truyền object { snapshotUrl, videoUrl, label, cameraId }
  const isObj = typeof snapshotUrl === "object" && snapshotUrl !== null;
  const imgUrl = isObj ? snapshotUrl.snapshotUrl : snapshotUrl;
  const videoUrl = isObj ? snapshotUrl.videoUrl : "";
  const titleLabel = isObj ? snapshotUrl.label : "Bằng chứng vi phạm an toàn";
  const cameraId = isObj ? snapshotUrl.cameraId : "";

  const effectiveMode = videoUrl && activeTab === "dvr" ? "dvr" : "image";
  const activeMediaUrl = effectiveMode === "dvr" ? videoUrl : imgUrl;

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="snapshot-lightbox" onClick={(e) => e.stopPropagation()}>
        <div className="dvr-modal-top-bar">
          <div className="dvr-bar-left">
            {cameraId && <span className="incident-cam-tag">{cameraId}</span>}
            <strong className="dvr-bar-title">{titleLabel}</strong>
          </div>

          <div className="dvr-bar-right">
            {videoUrl && imgUrl && (
              <div className="dvr-mode-tabs" role="tablist" aria-label="Chế độ xem bằng chứng">
                <button
                  type="button"
                  role="tab"
                  aria-selected={effectiveMode === "dvr"}
                  className={`dvr-tab-btn ${effectiveMode === "dvr" ? "active" : ""}`}
                  onClick={() => {
                    setImgError(false);
                    setActiveTab("dvr");
                  }}
                >
                  <IconVideoClip size={12} />
                  <span>Băng DVR 6s</span>
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={effectiveMode === "image"}
                  className={`dvr-tab-btn ${effectiveMode === "image" ? "active" : ""}`}
                  onClick={() => {
                    setImgError(false);
                    setActiveTab("image");
                  }}
                >
                  <IconImage size={12} />
                  <span>Ảnh Tĩnh</span>
                </button>
              </div>
            )}

            {!imgError && activeMediaUrl && (
              <a
                href={activeMediaUrl}
                download
                target="_blank"
                rel="noreferrer"
                className="c-btn c-btn-primary c-btn-xs"
                style={{ textDecoration: "none" }}
                title="Tải bằng chứng về máy"
              >
                <IconDownload size={12} />
                <span>
                  {effectiveMode === "dvr" ? "Tải DVR 6s" : "Tải Ảnh"}
                </span>
              </a>
            )}

            <button
              type="button"
              className="snapshot-close-btn"
              onClick={onClose}
              aria-label="Đóng cửa sổ xem bằng chứng"
            >
              <IconClose size={14} />
            </button>
          </div>
        </div>

        <div className="snapshot-media-stage">
          {imgError || !activeMediaUrl ? (
            <div className="snapshot-error-box">
              Tệp bằng chứng đang được kết xuất hoặc không còn khả dụng trên đĩa cứng.
            </div>
          ) : activeMediaUrl.endsWith(".mp4") || activeMediaUrl.endsWith(".webm") ? (
            <video
              src={activeMediaUrl}
              controls
              autoPlay
              loop
              className="snapshot-img"
              onError={() => setImgError(true)}
            />
          ) : (
            <img
              src={activeMediaUrl}
              alt="Bằng chứng vi phạm / Băng DVR 6s"
              className="snapshot-img"
              onError={() => setImgError(true)}
            />
          )}
        </div>
      </div>
    </div>
  );
}
