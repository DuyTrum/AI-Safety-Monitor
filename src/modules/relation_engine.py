"""Safety Relation Engine & Scene Graph Generator Module.

Mô-đun phân tích quan hệ ngữ nghĩa thị giác (Open-Vocabulary Visual Relationship Reasoning)
dựa trên kiến trúc RelateAnything (arXiv:2609.12552) phục vụ an toàn lao động:
1. Dự đoán mối quan hệ động giữa các thực thể phát hiện từ YOLO11 (Người - Trang bị - Máy móc - Giàn giáo).
2. Xây dựng đồ thị ngữ cảnh an toàn (Safety Scene Graph) thời gian thực.
3. Nhận diện các tương tác rủi ro nghiêm trọng theo chuẩn OSHA Focus Four (Ngã cao, Va quẹt xe cơ giới, Vật rơi).
4. Hỗ trợ cơ chế Graceful Fallback (tự động chuyển sang mô hình suy luận hình học ngữ nghĩa khi chạy CPU/thiếu thư viện).
"""

import logging
from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np

from src.utils.text_utils import strip_accents

logger = logging.getLogger("SafetyRelationEngine")


class RelationHazardSeverity(str, Enum):
    """Mức độ nghiêm trọng của quan hệ nguy hiểm."""

    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


@dataclass
class SafetyRelationTriplet:
    """Bộ ba quan hệ an toàn (Subject - Predicate - Object)."""

    subject_id: int
    subject_label: str
    subject_bbox: Tuple[int, int, int, int]
    predicate: str
    object_id: int
    object_label: str
    object_bbox: Tuple[int, int, int, int]
    confidence: float
    is_hazard: bool = False
    hazard_severity: RelationHazardSeverity = RelationHazardSeverity.LOW
    hazard_description: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """Chuyển đổi bộ ba quan hệ sang dạng Dictionary."""
        data = asdict(self)
        data["hazard_severity"] = self.hazard_severity.value
        return data


# Danh mục từ vựng quan hệ an toàn chuẩn hóa cho công trường & nhà máy
DEFAULT_SAFETY_VOCABULARY: List[str] = [
    # Làm việc trên cao & Giàn giáo (Fall Hazards - OSHA 1926 Subpart M & L)
    "hooked to",
    "unhooked from",
    "climbing on",
    "standing on",
    "leaning dangerously over",
    # Va chạm xe cơ giới & Máy móc nguy hiểm (Struck-By & Caught-In - OSHA 1926 Subpart O)
    "standing in blind spot of",
    "walking in path of",
    "operating",
    "riding on",
    "approaching danger zone of",
    # Vật rơi từ trên cao & Dụng cụ lao động (Struck-By Falling Objects)
    "working underneath",
    "carrying",
    "holding",
    # Trang bị bảo hộ cá nhân (PPE Association)
    "wearing",
    "attached to",
]


