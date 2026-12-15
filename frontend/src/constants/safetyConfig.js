// Chuẩn hóa cấu hình An toàn Lao động, Nhãn Vi phạm & Danh mục Camera Đa Luồng

export const CURATED_VIDEO_SOURCES = [
  {
    path: "data/videos/42926-434300944.mp4",
    label: "Khu A — Toàn Cảnh Sàn Thi Công Mái",
  },
  {
    path: "data/videos/real_ppe_site_02.mp4",
    label: "Khu B — Cổng Kiểm Soát & Xe Cơ Giới",
  },
  {
    path: "data/videos/67460-522170651_medium.mp4",
    label: "Khu C — Bãi Vật Liệu (Vi Phạm Không Mũ)",
  },
  {
    path: "data/videos/real_ppe_site_03.mp4",
    label: "Khu D — Lắp Đặt Thiết Bị (Đạt Chuẩn PPE)",
  },
  {
    path: "data/videos/real_ppe_site_01.mp4",
    label: "Khu E — Kiểm Định Kỹ Thuật Hiện Trường",
  },
];

export const VALID_CAMERA_SOURCES = new Set([
  ...CURATED_VIDEO_SOURCES.map((v) => v.path),
  "0",
  "1",
  "custom",
]);

export const INITIAL_CAMERAS = [
  {
    id: "CAM-01",
    name: "Sàn Thi Công Khu A",
    source: "data/videos/42926-434300944.mp4",
    customPath: "",
  },
  {
    id: "CAM-02",
    name: "Cổng Kiểm Soát Khu B",
    source: "data/videos/real_ppe_site_02.mp4",
    customPath: "",
  },
];

export const SITE_PRESET_4_CAMERAS = [
  {
    id: "CAM-01",
    name: "Sàn Thi Công Khu A",
    source: "data/videos/42926-434300944.mp4",
    customPath: "",
  },
  {
    id: "CAM-02",
    name: "Cổng Kiểm Soát Khu B",
    source: "data/videos/real_ppe_site_02.mp4",
    customPath: "",
  },
  {
    id: "CAM-03",
    name: "Bãi Vật Liệu Khu C",
    source: "data/videos/67460-522170651_medium.mp4",
    customPath: "",
  },
  {
    id: "CAM-04",
    name: "Khu Lắp Đặt Khu D",
    source: "data/videos/real_ppe_site_03.mp4",
    customPath: "",
  },
];

export const PPE_RULES_LIST = [
  { key: "helmet", name: "Mũ Bảo Hộ", shortName: "Mũ", code: "PPE-01" },
  { key: "vest", name: "Áo Phản Quang", shortName: "Áo", code: "PPE-02" },
  { key: "boots", name: "Ủng Bảo Hộ", shortName: "Ủng", code: "PPE-03" },
  { key: "gloves", name: "Găng Tay", shortName: "Găng", code: "PPE-04" },
  { key: "goggles", name: "Kính Bảo Hộ", shortName: "Kính", code: "PPE-05" },
];

export const WHATIF_QUICK_SCENARIOS = [
  { type: "relation_imminent_collision_with_vehicle", label: "Va Chạm Xe Cơ Giới" },
  { type: "relation_standing_in_blind_spot_of_vehicle", label: "Điểm Mù Máy Móc" },
  { type: "fire_smoke_detected", label: "Phát Hiện Khói / Lửa" },
  { type: "zone_overcrowding", label: "Quá Tải Quân Số Vùng" },
  { type: "phone_usage_hazard", label: "Dùng Điện Thoại" },
  { type: "tool_drop_hazard", label: "Rơi Dụng Cụ Trên Cao" },
  { type: "on_scaffold_unhooked", label: "Chưa Móc Dây Neo" },
  { type: "fall_detected", label: "Té Ngã Bất Động" },
  { type: "zone_intrusion", label: "Vào Hố Móng / Vùng Cấm" },
  { type: "no-helmet", label: "Không Đội Mũ Bảo Hộ" },
];

export const ZONE_TYPES_LIST = [
  { value: "restricted_access", label: "Khu Vực Cấm Phận Sự (Restricted)" },
  { value: "excavation_pit", label: "Hố Móng Sâu / Hào Kỹ Thuật" },
  { value: "scaffold_drop_zone", label: "Sàn Giàn Giáo / Chân Vật Rơi" },
  { value: "machinery_proximity", label: "Bán Kính Quay Xe Cơ Giới / Cẩu" },
  { value: "edge_fall_hazard", label: "Mép Sàn Cao Không Lan Can" },
];

export const ZONE_SEVERITY_LIST = [
  { value: "warning", label: "Cảnh Báo (Vàng)", color: "#d97706" },
  { value: "danger", label: "Nguy Hiểm Cao (Cam Đỏ)", color: "#ea580c" },
  { value: "critical", label: "Khẩn Cấp / Cấm Tuyệt Đối (Đỏ)", color: "#e11d48" },
];

