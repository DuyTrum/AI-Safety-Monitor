import React, { useState, useEffect, useCallback, useMemo, useRef } from "react";
import {
  IconSafetyLogo,
  IconGrid1x1,
  IconGrid2x2,
  IconGrid3x2,
  IconFocus,
  IconPlus,
  IconPlay,
  IconStop,
  IconExport,
  IconGear,
  IconSparkles,
  IconLayers,
  IconSidebarOpen,
  IconSidebarClose,
  IconHelmet,
  IconVest,
  IconBoots,
  IconGloves,
  IconGoggles,
  IconChartBar,
  IconVideoClip,
  IconShieldLock,
  IconKey,
  IconLogout,
  IconChevronDown,
} from "./components/Icons";
import CameraTile from "./components/CameraTile";
import ZoneEditorModal from "./components/ZoneEditorModal";
import AnalyticsView from "./components/AnalyticsView";
import AdminPanelView from "./components/AdminPanelView";
import LoginView from "./components/LoginView";
import ChangePasswordModal from "./components/ChangePasswordModal";
import {
  AddCameraModal,
  ReportModal,
  SettingsModal,
  WhatIfModal,
  SnapshotModal,
} from "./components/Modals";
import {
  INITIAL_CAMERAS,
  SITE_PRESET_4_CAMERAS,
  VALID_CAMERA_SOURCES,
  PPE_RULES_LIST,
  getViolationBadge,
} from "./constants/safetyConfig";
import { useAuth } from "./context/useAuth";
import {
  API_BASE,
  WS_BASE,
  apiFetch,
  downloadAuthFile,
} from "./services/apiClient";

const CAMERAS_STORAGE_KEY = "hse_cameras_v3";
const SIDEBAR_STORAGE_KEY = "hse_sidebar_open_v1";

const PPE_ICON_MAP = {
  helmet: IconHelmet,
  vest: IconVest,
  boots: IconBoots,
  gloves: IconGloves,
  goggles: IconGoggles,
};

const ROLE_SHORT_LABELS = {
  admin: "ADMIN",
  safety_officer: "HSE",
  viewer: "VIEWER",
};

