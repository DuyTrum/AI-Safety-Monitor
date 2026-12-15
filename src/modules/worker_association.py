"""Worker-Centric Entity Association & Construction Site Perception Module.

Hợp nhất luồng nhận diện đa mô hình (Multi-Detector Fusion):
1. Phát hiện Người / Công nhân (Worker) và Phương tiện / Máy móc cơ giới (Site Machinery) từ mô hình nền.
2. Phát hiện Trang bị bảo hộ cá nhân (PPE: helmet, vest, boots, gloves, goggles) từ mô hình PPE kết hợp
   Worker-Guided Adaptive Slicing (WG-SAHI) cho các đối tượng ở xa / kích thước nhỏ.
3. Ghép nối hình học giải phẫu (Anatomical Spatial Association) có trọng số độ tin cậy và kiểm chứng
   màu sắc vùng giải phẫu (Sub-Region HSV Chromatic Verifier) để gán đúng PPE vào từng Worker #ID.
4. Lọc nhiễu đa khung hình (Temporal PPE Hysteresis) chống nhấp nháy nhãn khi công nhân xoay người.
5. Theo dõi định danh bền vững cho vật thể công trường (SiteObjectEntity) và tính toán động học chính xác.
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

from src.modules.machinery_verifier import (
    HEAVY_MACHINERY_LABELS,
    SiteMachineryVerifier,
    box_ios,
    deduplicate_machinery_detections,
    get_machinery_hud_label,
    normalize_machinery_label,
)
from src.modules.zone_manager import SafetyZone, ZoneManager, ZoneType
from src.utils.text_utils import strip_accents

logger = logging.getLogger("WorkerAssociation")

# Ánh xạ nhãn COCO sang các thực thể công trường xây dựng
COCO_SITE_VEHICLE_MAP: Dict[str, str] = {
    "truck": "truck",
    "car": "vehicle",
    "bus": "transit_vehicle",
}

# Ánh xạ nhãn phụ trợ từ COCO sang PPE hoặc thiết bị cầm tay khi nằm trong vùng cơ thể công nhân
COCO_AUX_PPE_MAP: Dict[str, str] = {
    "baseball glove": "gloves",
    "sports ball": "helmet",
    "cell phone": "cell_phone",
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
    "concrete_pump",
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

# Nhãn hiển thị ngắn gọn trên HUD cho từng loại PPE
PPE_HUD_SHORT_NAMES: Dict[str, str] = {
    "helmet": "Mu",
    "vest": "Ao",
    "boots": "Ung",
    "gloves": "Gang",
    "goggles": "Kinh",
    "no-helmet": "Thieu Mu",
    "no-vest": "Thieu Ao",
    "no-boots": "Thieu Ung",
    "no-gloves": "Thieu Gang",
    "no-goggles": "Thieu Kinh",
}


def _box_iou(box_a: Tuple[int, int, int, int], box_b: Tuple[int, int, int, int]) -> float:
    """Tính chỉ số IoU giữa hai bounding box (x1, y1, x2, y2)."""
    ix1 = max(box_a[0], box_b[0])
    iy1 = max(box_a[1], box_b[1])
    ix2 = min(box_a[2], box_b[2])
    iy2 = min(box_a[3], box_b[3])
    iw = max(0, ix2 - ix1)
    ih = max(0, iy2 - iy1)
    inter = iw * ih
    if inter <= 0:
        return 0.0
    area_a = max(1, (box_a[2] - box_a[0]) * (box_a[3] - box_a[1]))
    area_b = max(1, (box_b[2] - box_b[0]) * (box_b[3] - box_b[1]))
    return inter / float(area_a + area_b - inter)


def _nms_detections(
    detections: List[Tuple[Tuple[int, int, int, int], str, float]],
    iou_threshold: float = 0.45,
    same_base_rule: bool = False,
) -> List[Tuple[Tuple[int, int, int, int], str, float]]:
    """Khử trùng lặp (Non-Maximum Suppression) danh sách phát hiện [(bbox, cls_name, conf)]."""
    if not detections:
        return []

    sorted_dets = sorted(detections, key=lambda x: x[2], reverse=True)
    kept: List[Tuple[Tuple[int, int, int, int], str, float]] = []

    for box, cls_name, conf in sorted_dets:
        base_cls = cls_name.replace("no-", "") if same_base_rule else cls_name
        is_dup = False
        for k_box, k_cls, _ in kept:
            k_base = k_cls.replace("no-", "") if same_base_rule else k_cls
            if base_cls == k_base and _box_iou(box, k_box) >= iou_threshold:
                is_dup = True
                break
        if not is_dup:
            kept.append((box, cls_name, conf))

    return kept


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
    ppe_confidences: Dict[str, float] = field(default_factory=dict)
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

    @property
    def associated_labels(self) -> List[str]:
        """Danh sách tất cả các nhãn trang bị dương tính (và âm tính) gắn với công nhân."""
        positives = [k for k, has_item in self.ppe_status.items() if has_item]
        for k in self.ppe_bboxes.keys():
            if not k.startswith("no-") and k not in positives:
                positives.append(k)
        return positives + list(self.missing_ppe)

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
        world_model_path: str = "yolov8s-worldv2.pt",
        machinery_model_path: Optional[str] = "weights/machinery_best.pt",
        enable_world_detector: bool = True,
        enable_machinery_verifier: bool = True,
        enable_clip_verifier: bool = True,
        structure_classes: Optional[List[str]] = None,
        device: Optional[str] = None,
        conf_threshold: float = 0.25,
    ) -> None:
        """Khởi tạo WorkerAssociationEngine.

        Args:
            ppe_model_path: Đường dẫn trọng số mô hình phát hiện PPE.
            base_model_path: Đường dẫn trọng số mô hình phát hiện Worker & Vật thể.
            world_model_path: Đường dẫn mô hình Open-Vocabulary YOLO-World.
            machinery_model_path: Đường dẫn trọng số chuyên dụng nhận diện máy móc công trường.
            enable_world_detector: Cờ bật/tắt nhận diện vật thể mở (giàn giáo, cẩu, thang).
            enable_machinery_verifier: Cờ bật/tắt bộ lọc hình học và ngữ nghĩa cho máy móc.
            enable_clip_verifier: Cờ bật/tắt xác thực ngữ nghĩa CLIP ViT-B/32 ngoại tuyến.
            structure_classes: Danh sách lớp kết cấu tùy biến cần nhận diện.
            device: Thiết bị tính toán ('cuda', '0', 'cpu' hoặc None để tự phát hiện).
            conf_threshold: Ngưỡng tin cậy suy luận tối thiểu.
        """
        self.ppe_model_path = ppe_model_path
        self.base_model_path = base_model_path
        self.world_model_path = world_model_path
        self.machinery_model_path = machinery_model_path or ""
        self.enable_world_detector = enable_world_detector
        self.enable_machinery_verifier = enable_machinery_verifier
        self.enable_clip_verifier = enable_clip_verifier
        self.conf_threshold = conf_threshold

        self.structure_classes = structure_classes or [
            "scaffolding",
            "scaffold",
            "ladder",
            "tower crane",
            "excavator",
            "concrete pump truck",
        ]

        if device is None:
            self.device = "0" if torch.cuda.is_available() else "cpu"
        else:
            self.device = device

        self.ppe_model: Optional[YOLO] = None
        self.base_model: Optional[YOLO] = None
        self.machinery_model: Optional[YOLO] = None
        self.machinery_class_ids: List[int] = []
        self.world_model: Optional[Any] = None

        self.machinery_verifier: Optional[SiteMachineryVerifier] = (
            SiteMachineryVerifier(enable_clip=enable_clip_verifier, device=self.device)
            if enable_machinery_verifier
            else None
        )

        # Bộ nhớ cache theo từng camera_id để tránh nhiễm chéo giữa các luồng video
        self.world_frame_counters: Dict[str, int] = {}
        self.cached_world_by_cam: Dict[str, List[Tuple[Tuple[int, int, int, int], str, float]]] = {}
        self.machinery_clip_cache_by_cam: Dict[str, List[Dict[str, Any]]] = {}
        self.machinery_stream_memory: Dict[str, List[Dict[str, Any]]] = {}
        self.stream_frame_counts: Dict[str, int] = {}

        # Bộ nhớ cache Slicing RoI (WG-SAHI) theo từng camera_id
        self.sahi_frame_counters: Dict[str, int] = {}
        self.cached_sahi_ppe_by_cam: Dict[str, List[Tuple[Tuple[int, int, int, int], str, float]]] = {}

        # Lịch sử vị trí phục vụ tính toán vận tốc động: key -> Deque[(x, y, timestamp)]
        self.position_histories: Dict[str, Deque[Tuple[float, float, float]]] = {}
        # Theo dõi đối tượng công trường bền vững qua IoU: cam_id -> List[Dict]
        self.tracked_site_objects: Dict[str, List[Dict[str, Any]]] = {}
        self.next_site_obj_id: int = 1

        # Bộ lọc ổn định PPE theo thời gian (Temporal PPE Smoothing):
        # key = f"{camera_id}_w_{track_id}" -> Dict[rule, Deque[float]]
        self.ppe_temporal_memory: Dict[str, Dict[str, Deque[float]]] = {}

        self._load_models()

    def _load_models(self) -> None:
        """Tải các mô hình YOLO."""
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

        if self.machinery_model_path and os.path.exists(self.machinery_model_path):
            try:
                self.machinery_model = YOLO(self.machinery_model_path)
                self.machinery_class_ids = [
                    int(cid)
                    for cid, cname in self.machinery_model.names.items()
                    if normalize_machinery_label(str(cname)) is not None
                ]
                mapped_names = [
                    f"{cid}:{self.machinery_model.names[cid]}->{normalize_machinery_label(str(self.machinery_model.names[cid]))}"
                    for cid in self.machinery_class_ids
                ]
                logger.info(
                    "Đã tải thành công Machinery Detector từ '%s' trên thiết bị %s (lớp cơ giới: %s)",
                    self.machinery_model_path,
                    self.device,
                    ", ".join(mapped_names) if mapped_names else "toàn bộ",
                )
            except Exception as exc:
                logger.error("Lỗi tải Machinery Detector từ %s: %s", self.machinery_model_path, exc)
                self.machinery_model = None
                self.machinery_class_ids = []
        elif self.machinery_model_path:
            logger.warning(
                "Không tìm thấy tệp trọng số Machinery tại: %s (dùng fallback Base Detector)",
                self.machinery_model_path,
            )

        if self.enable_world_detector and os.path.exists(self.world_model_path):
            try:
                from ultralytics import YOLOWorld
                self.world_model = YOLOWorld(self.world_model_path)
                self.world_model.set_classes(self.structure_classes)
                logger.info(
                    "Đã kích hoạt Open-Vocabulary YOLO-World từ '%s' nhận diện: %s",
                    self.world_model_path,
                    self.structure_classes,
                )
            except Exception as exc:
                logger.warning("Không thể khởi tạo YOLO-World Detector (%s). Bỏ qua.", exc)
                self.world_model = None

    def _run_machinery_detector(
        self,
        frame: np.ndarray,
        use_half: bool,
    ) -> List[Tuple[Tuple[int, int, int, int], str, float]]:
        """Chạy mô hình chuyên dụng nhận diện máy móc công trường và chuẩn hóa nhãn."""
        if self.machinery_model is None:
            return []

        clip_ready = self.machinery_verifier is not None and self.machinery_verifier.is_clip_active
        det_conf = 0.13 if clip_ready else 0.40

        candidates: List[Tuple[Tuple[int, int, int, int], str, float]] = []
        try:
            results = self.machinery_model(
                frame,
                imgsz=640,
                conf=det_conf,
                classes=self.machinery_class_ids or None,
                device=self.device,
                half=use_half,
                verbose=False,
            )
            if results and len(results) > 0:
                for box in results[0].boxes:
                    x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())
                    conf = float(box.conf[0])
                    cls_id = int(box.cls[0])
                    raw_name = str(self.machinery_model.names.get(cls_id, ""))
                    canonical = normalize_machinery_label(raw_name)
                    if canonical is not None:
                        candidates.append(((x1, y1, x2, y2), canonical, conf))
        except Exception as exc:
            logger.error("Lỗi suy luận Machinery Detector: %s", exc)

        return candidates

    def _stabilize_machinery_stream(
        self,
        camera_id: str,
        verified_dets: List[Tuple[Tuple[int, int, int, int], str, float]],
        frame_idx: int,
        now: float,
        holdover_seconds: float = 1.2,
    ) -> List[Tuple[Tuple[int, int, int, int], str, float]]:
        """Xác nhận liên khung hình và giữ ổn định ngắn hạn cho máy móc cơ giới.

        Loại bỏ nhiễu chớp nhoáng 1 khung hình ở mức tin cậy thấp (< 0.45), đồng thời giữ
        ổn định nhãn máy xúc khi bị hàng rào chắn ngang tạm thời trong tối đa `holdover_seconds`.
        """
        tracks = self.machinery_stream_memory.setdefault(camera_id, [])
        matched_indices: Set[int] = set()
        output: List[Tuple[Tuple[int, int, int, int], str, float]] = []

        for bbox, label, conf in verified_dets:
            best_idx = -1
            best_score = 0.0
            for idx, trk in enumerate(tracks):
                if idx in matched_indices:
                    continue
                same_group = (
                    trk["label"] == label
                    or (trk["label"] in HEAVY_MACHINERY_LABELS and label in HEAVY_MACHINERY_LABELS)
                )
                if not same_group:
                    continue
                iou = _box_iou(bbox, trk["bbox"])
                ios = box_ios(bbox, trk["bbox"])
                if iou >= 0.35 or ios >= 0.55:
                    score = max(iou, ios * 0.85) + (0.05 if trk["label"] == label else 0.0)
                    if score > best_score:
                        best_score = score
                        best_idx = idx

            if best_idx >= 0:
                trk = tracks[best_idx]
                trk["bbox"] = bbox
                trk["label"] = label
                trk["conf"] = float(conf)
                trk["hits"] = int(trk["hits"]) + 1
                trk["last_seen"] = now
                matched_indices.add(best_idx)
                hits = trk["hits"]
            else:
                tracks.append({
                    "bbox": bbox,
                    "label": label,
                    "conf": float(conf),
                    "hits": 1,
                    "last_seen": now,
                })
                matched_indices.add(len(tracks) - 1)
                hits = 1

            if hits >= 2 or conf >= 0.45 or frame_idx <= 1:
                output.append((bbox, label, float(conf)))

        for idx, trk in enumerate(tracks):
            if idx in matched_indices or int(trk["hits"]) < 2:
                continue
            age = now - float(trk["last_seen"])
            if 0.0 <= age <= holdover_seconds:
                # Không phát lại hộp giữ tạm nếu khung hiện tại đã có hộp khác của cùng máy móc trùng vị trí
                already_covered = any(
                    (_box_iou(trk["bbox"], ob) >= 0.25 or box_ios(trk["bbox"], ob) >= 0.40)
                    for ob, olbl, _ in output
                    if olbl == trk["label"] or (olbl in HEAVY_MACHINERY_LABELS and trk["label"] in HEAVY_MACHINERY_LABELS)
                )
                if not already_covered:
                    decayed_conf = max(0.20, float(trk["conf"]) * 0.90)
                    output.append((trk["bbox"], trk["label"], decayed_conf))

        max_ttl = holdover_seconds + 2.5
        self.machinery_stream_memory[camera_id] = [
            trk for trk in tracks if (now - float(trk["last_seen"])) <= max_ttl
        ]
        return deduplicate_machinery_detections(output)

    def _collect_verified_machinery(
        self,
        frame: np.ndarray,
        worker_boxes: List[Tuple[int, int, int, int]],
        aux_candidates: List[Tuple[Tuple[int, int, int, int], str, float]],
        camera_id: str,
        now: float,
        use_half: bool,
    ) -> List[Tuple[Tuple[int, int, int, int], str, float]]:
        """Hợp nhất ứng viên máy móc từ các detector, xác thực ngữ nghĩa và làm mượt luồng."""
        proposals = self._run_machinery_detector(frame, use_half) + list(aux_candidates)
        frame_idx = self.stream_frame_counts.get(camera_id, 0) + 1
        self.stream_frame_counts[camera_id] = frame_idx

        if not proposals and not self.machinery_stream_memory.get(camera_id):
            return []

        if self.machinery_verifier is not None:
            cam_cache = self.machinery_clip_cache_by_cam.setdefault(camera_id, [])
            verified = self.machinery_verifier.verify_proposals(
                frame=frame,
                candidates=proposals,
                worker_boxes=worker_boxes,
                cache_entries=cam_cache,
                now=now,
            )
        else:
            verified = deduplicate_machinery_detections(
                [item for item in proposals if item[2] >= 0.45]
            )

        return self._stabilize_machinery_stream(camera_id, verified, frame_idx, now)

    def reset_camera_state(self, camera_id: str) -> None:
        """Xóa toàn bộ bộ nhớ đệm và dấu vết tạm thời của một luồng camera."""
        self.world_frame_counters.pop(camera_id, None)
        self.cached_world_by_cam.pop(camera_id, None)
        self.sahi_frame_counters.pop(camera_id, None)
        self.cached_sahi_ppe_by_cam.pop(camera_id, None)
        self.machinery_clip_cache_by_cam.pop(camera_id, None)
        self.machinery_stream_memory.pop(camera_id, None)
        self.stream_frame_counts.pop(camera_id, None)
        self.tracked_site_objects.pop(camera_id, None)

        worker_prefix = f"{camera_id}_w_"
        obj_prefix = f"{camera_id}_obj_"
        for k in [key for key in self.ppe_temporal_memory if key.startswith(worker_prefix)]:
            self.ppe_temporal_memory.pop(k, None)
        for k in [
            key
            for key in self.position_histories
            if key.startswith(worker_prefix) or key.startswith(obj_prefix)
        ]:
            self.position_histories.pop(k, None)

    def _build_adaptive_worker_tiles(
        self,
        frame: np.ndarray,
        raw_workers: List[Tuple[Tuple[int, int, int, int], str, float]],
        max_tiles: int = 4,
    ) -> List[Tuple[int, int, np.ndarray]]:
        """Tạo các vùng cắt ngữ cảnh chuẩn xác (Worker-Guided Adaptive Slicing - WG-SAHI).

        Khi công nhân ở xa (chiều cao bounding box < 320px), cắt các cụm vùng vuông
        có độ phân giải gốc (tỷ lệ ~2.1x chiều cao người). Đối với công nhân lớn hơn (>= 320px),
        tạo vùng cắt nửa thân trên (đầu + ngực) để bắt chính xác mũ bảo hộ / không mũ / kính.
        """
        h, w = frame.shape[:2]
        small_boxes = [
            box for (box, _, _) in raw_workers if 32 <= (box[3] - box[1]) < 320
        ]
        large_boxes = [
            box for (box, _, _) in raw_workers if (box[3] - box[1]) >= 320
        ]

        tiles: List[Tuple[int, int, np.ndarray]] = []
        covered = [False] * len(small_boxes)

        for i, p_box in enumerate(small_boxes):
            if covered[i] or len(tiles) >= max_tiles:
                break

            pw = p_box[2] - p_box[0]
            ph = p_box[3] - p_box[1]
            half_side = max(170, min(340, int(max(pw, ph) * 2.1)))
            cx = (p_box[0] + p_box[2]) // 2
            cy = (p_box[1] + p_box[3]) // 2

            cluster = [p_box]
            covered[i] = True
            for j, q_box in enumerate(small_boxes):
                if not covered[j]:
                    qcx = (q_box[0] + q_box[2]) // 2
                    qcy = (q_box[1] + q_box[3]) // 2
                    if abs(qcx - cx) <= int(half_side * 0.80) and abs(qcy - cy) <= int(half_side * 0.80):
                        covered[j] = True
                        cluster.append(q_box)

            avg_cx = int(sum((b[0] + b[2]) / 2.0 for b in cluster) / len(cluster))
            avg_cy = int(sum((b[1] + b[3]) / 2.0 for b in cluster) / len(cluster))

            tx1 = max(0, avg_cx - half_side)
            ty1 = max(0, avg_cy - half_side)
            tx2 = min(w, avg_cx + half_side)
            ty2 = min(h, avg_cy + half_side)

            if (tx2 - tx1) >= 96 and (ty2 - ty1) >= 96:
                tiles.append((tx1, ty1, frame[ty1:ty2, tx1:tx2]))

        # Bổ sung vùng cắt nửa thân trên (Upper-body crop) cho công nhân lớn (ví dụ đang cúi xúc cát)
        for l_box in large_boxes:
            if len(tiles) >= max_tiles:
                break
            lx1, ly1, lx2, ly2 = l_box
            lw = lx2 - lx1
            lh = ly2 - ly1
            ucx = (lx1 + lx2) // 2
            ucy = ly1 + int(lh * 0.32)
            half_u = max(180, int(max(lw * 1.15, lh * 0.42)))
            tx1 = max(0, ucx - half_u)
            ty1 = max(0, ucy - half_u)
            tx2 = min(w, ucx + half_u)
            ty2 = min(h, ucy + half_u)
            if (tx2 - tx1) >= 120 and (ty2 - ty1) >= 120:
                tiles.append((tx1, ty1, frame[ty1:ty2, tx1:tx2]))

        return tiles

    def detect_and_associate(
        self,
        frame: np.ndarray,
        zone_manager: Optional[ZoneManager] = None,
        active_rules: Optional[Dict[str, bool]] = None,
        timestamp: Optional[float] = None,
        camera_id: str = "CAM-01",
    ) -> Tuple[List[WorkerEntity], List[SiteObjectEntity], List[Tuple[Tuple[int, int, int, int], str, float]]]:
        """Thực thi toàn bộ quy trình phát hiện đa thực thể, gắn kết PPE và trích xuất vật thể công trường.

        Args:
            frame: Khung hình OpenCV BGR.
            zone_manager: Bộ quản lý vùng nguy hiểm ảo để chuyển thành thực thể cấu trúc.
            active_rules: Bảng quy định bảo hộ đang kích hoạt (helmet, vest...).
            timestamp: Mốc thời gian xử lý (epoch seconds).
            camera_id: Mã định danh luồng camera để cô lập bộ nhớ đệm.

        Returns:
            Tuple chứa:
            - Danh sách WorkerEntity hoàn chỉnh đã gắn PPE.
            - Danh sách SiteObjectEntity (máy móc, giàn giáo, xe).
            - Danh sách raw PPE detections đã khử trùng lặp.
        """
        if frame is None or frame.size == 0:
            return [], [], []

        now = timestamp or time.time()
        h_frame, w_frame = frame.shape[:2]
        rules = active_rules or {
            "helmet": True,
            "vest": True,
            "boots": False,
            "gloves": False,
            "goggles": False,
        }

        # Chọn kích thước suy luận cân bằng giữa tốc độ thời gian thực (25-30 FPS) và độ chính xác
        use_half = self.device not in ("cpu", "mps") and torch.cuda.is_available()
        base_imgsz = 640
        ppe_imgsz = 800 if max(h_frame, w_frame) >= 900 else 640

        # 1. Chạy Base Detector để tìm Người (Person -> Worker), Phương tiện dự phòng & Găng tay phụ trợ
        raw_workers: List[Tuple[Tuple[int, int, int, int], str, float]] = []
        raw_site_objects: List[Tuple[Tuple[int, int, int, int], str, float]] = []
        raw_machinery_candidates: List[Tuple[Tuple[int, int, int, int], str, float]] = []
        aux_ppe_detections: List[Tuple[Tuple[int, int, int, int], str, float]] = []

        has_specialized_machinery = self.machinery_model is not None
        clip_ready = self.machinery_verifier is not None and self.machinery_verifier.is_clip_active

        if self.base_model is not None:
            try:
                base_results = self.base_model(
                    frame,
                    imgsz=base_imgsz,
                    conf=self.conf_threshold,
                    device=self.device,
                    half=use_half,
                    verbose=False,
                )
                if base_results and len(base_results) > 0:
                    boxes = base_results[0].boxes
                    for box in boxes:
                        x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())
                        conf = float(box.conf[0])
                        cls_id = int(box.cls[0])
                        cls_name = self.base_model.names.get(cls_id, "").lower()
                        bw, bh = x2 - x1, y2 - y1

                        if cls_name == "person":
                            # Loại bỏ các nhiễu quá nhỏ hoặc mảnh cắt sát mép khung hình (bị khuất >85% cơ thể)
                            is_edge_sliver = (x1 <= 4 or x2 >= w_frame - 4) and bw < 45
                            if bh >= 28 and bw >= 14 and not is_edge_sliver:
                                raw_workers.append(((x1, y1, x2, y2), "worker", conf))
                        elif cls_name in COCO_AUX_PPE_MAP and conf >= 0.30:
                            aux_ppe_detections.append(((x1, y1, x2, y2), COCO_AUX_PPE_MAP[cls_name], conf))
                        elif cls_name in COCO_SITE_VEHICLE_MAP:
                            # Khi đã có mô hình máy móc chuyên dụng: bỏ qua nhãn COCO 'car' vốn hay
                            # nhận nhầm hòm/bạt vật tư là [XE CO GIOI], và chỉ nhận 'truck'/'bus'
                            # độ tin cậy cao (>= 0.62) khi đã qua kiểm chứng CLIP.
                            if has_specialized_machinery:
                                if cls_name in ("truck", "bus") and clip_ready and conf >= 0.62:
                                    raw_machinery_candidates.append(
                                        ((x1, y1, x2, y2), COCO_SITE_VEHICLE_MAP[cls_name], conf)
                                    )
                            elif conf >= 0.55:
                                raw_machinery_candidates.append(
                                    ((x1, y1, x2, y2), COCO_SITE_VEHICLE_MAP[cls_name], conf)
                                )
                        else:
                            canonical_mach = normalize_machinery_label(cls_name)
                            if canonical_mach is not None:
                                raw_machinery_candidates.append(((x1, y1, x2, y2), canonical_mach, conf))
                            elif cls_name in CONSTRUCTION_STRUCTURE_LABELS and conf >= 0.45:
                                raw_site_objects.append(((x1, y1, x2, y2), cls_name, conf))
            except Exception as exc:
                logger.error("Lỗi suy luận Base Detector: %s", exc)

        raw_workers = _nms_detections(raw_workers, iou_threshold=0.50)
        worker_boxes = [w_box for w_box, _, _ in raw_workers]

        # 1.5. Chạy Open-Vocabulary YOLO-World với ngưỡng tin cậy chặt chẽ (>= 0.35) và cache cô lập theo camera_id
        if self.world_model is not None:
            cam_counter = self.world_frame_counters.get(camera_id, 0) + 1
            self.world_frame_counters[camera_id] = cam_counter
            cached_world = self.cached_world_by_cam.get(camera_id)

            if cam_counter % 10 == 1 or cached_world is None:
                try:
                    world_results = self.world_model(
                        frame,
                        imgsz=640,
                        conf=0.35,
                        device=self.device,
                        verbose=False,
                    )
                    new_world_dets: List[Tuple[Tuple[int, int, int, int], str, float]] = []
                    if world_results and len(world_results) > 0:
                        for box in world_results[0].boxes:
                            x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())
                            conf = float(box.conf[0])
                            cls_id = int(box.cls[0])
                            cls_name = self.world_model.names.get(cls_id, "").lower()

                            if "scaffold" in cls_name:
                                mapped_label = "scaffold"
                            elif "ladder" in cls_name:
                                mapped_label = "ladder"
                            else:
                                mapped_label = normalize_machinery_label(cls_name) or cls_name

                            new_world_dets.append(((x1, y1, x2, y2), mapped_label, conf))

                    cached_world = _nms_detections(new_world_dets, iou_threshold=0.45)
                    self.cached_world_by_cam[camera_id] = cached_world
                except Exception as exc:
                    logger.debug("Lỗi suy luận YOLO-World: %s", exc)
                    cached_world = []

            for box, lbl, conf in (cached_world or []):
                if normalize_machinery_label(lbl) is not None:
                    raw_machinery_candidates.append((box, lbl, conf))
                else:
                    raw_site_objects.append((box, lbl, conf))

        # 1.7. Chạy Machinery Detector chuyên dụng + kiểm chứng hình học / CLIP + làm mượt đa khung hình
        verified_machinery = self._collect_verified_machinery(
            frame=frame,
            worker_boxes=worker_boxes,
            aux_candidates=raw_machinery_candidates,
            camera_id=camera_id,
            now=now,
            use_half=use_half,
        )
        raw_site_objects.extend(verified_machinery)
        raw_site_objects = _nms_detections(raw_site_objects, iou_threshold=0.45)

        # 2. Chạy PPE Detector kết hợp Worker-Guided Adaptive Slicing (WG-SAHI)
        raw_ppe_detections: List[Tuple[Tuple[int, int, int, int], str, float]] = list(aux_ppe_detections)
        if self.ppe_model is not None:
            try:
                # 2.1. Suy luận PPE trên toàn khung hình
                ppe_results = self.ppe_model(
                    frame,
                    imgsz=ppe_imgsz,
                    conf=max(0.18, self.conf_threshold - 0.05),
                    device=self.device,
                    half=use_half,
                    verbose=False,
                )
                if ppe_results and len(ppe_results) > 0:
                    for box in ppe_results[0].boxes:
                        x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())
                        conf = float(box.conf[0])
                        cls_id = int(box.cls[0])
                        cls_name = self.ppe_model.names.get(cls_id, "")
                        raw_ppe_detections.append(((x1, y1, x2, y2), cls_name, conf))

                # 2.2. Suy luận WG-SAHI trên các cụm công nhân nhỏ / ở xa (cập nhật mỗi 5 chu kỳ AI để giữ 25-30 FPS)
                sahi_count = self.sahi_frame_counters.get(camera_id, 0) + 1
                self.sahi_frame_counters[camera_id] = sahi_count
                cached_sahi = self.cached_sahi_ppe_by_cam.get(camera_id)

                if sahi_count % 5 == 1 or cached_sahi is None:
                    tiles = self._build_adaptive_worker_tiles(frame, raw_workers, max_tiles=2)
                    sahi_dets: List[Tuple[Tuple[int, int, int, int], str, float]] = []
                    if tiles:
                        tile_imgs = [t[2] for t in tiles]
                        tile_results = self.ppe_model(
                            tile_imgs,
                            imgsz=640,
                            conf=0.20,
                            device=self.device,
                            half=use_half,
                            verbose=False,
                        )
                        for t_idx, (tx1, ty1, _) in enumerate(tiles):
                            if t_idx < len(tile_results):
                                for box in tile_results[t_idx].boxes:
                                    bx1, by1, bx2, by2 = map(int, box.xyxy[0].tolist())
                                    conf = float(box.conf[0])
                                    cls_id = int(box.cls[0])
                                    cls_name = self.ppe_model.names.get(cls_id, "")
                                    g_box = (tx1 + bx1, ty1 + by1, tx1 + bx2, ty1 + by2)
                                    sahi_dets.append((g_box, cls_name, conf))
                    cached_sahi = _nms_detections(sahi_dets, iou_threshold=0.45)
                    self.cached_sahi_ppe_by_cam[camera_id] = cached_sahi

                if cached_sahi:
                    raw_ppe_detections.extend(cached_sahi)

            except Exception as exc:
                logger.error("Lỗi suy luận PPE Detector: %s", exc)

        # Khử trùng lặp toàn bộ phát hiện PPE từ Full-Frame + WG-SAHI
        raw_ppe_detections = _nms_detections(raw_ppe_detections, iou_threshold=0.45)

        # 3. Gắn kết PPE vào từng Worker kèm kiểm chứng màu sắc giải phẫu (Anatomical HSV Verifier)
        workers = self._associate_ppe_to_workers(
            raw_workers,
            raw_ppe_detections,
            rules,
            frame=frame,
        )

        # 4. Trích xuất và theo dõi bền vững các thực thể công trường (Site Objects)
        site_objects = self._extract_site_objects(raw_site_objects, zone_manager, camera_id=camera_id)

        # 5. Cập nhật động học cho Site Objects (công nhân sẽ được cập nhật thêm sau khi có Track ID)
        self._update_kinematics(workers, site_objects, now, camera_id=camera_id)

        return workers, site_objects, raw_ppe_detections

    def _verify_anatomical_ppe(
        self,
        frame: np.ndarray,
        worker: WorkerEntity,
        resolved_rules: Set[str],
        active_rules: Optional[Dict[str, bool]] = None,
    ) -> None:
        """Kiểm chứng bổ sung bằng đặc trưng màu sắc vùng giải phẫu (Đầu & Thân).

        1. Với công nhân ở xa (45px <= ph <= 165px): xác nhận mũ bảo hộ / áo phản quang nếu có màu bảo hộ đặc trưng.
        2. Với công nhân cận cảnh rõ nét (ph >= 180px, conf >= 0.72): nếu quy định bật mà cả YOLO Full-Frame,
           WG-SAHI lẫn kiểm chứng màu sắc đều không thấy mũ / áo phản quang trên vùng đầu / thân -> suy luận thiếu PPE.
        """
        h_img, w_img = frame.shape[:2]
        wx1, wy1, wx2, wy2 = worker.bbox
        pw = max(1, wx2 - wx1)
        ph = max(1, wy2 - wy1)
        rules = active_rules or {"helmet": True, "vest": True}

        if ph < 45 or pw < 18:
            return

        # 1. Vùng đầu (Head Dome)
        if "helmet" not in resolved_rules:
            hx1 = max(0, wx1 + int(pw * 0.18))
            hx2 = min(w_img, wx2 - int(pw * 0.18))
            hy1 = max(0, wy1 + int(ph * 0.01))
            hy2 = min(h_img, wy1 + int(ph * 0.19))
            if (hx2 - hx1) >= 6 and (hy2 - hy1) >= 6:
                head_crop = frame[hy1:hy2, hx1:hx2]
                hsv = cv2.cvtColor(head_crop, cv2.COLOR_BGR2HSV)
                H, S, V = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]

                safety_warm = ((H <= 36) | (H >= 166)) & (S >= 78) & (V >= 100)
                safety_blue = (H >= 96) & (H <= 132) & (S >= 78) & (V >= 90)
                safety_white = (S <= 45) & (V >= 195)
                color_score = float((safety_warm | safety_blue | safety_white).mean())

                if ph <= 165 and color_score >= 0.28:
                    worker.ppe_status["helmet"] = True
                    worker.ppe_bboxes["helmet"] = (hx1, hy1, hx2, hy2)
                    worker.ppe_confidences["helmet"] = round(min(0.75, 0.45 + color_score * 0.4), 2)
                    resolved_rules.add("helmet")
                elif ph >= 180 and worker.confidence >= 0.72 and wy1 >= 6 and color_score < 0.18:
                    # Công nhân cận cảnh nhìn rõ đầu nhưng không có mũ bảo hộ
                    if rules.get("helmet", True):
                        worker.ppe_status["helmet"] = False
                        worker.ppe_bboxes["no-helmet"] = (wx1 + int(pw * 0.08), hy1, wx1 + int(pw * 0.55), hy2)
                        worker.ppe_confidences["no-helmet"] = 0.74
                        if "no-helmet" not in worker.missing_ppe:
                            worker.missing_ppe.append("no-helmet")
                        resolved_rules.add("helmet")

        # 2. Vùng thân (Torso Core)
        if "vest" not in resolved_rules:
            tx1 = max(0, wx1 + int(pw * 0.20))
            tx2 = min(w_img, wx2 - int(pw * 0.20))
            ty1 = max(0, wy1 + int(ph * 0.24))
            ty2 = min(h_img, wy1 + int(ph * 0.60))
            if (tx2 - tx1) >= 8 and (ty2 - ty1) >= 10:
                torso_crop = frame[ty1:ty2, tx1:tx2]
                t_hsv = cv2.cvtColor(torso_crop, cv2.COLOR_BGR2HSV)
                TH, TS, TV = t_hsv[:, :, 0], t_hsv[:, :, 1], t_hsv[:, :, 2]

                neon_lime = (TH >= 22) & (TH <= 52) & (TS >= 75) & (TV >= 115)
                fluo_orange = ((TH <= 21) | (TH >= 168)) & (TS >= 100) & (TV >= 115)
                vest_ratio = float((neon_lime | fluo_orange).mean())

                if vest_ratio >= 0.24:
                    worker.ppe_status["vest"] = True
                    worker.ppe_bboxes["vest"] = (tx1, ty1, tx2, ty2)
                    worker.ppe_confidences["vest"] = round(min(0.80, 0.50 + vest_ratio * 0.4), 2)
                    resolved_rules.add("vest")
                elif ph >= 220 and worker.confidence >= 0.75 and vest_ratio < 0.06:
                    if rules.get("vest", True):
                        worker.ppe_status["vest"] = False
                        worker.ppe_bboxes["no-vest"] = (tx1, ty1, tx2, ty2)
                        worker.ppe_confidences["no-vest"] = 0.72
                        if "no-vest" not in worker.missing_ppe:
                            worker.missing_ppe.append("no-vest")
                        resolved_rules.add("vest")

    def _associate_ppe_to_workers(
        self,
        raw_workers: List[Tuple[Tuple[int, int, int, int], str, float]],
        raw_ppe: List[Tuple[Tuple[int, int, int, int], str, float]],
        active_rules: Dict[str, bool],
        frame: Optional[np.ndarray] = None,
    ) -> List[WorkerEntity]:
        """Gắn kết các phát hiện PPE vào khung bao người dựa trên giải phẫu cơ thể và độ tin cậy.

        Args:
            raw_workers: Danh sách công nhân [(bbox, 'worker', conf)].
            raw_ppe: Danh sách PPE [(bbox, class_name, conf)].
            active_rules: Bảng quy định đang kích hoạt.
            frame: Khung hình BGR tùy chọn để kiểm chứng màu sắc giải phẫu.

        Returns:
            List[WorkerEntity]: Danh sách công nhân đã được tổng hợp trang bị bảo hộ.
        """
        workers: List[WorkerEntity] = []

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
                    ppe_confidences={},
                )
            )

        # Lưu kết quả khớp tốt nhất cho từng công nhân: worker_idx -> rule -> {pos_conf, pos_box, neg_conf, neg_box}
        worker_rule_matches: Dict[int, Dict[str, Dict[str, Any]]] = {
            i: {} for i in range(len(workers))
        }
        assigned_ppe_indices: Set[int] = set()

        # Sắp xếp PPE theo độ tin cậy giảm dần để ưu tiên các phát hiện chắc chắn nhất trước
        indexed_ppe = sorted(
            list(enumerate(raw_ppe)),
            key=lambda item: item[1][2],
            reverse=True,
        )

        for p_idx, (p_box, p_cls, p_conf) in indexed_ppe:
            px1, py1, px2, py2 = p_box
            pw_box = max(1, px2 - px1)
            ph_box = max(1, py2 - py1)
            pcx = (px1 + px2) / 2.0
            pcy = (py1 + py2) / 2.0
            base_rule = p_cls.replace("no-", "")

            best_w_idx: Optional[int] = None
            best_match_score: float = -1.0

            for w_idx, w in enumerate(workers):
                wx1, wy1, wx2, wy2 = w.bbox
                w_w = max(1, wx2 - wx1)
                w_h = max(1, wy2 - wy1)

                # Kiểm tra độ giao cắt theo phương ngang giữa PPE và cơ thể người
                ix1 = max(wx1, px1)
                ix2 = min(wx2, px2)
                horiz_overlap = max(0, ix2 - ix1) / float(pw_box)
                margin_x = w_w * 0.12
                if not (wx1 - margin_x <= pcx <= wx2 + margin_x) and horiz_overlap < 0.35:
                    continue

                # Kiểm tra kích thước hợp lý: một chiếc mũ không thể rộng gấp đôi chiều rộng cơ thể người
                if base_rule in {"helmet", "goggles"} and pw_box > w_w * 1.15:
                    continue

                # Các dải giải phẫu cơ thể theo chiều dọc (Anatomical Vertical Bands)
                head_band = (wy1 - int(w_h * 0.12), wy1 + int(w_h * 0.32))
                torso_band = (wy1 + int(w_h * 0.16), wy1 + int(w_h * 0.75))
                hand_band = (wy1 + int(w_h * 0.25), wy1 + int(w_h * 0.88))
                feet_band = (wy1 + int(w_h * 0.65), wy2 + int(w_h * 0.12))

                is_anatomical_match = False
                target_y = wy1 + w_h * 0.5

                if base_rule in {"helmet", "goggles"}:
                    target_y = wy1 + w_h * 0.10
                    # Đối với no-helmet ở phía trên đầu (như đèn trần), yêu cầu phần lớn hộp phải nằm trong khung người
                    vert_overlap = max(0, min(wy2, py2) - max(wy1, py1)) / float(ph_box)
                    if head_band[0] <= pcy <= head_band[1] and (vert_overlap >= 0.45 or not p_cls.startswith("no-")):
                        is_anatomical_match = True
                elif base_rule == "vest":
                    target_y = wy1 + w_h * 0.42
                    if torso_band[0] <= pcy <= torso_band[1]:
                        is_anatomical_match = True
                elif base_rule == "gloves":
                    target_y = wy1 + w_h * 0.55
                    if hand_band[0] <= pcy <= hand_band[1]:
                        is_anatomical_match = True
                elif base_rule == "boots":
                    target_y = wy1 + w_h * 0.88
                    if feet_band[0] <= pcy <= feet_band[1]:
                        is_anatomical_match = True
                elif base_rule == "cell_phone":
                    target_y = wy1 + w_h * 0.35
                    if head_band[0] <= pcy <= hand_band[1]:
                        is_anatomical_match = True

                if not is_anatomical_match:
                    continue

                # Tính điểm khớp giải phẫu dựa trên khoảng cách tới tâm vùng cơ thể chuẩn
                w_cx = (wx1 + wx2) / 2.0
                norm_dx = abs(pcx - w_cx) / float(w_w)
                norm_dy = abs(pcy - target_y) / float(w_h)
                score = horiz_overlap * 2.0 - (norm_dx + norm_dy)

                if score > best_match_score:
                    best_match_score = score
                    best_w_idx = w_idx

            if best_w_idx is not None:
                assigned_ppe_indices.add(p_idx)
                rule_entry = worker_rule_matches[best_w_idx].setdefault(
                    base_rule,
                    {"pos_conf": 0.0, "pos_box": None, "neg_conf": 0.0, "neg_box": None},
                )
                if p_cls.startswith("no-"):
                    if p_conf > rule_entry["neg_conf"]:
                        rule_entry["neg_conf"] = p_conf
                        rule_entry["neg_box"] = p_box
                else:
                    if p_conf > rule_entry["pos_conf"]:
                        rule_entry["pos_conf"] = p_conf
                        rule_entry["pos_box"] = p_box

        # Giải quyết xung đột (Pos vs Neg) cho từng công nhân và kích hoạt kiểm chứng giải phẫu nếu cần
        for w_idx, w in enumerate(workers):
            rmap = worker_rule_matches[w_idx]
            resolved_rules: Set[str] = set()

            for base_rule, info in rmap.items():
                pos_c = info["pos_conf"]
                neg_c = info["neg_conf"]

                # Trang bị bảo hộ dương tính (helmet, vest, boots, gloves, goggles) được ưu tiên
                # nếu độ tin cậy tương đương hoặc lớn hơn phát hiện âm tính nhiễu
                if pos_c > 0.0 and pos_c >= neg_c * 0.70:
                    if base_rule in w.ppe_status:
                        w.ppe_status[base_rule] = True
                    w.ppe_bboxes[base_rule] = info["pos_box"]
                    w.ppe_confidences[base_rule] = round(pos_c, 2)
                    resolved_rules.add(base_rule)
                elif neg_c >= 0.20:
                    w.ppe_status[base_rule] = False
                    neg_cls = f"no-{base_rule}"
                    if active_rules.get(base_rule, True):
                        w.ppe_bboxes[neg_cls] = info["neg_box"]
                        w.ppe_confidences[neg_cls] = round(neg_c, 2)
                        if neg_cls not in w.missing_ppe:
                            w.missing_ppe.append(neg_cls)
                    resolved_rules.add(base_rule)

            # Kiểm chứng bổ sung bằng HSV giải phẫu cho các công nhân chưa có kết quả YOLO rõ ràng
            if frame is not None:
                self._verify_anatomical_ppe(frame, w, resolved_rules, active_rules=active_rules)

        # Cơ chế Fallback (Inferred Worker):
        # Khi camera quay cận cảnh (ví dụ cảnh cắt thép hoặc công nhân bị che khuất nửa người)
        # mà Base Detector không bắt được khung 'person' nhưng PPE Detector bắt được trang bị/vi phạm
        unassigned_ppe = [
            (p_box, p_cls, p_conf)
            for idx, (p_box, p_cls, p_conf) in enumerate(raw_ppe)
            if idx not in assigned_ppe_indices and p_conf >= 0.30
        ]

        if unassigned_ppe and len(workers) == 0:
            min_x = min(p[0][0] for p in unassigned_ppe)
            min_y = min(p[0][1] for p in unassigned_ppe)
            max_x = max(p[0][2] for p in unassigned_ppe)
            max_y = max(p[0][3] for p in unassigned_ppe)

            inferred_box = (
                max(0, min_x - 20),
                max(0, min_y - 20),
                max_x + 20,
                max_y + 40,
            )
            inferred_worker = WorkerEntity(
                track_id=1,
                bbox=inferred_box,
                confidence=round(max(p[2] for p in unassigned_ppe), 2),
                ppe_status={
                    "helmet": False,
                    "vest": False,
                    "boots": False,
                    "gloves": False,
                    "goggles": False,
                },
                missing_ppe=[],
                ppe_bboxes={},
                ppe_confidences={},
            )
            for p_box, p_cls, p_conf in unassigned_ppe:
                base_rule = p_cls.replace("no-", "")
                if p_cls.startswith("no-"):
                    if active_rules.get(base_rule, True) and not inferred_worker.ppe_status.get(base_rule, False):
                        inferred_worker.ppe_bboxes[p_cls] = p_box
                        inferred_worker.ppe_confidences[p_cls] = round(p_conf, 2)
                        if p_cls not in inferred_worker.missing_ppe:
                            inferred_worker.missing_ppe.append(p_cls)
                        inferred_worker.ppe_status[base_rule] = False
                else:
                    inferred_worker.ppe_status[base_rule] = True
                    inferred_worker.ppe_bboxes[base_rule] = p_box
                    inferred_worker.ppe_confidences[base_rule] = round(p_conf, 2)
                    neg_cls = f"no-{base_rule}"
                    if neg_cls in inferred_worker.missing_ppe:
                        inferred_worker.missing_ppe.remove(neg_cls)
                    inferred_worker.ppe_bboxes.pop(neg_cls, None)

            workers.append(inferred_worker)

        return workers

    def apply_temporal_smoothing(
        self,
        workers: List[WorkerEntity],
        active_rules: Dict[str, bool],
        camera_id: str = "CAM-01",
    ) -> None:
        """Làm mượt trạng thái PPE theo thời gian thực (Temporal Hysteresis) sau khi có Track ID ổn định.

        Ngăn chặn hiện tượng nhấp nháy nhãn (flickering) khi công nhân xoay đầu hoặc bị che khuất
        trong 1-2 khung hình ngắn ngủi.
        """
        rules_list = ["helmet", "vest", "boots", "gloves", "goggles"]

        for w in workers:
            mem_key = f"{camera_id}_w_{w.track_id}"
            rule_deques = self.ppe_temporal_memory.setdefault(
                mem_key,
                {r: collections.deque(maxlen=5) for r in rules_list},
            )

            new_missing: List[str] = []
            for rule in rules_list:
                dq = rule_deques[rule]
                neg_cls = f"no-{rule}"

                if w.ppe_status.get(rule, False):
                    conf_val = w.ppe_confidences.get(rule, 0.75)
                    dq.append(float(conf_val))
                elif neg_cls in w.missing_ppe:
                    conf_val = w.ppe_confidences.get(neg_cls, 0.60)
                    dq.append(-float(conf_val))
                else:
                    # Không phát hiện trực tiếp ở frame này -> suy giảm nhẹ điểm lịch sử
                    if dq:
                        dq.append(dq[-1] * 0.65)
                    else:
                        dq.append(0.0)

                avg_score = sum(dq) / float(len(dq))
                pos_votes = sum(1 for v in dq if v > 0.15)
                neg_votes = sum(1 for v in dq if v < -0.18)

                if avg_score >= 0.12 or pos_votes >= 2:
                    w.ppe_status[rule] = True
                    w.ppe_bboxes.pop(neg_cls, None)
                elif (avg_score <= -0.22 and neg_votes >= 2) or (len(dq) == 1 and dq[0] <= -0.45):
                    w.ppe_status[rule] = False
                    if active_rules.get(rule, False):
                        new_missing.append(neg_cls)

            w.missing_ppe = new_missing

    def _extract_site_objects(
        self,
        raw_site_objects: List[Tuple[Tuple[int, int, int, int], str, float]],
        zone_manager: Optional[ZoneManager],
        camera_id: str = "CAM-01",
    ) -> List[SiteObjectEntity]:
        """Trích xuất và gán ID bền vững theo IoU cho các thực thể công trường.

        Args:
            raw_site_objects: Danh sách đối tượng phát hiện từ YOLO [(bbox, label, conf)].
            zone_manager: Bộ quản lý vùng nguy hiểm ảo.
            camera_id: Mã định danh camera.

        Returns:
            List[SiteObjectEntity]: Danh sách thực thể công trường chuẩn hóa.
        """
        site_objects: List[SiteObjectEntity] = []
        now = time.time()

        cam_tracks = self.tracked_site_objects.setdefault(camera_id, [])
        # Xóa các đối tượng đã biến mất quá 5 giây
        cam_tracks[:] = [t for t in cam_tracks if (now - t["last_seen"]) <= 5.0]
        used_track_ids: Set[int] = set()

        # 1. Khớp IoU để giữ nguyên object_id ổn định qua các khung hình
        for bbox, label, conf in raw_site_objects:
            best_track = None
            best_iou = 0.35
            for trk in cam_tracks:
                if trk["id"] in used_track_ids or trk["label"] != label:
                    continue
                iou = _box_iou(bbox, trk["bbox"])
                if iou > best_iou:
                    best_iou = iou
                    best_track = trk

            if best_track is not None:
                obj_id = best_track["id"]
                best_track["bbox"] = bbox
                best_track["last_seen"] = now
                used_track_ids.add(obj_id)
            else:
                obj_id = self.next_site_obj_id
                self.next_site_obj_id += 1
                cam_tracks.append({
                    "id": obj_id,
                    "label": label,
                    "bbox": bbox,
                    "last_seen": now,
                })
                used_track_ids.add(obj_id)

            site_objects.append(
                SiteObjectEntity(
                    object_id=obj_id,
                    label=label,
                    bbox=bbox,
                    confidence=conf,
                    source="detector",
                    danger_radius_px=(
                        120.0
                        if any(h in label for h in HEAVY_MACHINERY_LABELS) or "machinery" in label
                        else 90.0
                    ),
                )
            )

        # 2. Thêm các cấu trúc cố định từ Virtual Geofencing Zones
        if zone_manager is not None:
            for z_idx, zone in enumerate(zone_manager.list_zones()):
                if not zone.is_active:
                    continue

                pts = np.array(zone.points)
                if len(pts) < 3:
                    continue

                zx1 = int(pts[:, 0].min())
                zy1 = int(pts[:, 1].min())
                zx2 = int(pts[:, 0].max())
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
                        object_id=9000 + z_idx,
                        label=label,
                        bbox=z_box,
                        confidence=0.95,
                        source="geofence_zone",
                        zone_type=zone.zone_type.value,
                        danger_radius_px=130.0,
                    )
                )

        return site_objects

    def _update_kinematics(
        self,
        workers: List[WorkerEntity],
        site_objects: List[SiteObjectEntity],
        timestamp: float,
        camera_id: str = "CAM-01",
    ) -> None:
        """Cập nhật lịch sử vị trí và tính toán vector vận tốc (vx, vy, speed) cô lập theo camera.

        Args:
            workers: Danh sách công nhân.
            site_objects: Danh sách vật thể công trường.
            timestamp: Thời điểm hiện tại.
            camera_id: Mã định danh camera.
        """
        for w in workers:
            key = f"{camera_id}_worker_{w.track_id}"
            hist = self.position_histories.setdefault(key, collections.deque(maxlen=12))
            if hist:
                prev_x, prev_y, _ = hist[-1]
                # Nếu khoảng cách nhảy đột biến (> 90px/frame) do đổi ID tạm thời, đặt lại lịch sử
                if math.hypot(w.center[0] - prev_x, w.center[1] - prev_y) > 90.0:
                    hist.clear()
            hist.append((w.center[0], w.center[1], timestamp))

            if len(hist) >= 4:
                first_x, first_y, first_t = hist[0]
                last_x, last_y, last_t = hist[-1]
                dt = last_t - first_t
                if dt > 0.12:
                    vx = (last_x - first_x) / dt
                    vy = (last_y - first_y) / dt
                    spd = min(220.0, math.sqrt(vx * vx + vy * vy))
                    w.velocity = (round(vx, 2), round(vy, 2))
                    w.speed = round(spd, 2)
                    w.is_moving = spd > 15.0

        for obj in site_objects:
            # Kết cấu tĩnh (giàn giáo, thang, cẩu tháp, vùng cấm) không tự di chuyển
            if obj.source == "geofence_zone" or obj.is_structure or "crane" in obj.label or "pump" in obj.label:
                obj.velocity = (0.0, 0.0)
                obj.speed = 0.0
                obj.is_moving = False
                continue

            key = f"{camera_id}_object_{obj.object_id}"
            hist = self.position_histories.setdefault(key, collections.deque(maxlen=12))
            if hist:
                prev_x, prev_y, _ = hist[-1]
                if math.hypot(obj.center[0] - prev_x, obj.center[1] - prev_y) > 75.0:
                    hist.clear()
            hist.append((obj.center[0], obj.center[1], timestamp))

            if len(hist) >= 5:
                first_x, first_y, first_t = hist[0]
                last_x, last_y, last_t = hist[-1]
                dt = last_t - first_t
                if dt > 0.15:
                    vx = (last_x - first_x) / dt
                    vy = (last_y - first_y) / dt
                    spd = min(250.0, math.sqrt(vx * vx + vy * vy))
                    obj.velocity = (round(vx, 2), round(vy, 2))
                    obj.speed = round(spd, 2)
                    obj.is_moving = spd > 18.0

    def draw_perception_hud(
        self,
        frame: np.ndarray,
        workers: List[WorkerEntity],
        site_objects: List[SiteObjectEntity],
        risk_assessments: Optional[List[Any]] = None,
        clean_mode: bool = True,
    ) -> np.ndarray:
        """Vẽ lớp phủ trực quan hóa công nhân, từng trang bị bảo hộ (PPE) và vật thể công trường.

        Args:
            frame: Ảnh frame gốc OpenCV BGR.
            workers: Danh sách công nhân.
            site_objects: Danh sách vật thể công trường.
            risk_assessments: Kết quả đánh giá rủi ro WRI để hiển thị hợp nhất.
            clean_mode: Chế độ hiển thị tinh gọn.

        Returns:
            np.ndarray: Ảnh đã vẽ HUD sắc nét, hiển thị rõ từng đối tượng được nhận diện.
        """
        if frame is None:
            return frame

        out = frame.copy()
        wri_map = {r.track_id: r for r in (risk_assessments or []) if hasattr(r, "track_id")}

        # 1. Vẽ các vật thể công trường (Giàn giáo, Thang, Máy móc cơ giới, Cấu trúc)
        for obj in site_objects:
            x1, y1, x2, y2 = obj.bbox
            is_mach = obj.is_machinery
            is_struct = obj.is_structure

            if is_struct:
                color = (255, 180, 0)
                label_vi = (
                    "GIAN GIAO"
                    if "scaffold" in obj.label
                    else "THANG TREO"
                    if "ladder" in obj.label
                    else obj.label.upper()
                )
                lbl = f"[{label_vi}]"
            elif is_mach:
                color = (0, 165, 255)
                label_vi = get_machinery_hud_label(obj.label)
                lbl = f"[{label_vi}]"
            else:
                color = (200, 200, 200)
                lbl = f"[{obj.label.upper()}]"

            lbl = strip_accents(lbl)
            cv2.rectangle(out, (x1, y1), (x2, y2), color, 2)

            (tw, th), _ = cv2.getTextSize(lbl, cv2.FONT_HERSHEY_SIMPLEX, 0.42, 1)
            badge_y1 = max(0, y1 - th - 6)
            badge_y2 = max(th + 6, y1)
            cv2.rectangle(out, (x1, badge_y1), (x1 + tw + 8, badge_y2), color, -1)
            cv2.putText(out, lbl, (x1 + 4, badge_y2 - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (0, 0, 0), 1, cv2.LINE_AA)

            if is_mach and not clean_mode:
                cx, cy = int(obj.center[0]), int(obj.center[1])
                cv2.circle(out, (cx, cy), int(obj.danger_radius_px), (0, 100, 255), 1, cv2.LINE_AA)

        # 2. Vẽ Công nhân (Workers) & các Hộp Trang bị Bảo hộ (PPE Sub-boxes) tinh gọn, dễ đọc
        for w in workers:
            x1, y1, x2, y2 = w.bbox
            w_h = max(1, y2 - y1)
            compliant = w.is_compliant
            wri_res = wri_map.get(w.track_id)

            detected_pos = [
                PPE_HUD_SHORT_NAMES.get(k, k.title())
                for k, has_it in w.ppe_status.items()
                if has_it
            ]
            pos_str = "+".join(detected_pos[:2])

            if not compliant:
                w_color = (45, 45, 240)  # Đỏ chuẩn công nghiệp
                missing_items = [PPE_HUD_SHORT_NAMES.get(m, m.replace("no-", "").title()) for m in w.missing_ppe]
                missing_str = ", ".join(missing_items[:2])
                title = f"#{w.track_id} {missing_str}"
            elif wri_res and getattr(wri_res, "risk_level", None) and getattr(wri_res.risk_level, "value", "") == "danger":
                w_color = (45, 45, 240)
                title = f"#{w.track_id} Nguy Hiem"
            elif wri_res and getattr(wri_res, "risk_level", None) and getattr(wri_res.risk_level, "value", "") == "warning":
                w_color = (0, 165, 255)
                title = f"#{w.track_id} Chu Y"
            else:
                w_color = (80, 200, 30)  # Xanh lá dịu mắt
                title = f"#{w.track_id} {pos_str}" if pos_str else f"#{w.track_id} Dat"

            # Khung bao quanh người
            cv2.rectangle(out, (x1, y1), (x2, y2), w_color, 2)

            title = strip_accents(title)
            font_scale = 0.42 if w_h >= 140 else 0.36
            (tw, th), _ = cv2.getTextSize(title, cv2.FONT_HERSHEY_SIMPLEX, font_scale, 1)

            badge_y1 = max(0, y1 - th - 6)
            badge_y2 = max(th + 6, y1)
            cv2.rectangle(out, (x1, badge_y1), (x1 + tw + 8, badge_y2), w_color, -1)
            cv2.putText(
                out,
                title,
                (x1 + 4, badge_y2 - 4),
                cv2.FONT_HERSHEY_SIMPLEX,
                font_scale,
                (255, 255, 255),
                1,
                cv2.LINE_AA,
            )

            # Vẽ khung con định vị từng trang bị PPE (không chèn chữ % rườm rà gây rối mắt)
            for p_cls, p_box in w.ppe_bboxes.items():
                if p_box is None:
                    continue
                px1, py1, px2, py2 = p_box
                is_neg = p_cls.startswith("no-")
                p_color = (45, 45, 245) if is_neg else (95, 230, 80)
                cv2.rectangle(out, (px1, py1), (px2, py2), p_color, 2 if is_neg else 1)

                # Chỉ gắn nhãn ngắn gọn cho vùng vi phạm hoặc khi ở chế độ chi tiết trên công nhân cận cảnh
                if (is_neg and w_h >= 120) or (not clean_mode and w_h >= 150):
                    short_lbl = PPE_HUD_SHORT_NAMES.get(p_cls, p_cls).upper()
                    p_tag = strip_accents(short_lbl)
                    (ptw, pth), _ = cv2.getTextSize(p_tag, cv2.FONT_HERSHEY_SIMPLEX, 0.33, 1)
                    if abs(py1 - y1) < 26:
                        tag_x1 = max(px1, px2 - ptw - 6)
                        tag_y1 = py1 + 2
                        tag_y2 = py1 + pth + 6
                    else:
                        tag_x1 = px1
                        tag_y2 = max(pth + 4, py1)
                        tag_y1 = max(0, tag_y2 - pth - 4)
                    cv2.rectangle(out, (tag_x1, tag_y1), (tag_x1 + ptw + 6, tag_y2), (15, 23, 42), -1)
                    cv2.putText(
                        out,
                        p_tag,
                        (tag_x1 + 3, tag_y2 - 3),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.33,
                        p_color,
                        1,
                        cv2.LINE_AA,
                    )

        return out
