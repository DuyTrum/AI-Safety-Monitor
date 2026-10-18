"""Worker-Centric Entity Association & Construction Site Perception Module.

Hợp nhất luồng nhận diện đa mô hình (Multi-Detector Fusion):
1. Phát hiện Người / Công nhân (Worker) và Phương tiện / Máy móc cơ giới (Site Machinery) từ mô hình nền.
2. Phát hiện Trang bị bảo hộ cá nhân (PPE: helmet, vest, boots, gloves, goggles) từ mô hình PPE.
3. Ghép nối hình học giải phẫu (Anatomical Spatial Association) để gán đúng PPE vào từng Worker #ID.
4. Chuyển đổi các vùng nguy hiểm ảo (Geofencing Zones) thành các thực thể công trường (SiteObjectEntity).
5. Tính toán động học chuyển động (Velocity & Kinematics) phục vụ dự đoán va chạm thời gian thực.
"""

from __future__ import annotations

import collections
import logging
import math
import os
import time
from dataclasses import asdict, dataclass, field
from typing import Any, Deque, Dict, List, Optional, Set, Tuple

import cv2
import numpy as np
import torch
from ultralytics import YOLO

from src.modules.zone_manager import SafetyZone, ZoneManager, ZoneType
from src.utils.text_utils import strip_accents

logger = logging.getLogger("WorkerAssociation")

# Ánh xạ nhãn COCO sang các thực thể công trường xây dựng
COCO_SITE_VEHICLE_MAP: Dict[str, str] = {
    "truck": "truck",
    "car": "vehicle",
    "bus": "transit_vehicle",
}

# Các nhãn máy móc / thiết bị công trường mở rộng
CONSTRUCTION_MACHINERY_LABELS: Set[str] = {
    "excavator",
    "bulldozer",
    "crane",
    "forklift",
    "truck",
    "vehicle",
    "roller",
    "concrete_mixer",
    "loader",
    "backhoe",
    "transit_vehicle",
}

# Các nhãn cấu trúc thi công
CONSTRUCTION_STRUCTURE_LABELS: Set[str] = {
    "scaffold",
    "scaffolding",
    "ladder",
    "platform",
    "guardrail",
    "excavation_pit",
    "pit",
    "opening",
    "hole",
}


@dataclass
class WorkerEntity:
    """Đại diện cho một công nhân hoàn chỉnh trên công trường."""

    track_id: int
    bbox: Tuple[int, int, int, int]
    confidence: float
    ppe_status: Dict[str, bool] = field(
        default_factory=lambda: {
            "helmet": False,
            "vest": False,
            "boots": False,
            "gloves": False,
            "goggles": False,
        }
    )
    missing_ppe: List[str] = field(default_factory=list)
    ppe_bboxes: Dict[str, Tuple[int, int, int, int]] = field(default_factory=dict)
    velocity: Tuple[float, float] = (0.0, 0.0)
    speed: float = 0.0
    is_moving: bool = False
    is_alerted: bool = False
    alerted_violations: Set[str] = field(default_factory=set)

    @property
    def center(self) -> Tuple[float, float]:
        """Tọa độ tâm bounding box (cx, cy)."""
        x1, y1, x2, y2 = self.bbox
        return ((x1 + x2) / 2.0, (y1 + y2) / 2.0)

    @property
    def feet_pos(self) -> Tuple[float, float]:
        """Tọa độ vị trí tiếp xúc mặt đất của công nhân (chân)."""
        x1, _, x2, y2 = self.bbox
        return ((x1 + x2) / 2.0, float(y2))

    @property
    def is_compliant(self) -> bool:
        """Kiểm tra công nhân có đang tuân thủ đầy đủ PPE bắt buộc không."""
        return len(self.missing_ppe) == 0

    def to_dict(self) -> Dict[str, Any]:
        """Chuyển đổi thực thể sang định dạng Dictionary."""
        data = asdict(self)
        data["alerted_violations"] = list(self.alerted_violations)
        data["center"] = self.center
        data["feet_pos"] = self.feet_pos
        data["is_compliant"] = self.is_compliant
        return data