class SafetyRelationEngine:
    """Bộ máy suy luận quan hệ thị giác an toàn mở (Open-Vocabulary Safety Relation Engine)."""

    def __init__(
        self,
        model_name: str = "maelic/relsgg-vits16",
        device: Optional[str] = None,
        confidence_threshold: float = 0.35,
        vocabulary: Optional[List[str]] = None,
    ) -> None:
        """Khởi tạo SafetyRelationEngine.

        Args:
            model_name: Tên hoặc đường dẫn trọng số RelateAnything trên Hugging Face.
            device: Thiết bị tính toán ('cuda', 'cpu', hoặc None để tự phát hiện).
            confidence_threshold: Ngưỡng tin cậy tối thiểu để giữ lại quan hệ.
            vocabulary: Danh sách từ vựng vị ngữ quan hệ an toàn tùy biến.
        """
        self.model_name = model_name
        self.confidence_threshold = confidence_threshold
        self.vocabulary = vocabulary or list(DEFAULT_SAFETY_VOCABULARY)
        self.model = None
        self.is_deep_learning_active = False

        if device is None:
            try:
                import torch
                self.device = "cuda" if torch.cuda.is_available() else "cpu"
            except ImportError:
                self.device = "cpu"
        else:
            self.device = device

        self._load_model()

    def _load_model(self) -> None:
        """Nạp mô hình RelateAnything từ thư viện relsgg (nếu có sẵn)."""
        try:
            from relsgg import RelateAnything  # type: ignore

            logger.info(f"Đang nạp mô hình RelateAnything '{self.model_name}' trên {self.device}...")
            self.model = RelateAnything.from_pretrained(self.model_name, device=self.device)
            if hasattr(self.model, "set_vocabulary"):
                self.model.set_vocabulary(self.vocabulary)
            self.is_deep_learning_active = True
            logger.info("Nạp thành công mô hình RelateAnything Deep Learning.")
        except ImportError:
            logger.info(
                "Chưa cài đặt thư viện 'relsgg' (Maelic/RelateAnything). "
                "Hệ thống sẽ kích hoạt bộ suy luận quan hệ ngữ cảnh hình học (Spatial-Semantic Fallback Engine)."
            )
            self.is_deep_learning_active = False
            self.model = None
        except Exception as err:
            logger.warning(
                f"Không thể khởi tạo mô hình RelateAnything ({err}). "
                "Chuyển sang chế độ dự phòng Spatial-Semantic Fallback Engine."
            )
            self.is_deep_learning_active = False
            self.model = None

    def set_vocabulary(self, vocabulary: List[str]) -> None:
        """Cập nhật danh mục từ vựng quan hệ an toàn.

        Args:
            vocabulary: Danh sách các vị ngữ quan hệ mới.
        """
        self.vocabulary = [v.strip().lower() for v in vocabulary if v.strip()]
        if self.is_deep_learning_active and self.model is not None:
            try:
                if hasattr(self.model, "set_vocabulary"):
                    self.model.set_vocabulary(self.vocabulary)
            except Exception as err:
                logger.error(f"Lỗi khi cập nhật vocabulary cho RelateAnything: {err}")

    def classify_relation_hazard(
        self,
        subject_label: str,
        predicate: str,
        object_label: str,
    ) -> Tuple[bool, RelationHazardSeverity, str]:
        """Phân loại mức độ nguy hiểm của một bộ ba quan hệ theo tiêu chuẩn an toàn lao động.

        Args:
            subject_label: Nhãn của chủ thể (ví dụ: 'person', 'worker', 'hook').
            predicate: Vị ngữ quan hệ (ví dụ: 'standing in blind spot of', 'hooked to').
            object_label: Nhãn đối tượng tương tác (ví dụ: 'forklift', 'scaffold').

        Returns:
            Tuple[bool, RelationHazardSeverity, str]: (Có rủi ro hay không, Mức độ, Mô tả cảnh báo).
        """
        s = subject_label.lower()
        p = predicate.lower()
        o = object_label.lower()

        # 0. Nhóm dự báo va chạm khẩn cấp (Imminent Collision & Time-To-Collision)
        if "imminent collision" in p or "collision" in p or "ttc" in p:
            return (
                True,
                RelationHazardSeverity.CRITICAL,
                f"CẢNH BÁO VA CHẠM KHẨN CẤP: Nguy cơ đâm va giữa {s} và {o}!",
            )

        # 1. Nhóm va quẹt phương tiện cơ giới & thiết bị nặng (Struck-By Hazards)
        vehicle_keywords = {"forklift", "truck", "excavator", "crane", "car", "vehicle", "machinery", "transit_vehicle", "bulldozer"}
        is_vehicle = any(v in o for v in vehicle_keywords) or any(v in s for v in vehicle_keywords)

        if is_vehicle:
            if "blind spot" in p:
                return (
                    True,
                    RelationHazardSeverity.CRITICAL,
                    f"CẢNH BÁO NGUY CẤP: Công nhân #{s} đang ở đúng ĐIỂM MÙ của {o}!",
                )
            if "path of" in p or "collide" in p:
                return (
                    True,
                    RelationHazardSeverity.HIGH,
                    f"NGUY HIỂM VA CHẠM: Công nhân #{s} cắt ngang đường di chuyển của {o}.",
                )
            if "dangerously close" in p or "approaching danger zone" in p or "swing radius" in p:
                return (
                    True,
                    RelationHazardSeverity.HIGH,
                    f"CẢNH BÁO BÁN KÍNH QUAY: Công nhân #{s} áp sát khu vực nguy hiểm của {o}!",
                )
            if "riding on" in p and "person" in s and not ("seat" in o or "cabin" in o):
                return (
                    True,
                    RelationHazardSeverity.HIGH,
                    f"VI PHẠM AN TOÀN: Đu bám bất hợp pháp trên phương tiện {o}.",
                )

        # 2. Nhóm làm việc trên cao & Giàn giáo (Fall Hazards)
        scaffold_keywords = {"scaffold", "ladder", "edge", "height", "platform", "roof", "edge_fall_hazard"}
        is_height = any(h in o for h in scaffold_keywords) or any(h in s for h in scaffold_keywords)

        if is_height:
            if "unhooked" in p or "no harness" in p:
                return (
                    True,
                    RelationHazardSeverity.CRITICAL,
                    f"CẢNH BÁO TỬ VONG: Công nhân trên {o} nhưng CHƯA CHỐT DÂY AN TOÀN!",
                )
            if "leaning" in p or "dangerously" in p:
                return (
                    True,
                    RelationHazardSeverity.HIGH,
                    f"NGUY CƠ NGÃ CAO: Nghiêng người nguy hiểm ngoài tầm lan can {o}.",
                )
            if "standing on" in p or "climbing on" in p:
                return (
                    False,
                    RelationHazardSeverity.LOW,
                    f"Đang thao tác làm việc trên {o}.",
                )

        # 2.5. Nhóm hố móng sâu & Mép sàn thi công (Excavation Pit / Opening Fall Hazard)
        pit_keywords = {"pit", "opening", "hole", "excavation", "excavation_pit"}
        is_pit = any(k in o for k in pit_keywords) or any(k in s for k in pit_keywords)
        if is_pit:
            if "approaching" in p or "near" in p or "walking towards" in p:
                return (
                    True,
                    RelationHazardSeverity.CRITICAL,
                    f"CẢNH BÁO RƠI NGÃ HỐ SÂU: Công nhân #{s} tiến sát miệng hố {o}!",
                )

        # 3. Nhóm vật thể rơi & Treo lơ lửng (Dropped Objects / Suspended Load)
        load_keywords = {"load", "crane", "suspended", "hoist", "hook"}
        is_suspended = any(k in o for k in load_keywords) or any(k in s for k in load_keywords)

        if is_suspended and "underneath" in p:
            return (
                True,
                RelationHazardSeverity.CRITICAL,
                f"CẢNH BÁO VẬT RƠI: Công nhân đứng ngay DƯỚI TẢI TREO NGUY HIỂM của {o}!",
            )

        # 4. Trạng thái móc an toàn (Safe Positive States)
        if "hooked to" in p or "attached to" in p:
            return (
                False,
                RelationHazardSeverity.LOW,
                f"An toàn: Đã chốt móc an toàn vào {o}.",
            )

        return False, RelationHazardSeverity.LOW, f"Tương tác {p} với {o}."

    def _fallback_infer_relations(
        self,
        frame: np.ndarray,
        detections: List[Tuple[int, Tuple[int, int, int, int], str, float]],
        velocities: Optional[Dict[int, Tuple[float, float]]] = None,
    ) -> List[SafetyRelationTriplet]:
        """Suy luận quan hệ dựa trên hình học không gian và động học (Spatial-Semantic & Kinematic Fallback).

        Kích hoạt khi chưa nạp mô hình deep learning hoặc chạy môi trường máy chủ nhẹ.

        Args:
            frame: Ảnh frame gốc.
            detections: Danh sách (track_id, (x1, y1, x2, y2), class_name, confidence).
            velocities: Bảng tra cứu vector vận tốc pixel/giây (track_id -> (vx, vy)).

        Returns:
            List[SafetyRelationTriplet]: Danh sách các bộ ba quan hệ.
        """
        triplets: List[SafetyRelationTriplet] = []
        n = len(detections)
        if n < 2:
            return triplets

        vel_map = velocities or {}

        for i in range(n):
            id_a, box_a, cls_a, conf_a = detections[i]
            ax1, ay1, ax2, ay2 = box_a
            acenter = ((ax1 + ax2) / 2.0, (ay1 + ay2) / 2.0)
            awidth = max(1, ax2 - ax1)
            aheight = max(1, ay2 - ay1)

            for j in range(n):
                if i == j:
                    continue

                id_b, box_b, cls_b, conf_b = detections[j]
                bx1, by1, bx2, by2 = box_b
                bcenter = ((bx1 + bx2) / 2.0, (by1 + by2) / 2.0)
                bwidth = max(1, bx2 - bx1)
                bheight = max(1, by2 - by1)

                # Tính khoảng cách tâm chuẩn hóa theo kích thước vật thể
                dx = acenter[0] - bcenter[0]
                dy = acenter[1] - bcenter[1]
                dist_px = np.sqrt(dx**2 + dy**2)

                # Tính phần diện tích giao thoa (IoU / Overlap)
                ix1, iy1 = max(ax1, bx1), max(ay1, by1)
                ix2, iy2 = min(ax2, bx2), min(ay2, by2)
                inter_area = max(0, ix2 - ix1) * max(0, iy2 - iy1)
                area_a = awidth * aheight
                overlap_ratio = inter_area / float(area_a)

                pred = None
                conf_rel = round(float(min(conf_a, conf_b) * 0.9), 2)

                # Xác định phân loại thực thể
                is_a_person = (
                    "person" in cls_a.lower()
                    or "worker" in cls_a.lower()
                    or cls_a.startswith("no-")
                    or cls_a in {"helmet", "vest"}
                )
                is_b_scaffold = "scaffold" in cls_b.lower() or "ladder" in cls_b.lower()
                is_b_vehicle = any(
                    v in cls_b.lower()
                    for v in ["forklift", "truck", "car", "vehicle", "machinery", "excavator", "bulldozer", "transit_vehicle"]
                )
                is_b_pit = any(k in cls_b.lower() for k in ["pit", "hole", "opening", "excavation", "edge"])
                is_b_crane = "crane" in cls_b.lower() or "load" in cls_b.lower() or "pump" in cls_b.lower()

                # Trường hợp 1: Người (Person) tương tác với Giàn giáo (Scaffold)
                if is_a_person and is_b_scaffold:
                    if ay2 <= by2 and ay2 >= by1 and (bx1 <= acenter[0] <= bx2):
                        pred = "standing on"
                    elif overlap_ratio > 0.2:
                        pred = "climbing on"
                    elif dist_px < max(awidth, aheight) * 1.3:
                        pred = "working underneath"

                # Trường hợp 2: Móc khóa / Dây an toàn (Hook / Harness) và Giàn giáo / Điểm neo
                is_a_hook = "hook" in cls_a.lower() or "harness" in cls_a.lower() or "belt" in cls_a.lower()
                if is_a_hook and is_b_scaffold:
                    if overlap_ratio > 0.15 or dist_px < 60:
                        pred = "hooked to"
                    else:
                        pred = "unhooked from"

                # Trường hợp 3: Người và Xe cơ giới / Máy móc (Vehicle / Machinery / Truck)
                if is_a_person and is_b_vehicle:
                    # 3.1. Dự đoán va chạm sớm dựa trên vector vận tốc (Kinematic Time-To-Collision)
                    if id_a in vel_map or id_b in vel_map:
                        va = vel_map.get(id_a, (0.0, 0.0))
                        vb = vel_map.get(id_b, (0.0, 0.0))
                        rel_vx = va[0] - vb[0]
                        rel_vy = va[1] - vb[1]
                        if dist_px > 1.0:
                            # Tốc độ áp sát theo hướng nối tâm (Closing velocity)
                            closing_speed = -(dx * rel_vx + dy * rel_vy) / dist_px
                            if closing_speed > 22.0 and dist_px <= max(bwidth, bheight) * 2.2:
                                ttc = dist_px / closing_speed
                                if ttc <= 3.5:
                                    pred = f"imminent collision with (TTC {ttc:.1f}s)"

                    # 3.2. Kiểm tra khoảng cách tĩnh và điểm mù nếu chưa có TTC
                    if not pred:
                        threshold_dist = max(awidth, aheight, bwidth, bheight) * 1.15
                        if dist_px < threshold_dist or overlap_ratio > 0.05:
                            if ax2 < bx1 or ax1 > bx2 or ay2 > by2 - 40:
                                pred = "standing in blind spot of"
                            elif ay2 > by2 - 50:
                                pred = "walking in path of"
                            else:
                                pred = "approaching danger zone of"

                # Trường hợp 4: Người ở ngay dưới Cẩu / Tải treo (Crane / Suspended Load)
                if is_a_person and is_b_crane:
                    if ay1 > by2 and (ay1 - by2) <= max(90, int(bheight * 0.45)) and (bx1 - 20 <= acenter[0] <= bx2 + 20):
                        pred = "working underneath"

                # Trường hợp 5: Người và Hố móng / Mép sàn nguy hiểm (Excavation Pit / Opening)
                if is_a_person and is_b_pit:
                    if overlap_ratio > 0.05 or dist_px < max(awidth, aheight) * 1.5:
                        pred = "approaching danger zone of"

                # Trường hợp 6: Người và Trang bị bảo hộ cá nhân (PPE Wearing)
                ppe_items = {"helmet", "vest", "boots", "gloves", "goggles", "safety-harness", "harness"}
                if is_a_person and cls_b.lower() in ppe_items:
                    # Bounding box của PPE nằm trong hoặc giao cắt lớn với cơ thể người
                    if (ax1 - 10 <= bcenter[0] <= ax2 + 10) and (ay1 - 10 <= bcenter[1] <= ay2 + 10):
                        pred = "wearing"

                if pred:
                    is_haz, sev, desc = self.classify_relation_hazard(cls_a, pred, cls_b)
                    triplets.append(
                        SafetyRelationTriplet(
                            subject_id=id_a,
                            subject_label=cls_a,
                            subject_bbox=box_a,
                            predicate=pred,
                            object_id=id_b,
                            object_label=cls_b,
                            object_bbox=box_b,
                            confidence=conf_rel,
                            is_hazard=is_haz,
                            hazard_severity=sev,
                            hazard_description=desc,
                        )
                    )

        return triplets

    def infer_safety_relations(
        self,
        frame: np.ndarray,
        detections: List[Tuple[int, Tuple[int, int, int, int], str, float]],
        topk: int = 15,
        velocities: Optional[Dict[int, Tuple[float, float]]] = None,
    ) -> List[SafetyRelationTriplet]:
        """Dự đoán các bộ ba quan hệ an toàn giữa các thực thể trong khung hình.

        Args:
            frame: Ảnh frame gốc (BGR NumPy array).
            detections: Danh sách thực thể [(track_id, (x1, y1, x2, y2), class_name, confidence)].
            topk: Số lượng quan hệ tối đa cần trích xuất.
            velocities: Bảng tra cứu vector vận tốc pixel/giây (track_id -> (vx, vy)).

        Returns:
            List[SafetyRelationTriplet]: Danh sách các quan hệ phát hiện được.
        """
        if frame is None or len(detections) < 2:
            return []

        # Nếu có mô hình RelateAnything Deep Learning hoạt động
        if self.is_deep_learning_active and self.model is not None:
            try:
                boxes_xyxy = np.array([det[1] for det in detections], dtype=np.float32)
                raw_results = self.model.predict(frame, boxes_xyxy, topk=topk)
                triplets: List[SafetyRelationTriplet] = []

                for item in raw_results:
                    if hasattr(item, "subj_idx") and hasattr(item, "obj_idx"):
                        s_idx = int(item.subj_idx)
                        o_idx = int(item.obj_idx)
                        pred = str(item.predicate)
                        score = float(getattr(item, "score", 0.5))
                    elif isinstance(item, (list, tuple)) and len(item) >= 4:
                        s_idx, pred, o_idx, score = item[0], item[1], item[2], item[3]
                    else:
                        continue

                    if score < self.confidence_threshold:
                        continue

                    if 0 <= s_idx < len(detections) and 0 <= o_idx < len(detections):
                        s_id, s_box, s_cls, _ = detections[s_idx]
                        o_id, o_box, o_cls, _ = detections[o_idx]

                        is_haz, sev, desc = self.classify_relation_hazard(s_cls, pred, o_cls)
                        triplets.append(
                            SafetyRelationTriplet(
                                subject_id=s_id,
                                subject_label=s_cls,
                                subject_bbox=s_box,
                                predicate=pred,
                                object_id=o_id,
                                object_label=o_cls,
                                object_bbox=o_box,
                                confidence=round(score, 2),
                                is_hazard=is_haz,
                                hazard_severity=sev,
                                hazard_description=desc,
                            )
                        )

                if triplets:
                    return triplets
            except Exception as err:
                logger.warning(f"Lỗi khi chạy model.predict của RelateAnything ({err}). Sử dụng fallback.")

        # Fallback về bộ suy luận hình học và động học
        return self._fallback_infer_relations(frame, detections, velocities=velocities)

    def infer_from_entities(
        self,
        frame: np.ndarray,
        workers: List[Any],
        site_objects: List[Any],
        topk: int = 20,
    ) -> List[SafetyRelationTriplet]:
        """Suy luận quan hệ an toàn trực tiếp từ các thực thể WorkerEntity và SiteObjectEntity.

        Args:
            frame: Ảnh khung hình OpenCV BGR.
            workers: Danh sách đối tượng WorkerEntity.
            site_objects: Danh sách đối tượng SiteObjectEntity.
            topk: Số lượng quan hệ tối đa.

        Returns:
            List[SafetyRelationTriplet]: Danh sách các bộ ba quan hệ đã phân loại rủi ro.
        """
        detections: List[Tuple[int, Tuple[int, int, int, int], str, float]] = []
        velocities: Dict[int, Tuple[float, float]] = {}

        for w in workers:
            w_id = int(getattr(w, "track_id", 1))
            w_box = getattr(w, "bbox", (0, 0, 0, 0))
            w_conf = float(getattr(w, "confidence", 0.9))
            detections.append((w_id, w_box, "worker", w_conf))
            if hasattr(w, "velocity"):
                velocities[w_id] = w.velocity

        for obj in site_objects:
            o_id = int(getattr(obj, "object_id", 100)) + 100  # Offset để tránh trùng ID với worker
            o_box = getattr(obj, "bbox", (0, 0, 0, 0))
            o_lbl = str(getattr(obj, "label", "machinery"))
            o_conf = float(getattr(obj, "confidence", 0.9))
            detections.append((o_id, o_box, o_lbl, o_conf))
            if hasattr(obj, "velocity"):
                velocities[o_id] = obj.velocity

        return self.infer_safety_relations(frame, detections, topk=topk, velocities=velocities)

    def draw_relations_on_frame(
        self,
        frame: np.ndarray,
        triplets: List[SafetyRelationTriplet],
        draw_arrows: bool = True,
        max_draw: int = 2,
    ) -> np.ndarray:
        """Vẽ trực quan hóa các mối quan hệ an toàn lên khung hình video theo cách tinh gọn.

        Args:
            frame: Ảnh frame OpenCV BGR.
            triplets: Danh sách bộ ba quan hệ an toàn.
            draw_arrows: Cờ bật vẽ mũi tên liên kết giữa 2 đối tượng.
            max_draw: Giới hạn tối đa số quan hệ nguy hiểm nhất được vẽ.

        Returns:
            np.ndarray: Khung hình đã vẽ trực quan tinh gọn.
        """
        if frame is None or not triplets or not draw_arrows:
            return frame

        out_frame = frame.copy()

        # Bảng màu đại diện cho các mức độ nguy hiểm
        color_map = {
            RelationHazardSeverity.LOW: (0, 220, 0),       # Xanh lá
            RelationHazardSeverity.MEDIUM: (0, 215, 255), # Vàng cam
            RelationHazardSeverity.HIGH: (0, 100, 255),   # Cam đậm
            RelationHazardSeverity.CRITICAL: (0, 0, 255), # Đỏ tươi
        }

        # Lọc CHỈ lấy các quan hệ thực sự là mối đe dọa nghiêm trọng
        hazards = [
            t for t in triplets
            if t.is_hazard and t.hazard_severity in {RelationHazardSeverity.CRITICAL, RelationHazardSeverity.HIGH}
        ]
        if not hazards:
            return frame

        drawn_count = 0
        for trip in hazards:
            if drawn_count >= max_draw:
                break

            sx1, sy1, sx2, sy2 = trip.subject_bbox
            ox1, oy1, ox2, oy2 = trip.object_bbox

            # Tâm của Subject và Object
            sc = (int((sx1 + sx2) / 2), int((sy1 + sy2) / 2))
            oc = (int((ox1 + ox2) / 2), int((oy1 + oy2) / 2))

            color = color_map.get(trip.hazard_severity, (0, 0, 255))

            # Vẽ đường nét mảnh 1px
            cv2.line(out_frame, sc, oc, color, 1, cv2.LINE_AA)

            # Điểm đặt nhãn quan hệ (nằm giữa đoạn thẳng)
            mid_pt = (int((sc[0] + oc[0]) / 2), int((sc[1] + oc[1]) / 2))

            # Nội dung nhãn ngắn gọn
            pred_short = (
                trip.predicate
                .replace("imminent collision with", "VA CHAM")
                .replace("standing in blind spot of", "DIEM MU")
                .replace("approaching danger zone of", "VUNG NGUY HIEM")
            )
            label_txt = strip_accents(f"! {pred_short.upper()}")

            (txt_w, txt_h), _ = cv2.getTextSize(label_txt, cv2.FONT_HERSHEY_SIMPLEX, 0.35, 1)
            rx1 = mid_pt[0] - txt_w // 2 - 2
            ry1 = mid_pt[1] - txt_h - 2
            rx2 = rx1 + txt_w + 4
            ry2 = ry1 + txt_h + 4

            cv2.rectangle(out_frame, (rx1, ry1), (rx2, ry2), (20, 20, 20), -1)
            cv2.putText(out_frame, label_txt, (rx1 + 2, ry2 - 2), cv2.FONT_HERSHEY_SIMPLEX, 0.35, color, 1, cv2.LINE_AA)
            drawn_count += 1

        return out_frame
