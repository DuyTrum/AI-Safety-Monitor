import React, { useState, useEffect, useRef, useCallback } from "react";
import {
  IconClose,
  IconPolygon,
  IconPlus,
  IconTrash,
  IconRefresh,
  IconCheckCircle,
  IconUsers,
} from "./Icons";
import { ZONE_TYPES_LIST, ZONE_SEVERITY_LIST } from "../constants/safetyConfig";
import { apiFetch } from "../services/apiClient";

const CANONICAL_W = 960;
const CANONICAL_H = 540;

export default function ZoneEditorModal({
  isOpen,
  onClose,
  apiBase,
  cameras,
  initialCameraId,
  camTelemetry,
  canEditZones = true,
}) {
  const [selectedCamId, setSelectedCamId] = useState(
    initialCameraId || cameras[0]?.id || "CAM-01"
  );
  const [zones, setZones] = useState([]);
  const [refFrame, setRefFrame] = useState(null);
  const [loadingFrame, setLoadingFrame] = useState(false);

  // Đa giác đang vẽ (tọa độ chuẩn 960x540)
  const [points, setPoints] = useState([]);
  const [hoverPt, setHoverPt] = useState(null);

  // Cấu hình vùng mới
  const [zoneName, setZoneName] = useState("Khu vực Hố móng / Giàn giáo");
  const [zoneType, setZoneType] = useState("restricted_access");
  const [severity, setSeverity] = useState("danger");
  const [maxWorkers, setMaxWorkers] = useState(0);
  const [applyAllCams, setApplyAllCams] = useState(false);
  const [statusMsg, setStatusMsg] = useState("");

  const svgRef = useRef(null);

  useEffect(() => {
    if (initialCameraId) {
      setSelectedCamId(initialCameraId);
    }
  }, [initialCameraId]);

  const fetchZones = useCallback(async () => {
    try {
      const res = await apiFetch(`${apiBase}/api/zones`);
      if (res.ok) {
        const data = await res.json();
        setZones(data.zones || []);
      }
    } catch (err) {
      console.error("Lỗi tải danh sách vùng cấm:", err);
    }
  }, [apiBase]);

  const fetchReferenceFrame = useCallback(
    async (camId) => {
      // Ưu tiên lấy frame trực tiếp từ luồng đang chạy
      const liveFrame = camTelemetry?.[camId]?.frame;
      if (liveFrame) {
        setRefFrame(liveFrame);
        return;
      }
      setLoadingFrame(true);
      try {
        const camObj = cameras.find((c) => c.id === camId);
        const sourceParam = camObj?.source || "";
        const res = await apiFetch(
          `${apiBase}/api/cameras/${encodeURIComponent(
            camId
          )}/reference-frame?source=${encodeURIComponent(sourceParam)}`
        );
        if (res.ok) {
          const data = await res.json();
          if (data.frame) {
            setRefFrame(data.frame);
          }
        }
      } catch (err) {
        console.error("Lỗi lấy khung hình tham chiếu:", err);
      } finally {
        setLoadingFrame(false);
      }
    },
    [apiBase, cameras, camTelemetry]
  );

  useEffect(() => {
    if (isOpen) {
      fetchZones();
      fetchReferenceFrame(selectedCamId);
    }
  }, [isOpen, selectedCamId, fetchZones, fetchReferenceFrame]);

  if (!isOpen) return null;

  const getSvgCoords = (e) => {
    if (!svgRef.current) return null;
    const rect = svgRef.current.getBoundingClientRect();
    if (rect.width === 0 || rect.height === 0) return null;
    const scaleX = CANONICAL_W / rect.width;
    const scaleY = CANONICAL_H / rect.height;
    const x = Math.round(
      Math.max(0, Math.min(CANONICAL_W, (e.clientX - rect.left) * scaleX))
    );
    const y = Math.round(
      Math.max(0, Math.min(CANONICAL_H, (e.clientY - rect.top) * scaleY))
    );
    return [x, y];
  };

  const handleCanvasClick = (e) => {
    if (!canEditZones) return;
    const pt = getSvgCoords(e);
    if (!pt) return;
    setPoints((prev) => [...prev, pt]);
  };

  const handleMouseMove = (e) => {
    if (!canEditZones) return;
    const pt = getSvgCoords(e);
    setHoverPt(pt);
  };

  const handleUndoPoint = () => {
    setPoints((prev) => prev.slice(0, -1));
  };

  const handleClearPoints = () => {
    setPoints([]);
  };

  const handleApplyQuickPresetRect = () => {
    if (!canEditZones) return;
    setPoints([
      [210, 140],
      [750, 140],
      [780, 460],
      [180, 460],
    ]);
  };

  const handleSaveZone = async (e) => {
    e.preventDefault();
    if (!canEditZones) {
      setStatusMsg("Chỉ Quản trị viên Hệ thống được phép tạo hoặc chỉnh sửa vùng nguy hiểm.");
      return;
    }
    if (points.length < 3) {
      setStatusMsg("Vui lòng click chấm ít nhất 3 đỉnh trên khung hình camera!");
      return;
    }
    const zoneId = `zone_${selectedCamId.toLowerCase().replace(/[^a-z0-9]/g, "")}_${Date.now()
      .toString()
      .slice(-5)}`;
    const payload = {
      zone_id: zoneId,
      name: zoneName.trim() || "Vùng Giám Sát An Toàn",
      zone_type: zoneType,
      points: points,
      severity: severity,
      is_active: true,
      penalty_score: severity === "critical" ? 95.0 : severity === "danger" ? 80.0 : 55.0,
      camera_id: applyAllCams ? "ALL" : selectedCamId,
      max_workers: Math.max(0, parseInt(String(maxWorkers || "0"), 10)),
    };

    try {
      const res = await apiFetch(`${apiBase}/api/zones`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (res.ok) {
        setPoints([]);
        setStatusMsg("Đã lưu và kích hoạt vùng giám sát thành công!");
        fetchZones();
        setTimeout(() => setStatusMsg(""), 3000);
      } else {
        const err = await res.json();
        setStatusMsg(`Lỗi: ${err.detail || "Không thể lưu vùng"}`);
      }
    } catch (err) {
      setStatusMsg(`Lỗi kết nối: ${err.message}`);
    }
  };

  const handleToggleZone = async (zoneId) => {
    if (!canEditZones) return;
    try {
      const res = await apiFetch(
        `${apiBase}/api/zones/${encodeURIComponent(zoneId)}/toggle`,
        { method: "PATCH" }
      );
      if (res.ok) {
        fetchZones();
      }
    } catch (err) {
      console.error("Lỗi bật/tắt vùng:", err);
    }
  };

  const handleDeleteZone = async (zoneId) => {
    if (!canEditZones) return;
    try {
      const res = await apiFetch(
        `${apiBase}/api/zones/${encodeURIComponent(zoneId)}`,
        { method: "DELETE" }
      );
      if (res.ok) {
        fetchZones();
      }
    } catch (err) {
      console.error("Lỗi xóa vùng:", err);
    }
  };

  const visibleZonesOnCanvas = zones.filter(
    (z) =>
      !z.camera_id ||
      z.camera_id === "ALL" ||
      z.camera_id.toUpperCase() === selectedCamId.toUpperCase()
  );

  const severityColorMap = {
    warning: "#d97706",
    danger: "#ea580c",
    critical: "#e11d48",
  };

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div
        className="zone-studio-card"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="modal-head">
          <div className="modal-head-title">
            <IconPolygon size={16} />
            <span>
              TRÌNH VẼ VÙNG NGUY HIỂM ĐA GIÁC & KIỂM SOÁT QUÂN SỐ (GEOFENCING STUDIO)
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

        <div className="zone-studio-body">
          {/* CỘT TRÁI: BÀN VẼ ĐA GIÁC TRỰC TIẾP TRÊN KHUNG HÌNH CAMERA */}
          <div className="zone-canvas-pane">
            <div className="zone-canvas-toolbar">
              <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                <label className="field-label" style={{ margin: 0 }}>
                  Kênh Camera:
                </label>
                <select
                  className="c-select"
                  value={selectedCamId}
                  onChange={(e) => {
                    setSelectedCamId(e.target.value);
                    setPoints([]);
                  }}
                >
                  {cameras.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.id} — {c.name}
                    </option>
                  ))}
                </select>
                <button
                  type="button"
                  className="c-btn c-btn-ghost c-btn-xs"
                  onClick={() => fetchReferenceFrame(selectedCamId)}
                  title="Tải lại ảnh khung hình hiện trường"
                >
                  <IconRefresh size={12} />
                  <span>Làm mới ảnh nền</span>
                </button>
              </div>

              <div style={{ display: "flex", alignItems: "center", gap: "6px" }}>
                <button
                  type="button"
                  className="c-btn c-btn-ghost c-btn-xs"
                  onClick={handleApplyQuickPresetRect}
                  title="Tạo nhanh khung tứ giác mẫu ở giữa màn hình"
                >
                  Khung Mẫu 4 Đỉnh
                </button>
                <button
                  type="button"
                  className="c-btn c-btn-ghost c-btn-xs"
                  onClick={handleUndoPoint}
                  disabled={points.length === 0}
                >
                  Hoàn tác đỉnh ({points.length})
                </button>
                <button
                  type="button"
                  className="c-btn c-btn-ghost c-btn-xs"
                  onClick={handleClearPoints}
                  disabled={points.length === 0}
                >
                  Xóa đang vẽ
                </button>
              </div>
            </div>

            <div className="zone-drawing-stage">
              {refFrame ? (
                <img
                  src={refFrame}
                  alt="Khung hình tham chiếu"
                  className="zone-stage-img"
                  draggable={false}
                />
              ) : (
                <div className="zone-stage-placeholder">
                  {loadingFrame
                    ? "Đang trích xuất khung hình chuẩn 960x540 từ Camera..."
                    : "Chưa có ảnh nền"}
                </div>
              )}

              <svg
                ref={svgRef}
                viewBox={`0 0 ${CANONICAL_W} ${CANONICAL_H}`}
                className="zone-svg-overlay"
                onClick={handleCanvasClick}
                onMouseMove={handleMouseMove}
                onMouseLeave={() => setHoverPt(null)}
              >
                {/* 1. Hiển thị các vùng đã lưu trên kênh này */}
                {visibleZonesOnCanvas.map((z) => {
                  const col = severityColorMap[z.severity] || "#e11d48";
                  const ptsStr = (z.points || [])
                    .map((p) => `${p[0]},${p[1]}`)
                    .join(" ");
                  const cx =
                    z.points?.length > 0
                      ? Math.round(
                          z.points.reduce((acc, p) => acc + p[0], 0) /
                            z.points.length
                        )
                      : 480;
                  const cy =
                    z.points?.length > 0
                      ? Math.round(
                          z.points.reduce((acc, p) => acc + p[1], 0) /
                            z.points.length
                        )
                      : 270;

                  return (
                    <g key={z.zone_id} opacity={z.is_active ? 0.92 : 0.35}>
                      <polygon
                        points={ptsStr}
                        fill={col}
                        fillOpacity="0.24"
                        stroke={col}
                        strokeWidth="2.5"
                        strokeDasharray={z.is_active ? "none" : "6 4"}
                      />
                      <rect
                        x={cx - 110}
                        y={cy - 14}
                        width="220"
                        height="26"
                        rx="4"
                        fill="#0f172a"
                        fillOpacity="0.86"
                        stroke={col}
                        strokeWidth="1"
                      />
                      <text
                        x={cx}
                        y={cy + 3}
                        textAnchor="middle"
                        fill="#ffffff"
                        fontSize="12"
                        fontWeight="700"
                        fontFamily="var(--font-mono)"
                      >
                        {z.name}
                        {z.max_workers > 0 ? ` (Tối đa ${z.max_workers} người)` : " (CẤM)"}
                      </text>
                    </g>
                  );
                })}

                {/* 2. Đa giác đang được người dùng click vẽ */}
                {points.length > 0 && (
                  <g>
                    <polygon
                      points={points.map((p) => `${p[0]},${p[1]}`).join(" ")}
                      fill="#2563eb"
                      fillOpacity="0.28"
                      stroke="#2563eb"
                      strokeWidth="2.5"
                    />
                    {hoverPt && (
                      <line
                        x1={points[points.length - 1][0]}
                        y1={points[points.length - 1][1]}
                        x2={hoverPt[0]}
                        y2={hoverPt[1]}
                        stroke="#60a5fa"
                        strokeWidth="2"
                        strokeDasharray="5 4"
                      />
                    )}
                    {points.map((pt, idx) => (
                      <g key={idx}>
                        <circle
                          cx={pt[0]}
                          cy={pt[1]}
                          r="6"
                          fill="#ffffff"
                          stroke="#2563eb"
                          strokeWidth="2.5"
                        />
                        <text
                          x={pt[0] + 9}
                          y={pt[1] - 7}
                          fill="#ffffff"
                          fontSize="11"
                          fontWeight="700"
                          fontFamily="var(--font-mono)"
                          style={{ textShadow: "0 1px 3px #000" }}
                        >
                          #{idx + 1}
                        </text>
                      </g>
                    ))}
                  </g>
                )}
              </svg>
            </div>

            <div className="zone-canvas-hint">
              <span>
                💡 <strong>Hướng dẫn:</strong> Click chuột trái trực tiếp lên hình ảnh camera để chấm các đỉnh đa giác (tối thiểu 3 đỉnh). Sau đó điền thông tin ở cột phải và bấm <strong>Lưu & Kích Hoạt Vùng</strong>.
              </span>
            </div>
          </div>

          {/* CỘT PHẢI: BIỂU MẪU CẤU HÌNH VÙNG & DANH SÁCH VÙNG HIỆN CÓ */}
          <div className="zone-config-pane">
            <form onSubmit={handleSaveZone} className="zone-form-card">
              <div className="settings-section-title">
                <IconPlus size={14} />
                <span>Thiết Lập Vùng Giám Sát Mới ({points.length} đỉnh)</span>
              </div>

              <div className="field-group">
                <label className="field-label">Tên Khu Vực / Vùng Nguy Hiểm</label>
                <input
                  type="text"
                  className="c-input"
                  style={{ width: "100%" }}
                  placeholder="VD: Hố móng Trục B2, Sàn Giàn Giáo Tầng 3..."
                  value={zoneName}
                  onChange={(e) => setZoneName(e.target.value)}
                  required
                />
              </div>

              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "8px" }}>
                <div className="field-group">
                  <label className="field-label">Loại Nguy Cơ</label>
                  <select
                    className="c-select"
                    style={{ width: "100%" }}
                    value={zoneType}
                    onChange={(e) => setZoneType(e.target.value)}
                  >
                    {ZONE_TYPES_LIST.map((zt) => (
                      <option key={zt.value} value={zt.value}>
                        {zt.label}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="field-group">
                  <label className="field-label">Cấp Độ Cảnh Báo</label>
                  <select
                    className="c-select"
                    style={{ width: "100%" }}
                    value={severity}
                    onChange={(e) => setSeverity(e.target.value)}
                  >
                    {ZONE_SEVERITY_LIST.map((zs) => (
                      <option key={zs.value} value={zs.value}>
                        {zs.label}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="field-group">
                <label className="field-label">
                  <IconUsers size={12} /> Giới hạn quân số tối đa trong vùng (0 = Cấm xâm nhập hoàn toàn)
                </label>
                <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                  <input
                    type="number"
                    min={0}
                    max={50}
                    className="c-input"
                    style={{ width: "90px", fontFamily: "var(--font-mono)", fontWeight: 700 }}
                    value={maxWorkers}
                    onChange={(e) =>
                      setMaxWorkers(Math.max(0, parseInt(e.target.value || "0", 10)))
                    }
                  />
                  <span style={{ fontSize: "11px", color: "var(--text-dim)" }}>
                    {maxWorkers === 0
                      ? "Báo động ngay khi có bất kỳ ai bước vào (zone_intrusion)"
                      : `Cho phép tối đa ${maxWorkers} người; báo động quá tải (zone_overcrowding) nếu vượt quá`}
                  </span>
                </div>
              </div>

              <label className="checkbox-row">
                <input
                  type="checkbox"
                  checked={applyAllCams}
                  onChange={(e) => setApplyAllCams(e.target.checked)}
                />
                <span>Áp dụng vùng này cho tất cả các kênh Camera (ALL)</span>
              </label>

              {statusMsg && <div className="status-feedback">{statusMsg}</div>}

              <button
                type="submit"
                className="c-btn c-btn-primary"
                style={{ width: "100%", justifyContent: "center", marginTop: "4px" }}
                disabled={!canEditZones}
                title={
                  canEditZones
                    ? "Lưu và kích hoạt vùng đa giác"
                    : "Chỉ Quản trị viên được phép tạo/chỉnh sửa vùng cấm"
                }
              >
                <IconCheckCircle size={14} />
                <span>
                  {canEditZones
                    ? "Lưu & Kích Hoạt Vùng Đa Giác"
                    : "Chế Độ Chỉ Xem (Cần Quyền Admin)"}
                </span>
              </button>
            </form>

            <div className="zone-list-card">
              <div className="settings-section-title">
                <span>Danh Sách Vùng Đang Quản Lý ({zones.length})</span>
              </div>

              <div className="zone-items-scroll">
                {zones.length === 0 ? (
                  <p style={{ fontSize: "12px", color: "var(--text-dim)", padding: "8px 0" }}>
                    Chưa có vùng nguy hiểm nào. Hãy chấm các đỉnh trên khung hình bên trái để tạo mới.
                  </p>
                ) : (
                  zones.map((z) => (
                    <div
                      key={z.zone_id}
                      className={`zone-item-row ${z.is_active ? "zone-row-active" : "zone-row-off"}`}
                    >
                      <div className="zone-item-info">
                        <div className="zone-item-title">
                          <span
                            className="zone-sev-dot"
                            style={{
                              background: severityColorMap[z.severity] || "#e11d48",
                            }}
                          />
                          <strong>{z.name}</strong>
                          <span className="incident-cam-tag">
                            {z.camera_id || "ALL"}
                          </span>
                        </div>
                        <div className="zone-item-sub">
                          {z.points?.length || 0} đỉnh •{" "}
                          {z.max_workers > 0
                            ? `Tối đa ${z.max_workers} người`
                            : "Vùng cấm tuyệt đối"}
                        </div>
                      </div>

                      <div className="zone-item-actions">
                        <button
                          type="button"
                          className={`c-btn c-btn-xs ${
                            z.is_active ? "c-btn-primary" : "c-btn-ghost"
                          }`}
                          onClick={() => handleToggleZone(z.zone_id)}
                          disabled={!canEditZones}
                        >
                          {z.is_active ? "Đang Bật" : "Đang Tắt"}
                        </button>
                        {canEditZones && (
                          <button
                            type="button"
                            className="c-btn c-btn-ghost c-btn-icon-xs"
                            onClick={() => handleDeleteZone(z.zone_id)}
                            title="Xóa vùng này"
                          >
                            <IconTrash size={13} />
                          </button>
                        )}
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