@dataclass
class SiteObjectEntity:
    """Đại diện cho một vật thể / cấu trúc / máy móc trên công trường."""

    object_id: int
    label: str
    bbox: Tuple[int, int, int, int]
    confidence: float
    source: str = "detector"  # "detector" | "geofence_zone"
    zone_type: Optional[str] = None
    velocity: Tuple[float, float] = (0.0, 0.0)
    speed: float = 0.0
    is_moving: bool = False
    danger_radius_px: float = 120.0

    @property
    def center(self) -> Tuple[float, float]:
        """Tọa độ tâm bounding box (cx, cy)."""
        x1, y1, x2, y2 = self.bbox
        return ((x1 + x2) / 2.0, (y1 + y2) / 2.0)

    @property
    def is_machinery(self) -> bool:
        """Kiểm tra đối tượng có phải là phương tiện / máy móc cơ giới không."""
        lbl = self.label.lower()
        return any(m in lbl for m in CONSTRUCTION_MACHINERY_LABELS)

    @property
    def is_structure(self) -> bool:
        """Kiểm tra đối tượng có phải là giàn giáo / hố / thang không."""
        lbl = self.label.lower()
        return any(s in lbl for s in CONSTRUCTION_STRUCTURE_LABELS)

    def to_dict(self) -> Dict[str, Any]:
        """Chuyển đổi thực thể sang định dạng Dictionary."""
        data = asdict(self)
        data["center"] = self.center
        data["is_machinery"] = self.is_machinery
        data["is_structure"] = self.is_structure
        return data


