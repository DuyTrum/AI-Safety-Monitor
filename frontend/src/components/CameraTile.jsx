import React, { useState, useEffect, useRef, useCallback } from "react";
import {
  IconCamera,
  IconPlay,
  IconStop,
  IconMaximize,
  IconMinimize,
  IconTrash,
  IconAlertTriangle,
  IconPolygon,
  IconMoreHorizontal,
  IconArrowUpRight,
  IconFocus,
} from "./Icons";
import {
  CURATED_VIDEO_SOURCES,
  formatViolationLabel,
} from "../constants/safetyConfig";
import { requestWsTicket } from "../services/apiClient";

export default function CameraTile({
  camera,
  wsBase,
  availableVideos,
  canRemove,
  isSolo,
  isCompact,
  viewVariant = "grid",
  commandSignal,
  onUpdateCamera,
  onRemoveCamera,
  onToggleSolo,
  onPromoteFocus,
  onTelemetryUpdate,
  onOpenZoneEditor,
}) {
  const [streamActive, setStreamActive] = useState(false);
  const [connected, setConnected] = useState(false);
  const [streamError, setStreamError] = useState(null);
  const [frame, setFrame] = useState(null);
  const [fps, setFps] = useState(0);
  const [violations, setViolations] = useState([]);
  const [menuOpen, setMenuOpen] = useState(false);
  const [riskSummary, setRiskSummary] = useState({
    total_tracked: 0,
    danger_count: 0,
    warning_count: 0,
    average_wri: 0,
  });

  const wsRef = useRef(null);
  const frameRef = useRef(null);
  const lastCommandSeqRef = useRef(0);
  const menuRef = useRef(null);

  const videoOptions =
    availableVideos && availableVideos.length > 0
      ? availableVideos
      : CURATED_VIDEO_SOURCES;

  useEffect(() => {
    if (!menuOpen) return undefined;
    const handleOutside = (e) => {
      if (menuRef.current && !menuRef.current.contains(e.target)) {
        setMenuOpen(false);
      }
    };
    document.addEventListener("mousedown", handleOutside);
    return () => document.removeEventListener("mousedown", handleOutside);
  }, [menuOpen]);

  const stopStream = useCallback(() => {
    if (wsRef.current) {
      wsRef.current.onclose = null;
      wsRef.current.onerror = null;
      wsRef.current.onmessage = null;
      wsRef.current.close();
      wsRef.current = null;
    }
    setStreamActive(false);
    setConnected(false);
    setFrame(null);
    frameRef.current = null;
    setFps(0);
    setViolations([]);
    setRiskSummary({
      total_tracked: 0,
      danger_count: 0,
      warning_count: 0,
      average_wri: 0,
    });
    onTelemetryUpdate(camera.id, {
      active: false,
      connected: false,
      fps: 0,
      violations: [],
      detections: null,
      trackedWorkers: 0,
      avgWri: 0,
      frame: null,
    });
  }, [camera.id, onTelemetryUpdate]);

  const startStream = useCallback(async () => {
    if (wsRef.current) {
      wsRef.current.close();
    }
    setStreamError(null);
    const defaultCustom = "data/videos/42926-434300944.mp4";
    const sourceParam =
      camera.source === "custom"
        ? camera.customPath?.trim() || defaultCustom
        : camera.source;

    let wsTicket = "";
    try {
      wsTicket = await requestWsTicket();
    } catch (err) {
      setStreamError(err.message || "Lỗi xác thực luồng camera (401).");
      return;
    }

    const params = new URLSearchParams({
      source: sourceParam,
      camera_id: camera.id,
      camera_name: camera.name || "Khu vực giám sát",
      ticket: wsTicket,
    });
    const wsUrl = `${wsBase}/api/ws/stream?${params.toString()}`;

    const ws = new WebSocket(wsUrl);
    wsRef.current = ws;
    setStreamActive(true);

    ws.onopen = () => {
      setConnected(true);
      setStreamError(null);
    };

    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        if (data.error) {
          setStreamError(data.error);
          stopStream();
          return;
        }
        if (data.frame) {
          setFrame(data.frame);
          frameRef.current = data.frame;
        }
        const vList = Array.isArray(data.violations) ? data.violations : [];
        setViolations(vList);

        const nextFps = typeof data.fps === "number" ? data.fps : 26.0;
        setFps(nextFps);

        const rSum = data.risk_summary || {
          total_tracked: 0,
          danger_count: 0,
          warning_count: 0,
          average_wri: 0,
        };
        setRiskSummary(rSum);

        onTelemetryUpdate(camera.id, {
          active: true,
          connected: true,
          fps: nextFps,
          violations: vList,
          detections: data.current_detections || null,
          trackedWorkers: rSum.total_tracked || 0,
          avgWri: rSum.average_wri || 0,
          frame: data.frame || null,
          stats: data.stats || null,
          activeRules: data.active_rules || null,
        });
      } catch (err) {
        console.error(`[${camera.id}] WS parse error:`, err);
      }
    };

    ws.onerror = () => {
      setStreamError("Mất kết nối máy chủ AI (:8000)");
      stopStream();
    };

    ws.onclose = (ev) => {
      if (ev?.code === 4401) {
        setStreamError("Vé xác thực WebSocket hết hạn. Nhấn Phát để kết nối lại.");
      }
      stopStream();
    };
  }, [
    camera.id,
    camera.name,
    camera.source,
    camera.customPath,
    wsBase,
    stopStream,
    onTelemetryUpdate,
  ]);

  const handleToggle = () => {
    if (streamActive) {
      stopStream();
    } else {
      startStream();
    }
  };

  useEffect(() => {
    if (!commandSignal || commandSignal.seq === lastCommandSeqRef.current) return;
    lastCommandSeqRef.current = commandSignal.seq;
    if (commandSignal.action === "start" && !streamActive) {
      startStream();
    } else if (commandSignal.action === "stop" && streamActive) {
      stopStream();
    }
  }, [commandSignal, streamActive, startStream, stopStream]);

  useEffect(() => {
    return () => {
      if (wsRef.current) {
        wsRef.current.close();
      }
    };
  }, []);

  const hasViolations = streamActive && violations.length > 0;
  const isDock = viewVariant === "dock";
  const isSpotlight = viewVariant === "spotlight";

  // =========================================================================
  // CHẾ ĐỘ THẺ KÊNH PHỤ TRONG BỐ CỤC TIÊU ĐIỂM (16:9 DOCK CARD — KHÔNG CHẬT CHỘI)
  // =========================================================================
  if (isDock) {
    return (
      <article
        className={`cam-dock-card ${hasViolations ? "cam-dock-alert" : ""} ${
          connected ? "cam-dock-live" : ""
        }`}
        onClick={() => onPromoteFocus?.(camera.id)}
        title={`Nhấp để đưa ${camera.id} (${camera.name}) lên khung hình Tiêu điểm`}
      >
        <div className="cam-dock-preview">
          {connected && (
            <div className={`cam-dock-overlay-pill ${hasViolations ? "pill-danger" : ""}`}>
              <span className="cam-dock-overlay-dot" />
              <span>
                {hasViolations
                  ? formatViolationLabel(violations[0])
                  : `${Math.round(fps)} FPS · ${riskSummary.total_tracked} người`}
              </span>
            </div>
          )}

          {frame ? (
            <img
              src={frame}
              alt={`Xem trước ${camera.id} - ${camera.name}`}
              className="cam-dock-img"
            />
          ) : (
            <div className="cam-dock-standby">
              <IconCamera size={18} />
              <span>{streamError ? "Lỗi kết nối" : "Chưa phát"}</span>
              <button
                type="button"
                className="c-btn c-btn-primary c-btn-xs"
                onClick={(e) => {
                  e.stopPropagation();
                  handleToggle();
                }}
              >
                <IconPlay size={10} />
                <span>Phát</span>
              </button>
            </div>
          )}
        </div>

        <footer className="cam-dock-footer">
          <div className="cam-dock-meta">
            <span
              className={`cam-status-dot ${
                hasViolations
                  ? "dot-danger"
                  : connected
                  ? "dot-live"
                  : "dot-standby"
              }`}
            />
            <span className="cam-dock-id">{camera.id}</span>
            <span className="cam-dock-name">{camera.name}</span>
          </div>
          <span className="cam-dock-promote">
            <span>Tiêu điểm</span>
            <IconArrowUpRight size={11} />
          </span>
        </footer>
      </article>
    );
  }

  // =========================================================================
  // CHẾ ĐỘ SPOTLIGHT (TIÊU ĐIỂM CHÍNH) & LƯỚI ĐA KÊNH TINH GỌN
  // =========================================================================
  return (
    <article
      className={`cam-tile ${hasViolations ? "cam-tile-alert" : ""} ${
        connected ? "cam-tile-live" : ""
      } ${isCompact ? "cam-tile-compact" : ""} ${
        isSpotlight ? "cam-tile-spotlight" : ""
      }`}
    >
      <header className="cam-tile-header">
        <div className="cam-header-left">
          <span
            className={`cam-status-dot ${
              hasViolations
                ? "dot-danger"
                : connected
                ? "dot-live"
                : "dot-standby"
            }`}
          />
          {isSpotlight ? (
            <span className="cam-spotlight-badge">TIÊU ĐIỂM · {camera.id}</span>
          ) : (
            <span className="cam-id-badge">{camera.id}</span>
          )}
          <input
            id={`cam-name-${camera.id}`}
            name={`cam-name-${camera.id}`}
            type="text"
            className="cam-name-input"
            value={camera.name}
            onChange={(e) => onUpdateCamera(camera.id, { name: e.target.value })}
            aria-label={`Tên khu vực ${camera.id}`}
            title="Nhấn để đổi tên khu vực"
          />
        </div>

        <div className="cam-header-right">
          {connected && (
            <span className="telemetry-tag" title="Tốc độ khung hình thời gian thực">
              {Math.round(fps)} FPS
            </span>
          )}

          <button
            type="button"
            className={`c-btn c-btn-xs ${
              streamActive ? "c-btn-danger" : "c-btn-primary"
            }`}
            onClick={handleToggle}
            title={streamActive ? `Dừng ${camera.id}` : `Phát ${camera.id}`}
          >
            {streamActive ? <IconStop size={10} /> : <IconPlay size={10} />}
            <span>{streamActive ? "Dừng" : "Phát"}</span>
          </button>

          {/* Gộp Nguồn / Vùng Cấm / Phóng to / Gỡ kênh vào 1 menu gọn duy nhất */}
          <div className="popover-anchor" ref={menuRef}>
            <button
              type="button"
              className={`c-btn c-btn-ghost c-btn-icon-xs ${menuOpen ? "active" : ""}`}
              onClick={() => setMenuOpen((prev) => !prev)}
              title={`Tùy chọn kênh ${camera.id}`}
              aria-label={`Tùy chọn kênh ${camera.id}`}
              aria-expanded={menuOpen}
            >
              <IconMoreHorizontal size={14} />
            </button>

            {menuOpen && (
              <div className="hse-popover cam-actions-popover">
                <div className="popover-section-label">Nguồn tín hiệu</div>
                <select
                  id={`cam-source-${camera.id}`}
                  name={`cam-source-${camera.id}`}
                  className="c-select"
                  style={{ width: "100%", height: "28px", fontSize: "11px" }}
                  value={camera.source}
                  disabled={streamActive}
                  onChange={(e) =>
                    onUpdateCamera(camera.id, { source: e.target.value })
                  }
                  aria-label={`Chọn nguồn camera cho ${camera.id}`}
                >
                  <optgroup label="Khu Vực Công Trường (Demo HD)">
                    {videoOptions.map((v) => (
                      <option key={v.path} value={v.path}>
                        {v.label}
                      </option>
                    ))}
                  </optgroup>
                  <optgroup label="Camera Thời Gian Thực">
                    <option value="0">Webcam USB / Laptop (#0)</option>
                    <option value="1">Webcam USB Phụ (#1)</option>
                    <option value="custom">Camera IP (RTSP / HTTP)</option>
                  </optgroup>
                </select>
                {streamActive && (
                  <div className="popover-hint">
                    Dừng luồng để chuyển đổi nguồn tín hiệu.
                  </div>
                )}

                <div className="popover-divider" />

                <button
                  type="button"
                  className="popover-item-btn"
                  onClick={() => {
                    setMenuOpen(false);
                    onOpenZoneEditor?.(camera.id);
                  }}
                >
                  <IconPolygon size={13} />
                  <span>Vùng cấm đa giác (Geofencing)</span>
                </button>

                {!isSpotlight && onPromoteFocus && (
                  <button
                    type="button"
                    className="popover-item-btn"
                    onClick={() => {
                      setMenuOpen(false);
                      onPromoteFocus(camera.id);
                    }}
                  >
                    <IconFocus size={13} />
                    <span>Mở trong chế độ Tiêu điểm</span>
                  </button>
                )}

                <button
                  type="button"
                  className="popover-item-btn"
                  onClick={() => {
                    setMenuOpen(false);
                    onToggleSolo(camera.id);
                  }}
                >
                  {isSolo ? <IconMinimize size={13} /> : <IconMaximize size={13} />}
                  <span>{isSolo ? "Thu nhỏ về lưới" : "Phóng toàn màn hình"}</span>
                </button>

                {canRemove && (
                  <>
                    <div className="popover-divider" />
                    <button
                      type="button"
                      className="popover-item-btn popover-item-danger"
                      onClick={() => {
                        setMenuOpen(false);
                        stopStream();
                        onRemoveCamera(camera.id);
                      }}
                    >
                      <IconTrash size={13} />
                      <span>Gỡ kênh {camera.id}</span>
                    </button>
                  </>
                )}
              </div>
            )}
          </div>
        </div>
      </header>

      {camera.source === "custom" && !streamActive && (
        <div className="cam-rtsp-bar">
          <input
            id={`cam-rtsp-${camera.id}`}
            name={`cam-rtsp-${camera.id}`}
            type="text"
            className="c-input cam-rtsp-input"
            placeholder="Nhập đường dẫn RTSP (VD: rtsp://admin:pass@192.168.1.100:554/stream1)"
            value={camera.customPath || ""}
            onChange={(e) =>
              onUpdateCamera(camera.id, { customPath: e.target.value })
            }
          />
        </div>
      )}

      <div className="cam-viewport" onDoubleClick={() => onToggleSolo(camera.id)}>
        {connected && (
          <div className="cam-hud-overlay">
            <div className="cam-hud-left">
              <span className="hud-chip">
                <span className="hud-live-dot" />
                {riskSummary.total_tracked > 0
                  ? `${riskSummary.total_tracked} công nhân · WRI TB ${riskSummary.average_wri}`
                  : "Đang giám sát"}
              </span>
            </div>

            {hasViolations && (
              <div className="hud-alert-banner">
                <IconAlertTriangle size={12} />
                <span>{formatViolationLabel(violations[0])}</span>
              </div>
            )}
          </div>
        )}

        {frame ? (
          <img
            src={frame}
            alt={`Luồng giám sát ${camera.id} - ${camera.name}`}
            className="cam-video-img"
          />
        ) : (
          <div className="cam-empty-state">
            <div className="cam-empty-icon">
              <IconCamera size={22} />
            </div>
            {streamError ? (
              <p className="cam-error-title">{streamError}</p>
            ) : (
              <p className="cam-empty-title">{camera.name}</p>
            )}
            <button
              type="button"
              className="c-btn c-btn-primary"
              onClick={handleToggle}
            >
              <IconPlay size={11} />
              <span>Bắt Đầu Giám Sát</span>
            </button>
          </div>
        )}

        {isSpotlight && (
          <div className="cam-spotlight-hint">
            Nhấp vào kênh ở cột phải để chuyển nhanh lên Tiêu điểm · Nhấp đúp khung hình để phóng toàn màn hình
          </div>
        )}
      </div>
    </article>
  );
}
