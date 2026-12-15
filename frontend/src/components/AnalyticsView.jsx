import React, { useState, useEffect, useRef, useCallback } from "react";
import {
  IconChartBar,
  IconPolygon,
  IconRefresh,
  IconVideoClip,
  IconAlertTriangle,
  IconCheckCircle,
  IconSparkles,
} from "./Icons";
import { apiFetch } from "../services/apiClient";

const CANONICAL_W = 960;
const CANONICAL_H = 540;

export default function AnalyticsView({
  apiBase,
  cameras,
  camTelemetry,
  canEditZones = true,
  onOpenZoneEditor,
  onSelectEvidence,
  onTriggerWhatIf,
}) {
  const [selectedCamId, setSelectedCamId] = useState(cameras[0]?.id || "CAM-01");
  const [period, setPeriod] = useState("all");
  const [loading, setLoading] = useState(false);
  const [refFrame, setRefFrame] = useState(null);

  const [showThermalLayer, setShowThermalLayer] = useState(true);
  const [showHotspotPins, setShowHotspotPins] = useState(true);
  const [showZoneOverlay, setShowZoneOverlay] = useState(true);

  const [analyticsData, setAnalyticsData] = useState({
    total_analyzed: 0,
    heatmap_points: [],
    shift_stats: [],
    hourly_distribution: [],
    category_breakdown: [],
    camera_scorecard: [],
    zones: [],
  });

  const canvasRef = useRef(null);

  const fetchAnalytics = useCallback(async () => {
    setLoading(true);
    try {
      const camParam = selectedCamId || "all";
      const res = await apiFetch(
        `${apiBase}/api/analytics/heatmap?camera_id=${encodeURIComponent(
          camParam
        )}&period=${encodeURIComponent(period)}`
      );
      if (res.ok) {
        const data = await res.json();
        setAnalyticsData({
          total_analyzed: data.total_analyzed || 0,
          heatmap_points: data.heatmap_points || [],
          shift_stats: data.shift_stats || [],
          hourly_distribution: data.hourly_distribution || [],
          category_breakdown: data.category_breakdown || [],
          camera_scorecard: data.camera_scorecard || [],
          zones: data.zones || [],
        });
      }
    } catch (err) {
      console.error("Lỗi tải dữ liệu phân tích & bản đồ nhiệt:", err);
    } finally {
      setLoading(false);
    }
  }, [apiBase, selectedCamId, period]);

  const fetchRefFrame = useCallback(
    async (camId) => {
      const targetCam =
        camId === "all" ? cameras[0]?.id || "CAM-01" : camId;
      const liveFrame = camTelemetry?.[targetCam]?.frame;
      if (liveFrame) {
        setRefFrame(liveFrame);
        return;
      }
      try {
        const camObj = cameras.find((c) => c.id === targetCam);
        const sourceParam = camObj?.source || "";
        const res = await apiFetch(
          `${apiBase}/api/cameras/${encodeURIComponent(
            targetCam
          )}/reference-frame?source=${encodeURIComponent(sourceParam)}`
        );
        if (res.ok) {
          const data = await res.json();
          if (data.frame) setRefFrame(data.frame);
        }
      } catch (err) {
        console.debug("Ref frame error:", err);
      }
    },
    [apiBase, cameras, camTelemetry]
  );

  useEffect(() => {
    fetchAnalytics();
    fetchRefFrame(selectedCamId);
  }, [fetchAnalytics, fetchRefFrame, selectedCamId]);

  // Vẽ Bản đồ Nhiệt Gaussian (Thermal Risk Heatmap) lên HTML5 Canvas
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    ctx.clearRect(0, 0, CANONICAL_W, CANONICAL_H);

    if (!showThermalLayer) return;

    const points = analyticsData.heatmap_points || [];
    if (points.length === 0) return;

    // Bước 1: Tích lũy cường độ Gaussian trên kênh Alpha
    const offCanvas = document.createElement("canvas");
    offCanvas.width = CANONICAL_W;
    offCanvas.height = CANONICAL_H;
    const offCtx = offCanvas.getContext("2d");

    const radius = 78;
    points.forEach((pt) => {
      const px = Math.round((pt.x || 0.5) * CANONICAL_W);
      const py = Math.round((pt.y || 0.5) * CANONICAL_H);
      const alpha = Math.min(0.65, Math.max(0.18, (pt.weight || 1.0) * 0.28));

      const grad = offCtx.createRadialGradient(px, py, 4, px, py, radius);
      grad.addColorStop(0, `rgba(0, 0, 0, ${alpha})`);
      grad.addColorStop(0.55, `rgba(0, 0, 0, ${alpha * 0.45})`);
      grad.addColorStop(1, "rgba(0, 0, 0, 0)");

      offCtx.fillStyle = grad;
      offCtx.beginPath();
      offCtx.arc(px, py, radius, 0, Math.PI * 2);
      offCtx.fill();
    });

    // Bước 2: Ánh xạ phổ nhiệt công nghiệp (Xanh Ngọc -> Vàng Cam -> Đỏ Crimson)
    const imgData = offCtx.getImageData(0, 0, CANONICAL_W, CANONICAL_H);
    const data = imgData.data;

    for (let i = 0; i < data.length; i += 4) {
      const a = data[i + 3];
      if (a < 8) {
        data[i + 3] = 0;
        continue;
      }
      const norm = a / 255.0;
      let r = 0,
        g = 0,
        b = 0,
        outA = 0;

      if (norm < 0.35) {
        // Vùng rủi ro thấp: Xanh lá ngọc -> Vàng
        const t = norm / 0.35;
        r = Math.round(16 + t * 220);
        g = Math.round(185 + t * 40);
        b = Math.round(129 * (1 - t));
        outA = Math.round(75 + t * 65);
      } else if (norm < 0.7) {
        // Vùng nguy cơ trung bình-cao: Vàng -> Cam đậm
        const t = (norm - 0.35) / 0.35;
        r = Math.round(245);
        g = Math.round(215 - t * 130);
        b = Math.round(15);
        outA = Math.round(140 + t * 50);
      } else {
        // Điểm đen vi phạm (Hotspot): Cam -> Đỏ Crimson rực
        const t = (norm - 0.7) / 0.3;
        r = Math.round(235 + t * 20);
        g = Math.round(85 * (1 - t));
        b = Math.round(45 + t * 25);
        outA = Math.round(190 + t * 35);
      }

      data[i] = r;
      data[i + 1] = g;
      data[i + 2] = b;
      data[i + 3] = outA;
    }

    ctx.putImageData(imgData, 0, 0);
  }, [analyticsData.heatmap_points, showThermalLayer]);

  const maxHourCount = Math.max(
    1,
    ...(analyticsData.hourly_distribution || []).map((h) => h.count || 0)
  );
  const maxCatCount = Math.max(
    1,
    ...(analyticsData.category_breakdown || []).map((c) => c.count || 0)
  );

  return (
    <section className="analytics-workspace">
      {/* THANH CÔNG CỤ PHÂN TÍCH & LỌC KỲ DỮ LIỆU */}
      <div className="workspace-header matrix-toolbar">
        <div className="toolbar-left">
          <div style={{ display: "flex", alignItems: "center", gap: "6px" }}>
            <IconChartBar size={15} />
            <span>PHÂN TÍCH RỦI RO & BẢN ĐỒ NHIỆT KHÔNG GIAN (SPATIAL HEATMAP)</span>
          </div>

          <div className="toolbar-divider" />

          <div style={{ display: "flex", alignItems: "center", gap: "6px" }}>
            <span className="inline-ppe-label">Khu vực:</span>
            <select
              className="c-select"
              value={selectedCamId}
              onChange={(e) => setSelectedCamId(e.target.value)}
            >
              {cameras.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.id} — {c.name}
                </option>
              ))}
              <option value="all">Tất Cả Kênh Camera (Gộp)</option>
            </select>

            <span className="inline-ppe-label">Kỳ dữ liệu:</span>
            <select
              className="c-select"
              value={period}
              onChange={(e) => setPeriod(e.target.value)}
            >
              <option value="all">Toàn Bộ Lịch Sử</option>
              <option value="today">Ca Trực Hôm Nay</option>
              <option value="week">7 Ngày Gần Nhất</option>
              <option value="month">30 Ngày Gần Nhất</option>
            </select>
          </div>
        </div>

        <div className="toolbar-right">
          <button
            type="button"
            className={`ppe-chip ${showThermalLayer ? "ppe-chip-on" : "ppe-chip-off"}`}
            onClick={() => setShowThermalLayer((p) => !p)}
          >
            <span>Lớp Phổ Nhiệt</span>
          </button>
          <button
            type="button"
            className={`ppe-chip ${showHotspotPins ? "ppe-chip-on" : "ppe-chip-off"}`}
            onClick={() => setShowHotspotPins((p) => !p)}
          >
            <span>Điểm Tọa Độ ({analyticsData.heatmap_points.length})</span>
          </button>
          <button
            type="button"
            className={`ppe-chip ${showZoneOverlay ? "ppe-chip-on" : "ppe-chip-off"}`}
            onClick={() => setShowZoneOverlay((p) => !p)}
          >
            <span>Đa Giác Vùng Cấm ({analyticsData.zones.length})</span>
          </button>

          <button
            type="button"
            className="c-btn c-btn-ghost c-btn-xs"
            onClick={() =>
              onOpenZoneEditor(
                selectedCamId === "all" ? cameras[0]?.id || "CAM-01" : selectedCamId
              )
            }
          >
            <IconPolygon size={12} />
            <span>{canEditZones ? "Chỉnh Sửa Vùng Cấm" : "Xem Vùng Cấm"}</span>
          </button>

          <button
            type="button"
            className="c-btn c-btn-primary c-btn-xs"
            onClick={fetchAnalytics}
            disabled={loading}
          >
            <IconRefresh size={12} />
            <span>{loading ? "Đang tải..." : "Làm Mới"}</span>
          </button>
        </div>
      </div>

      {/* BỐ CỤC CHÍNH 2 CỘT: TRÁI (BẢN ĐỒ NHIỆT + BIỂU ĐỒ GIỜ) | PHẢI (PHÂN BỔ NGUYÊN NHÂN + BẢNG XẾP HẠNG KÊNH) */}
      <div className="analytics-grid-body">
        <div className="analytics-col-left">
          {/* 1. KHUNG BẢN ĐỒ NHIỆT KHÔNG GIAN (SPATIAL HEATMAP VIEWPORT) */}
          <div className="analytics-card heatmap-card">
            <div className="analytics-card-head">
              <div>
                <strong>
                  Bản Đồ Nhiệt Điểm Đen Vi Phạm —{" "}
                  {selectedCamId === "all" ? "Toàn Công Trường" : selectedCamId}
                </strong>
                <span className="analytics-sub-badge">
                  {analyticsData.total_analyzed} sự kiện phân tích
                </span>
              </div>
              <div className="heatmap-legend">
                <span className="legend-dot" style={{ background: "#10b981" }} />
                <span>Thấp</span>
                <span className="legend-dot" style={{ background: "#f59e0b" }} />
                <span>Trung bình</span>
                <span className="legend-dot" style={{ background: "#e11d48" }} />
                <span>Điểm đen nguy cấp</span>
              </div>
            </div>

            <div className="heatmap-stage">
              {refFrame ? (
                <img
                  src={refFrame}
                  alt="Nền khu vực bản đồ nhiệt"
                  className="heatmap-bg-img"
                />
              ) : (
                <div className="zone-stage-placeholder">
                  Đang tải khung hình khu vực...
                </div>
              )}

              <canvas
                ref={canvasRef}
                width={CANONICAL_W}
                height={CANONICAL_H}
                className="heatmap-canvas-layer"
              />

              <svg
                viewBox={`0 0 ${CANONICAL_W} ${CANONICAL_H}`}
                className="heatmap-svg-layer"
              >
                {showZoneOverlay &&
                  analyticsData.zones.map((z) => {
                    const pts = (z.points || [])
                      .map((p) => `${p[0]},${p[1]}`)
                      .join(" ");
                    return (
                      <g key={z.zone_id}>
                        <polygon
                          points={pts}
                          fill="none"
                          stroke="#38bdf8"
                          strokeWidth="2.2"
                          strokeDasharray="6 4"
                        />
                      </g>
                    );
                  })}

                {showHotspotPins &&
                  analyticsData.heatmap_points.slice(0, 80).map((pt) => {
                    const cx = Math.round((pt.x || 0.5) * CANONICAL_W);
                    const cy = Math.round((pt.y || 0.5) * CANONICAL_H);
                    const isDvr = !!pt.video_url;
                    return (
                      <g
                        key={pt.id}
                        className="hotspot-pin-group"
                        onClick={() =>
                          onSelectEvidence({
                            snapshotUrl: pt.snapshot_url
                              ? `${apiBase}${pt.snapshot_url}`
                              : null,
                            videoUrl: pt.video_url
                              ? `${apiBase}${pt.video_url}`
                              : null,
                            label: pt.label,
                            cameraId: pt.camera_id,
                            timestamp: pt.timestamp,
                          })
                        }
                      >
                        <circle
                          cx={cx}
                          cy={cy}
                          r={isDvr ? 8 : 6}
                          fill={isDvr ? "#2563eb" : "#e11d48"}
                          stroke="#ffffff"
                          strokeWidth="2"
                        />
                        <title>
                          {pt.label} ({pt.camera_id}) — Nhấn để xem bằng chứng
                        </title>
                      </g>
                    );
                  })}
              </svg>
            </div>
          </div>

          {/* 2. BIỂU ĐỒ XU HƯỚNG THEO KHUNG GIỜ & CA TRỰC */}
          <div className="analytics-card">
            <div className="analytics-card-head">
              <strong>Phân Bố Mật Độ Vi Phạm Theo Ca Trực & Khung Giờ Hoạt Động</strong>
            </div>

            <div className="shift-cards-row">
              {analyticsData.shift_stats.map((sh) => (
                <div key={sh.code} className="shift-stat-box">
                  <div className="shift-title">{sh.shift}</div>
                  <div className="shift-nums">
                    <strong className="shift-total">{sh.count} sự cố</strong>
                    <span className="shift-crit">
                      ({sh.critical} lỗi nghiêm trọng)
                    </span>
                  </div>
                </div>
              ))}
            </div>

            <div className="hourly-bars-wrap">
              {analyticsData.hourly_distribution.map((hb) => {
                const pct = Math.round((hb.count / maxHourCount) * 100);
                return (
                  <div key={hb.hour} className="hour-bar-col">
                    <div className="hour-bar-track">
                      <div
                        className="hour-bar-fill"
                        style={{ height: `${Math.max(6, pct)}%` }}
                        title={`${hb.hour}: ${hb.count} sự cố`}
                      />
                    </div>
                    <span className="hour-bar-label">
                      {hb.hour.replace(":00", "h")}
                    </span>
                  </div>
                );
              })}
            </div>
          </div>
        </div>

        {/* CỘT PHẢI: PHÂN BỔ NGUYÊN NHÂN GỐC RỄ & BẢNG XẾP HẠNG AN TOÀN KHU VỰC */}
        <div className="analytics-col-right">
          {/* 3. PHÂN BỔ 5 NHÓM NGUYÊN NHÂN GỐC RỄ */}
          <div className="analytics-card">
            <div className="analytics-card-head">
              <strong>Cơ Cấu 5 Nhóm Nguyên Nhân Gốc Rễ (HSE Root Causes)</strong>
            </div>

            <div className="cat-breakdown-list">
              {analyticsData.category_breakdown.map((cat) => {
                const widthPct = Math.round((cat.count / maxCatCount) * 100);
                return (
                  <div key={cat.key} className="cat-row">
                    <div className="cat-row-top">
                      <span className="cat-label">{cat.label}</span>
                      <strong className="cat-count">{cat.count}</strong>
                    </div>
                    <div className="cat-progress-bg">
                      <div
                        className="cat-progress-fill"
                        style={{
                          width: `${Math.max(3, widthPct)}%`,
                          background: cat.color,
                        }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {/* 4. BẢNG XẾP HẠNG AN TOÀN TỪNG KÊNH CAMERA */}
          <div className="analytics-card" style={{ flex: 1 }}>
            <div className="analytics-card-head">
              <strong>Bảng Đánh Giá Mức Độ Tuân Thủ Theo Khu Vực (Camera Scorecard)</strong>
            </div>

            <div className="scorecard-table-wrap">
              {analyticsData.camera_scorecard.length === 0 ? (
                <p style={{ fontSize: "12px", color: "var(--text-dim)", padding: "12px 0" }}>
                  Chưa có dữ liệu sự cố được ghi nhận trong kỳ này.
                </p>
              ) : (
                <table className="scorecard-table">
                  <thead>
                    <tr>
                      <th>Kênh</th>
                      <th>Điểm Tuân Thủ</th>
                      <th>Tổng Lỗi</th>
                      <th>DVR 6s</th>
                      <th>Lỗi Phổ Biến Nhất</th>
                      <th>Tác Vụ</th>
                    </tr>
                  </thead>
                  <tbody>
                    {analyticsData.camera_scorecard.map((sc) => (
                      <tr key={sc.camera_id}>
                        <td>
                          <span className="incident-cam-tag">{sc.camera_id}</span>
                          <div style={{ fontSize: "11px", color: "var(--text-dim)" }}>
                            {sc.camera_name}
                          </div>
                        </td>
                        <td>
                          <strong
                            className={
                              sc.compliance_score >= 85
                                ? "text-safe"
                                : sc.compliance_score >= 70
                                ? "text-warning"
                                : "text-danger"
                            }
                            style={{ fontFamily: "var(--font-mono)" }}
                          >
                            {sc.compliance_score}%
                          </strong>
                        </td>
                        <td style={{ fontFamily: "var(--font-mono)", fontWeight: 700 }}>
                          {sc.total_violations}
                        </td>
                        <td>
                          <span className="dvr-badge">
                            <IconVideoClip size={10} /> {sc.dvr_clips_count}
                          </span>
                        </td>
                        <td style={{ fontSize: "11px", fontWeight: 600 }}>
                          {sc.top_violation}
                        </td>
                        <td>
                          <div style={{ display: "flex", gap: "4px" }}>
                            <button
                              type="button"
                              className="c-btn c-btn-ghost c-btn-xs"
                              onClick={() => onOpenZoneEditor(sc.camera_id)}
                              title="Vẽ vùng cấm cho kênh này"
                            >
                              <IconPolygon size={11} />
                            </button>
                            <button
                              type="button"
                              className="c-btn c-btn-ghost c-btn-xs"
                              onClick={() =>
                                onTriggerWhatIf("zone_intrusion", {
                                  camera_id: sc.camera_id,
                                })
                              }
                              title="Chạy AI What-If cho kênh này"
                            >
                              <IconSparkles size={11} />
                            </button>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