class WorkerAssociationEngine:
    """Bộ máy hợp nhất đa mô hình và gắn kết thực thể công trường lấy Worker làm trung tâm."""

    def __init__(
        self,
        ppe_model_path: str = "weights/best.pt",
        base_model_path: str = "yolo11s.pt",
        device: Optional[str] = None,
        conf_threshold: float = 0.25,
    ) -> None:
        """Khởi tạo WorkerAssociationEngine.

        Args:
            ppe_model_path: Đường dẫn trọng số mô hình phát hiện PPE.
            base_model_path: Đường dẫn trọng số mô hình phát hiện Worker & Vật thể.
            device: Thiết bị tính toán ('cuda', '0', 'cpu' hoặc None để tự phát hiện).
            conf_threshold: Ngưỡng tin cậy suy luận tối thiểu.
        """
        self.ppe_model_path = ppe_model_path
        self.base_model_path = base_model_path
        self.conf_threshold = conf_threshold

        if device is None:
            self.device = "0" if torch.cuda.is_available() else "cpu"
        else:
            self.device = device

        self.ppe_model: Optional[YOLO] = None
        self.base_model: Optional[YOLO] = None

        # Lịch sử vị trí phục vụ tính toán vận tốc động: entity_key -> Deque[(x, y, timestamp)]
        self.position_histories: Dict[str, Deque[Tuple[float, float, float]]] = {}
        self.next_synthetic_id: int = 100

        self._load_models()

    def _load_models(self) -> None:
        """Tải các mô hình YOLO."""
        # 1. Tải mô hình PPE
        if os.path.exists(self.ppe_model_path):
            try:
                self.ppe_model = YOLO(self.ppe_model_path)
                logger.info(
                    "Đã tải thành công PPE Detector từ '%s' trên thiết bị %s",
                    self.ppe_model_path,
                    self.device,
                )
            except Exception as exc:
                logger.error("Lỗi tải PPE Detector từ %s: %s", self.ppe_model_path, exc)
                self.ppe_model = None
        else:
            logger.warning("Không tìm thấy tệp trọng số PPE tại: %s", self.ppe_model_path)

        # 2. Tải mô hình Base (Worker + Site Objects)
        if os.path.exists(self.base_model_path):
            try:
                self.base_model = YOLO(self.base_model_path)
                logger.info(
                    "Đã tải thành công Base Object Detector từ '%s' trên thiết bị %s",
                    self.base_model_path,
                    self.device,
                )
            except Exception as exc:
                logger.error("Lỗi tải Base Detector từ %s: %s", self.base_model_path, exc)
                self.base_model = None
        else:
            logger.warning("Không tìm thấy tệp trọng số Base tại: %s", self.base_model_path)

    def detect_and_associate(
        self,
        frame: np.ndarray,
        zone_manager: Optional[ZoneManager] = None,
        active_rules: Optional[Dict[str, bool]] = None,
        timestamp: Optional[float] = None,
    ) -> Tuple[List[WorkerEntity], List[SiteObjectEntity], List[Tuple[Tuple[int, int, int, int], str, float]]]:
        """Thực thi toàn bộ quy trình phát hiện đa thực thể, gắn kết PPE và trích xuất vật thể công trường.

        Args:
            frame: Khung hình OpenCV BGR.
            zone_manager: Bộ quản lý vùng nguy hiểm ảo để chuyển thành thực thể cấu trúc.
            active_rules: Bảng quy định bảo hộ đang kích hoạt (helmet, vest...).
            timestamp: Mốc thời gian xử lý (epoch seconds).

        Returns:
            Tuple chứa:
            - Danh sách WorkerEntity hoàn chỉnh đã gắn PPE.
            - Danh sách SiteObjectEntity (máy móc, giàn giáo, xe).
            - Danh sách raw PPE detections để backward compatibility.
        """
        if frame is None or frame.size == 0:
            return [], [], []

        now = timestamp or time.time()
        rules = active_rules or {
            "helmet": True,
            "vest": True,
            "boots": False,
            "gloves": False,
            "goggles": False,
        }

        # 1. Chạy Base Detector để tìm Người (Person -> Worker) và Phương tiện (Truck, Car, Machinery)
        raw_workers: List[Tuple[Tuple[int, int, int, int], str, float]] = []
        raw_site_objects: List[Tuple[Tuple[int, int, int, int], str, float]] = []

        if self.base_model is not None:
            try:
                base_results = self.base_model(
                    frame,
                    conf=self.conf_threshold,
                    device=self.device,
                    verbose=False,
                )
                if base_results and len(base_results) > 0:
                    boxes = base_results[0].boxes
                    for box in boxes:
                        x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())
                        conf = float(box.conf[0])
                        cls_id = int(box.cls[0])
                        cls_name = self.base_model.names.get(cls_id, "").lower()

                        if cls_name == "person":
                            raw_workers.append(((x1, y1, x2, y2), "worker", conf))
                        elif cls_name in COCO_SITE_VEHICLE_MAP:
                            mapped_label = COCO_SITE_VEHICLE_MAP[cls_name]
                            raw_site_objects.append(((x1, y1, x2, y2), mapped_label, conf))
                        elif cls_name in CONSTRUCTION_MACHINERY_LABELS or cls_name in CONSTRUCTION_STRUCTURE_LABELS:
                            raw_site_objects.append(((x1, y1, x2, y2), cls_name, conf))
            except Exception as exc:
                logger.error("Lỗi suy luận Base Detector: %s", exc)

        # 2. Chạy PPE Detector để tìm các trang bị bảo hộ
        raw_ppe_detections: List[Tuple[Tuple[int, int, int, int], str, float]] = []
        if self.ppe_model is not None:
            try:
                ppe_results = self.ppe_model(
                    frame,
                    conf=self.conf_threshold,
                    device=self.device,
                    verbose=False,
                )
                if ppe_results and len(ppe_results) > 0:
                    boxes = ppe_results[0].boxes
                    for box in boxes:
                        x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())
                        conf = float(box.conf[0])
                        cls_id = int(box.cls[0])
                        cls_name = self.ppe_model.names.get(cls_id, "")
                        raw_ppe_detections.append(((x1, y1, x2, y2), cls_name, conf))
            except Exception as exc:
                logger.error("Lỗi suy luận PPE Detector: %s", exc)

        # 3. Gắn kết PPE vào từng Worker
        workers = self._associate_ppe_to_workers(raw_workers, raw_ppe_detections, rules)

        # 4. Trích xuất các thực thể công trường (Máy móc cơ giới + Cấu trúc từ Geofence Zones)
        site_objects = self._extract_site_objects(raw_site_objects, zone_manager)

        # 5. Cập nhật động học (Vận tốc, tốc độ) cho Workers và Site Objects
        self._update_kinematics(workers, site_objects, now)

        return workers, site_objects, raw_ppe_detections

    def _associate_ppe_to_workers(
        self,
        raw_workers: List[Tuple[Tuple[int, int, int, int], str, float]],
        raw_ppe: List[Tuple[Tuple[int, int, int, int], str, float]],
        active_rules: Dict[str, bool],
    ) -> List[WorkerEntity]:
        """Gắn kết các phát hiện PPE vào khung bao người dựa trên giải phẫu cơ thể.

        Args:
            raw_workers: Danh sách công nhân [(bbox, 'worker', conf)].
            raw_ppe: Danh sách PPE [(bbox, class_name, conf)].
            active_rules: Bảng quy định đang kích hoạt.

        Returns:
            List[WorkerEntity]: Danh sách công nhân đã được tổng hợp trang bị bảo hộ.
        """
        workers: List[WorkerEntity] = []

        # Khởi tạo danh sách WorkerEntity ban đầu
        for idx, (w_box, _, w_conf) in enumerate(raw_workers):
            workers.append(
                WorkerEntity(
                    track_id=idx + 1,
                    bbox=w_box,
                    confidence=w_conf,
                    ppe_status={
                        "helmet": False,
                        "vest": False,
                        "boots": False,
                        "gloves": False,
                        "goggles": False,
                    },
                    missing_ppe=[],
                    ppe_bboxes={},
                )
            )

        assigned_ppe_indices: Set[int] = set()

        for w in workers:
            wx1, wy1, wx2, wy2 = w.bbox
            w_w = max(1, wx2 - wx1)
            w_h = max(1, wy2 - wy1)

            # Các vùng giải phẫu cơ thể theo chiều dọc (Anatomical vertical bands)
            head_band = (wy1 - 15, wy1 + int(w_h * 0.35))
            torso_band = (wy1 + int(w_h * 0.15), wy1 + int(w_h * 0.75))
            feet_band = (wy1 + int(w_h * 0.65), wy2 + 20)

            for p_idx, (p_box, p_cls, p_conf) in enumerate(raw_ppe):
                if p_idx in assigned_ppe_indices:
                    continue

                px1, py1, px2, py2 = p_box
                pcx = (px1 + px2) / 2.0
                pcy = (py1 + py2) / 2.0

                # Kiểm tra tâm PPE có nằm trong chiều ngang của Worker không (cho phép dung sai 15%)
                margin_x = w_w * 0.15
                if not (wx1 - margin_x <= pcx <= wx2 + margin_x):
                    continue

                base_rule = p_cls.replace("no-", "")
                if not active_rules.get(base_rule, True):
                    continue

                is_matched = False

                # Khớp vùng đầu: helmet, no-helmet, goggles, no-goggles
                if base_rule in {"helmet", "goggles"}:
                    if head_band[0] <= pcy <= head_band[1]:
                        is_matched = True

                # Khớp vùng thân: vest, no-vest
                elif base_rule == "vest":
                    if torso_band[0] <= pcy <= torso_band[1]:
                        is_matched = True

                # Khớp vùng chân: boots, no-boots
                elif base_rule == "boots":
                    if feet_band[0] <= pcy <= feet_band[1]:
                        is_matched = True

                # Khớp găng tay: gloves, no-gloves
                elif base_rule == "gloves":
                    if wy1 + int(w_h * 0.30) <= pcy <= wy1 + int(w_h * 0.85):
                        is_matched = True

                # Fallback: Nếu nằm hoàn toàn trong bounding box của Worker
                if not is_matched and (wx1 <= pcx <= wx2) and (wy1 <= pcy <= wy2):
                    is_matched = True

                if is_matched:
                    assigned_ppe_indices.add(p_idx)
                    w.ppe_bboxes[p_cls] = p_box
                    if p_cls.startswith("no-"):
                        if p_cls not in w.missing_ppe:
                            w.missing_ppe.append(p_cls)
                        w.ppe_status[base_rule] = False
                    else:
                        w.ppe_status[base_rule] = True

        # Cơ chế Fallback (Inferred Worker):
        # Nếu mô hình Base không phát hiện được Person (ví dụ bị che khuất thân dưới),
        # nhưng mô hình PPE phát hiện được cụm vi phạm (no-helmet, vest...),
        # tự động suy luận một WorkerEntity bao quanh cụm PPE đó để không bao giờ bỏ sót vi phạm!
        unassigned_ppe = [
            (p_box, p_cls, p_conf)
            for idx, (p_box, p_cls, p_conf) in enumerate(raw_ppe)
            if idx not in assigned_ppe_indices
        ]

        if unassigned_ppe and len(workers) == 0:
            # Gom nhóm các PPE chưa được gán thành 1 worker giả định
            min_x = min(p[0][0] for p in unassigned_ppe)
            min_y = min(p[0][1] for p in unassigned_ppe)
            max_x = max(p[0][2] for p in unassigned_ppe)
            max_y = max(p[0][3] for p in unassigned_ppe)

            # Mở rộng nhẹ để tạo dáng người đứng
            inferred_box = (
                max(0, min_x - 20),
                max(0, min_y - 20),
                max_x + 20,
                max_y + 40,
            )
            inferred_worker = WorkerEntity(
                track_id=1,
                bbox=inferred_box,
                confidence=0.80,
                ppe_status={
                    "helmet": False,
                    "vest": False,
                    "boots": False,
                    "gloves": False,
                    "goggles": False,
                },
                missing_ppe=[],
                ppe_bboxes={},
            )
            for p_box, p_cls, _ in unassigned_ppe:
                base_rule = p_cls.replace("no-", "")
                inferred_worker.ppe_bboxes[p_cls] = p_box
                if p_cls.startswith("no-"):
                    if p_cls not in inferred_worker.missing_ppe:
                        inferred_worker.missing_ppe.append(p_cls)
                    inferred_worker.ppe_status[base_rule] = False
                else:
                    inferred_worker.ppe_status[base_rule] = True

            workers.append(inferred_worker)

        return workers

    def _extract_site_objects(
        self,
        raw_site_objects: List[Tuple[Tuple[int, int, int, int], str, float]],
        zone_manager: Optional[ZoneManager],
    ) -> List[SiteObjectEntity]:
        """Trích xuất các thực thể công trường từ phát hiện máy móc và cấu trúc vùng nguy hiểm.

        Args:
            raw_site_objects: Danh sách đối tượng phát hiện từ YOLO [(bbox, label, conf)].
            zone_manager: Bộ quản lý vùng nguy hiểm ảo.

        Returns:
            List[SiteObjectEntity]: Danh sách thực thể công trường chuẩn hóa.
        """
        site_objects: List[SiteObjectEntity] = []
        obj_id_counter = 1

        # 1. Thêm máy móc / phương tiện phát hiện từ Camera
        for bbox, label, conf in raw_site_objects:
            site_objects.append(
                SiteObjectEntity(
                    object_id=obj_id_counter,
                    label=label,
                    bbox=bbox,
                    confidence=conf,
                    source="detector",
                    danger_radius_px=140.0 if "truck" in label or "machinery" in label else 100.0,
                )
            )
            obj_id_counter += 1

        # 2. Thêm các cấu trúc cố định từ Virtual Geofencing Zones
        if zone_manager is not None:
            for zone in zone_manager.list_zones():
                if not zone.is_active:
                    continue

                pts = np.array(zone.points)
                if len(pts) < 3:
                    continue

                zx1 = int(pts[:, 0].min())
                zy1 = int(pts[:, 1].min())
                zx2 = int(pts[:, 2 if pts.shape[1] > 2 else 0].max())
                zy2 = int(pts[:, 1].max())
                z_box = (zx1, zy1, zx2, zy2)

                label = "hazard_zone"
                if zone.zone_type == ZoneType.SCAFFOLD_DROP_ZONE:
                    label = "scaffold"
                elif zone.zone_type == ZoneType.MACHINERY_PROXIMITY:
                    label = "excavator"
                elif zone.zone_type == ZoneType.EXCAVATION_PIT:
                    label = "excavation_pit"
                elif zone.zone_type == ZoneType.EDGE_FALL_HAZARD:
                    label = "edge_fall_hazard"

                site_objects.append(
                    SiteObjectEntity(
                        object_id=obj_id_counter,
                        label=label,
                        bbox=z_box,
                        confidence=0.95,
                        source="geofence_zone",
                        zone_type=zone.zone_type.value,
                        danger_radius_px=150.0,
                    )
                )
                obj_id_counter += 1

        return site_objects

    def _update_kinematics(
        self,
        workers: List[WorkerEntity],
        site_objects: List[SiteObjectEntity],
        timestamp: float,
    ) -> None:
        """Cập nhật lịch sử vị trí và tính toán vector vận tốc (vx, vy, speed).

        Args:
            workers: Danh sách công nhân.
            site_objects: Danh sách vật thể công trường.
            timestamp: Thời điểm hiện tại.
        """
        # Cập nhật cho Workers
        for w in workers:
            key = f"worker_{w.track_id}"
            hist = self.position_histories.setdefault(key, collections.deque(maxlen=15))
            hist.append((w.center[0], w.center[1], timestamp))

            if len(hist) >= 3:
                first_x, first_y, first_t = hist[0]
                last_x, last_y, last_t = hist[-1]
                dt = last_t - first_t
                if dt > 0.08:
                    vx = (last_x - first_x) / dt
                    vy = (last_y - first_y) / dt
                    spd = math.sqrt(vx * vx + vy * vy)
                    w.velocity = (round(vx, 2), round(vy, 2))
                    w.speed = round(spd, 2)
                    w.is_moving = spd > 12.0

        # Cập nhật cho Site Objects
        for obj in site_objects:
            if obj.source == "geofence_zone":
                continue  # Vùng cố định không di chuyển

            key = f"object_{obj.object_id}"
            hist = self.position_histories.setdefault(key, collections.deque(maxlen=15))
            hist.append((obj.center[0], obj.center[1], timestamp))

            if len(hist) >= 3:
                first_x, first_y, first_t = hist[0]
                last_x, last_y, last_t = hist[-1]
                dt = last_t - first_t
                if dt > 0.08:
                    vx = (last_x - first_x) / dt
                    vy = (last_y - first_y) / dt
                    spd = math.sqrt(vx * vx + vy * vy)
                    obj.velocity = (round(vx, 2), round(vy, 2))
                    obj.speed = round(spd, 2)
                    obj.is_moving = spd > 10.0

    def draw_perception_hud(
        self,
        frame: np.ndarray,
        workers: List[WorkerEntity],
        site_objects: List[SiteObjectEntity],
    ) -> np.ndarray:
        """Vẽ lớp phủ trực quan hóa công nhân và vật thể công trường lên khung hình.

        Args:
            frame: Ảnh frame gốc OpenCV BGR.
            workers: Danh sách công nhân.
            site_objects: Danh sách vật thể công trường.

        Returns:
            np.ndarray: Ảnh đã vẽ HUD.
        """
        if frame is None:
            return frame

        out = frame.copy()

        # 1. Vẽ các vật thể công trường (Máy móc cơ giới, Cấu trúc)
        for obj in site_objects:
            x1, y1, x2, y2 = obj.bbox
            is_mach = obj.is_machinery
            color = (0, 165, 255) if is_mach else (255, 140, 0)  # Cam vàng cho máy móc, Xanh dương nhạt cho giàn giáo

            cv2.rectangle(out, (x1, y1), (x2, y2), color, 2)

            # Nhãn vật thể
            status = "MOVING" if obj.is_moving else "STATIC"
            lbl = f"[{obj.label.upper()} #{obj.object_id}] {status}"
            lbl = strip_accents(lbl)

            (tw, th), _ = cv2.getTextSize(lbl, cv2.FONT_HERSHEY_SIMPLEX, 0.45, 1)
            cv2.rectangle(out, (x1, y1 - 20), (x1 + tw + 6, y1), color, -1)
            cv2.putText(out, lbl, (x1 + 3, y1 - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 0, 0), 1, cv2.LINE_AA)

            # Nếu là máy móc, vẽ vòng tròn bán kính nguy hiểm quanh máy
            if is_mach:
                cx, cy = int(obj.center[0]), int(obj.center[1])
                cv2.circle(out, (cx, cy), int(obj.danger_radius_px), (0, 100, 255), 1, cv2.LINE_AA)

        # 2. Vẽ Công nhân (Workers)
        for w in workers:
            x1, y1, x2, y2 = w.bbox
            compliant = w.is_compliant
            w_color = (0, 230, 0) if compliant else (0, 0, 255)  # Xanh lá nếu đủ, Đỏ nếu vi phạm

            cv2.rectangle(out, (x1, y1), (x2, y2), w_color, 2)

            # Huy hiệu định danh công nhân
            if compliant:
                title = f"[ID #{w.track_id}] WORKER: AN TOAN"
            else:
                missing_str = ", ".join(m.replace("no-", "").upper() for m in w.missing_ppe)
                title = f"[ID #{w.track_id}] WORKER: THIEU {missing_str}"

            title = strip_accents(title)
            (tw, th), _ = cv2.getTextSize(title, cv2.FONT_HERSHEY_SIMPLEX, 0.45, 1)
            cv2.rectangle(out, (x1, y1 - 22), (x1 + tw + 6, y1), w_color, -1)
            cv2.putText(out, title, (x1 + 3, y1 - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1, cv2.LINE_AA)

            # Vẽ các box con PPE đã khớp trên người
            for p_cls, p_box in w.ppe_bboxes.items():
                px1, py1, px2, py2 = p_box
                p_color = (0, 0, 255) if p_cls.startswith("no-") else (0, 255, 0)
                cv2.rectangle(out, (px1, py1), (px2, py2), p_color, 1)

        return out