function AuthenticatedWorkspace() {
  const { user, isAdmin, canHandleViolations, logout } = useAuth();
  const [showChangePwdModal, setShowChangePwdModal] = useState(false);
  // 1. Trạng thái ẩn/hiện thanh Nhật ký vi phạm
  const [sidebarOpen, setSidebarOpen] = useState(() => {
    try {
      const saved = localStorage.getItem(SIDEBAR_STORAGE_KEY);
      return saved === null ? true : saved === "true";
    } catch {
      return true;
    }
  });

  useEffect(() => {
    try {
      localStorage.setItem(SIDEBAR_STORAGE_KEY, String(sidebarOpen));
    } catch (e) {
      console.debug("Save sidebar state error:", e);
    }
  }, [sidebarOpen]);

  // 2. Quản lý danh sách Đa Kênh Camera (bảo toàn cấu hình khi F5)
  const [cameras, setCameras] = useState(() => {
    try {
      const saved = localStorage.getItem(CAMERAS_STORAGE_KEY);
      if (saved) {
        const parsed = JSON.parse(saved);
        if (
          Array.isArray(parsed) &&
          parsed.length > 0 &&
          parsed.every(
            (c) =>
              VALID_CAMERA_SOURCES.has(c.source) ||
              String(c.source || "").startsWith("data/videos/") ||
              c.source === "mock"
          )
        ) {
          return parsed;
        }
      }
    } catch (e) {
      console.debug("Load saved cameras error:", e);
    }
    return INITIAL_CAMERAS;
  });

  useEffect(() => {
    try {
      localStorage.setItem(CAMERAS_STORAGE_KEY, JSON.stringify(cameras));
    } catch (e) {
      console.debug("Save cameras error:", e);
    }
  }, [cameras]);

  const [gridLayout, setGridLayout] = useState(() => {
    return localStorage.getItem("hse_grid_layout_v3") || "2x2";
  });

  useEffect(() => {
    localStorage.setItem("hse_grid_layout_v3", gridLayout);
  }, [gridLayout]);

  const [soloCamId, setSoloCamId] = useState(null);
  const [focusedCamId, setFocusedCamId] = useState(null);
  const [ppeMenuOpen, setPpeMenuOpen] = useState(false);
  const [channelMenuOpen, setChannelMenuOpen] = useState(false);
  const [userMenuOpen, setUserMenuOpen] = useState(false);

  const ppeMenuRef = useRef(null);
  const channelMenuRef = useRef(null);
  const userMenuRef = useRef(null);

  useEffect(() => {
    const handleOutsideClick = (e) => {
      if (ppeMenuRef.current && !ppeMenuRef.current.contains(e.target)) {
        setPpeMenuOpen(false);
      }
      if (channelMenuRef.current && !channelMenuRef.current.contains(e.target)) {
        setChannelMenuOpen(false);
      }
      if (userMenuRef.current && !userMenuRef.current.contains(e.target)) {
        setUserMenuOpen(false);
      }
    };
    document.addEventListener("mousedown", handleOutsideClick);
    return () => document.removeEventListener("mousedown", handleOutsideClick);
  }, []);

  const activeFocusedCamId = useMemo(() => {
    if (focusedCamId && cameras.some((c) => c.id === focusedCamId)) {
      return focusedCamId;
    }
    return cameras[0]?.id || null;
  }, [focusedCamId, cameras]);

  const handlePromoteFocus = useCallback((camId) => {
    setSoloCamId(null);
    setFocusedCamId(camId);
    setGridLayout("focus");
  }, []);

  const [commandSignal, setCommandSignal] = useState({ action: null, seq: 0 });
  const [availableVideos, setAvailableVideos] = useState([]);
  const [camTelemetry, setCamTelemetry] = useState({});

  // Thống kê & Nhật ký
  const [stats, setStats] = useState({
    total_violations: 0,
    compliance_rate: 100.0,
    violations_today: 0,
    class_stats: {},
  });
  const [violationLog, setViolationLog] = useState([]);
  const [logFilter, setLogFilter] = useState("all");
  const [cameraFilter, setCameraFilter] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");

  // What-If Auditor
  const [showWhatIfModal, setShowWhatIfModal] = useState(false);
  const [whatIfLoading, setWhatIfLoading] = useState(false);
  const [whatIfScenario, setWhatIfScenario] = useState(null);
  const [selectedViolationForWhatIf, setSelectedViolationForWhatIf] =
    useState("tool_drop_hazard");
  const [whatIfCameraContext, setWhatIfCameraContext] = useState(null);

  // Modals & Chế độ hiển thị (Live Matrix vs Analytics & Spatial Heatmap vs Admin)
  const [activeView, setActiveView] = useState("live");
  const [adminInitialTab, setAdminInitialTab] = useState("users");
  const [adminTemplateSection, setAdminTemplateSection] = useState("report");
  const [adminNavSeq, setAdminNavSeq] = useState(0);
  const [showAddCamModal, setShowAddCamModal] = useState(false);
  const [showSettingsModal, setShowSettingsModal] = useState(false);
  const [showReportModal, setShowReportModal] = useState(false);
  const [showZoneModal, setShowZoneModal] = useState(false);
  const [zoneModalCamId, setZoneModalCamId] = useState("CAM-01");
  const [selectedSnapshot, setSelectedSnapshot] = useState(null);

  const handleOpenZoneEditor = useCallback(
    (camId) => {
      setZoneModalCamId(camId || cameras[0]?.id || "CAM-01");
      setShowZoneModal(true);
    },
    [cameras]
  );

  // Cấu hình Cảnh báo & Quy định PPE
  const [notifySettings, setNotifySettings] = useState({
    telegram_enabled: false,
    telegram_bot_token: "",
    telegram_chat_id: "",
    webhook_enabled: false,
    webhook_url: "",
    gemini_api_key: "",
    vlm_provider: "offline_expert",
    snapshot_cooldown: 15,
    active_rules: {
      helmet: true,
      vest: true,
      boots: false,
      gloves: false,
      goggles: false,
    },
    advanced_features: {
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
    },
  });

  const [saveStatus, setSaveStatus] = useState("");
  const [testTelegramStatus, setTestTelegramStatus] = useState("");
  const [isTestingTelegram, setIsTestingTelegram] = useState(false);

  const activePpeSummary = useMemo(() => {
    const active = PPE_RULES_LIST.filter((r) => notifySettings.active_rules?.[r.key]);
    const names = active.map((r) => r.name);
    return {
      count: active.length,
      total: PPE_RULES_LIST.length,
      label:
        names.length === 0
          ? "Không bật"
          : names.length <= 2
          ? names.join(", ")
          : `${names.slice(0, 2).join(", ")} +${names.length - 2}`,
    };
  }, [notifySettings.active_rules]);

  // Tải dữ liệu REST API (kèm JWT Bearer qua apiFetch)
  const fetchStatsAndLogs = useCallback(async () => {
    try {
      const [statsRes, logRes] = await Promise.all([
        apiFetch("/api/stats"),
        apiFetch("/api/violations?limit=80"),
      ]);
      if (statsRes.ok) setStats(await statsRes.json());
      if (logRes.ok) setViolationLog(await logRes.json());
    } catch (e) {
      console.debug("API poll error:", e);
    }
  }, []);

  const fetchInitialData = useCallback(async () => {
    try {
      const [resStats, resLogs, resSettings, resVideos] = await Promise.all([
        apiFetch("/api/stats"),
        apiFetch("/api/violations?limit=80"),
        apiFetch("/api/settings/notifications"),
        apiFetch("/api/videos"),
      ]);
      if (resStats.ok) setStats(await resStats.json());
      if (resLogs.ok) setViolationLog(await resLogs.json());
      if (resSettings.ok) {
        const s = await resSettings.json();
        setNotifySettings(s);
      }
      if (resVideos.ok) {
        const vData = await resVideos.json();
        if (vData.videos?.length > 0) {
          setAvailableVideos(vData.videos);
        }
      }
    } catch (e) {
      console.debug("Initial load error:", e);
    }
  }, []);

  useEffect(() => {
    fetchInitialData();
    const interval = setInterval(fetchStatsAndLogs, 3500);
    return () => clearInterval(interval);
  }, [fetchInitialData, fetchStatsAndLogs]);

  // Cập nhật Telemetry từ từng CameraTile
  const handleTelemetryUpdate = useCallback((camId, data) => {
    setCamTelemetry((prev) => ({
      ...prev,
      [camId]: data,
    }));
    if (data.stats) {
      setStats(data.stats);
    }
  }, []);

  // Tổng hợp trạng thái toàn bộ các luồng Camera
  const aggregatedStreamMetrics = useMemo(() => {
    const entries = Object.entries(camTelemetry).filter(([id]) =>
      cameras.some((c) => c.id === id)
    );
    const activeStreams = entries.filter(([, d]) => d?.connected);
    const activeCount = activeStreams.length;
    const totalFps = activeStreams.reduce((acc, [, d]) => acc + (d.fps || 0), 0);
    const avgFps = activeCount > 0 ? totalFps / activeCount : 0;
    const totalWorkers = activeStreams.reduce(
      (acc, [, d]) => acc + (d.trackedWorkers || 0),
      0
    );
    const allViolations = activeStreams.flatMap(([, d]) => d.violations || []);
    const firstActiveWithFrame = activeStreams.find(([, d]) => d?.frame);

    return {
      activeCount,
      avgFps: Math.round(avgFps),
      totalWorkers,
      liveViolationCount: allViolations.length,
      defaultFrame: firstActiveWithFrame ? firstActiveWithFrame[1].frame : null,
    };
  }, [camTelemetry, cameras]);

  // Thêm / Sửa / Xóa / Preset Camera
  const nextCamNumber = useMemo(() => {
    const nums = cameras.map((c) => {
      const m = c.id.match(/(\d+)/);
      return m ? parseInt(m[1], 10) : 0;
    });
    return Math.max(0, ...nums) + 1;
  }, [cameras]);

  const handleAddCamera = useCallback(
    (newCam) => {
      setCameras((prev) => {
        const next = [...prev, newCam];
        if (next.length === 2 && gridLayout === "1x1") setGridLayout("2x2");
        if (next.length > 4 && gridLayout === "2x2") setGridLayout("3x2");
        return next;
      });
    },
    [gridLayout]
  );

  const handleOpenAdminSection = useCallback((tab, templateSection = "report") => {
    setAdminInitialTab(tab);
    setAdminTemplateSection(templateSection);
    setAdminNavSeq((prev) => prev + 1);
    setActiveView("admin");
  }, []);

  const handleLaunchVideoOnCamera = useCallback(
    (video) => {
      if (!video?.path) return;
      const existing = cameras.find((c) => c.source === video.path);
      if (!existing) {
        const camId = `CAM-${String(nextCamNumber).padStart(2, "0")}`;
        handleAddCamera({
          id: camId,
          name: video.label || `Video Demo #${nextCamNumber}`,
          source: video.path,
          customPath: "",
        });
      }
      setActiveView("live");
    },
    [cameras, nextCamNumber, handleAddCamera]
  );

  const handleUpdateCamera = useCallback((camId, patch) => {
    setCameras((prev) =>
      prev.map((c) => (c.id === camId ? { ...c, ...patch } : c))
    );
  }, []);

  const handleRemoveCamera = useCallback(
    (camId) => {
      setCameras((prev) => prev.filter((c) => c.id !== camId));
      setCamTelemetry((prev) => {
        const copy = { ...prev };
        delete copy[camId];
        return copy;
      });
      if (soloCamId === camId) setSoloCamId(null);
    },
    [soloCamId]
  );

  const handleToggleSolo = useCallback((camId) => {
    setSoloCamId((prev) => (prev === camId ? null : camId));
  }, []);

  const handleLoad4CamPreset = () => {
    setCommandSignal((prev) => ({ action: "stop", seq: prev.seq + 1 }));
    setTimeout(() => {
      setCameras(SITE_PRESET_4_CAMERAS);
      setGridLayout("2x2");
      setSoloCamId(null);
    }, 80);
  };

  const handleStartAllStreams = () => {
    setCommandSignal((prev) => ({ action: "start", seq: prev.seq + 1 }));
  };

  const handleStopAllStreams = () => {
    setCommandSignal((prev) => ({ action: "stop", seq: prev.seq + 1 }));
  };

  // Bật/Tắt quy tắc an toàn PPE (Chỉ Quản trị viên - UC-08)
  const handleToggleRule = async (ruleKey) => {
    if (!isAdmin) return;
    const prevSettings = notifySettings;
    const updated = {
      ...notifySettings.active_rules,
      [ruleKey]: !notifySettings.active_rules[ruleKey],
    };
    const newSettings = { ...notifySettings, active_rules: updated };
    setNotifySettings(newSettings);

    try {
      const res = await apiFetch("/api/settings/notifications", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(newSettings),
      });
      if (!res.ok) {
        setNotifySettings(prevSettings);
      }
    } catch (e) {
      setNotifySettings(prevSettings);
      console.error("Lỗi cập nhật quy định:", e);
    }
  };

  // Kích hoạt phân tích What-If
  const handleTriggerWhatIf = useCallback(
    async (
      hazardType = "tool_drop_hazard",
      context = {},
      frameOverride = null,
      cameraObj = null
    ) => {
      setShowWhatIfModal(true);
      setWhatIfLoading(true);
      setWhatIfScenario(null);
      setSelectedViolationForWhatIf(hazardType);
      if (cameraObj) {
        setWhatIfCameraContext(cameraObj);
      }

      const targetFrame = frameOverride || aggregatedStreamMetrics.defaultFrame;

      try {
        const resp = await apiFetch("/api/simulation/what-if", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            violation_type: hazardType,
            context_data: context,
            image_base64: targetFrame || null,
          }),
        });
        const data = await resp.json();
        if (data.status === "success") {
          setWhatIfScenario(data.scenario);
        }
      } catch (err) {
        console.error("Lỗi gọi API What-If:", err);
      } finally {
        setWhatIfLoading(false);
      }
    },
    [aggregatedStreamMetrics.defaultFrame]
  );

  // Xóa lịch sử vi phạm (Chỉ Quản trị viên)
  const handleClearHistory = async () => {
    if (!isAdmin) return;
    if (
      !window.confirm("Bạn có chắc chắn muốn xóa toàn bộ lịch sử vi phạm không?")
    )
      return;
    try {
      const res = await apiFetch("/api/violations", {
        method: "DELETE",
      });
      if (res.ok) {
        setViolationLog([]);
        setStats((prev) => ({
          ...prev,
          total_violations: 0,
          violations_today: 0,
          compliance_rate: 100.0,
          class_stats: {},
        }));
      }
    } catch (e) {
      console.error("Lỗi khi xóa lịch sử:", e);
    }
  };

  // Lưu cấu hình Cảnh báo (Chỉ Quản trị viên - UC-09)
  const handleSaveSettings = async (e) => {
    e.preventDefault();
    if (!isAdmin) return;
    setSaveStatus("Đang lưu...");
    try {
      const res = await apiFetch("/api/settings/notifications", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(notifySettings),
      });
      const data = await res.json();
      setSaveStatus(
        res.ok && data.status === "success"
          ? "Đã lưu cấu hình thành công!"
          : `Lỗi: ${data.detail || data.message}`
      );
      setTimeout(() => setSaveStatus(""), 3000);
    } catch (err) {
      setSaveStatus(`Lỗi: ${err.message}`);
    }
  };

  // Test gửi Telegram (Chỉ Quản trị viên)
  const handleTestTelegram = async () => {
    if (!isAdmin) return;
    setIsTestingTelegram(true);
    setTestTelegramStatus("Đang gửi thử...");
    try {
      const res = await apiFetch("/api/settings/notifications/test-telegram", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          token: notifySettings.telegram_bot_token.trim(),
          chat_id: notifySettings.telegram_chat_id.trim(),
        }),
      });
      const data = await res.json();
      setTestTelegramStatus(
        res.ok && data.status === "success"
          ? `OK: ${data.message}`
          : `Lỗi: ${data.detail || data.message}`
      );
    } catch (err) {
      setTestTelegramStatus(`Lỗi: ${err.message}`);
    } finally {
      setIsTestingTelegram(false);
    }
  };

  // Xuất Báo cáo Excel (.xlsx kèm ảnh) / ZIP (.zip kèm ảnh) / CSV qua authenticated Blob download
  const handleExportReport = async (period, format = "excel") => {
    const ext = format === "excel" ? "xlsx" : format === "zip" ? "zip" : "csv";
    try {
      await downloadAuthFile(
        `/api/reports/export?period=${encodeURIComponent(
          period
        )}&format=${encodeURIComponent(format)}`,
        `baocao_vipham_${period}.${ext}`
      );
      setShowReportModal(false);
    } catch (err) {
      window.alert(err.message || "Không thể xuất tệp báo cáo.");
    }
  };

  // Cập nhật trạng thái xử lý vi phạm (UC-06: Admin & Cán bộ An toàn)
  const handleUpdateViolationStatus = useCallback(
    async (violationId, newStatus) => {
      if (!canHandleViolations) return;
      try {
        const res = await apiFetch(
          `/api/violations/${encodeURIComponent(violationId)}/status`,
          {
            method: "PATCH",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ status: newStatus, notes: "" }),
          }
        );
        if (res.ok) {
          const updated = await res.json();
          setViolationLog((prev) =>
            prev.map((item) => (item.id === violationId ? updated : item))
          );
          fetchStatsAndLogs();
        }
      } catch (err) {
        console.error("Lỗi cập nhật trạng thái vi phạm:", err);
      }
    },
    [canHandleViolations, fetchStatsAndLogs]
  );

  // Lọc nhật ký theo Mức độ, Trạng thái xử lý VÀ theo Nguồn Camera
  const filteredLogs = useMemo(() => {
    return violationLog.filter((log) => {
      if (cameraFilter !== "all") {
        const logCam = log.camera_id || "CAM-01";
        if (logCam !== cameraFilter) return false;
      }
      if (statusFilter !== "all") {
        const curStatus = log.status || "Pending";
        if (curStatus !== statusFilter) return false;
      }
      if (logFilter === "snapshot") return !!log.snapshot_url;
      if (logFilter === "violation") {
        const b = getViolationBadge(log.type, log.label);
        return b.level === "violation";
      }
      if (logFilter === "hazard") {
        const b = getViolationBadge(log.type, log.label);
        return b.level === "hazard";
      }
      return true;
    });
  }, [violationLog, logFilter, cameraFilter, statusFilter]);

  const pendingCount = useMemo(() => {
    return violationLog.filter((l) => (l.status || "Pending") === "Pending").length;
  }, [violationLog]);

  // Thống kê phân loại sự cố gọn nhẹ
  const analyticsSummary = useMemo(() => {
    const sourceList =
      cameraFilter === "all"
        ? violationLog
        : violationLog.filter((l) => (l.camera_id || "CAM-01") === cameraFilter);

    let helmetCount = 0;
    let vestCount = 0;
    let hazardCount = 0;

    sourceList.forEach((item) => {
      const t = String(item.type || "").toLowerCase();
      if (t === "no-helmet") helmetCount++;
      else if (t === "no-vest") vestCount++;
      else hazardCount++;
    });

    return {
      total: sourceList.length,
      helmetCount,
      vestCount,
      hazardCount,
    };
  }, [violationLog, cameraFilter]);

  const availableCameraIds = useMemo(() => {
    const ids = new Set(cameras.map((c) => c.id));
    violationLog.forEach((l) => {
      if (l.camera_id) ids.add(l.camera_id);
    });
    return Array.from(ids);
  }, [cameras, violationLog]);

  const isFocusModeActive =
    !soloCamId && gridLayout === "focus" && cameras.length > 1;

  const effectiveGridClass = soloCamId
    ? "cam-matrix-solo"
    : cameras.length === 1
    ? "cam-matrix-1x1"
    : gridLayout === "2x2" && cameras.length <= 2
    ? "cam-matrix-2x1"
    : `cam-matrix-${gridLayout}`;

  const focusRowStyle = isFocusModeActive
    ? {
        gridTemplateRows: `34px repeat(${Math.max(
          1,
          cameras.length - 1
        )}, max-content) minmax(0, 1fr)`,
      }
    : undefined;

  return (
    <div className="cctv-app">
      {/* 1. THANH ĐIỀU HÀNH TRUNG TÂM 3 VÙNG TINH GỌN (ĐỒNG BỘ FIGMA) */}
      <header className="cctv-navbar">
        <div className="nav-left">
          <div className="brand-badge">
            <div className="brand-icon">
              <IconSafetyLogo size={20} />
            </div>
            <span className="brand-name">AI SAFETY MONITOR</span>
          </div>

          <div
            className={`live-beacon ${
              aggregatedStreamMetrics.activeCount > 0
                ? "beacon-online"
                : "beacon-standby"
            }`}
          >
            <span className="live-dot" />
            <span>
              {aggregatedStreamMetrics.activeCount > 0
                ? `LIVE ${aggregatedStreamMetrics.activeCount}/${cameras.length}`
                : `${cameras.length} KÊNH`}
            </span>
          </div>

          <div className="nav-kpi-strip">
            <div className="nav-kpi-item">
              <span className="nav-kpi-label">Tuân thủ</span>
              <strong className="nav-kpi-val text-safe">
                {stats.compliance_rate}%
              </strong>
            </div>
            <span className="nav-kpi-sep" />
            <div className="nav-kpi-item">
              <span className="nav-kpi-label">Vi phạm</span>
              <strong
                className={`nav-kpi-val ${
                  stats.violations_today > 0 ? "text-danger" : "text-safe"
                }`}
              >
                {stats.violations_today}
              </strong>
            </div>
          </div>
        </div>

        <div className="nav-center">
          <div className="layout-switcher nav-view-tabs" role="group" aria-label="Chế độ điều hành">
            <button
              type="button"
              className={`layout-btn ${activeView === "live" ? "active" : ""}`}
              onClick={() => setActiveView("live")}
              title="Ma trận camera giám sát trực tiếp"
            >
              <IconGrid2x2 size={13} />
              <span>Giám Sát</span>
            </button>
            <button
              type="button"
              className={`layout-btn ${activeView === "analytics" ? "active" : ""}`}
              onClick={() => setActiveView("analytics")}
              title="Bản đồ nhiệt rủi ro (Spatial Heatmap) & Thống kê ca trực"
            >
              <IconChartBar size={13} />
              <span>Phân Tích</span>
            </button>
            {isAdmin && (
              <button
                type="button"
                className={`layout-btn ${activeView === "admin" ? "active" : ""}`}
                onClick={() => setActiveView("admin")}
                title="Quản lý tài khoản RBAC (UC-11) & Nhật ký Kiểm toán (UC-12)"
              >
                <IconShieldLock size={13} />
                <span>Quản Trị</span>
              </button>
            )}
          </div>
        </div>

        <div className="nav-right">
          <button
            type="button"
            className="c-btn c-btn-ghost"
            onClick={() => setShowReportModal(true)}
            title="Xuất báo cáo Excel / ZIP kèm ảnh bằng chứng"
          >
            <IconExport size={14} />
            <span>Báo Cáo</span>
          </button>

          {isAdmin && (
            <button
              type="button"
              className="c-btn c-btn-ghost"
              onClick={() => setShowSettingsModal(true)}
              title="Cấu hình hệ thống, AI & thông báo (Chỉ Quản trị viên)"
            >
              <IconGear size={14} />
              <span>Cài Đặt</span>
            </button>
          )}

          <button
            type="button"
            className={`c-btn ${
              sidebarOpen ? "c-btn-primary-soft" : "c-btn-ghost"
            }`}
            onClick={() => setSidebarOpen((prev) => !prev)}
            title={
              sidebarOpen
                ? "Ẩn thanh nhật ký để xem camera toàn màn hình"
                : "Mở thanh nhật ký vi phạm"
            }
            aria-expanded={sidebarOpen}
          >
            {sidebarOpen ? (
              <IconSidebarClose size={15} />
            ) : (
              <IconSidebarOpen size={15} />
            )}
            <span>Nhật Ký</span>
            {violationLog.length > 0 && (
              <span
                className={`sidebar-badge-count ${
                  pendingCount > 0 ? "badge-danger" : ""
                }`}
              >
                {violationLog.length}
              </span>
            )}
          </button>

          {user && (
            <div className="popover-anchor" ref={userMenuRef}>
              <button
                type="button"
                className="nav-user-btn"
                onClick={() => {
                  setUserMenuOpen((prev) => !prev);
                  setPpeMenuOpen(false);
                  setChannelMenuOpen(false);
                }}
                aria-expanded={userMenuOpen}
                title={`${user.full_name} (${user.role_label})`}
              >
                <span className={`role-pill role-pill-${user.role}`}>
                  {ROLE_SHORT_LABELS[user.role] || user.role}
                </span>
                <span className="nav-user-name">{user.username}</span>
                <IconChevronDown size={11} />
              </button>

              {userMenuOpen && (
                <div className="hse-popover user-menu-popover">
                  <div className="user-popover-header">
                    <strong>{user.full_name}</strong>
                    <span>{user.role_label}</span>
                  </div>
                  <div className="popover-divider" />
                  <button
                    type="button"
                    className="popover-item-btn"
                    onClick={() => {
                      setUserMenuOpen(false);
                      setShowChangePwdModal(true);
                    }}
                  >
                    <IconKey size={13} />
                    <span>Đổi mật khẩu cá nhân</span>
                  </button>
                  <button
                    type="button"
                    className="popover-item-btn popover-item-danger"
                    onClick={() => {
                      setUserMenuOpen(false);
                      logout();
                    }}
                  >
                    <IconLogout size={13} />
                    <span>Đăng xuất hệ thống</span>
                  </button>
                </div>
              )}
            </div>
          )}
        </div>
      </header>

      {/* 2. KHÔNG GIAN GIÁM SÁT TRÀN VIỀN / PHÂN TÍCH HEATMAP / QUẢN TRỊ & KIỂM TOÁN */}
      <main className="cctv-grid">
        {activeView === "admin" && isAdmin ? (
          <AdminPanelView
            initialTab={adminInitialTab}
            initialTemplateSection={adminTemplateSection}
            navSeq={adminNavSeq}
            onVideosChanged={(list) => setAvailableVideos(list || [])}
            onLaunchVideoOnCamera={handleLaunchVideoOnCamera}
          />
        ) : activeView === "analytics" ? (
          <AnalyticsView
            apiBase={API_BASE}
            cameras={cameras}
            camTelemetry={camTelemetry}
            canEditZones={isAdmin}
            onOpenZoneEditor={handleOpenZoneEditor}
            onSelectEvidence={(ev) => setSelectedSnapshot(ev)}
            onTriggerWhatIf={handleTriggerWhatIf}
          />
        ) : (
        <section className="matrix-workspace">
          <div className="workspace-header matrix-toolbar">
            <div className="toolbar-left">
              <div
                className="layout-switcher"
                role="group"
                aria-label="Bố cục lưới camera"
              >
                <button
                  type="button"
                  className={`layout-btn ${
                    gridLayout === "1x1" && !soloCamId ? "active" : ""
                  }`}
                  onClick={() => {
                    setSoloCamId(null);
                    setGridLayout("1x1");
                  }}
                  title="Xem 1 kênh lớn (1x1)"
                >
                  <IconGrid1x1 size={13} />
                  <span>1x1</span>
                </button>
                <button
                  type="button"
                  className={`layout-btn ${
                    gridLayout === "2x2" && !soloCamId ? "active" : ""
                  }`}
                  onClick={() => {
                    setSoloCamId(null);
                    setGridLayout("2x2");
                  }}
                  title="Lưới 2–4 kênh (2x2)"
                >
                  <IconGrid2x2 size={13} />
                  <span>2x2</span>
                </button>
                <button
                  type="button"
                  className={`layout-btn ${
                    gridLayout === "focus" && !soloCamId ? "active" : ""
                  }`}
                  onClick={() => {
                    setSoloCamId(null);
                    setGridLayout("focus");
                  }}
                  title="Bố cục Tiêu Điểm (1 kênh chính + cột kênh phụ 16:9)"
                >
                  <IconFocus size={13} />
                  <span>Tiêu điểm</span>
                </button>
                <button
                  type="button"
                  className={`layout-btn ${
                    gridLayout === "3x2" && !soloCamId ? "active" : ""
                  }`}
                  onClick={() => {
                    setSoloCamId(null);
                    setGridLayout("3x2");
                  }}
                  title="Lưới 6 kênh (3x2)"
                >
                  <IconGrid3x2 size={13} />
                  <span>3x2</span>
                </button>
              </div>

              {/* Gộp 5 nút PPE thành 1 nút Popover tinh gọn */}
              <div className="popover-anchor" ref={ppeMenuRef}>
                <button
                  type="button"
                  className={`ppe-summary-pill ${
                    activePpeSummary.count > 0 ? "ppe-summary-active" : ""
                  }`}
                  onClick={() => {
                    setPpeMenuOpen((prev) => !prev);
                    setChannelMenuOpen(false);
                    setUserMenuOpen(false);
                  }}
                  aria-expanded={ppeMenuOpen}
                  title="Xem hoặc bật/tắt quy tắc kiểm tra trang bị bảo hộ PPE"
                >
                  <span className="ppe-summary-dot" />
                  <span>
                    Quy tắc PPE: {activePpeSummary.label} ({activePpeSummary.count}/
                    {activePpeSummary.total})
                  </span>
                  <IconChevronDown size={11} />
                </button>

                {ppeMenuOpen && (
                  <div className="hse-popover ppe-popover">
                    <div className="popover-section-label">
                      Quy tắc bảo hộ PPE đang kiểm tra
                    </div>
                    {PPE_RULES_LIST.map((rule) => {
                      const isActive =
                        notifySettings.active_rules?.[rule.key] ?? false;
                      const RuleIcon = PPE_ICON_MAP[rule.key] || IconHelmet;
                      return (
                        <button
                          key={rule.key}
                          type="button"
                          className={`ppe-popover-row ${
                            isActive ? "is-on" : ""
                          }`}
                          onClick={() => handleToggleRule(rule.key)}
                          disabled={!isAdmin}
                        >
                          <div className="ppe-popover-left">
                            <RuleIcon size={14} />
                            <span>{rule.name}</span>
                          </div>
                          <span
                            className={`ppe-mini-switch ${
                              isActive ? "on" : "off"
                            }`}
                          />
                        </button>
                      );
                    })}
                    {!isAdmin && (
                      <div className="popover-hint">
                        Chỉ Quản trị viên được phép thay đổi quy tắc PPE.
                      </div>
                    )}
                  </div>
                )}
              </div>
            </div>

            <div className="toolbar-right">
              {soloCamId && (
                <button
                  type="button"
                  className="c-btn c-btn-ghost c-btn-xs"
                  onClick={() => setSoloCamId(null)}
                >
                  Thu nhỏ về lưới
                </button>
              )}

              {/* Gộp Thêm Kênh & Mẫu 4 Kênh thành 1 menu gọn */}
              <div className="popover-anchor" ref={channelMenuRef}>
                <button
                  type="button"
                  className="c-btn c-btn-ghost c-btn-xs"
                  onClick={() => {
                    setChannelMenuOpen((prev) => !prev);
                    setPpeMenuOpen(false);
                    setUserMenuOpen(false);
                  }}
                  aria-expanded={channelMenuOpen}
                >
                  <IconPlus size={12} />
                  <span>Kênh</span>
                  <IconChevronDown size={11} />
                </button>

                {channelMenuOpen && (
                  <div className="hse-popover channel-popover">
                    <button
                      type="button"
                      className="popover-item-btn"
                      onClick={() => {
                        setChannelMenuOpen(false);
                        setShowAddCamModal(true);
                      }}
                    >
                      <IconPlus size={13} />
                      <span>Thêm kênh camera mới...</span>
                    </button>
                    <button
                      type="button"
                      className="popover-item-btn"
                      onClick={() => {
                        setChannelMenuOpen(false);
                        handleLoad4CamPreset();
                      }}
                    >
                      <IconLayers size={13} />
                      <span>Nạp bộ 4 kênh công trường mẫu</span>
                    </button>
                  </div>
                )}
              </div>

              {aggregatedStreamMetrics.activeCount < cameras.length ? (
                <button
                  type="button"
                  className="c-btn c-btn-primary c-btn-xs"
                  onClick={handleStartAllStreams}
                >
                  <IconPlay size={10} />
                  <span>Phát Tất Cả</span>
                </button>
              ) : (
                <button
                  type="button"
                  className="c-btn c-btn-danger c-btn-xs"
                  onClick={handleStopAllStreams}
                >
                  <IconStop size={10} />
                  <span>Dừng Tất Cả</span>
                </button>
              )}
            </div>
          </div>

          <div
            className={`cam-matrix-container ${effectiveGridClass}`}
            style={focusRowStyle}
          >
            {isFocusModeActive && (
              <div className="cam-dock-header-cell">
                <span className="cam-dock-header-title">
                  KÊNH KHÁC ({cameras.length - 1})
                </span>
                <span className="cam-dock-header-hint">Click để chọn</span>
              </div>
            )}

            {cameras.map((cam) => {
              const isHiddenBySolo = soloCamId && soloCamId !== cam.id;
              const isFocusedHero =
                isFocusModeActive && cam.id === activeFocusedCamId;
              const isFocusDock =
                isFocusModeActive && cam.id !== activeFocusedCamId;
              const tileVariant = isFocusedHero
                ? "spotlight"
                : isFocusDock
                ? "dock"
                : "grid";

              return (
                <div
                  key={cam.id}
                  className={`cam-slot-wrapper ${
                    isHiddenBySolo ? "cam-slot-hidden" : ""
                  } ${isFocusedHero ? "cam-slot-primary" : ""} ${
                    isFocusDock ? "cam-slot-dock" : ""
                  }`}
                >
                  <CameraTile
                    camera={cam}
                    wsBase={WS_BASE}
                    availableVideos={availableVideos}
                    canRemove={cameras.length > 1}
                    isSolo={soloCamId === cam.id}
                    isCompact={gridLayout === "3x2"}
                    viewVariant={tileVariant}
                    commandSignal={commandSignal}
                    onUpdateCamera={handleUpdateCamera}
                    onRemoveCamera={handleRemoveCamera}
                    onToggleSolo={handleToggleSolo}
                    onPromoteFocus={handlePromoteFocus}
                    onTelemetryUpdate={handleTelemetryUpdate}
                    onOpenZoneEditor={handleOpenZoneEditor}
                  />
                </div>
              );
            })}
          </div>
        </section>
        )}

        {/* CỘT PHẢI: THANH NHẬT KÝ VI PHẠM (CÓ THỂ ẨN/HIỆN) */}
        {sidebarOpen && (
          <aside className="incident-list-container">
            <div className="workspace-header">
              <span>NHẬT KÝ VI PHẠM ({filteredLogs.length})</span>
              <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                {isAdmin && violationLog.length > 0 && (
                  <button
                    type="button"
                    onClick={handleClearHistory}
                    className="clear-log-btn"
                  >
                    Xóa tất cả
                  </button>
                )}
                <button
                  type="button"
                  className="c-btn c-btn-ghost c-btn-icon-xs"
                  onClick={() => setSidebarOpen(false)}
                  title="Thu gọn thanh nhật ký"
                  aria-label="Ẩn thanh nhật ký vi phạm"
                >
                  <IconSidebarClose size={14} />
                </button>
              </div>
            </div>

            <div className="incident-filter-bar">
              <div className="filter-chips-group">
                <button
                  type="button"
                  className={`filter-chip ${logFilter === "all" ? "active" : ""}`}
                  onClick={() => setLogFilter("all")}
                >
                  Tất cả
                </button>
                <button
                  type="button"
                  className={`filter-chip ${
                    logFilter === "violation" ? "active" : ""
                  }`}
                  onClick={() => setLogFilter("violation")}
                >
                  Thiếu PPE
                </button>
                <button
                  type="button"
                  className={`filter-chip ${
                    logFilter === "hazard" ? "active" : ""
                  }`}
                  onClick={() => setLogFilter("hazard")}
                >
                  Nguy cơ
                </button>
                <button
                  type="button"
                  className={`filter-chip ${
                    logFilter === "snapshot" ? "active" : ""
                  }`}
                  onClick={() => setLogFilter("snapshot")}
                >
                  Có ảnh
                </button>
              </div>

              <div style={{ display: "flex", gap: "4px" }}>
                <select
                  id="incident-status-filter"
                  name="incident-status-filter"
                  className="c-select cam-filter-select"
                  value={statusFilter}
                  onChange={(e) => setStatusFilter(e.target.value)}
                  aria-label="Lọc theo trạng thái xử lý"
                  title="Lọc theo trạng thái xử lý"
                >
                  <option value="all">Mọi TT</option>
                  <option value="Pending">Chờ xử lý</option>
                  <option value="Reminded">Đã nhắc nhở</option>
                  <option value="Penalized">Đã lập BB</option>
                  <option value="False Positive">Báo giả</option>
                </select>

                <select
                  id="incident-camera-filter"
                  name="incident-camera-filter"
                  className="c-select cam-filter-select"
                  value={cameraFilter}
                  onChange={(e) => setCameraFilter(e.target.value)}
                  aria-label="Lọc sự cố theo kênh"
                >
                  <option value="all">Mọi kênh</option>
                  {availableCameraIds.map((cid) => (
                    <option key={cid} value={cid}>
                      {cid}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="incident-scroll">
              {filteredLogs.length === 0 ? (
                <div className="incident-empty">
                  <p className="incident-empty-title">Chưa có vi phạm nào</p>
                  <p className="incident-empty-sub">
                    Ảnh chụp vi phạm tự động từ các kênh camera sẽ hiển thị tại đây.
                  </p>
                </div>
              ) : (
                filteredLogs.map((log, idx) => {
                  const b = getViolationBadge(log.type, log.label);
                  const time = new Date(log.timestamp).toLocaleTimeString("vi-VN");
                  const camId = log.camera_id || "CAM-01";
                  const curStatus = log.status || "Pending";
                  return (
                    <div
                      key={`${log.id || "log"}-${idx}`}
                      className={`incident-row ${b.rowClass}`}
                    >
                      {log.snapshot_url && (
                        <div
                          className="incident-thumb-sq"
                          onClick={() =>
                            setSelectedSnapshot({
                              snapshotUrl: `${API_BASE}${log.snapshot_url}`,
                              videoUrl: log.video_url
                                ? `${API_BASE}${log.video_url}`
                                : "",
                              label: b.label,
                              cameraId: camId,
                              timestamp: log.timestamp,
                            })
                          }
                          title={
                            log.video_url
                              ? "Nhấn để xem băng bằng chứng DVR 6s & Ảnh"
                              : "Nhấn để phóng to ảnh"
                          }
                        >
                          <img
                            src={`${API_BASE}${log.snapshot_url}`}
                            alt={b.label}
                            onError={(e) => {
                              e.currentTarget.style.display = "none";
                            }}
                          />
                          {log.video_url && (
                            <span className="thumb-dvr-overlay">DVR 6s</span>
                          )}
                        </div>
                      )}
                      <div className="incident-details">
                        <div className="incident-line1">
                          <span
                            className="incident-tag"
                            style={{ color: b.textCol }}
                            title={b.label}
                          >
                            {b.label}
                          </span>
                          <span className="incident-time">{time}</span>
                        </div>
                        <div className="incident-line2">
                          <div className="incident-meta-left">
                            <span className="incident-cam-tag">{camId}</span>
                            <span className="incident-zone-text">
                              {log.camera_name || "Khu vực giám sát"} •{" "}
                              {Math.round(log.confidence * 100)}%
                              {log.updated_by_username
                                ? ` • @${log.updated_by_username}`
                                : ""}
                            </span>
                          </div>
                          <div
                            style={{
                              display: "flex",
                              alignItems: "center",
                              gap: "4px",
                            }}
                          >
                            {log.id && (
                              <select
                                id={`log-status-${log.id}`}
                                name={`log-status-${log.id}`}
                                className="c-select"
                                aria-label={`Cập nhật trạng thái vi phạm ${log.id}`}
                                style={{
                                  fontSize: "10px",
                                  padding: "1px 4px",
                                  height: "20px",
                                  maxWidth: "96px",
                                }}
                                value={curStatus}
                                disabled={!canHandleViolations}
                                onChange={(e) =>
                                  handleUpdateViolationStatus(
                                    log.id,
                                    e.target.value
                                  )
                                }
                                title={
                                  canHandleViolations
                                    ? "Cập nhật trạng thái xử lý vi phạm"
                                    : "Tài khoản chỉ xem không được đổi trạng thái vi phạm"
                                }
                              >
                                <option value="Pending">Chờ xử lý</option>
                                <option value="Reminded">Đã nhắc nhở</option>
                                <option value="Penalized">Đã lập BB</option>
                                <option value="False Positive">Báo giả</option>
                              </select>
                            )}
                            {log.video_url && (
                              <button
                                type="button"
                                className="dvr-badge dvr-badge-btn"
                                onClick={() =>
                                  setSelectedSnapshot({
                                    snapshotUrl: log.snapshot_url
                                      ? `${API_BASE}${log.snapshot_url}`
                                      : "",
                                    videoUrl: `${API_BASE}${log.video_url}`,
                                    label: b.label,
                                    cameraId: camId,
                                    timestamp: log.timestamp,
                                  })
                                }
                                title="Phát đoạn băng bằng chứng 6 giây (3s trước + 3s sau sự cố)"
                              >
                                <IconVideoClip size={10} />
                                <span>DVR 6s</span>
                              </button>
                            )}
                            <button
                              type="button"
                              className="c-btn c-btn-ghost c-btn-icon-xs incident-ai-btn"
                              onClick={() =>
                                handleTriggerWhatIf(log.type, {
                                  confidence: log.confidence,
                                  camera_id: camId,
                                })
                              }
                              title="Phân tích hệ quả an toàn (AI What-If)"
                            >
                              <IconSparkles size={12} />
                            </button>
                          </div>
                        </div>
                      </div>
                    </div>
                  );
                })
              )}
            </div>

            <div className="compact-summary-footer">
              <div className="summary-pill">
                <span className="summary-label">Thiếu mũ</span>
                <strong className="summary-val text-danger">
                  {analyticsSummary.helmetCount}
                </strong>
              </div>
              <div className="summary-pill">
                <span className="summary-label">Thiếu áo</span>
                <strong className="summary-val text-danger">
                  {analyticsSummary.vestCount}
                </strong>
              </div>
              <div className="summary-pill">
                <span className="summary-label">Nguy cơ khác</span>
                <strong className="summary-val text-warning">
                  {analyticsSummary.hazardCount}
                </strong>
              </div>
            </div>
          </aside>
        )}
      </main>

      {/* MODALS */}
      <AddCameraModal
        isOpen={showAddCamModal}
        onClose={() => setShowAddCamModal(false)}
        onAddCamera={handleAddCamera}
        onLoad4CamPreset={handleLoad4CamPreset}
        availableVideos={availableVideos}
        nextCamNumber={nextCamNumber}
        canManageVideos={isAdmin}
        onOpenVideoLibrary={() => handleOpenAdminSection("videos")}
      />

      <ReportModal
        isOpen={showReportModal}
        onClose={() => setShowReportModal(false)}
        onExport={handleExportReport}
        canEditTemplates={isAdmin}
        onOpenReportTemplates={() => handleOpenAdminSection("templates", "report")}
      />

      <SettingsModal
        isOpen={showSettingsModal}
        onClose={() => setShowSettingsModal(false)}
        notifySettings={notifySettings}
        setNotifySettings={setNotifySettings}
        onSaveSettings={handleSaveSettings}
        onTestTelegram={handleTestTelegram}
        isTestingTelegram={isTestingTelegram}
        testTelegramStatus={testTelegramStatus}
        saveStatus={saveStatus}
        onOpenTelegramTemplates={() =>
          handleOpenAdminSection("templates", "telegram")
        }
      />

      <WhatIfModal
        isOpen={showWhatIfModal}
        onClose={() => setShowWhatIfModal(false)}
        loading={whatIfLoading}
        scenario={whatIfScenario}
        selectedType={selectedViolationForWhatIf}
        cameraContext={whatIfCameraContext}
        onSelectScenarioType={(type) =>
          handleTriggerWhatIf(type, {}, null, whatIfCameraContext)
        }
      />

      <SnapshotModal
        snapshotUrl={selectedSnapshot}
        onClose={() => setSelectedSnapshot(null)}
      />

      <ZoneEditorModal
        isOpen={showZoneModal}
        onClose={() => setShowZoneModal(false)}
        apiBase={API_BASE}
        cameras={cameras}
        initialCameraId={zoneModalCamId}
        camTelemetry={camTelemetry}
        canEditZones={isAdmin}
      />

      <ChangePasswordModal
        isOpen={showChangePwdModal}
        onClose={() => setShowChangePwdModal(false)}
      />
    </div>
  );
}

function App() {
  const { authLoading, isAuthenticated } = useAuth();

  if (authLoading) {
    return (
      <div className="login-shell">
        <div className="login-loading-box">
          <div className="brand-icon login-brand-icon">
            <IconSafetyLogo size={22} />
          </div>
          <span>Đang kiểm tra phiên đăng nhập an toàn...</span>
        </div>
      </div>
    );
  }

  if (!isAuthenticated) {
    return <LoginView />;
  }

  return <AuthenticatedWorkspace />;
}

export default App;