// Chuẩn hóa tên vi phạm sang Tiếng Việt chuẩn mực
export function formatViolationLabel(rawType, fallbackLabel = "") {
  if (fallbackLabel && fallbackLabel !== rawType) return fallbackLabel;
  if (!rawType) return "Sự cố an toàn";

  const type = String(rawType).trim();

  // 1. Nhóm PPE tiêu chuẩn
  const ppeMap = {
    "no-helmet": "Không đội mũ bảo hộ",
    "no-vest": "Không mặc áo phản quang",
    "no-boots": "Không đi ủng bảo hộ",
    "no-gloves": "Không đeo găng tay",
    "no-goggles": "Không đeo kính bảo hộ",
    helmet: "Mũ bảo hộ",
    vest: "Áo phản quang",
    boots: "Ủng bảo hộ",
    gloves: "Găng tay",
    goggles: "Kính bảo hộ",
  };
  if (ppeMap[type]) return ppeMap[type];

  // 2. Nhóm an toàn tư thế, độ cao & thị giác nâng cao
  const heightMap = {
    fall_detected: "Phát hiện té ngã / Bất động",
    zone_intrusion: "Xâm nhập vùng nguy hiểm",
    on_scaffold_no_harness: "Trên giàn giáo không đeo dây an toàn",
    on_scaffold_unhooked: "Dây an toàn chưa móc chốt neo",
    tool_drop_hazard: "Nguy cơ rơi dụng cụ từ trên cao",
    fire_smoke_detected: "Phát hiện khói / lửa / tia lửa hàn",
    zone_overcrowding: "Quá tải quân số trong vùng hạn chế",
    phone_usage_hazard: "Sử dụng điện thoại trong vùng nguy hiểm",
  };
  if (heightMap[type]) return heightMap[type];

  // 3. Nhóm quan hệ ngữ nghĩa thị giác & va chạm máy móc
  if (type.startsWith("relation_")) {
    const rel = type.replace(/^relation_/, "");

    const ttcMatch = rel.match(/ttc[_\s]*([0-9.]+s?)/i);
    if (rel.includes("collision") || rel.includes("imminent")) {
      if (ttcMatch) {
        const sec = ttcMatch[1].endsWith("s") ? ttcMatch[1] : `${ttcMatch[1]}s`;
        return `Nguy cơ va chạm khẩn cấp (TTC ${sec})`;
      }
      return "Nguy cơ va chạm phương tiện";
    }

    if (rel.includes("blind_spot")) {
      return "Đứng trong điểm mù phương tiện";
    }
    if (rel.includes("path_of") || rel.includes("walking_in_path")) {
      return "Cắt ngang đường di chuyển của xe";
    }
    if (rel.includes("danger_zone") || rel.includes("approaching")) {
      return "Tiếp cận vùng nguy hiểm máy móc";
    }
    if (rel.includes("working_underneath") || rel.includes("underneath")) {
      return "Làm việc dưới vật nâng / tải treo";
    }
    if (rel.includes("unhooked")) {
      return "Chưa chốt dây an toàn vào điểm neo";
    }
    if (rel.includes("leaning")) {
      return "Nghiêng người nguy hiểm ngoài lan can";
    }
    if (rel.includes("riding_on")) {
      return "Đu bám trái phép trên xe";
    }
    if (rel.includes("climbing")) {
      return "Leo trèo giàn giáo không an toàn";
    }
    if (rel.includes("standing_on")) {
      return "Đang đứng thao tác trên giàn giáo";
    }
    if (rel.includes("wearing")) {
      return "Đang mặc trang bị bảo hộ";
    }

    const cleanRel = rel.replace(/_/g, " ");
    return `Cảnh báo: ${cleanRel}`;
  }

  return type.replace(/_/g, " ");
}

// Map tên vi phạm & mức độ rủi ro (badge, màu sắc, category pill)
export function getViolationBadge(type, fallbackLabel = "") {
  const label = formatViolationLabel(type, fallbackLabel);
  const t = String(type || "").toLowerCase();

  const isDirectViolation =
    t === "no-helmet" ||
    t === "no-vest" ||
    t === "on_scaffold_no_harness" ||
    t === "zone_intrusion" ||
    t === "fire_smoke_detected" ||
    t === "zone_overcrowding" ||
    t.includes("fall");

  if (isDirectViolation) {
    return {
      label,
      category: "VI PHẠM",
      pillClass: "pill-violation",
      rowClass: "row-violation",
      textCol: "var(--status-danger-text)",
      level: "violation",
    };
  }

  const isHazard =
    t.startsWith("relation_") ||
    t === "tool_drop_hazard" ||
    t === "on_scaffold_unhooked" ||
    t === "phone_usage_hazard" ||
    t.includes("collision") ||
    t.includes("blind_spot") ||
    t.includes("path_of") ||
    t.includes("danger_zone") ||
    t.includes("underneath") ||
    t.includes("drop") ||
    t.includes("leaning") ||
    t.includes("riding_on");

  if (isHazard) {
    return {
      label,
      category: "NGUY CƠ",
      pillClass: "pill-hazard",
      rowClass: "row-hazard",
      textCol: "var(--status-warning-text)",
      level: "hazard",
    };
  }

  const isNotice = t === "no-gloves" || t === "no-boots" || t === "no-goggles";

  if (isNotice) {
    return {
      label,
      category: "PHỤ TRỢ",
      pillClass: "pill-notice",
      rowClass: "row-notice",
      textCol: "var(--status-info-text)",
      level: "notice",
    };
  }

  return {
    label,
    category: "CẢNH BÁO",
    pillClass: "pill-hazard",
    rowClass: "row-hazard",
    textCol: "var(--status-warning-text)",
    level: "hazard",
  };
}
