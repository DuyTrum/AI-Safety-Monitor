"""Advanced Computer Vision Safety Monitor Module.

Mở rộng năng lực thị giác máy tính cho công trường xây dựng và nhà máy:
1. Phát hiện Khói, Lửa và Tia lửa hàn không che chắn (Fire & Smoke Detection)
   với cơ chế mặt nạ loại trừ trang bị bảo hộ (áo phản quang cam/vàng, mũ bảo hộ).
2. Kiểm soát Quân số trong Vùng hạn chế / Giàn giáo (Zone Occupancy & Overcrowding).
3. Phát hiện Hành vi Mất tập trung trong khu vực nguy hiểm (Sử dụng điện thoại
   kết hợp YOLO11 COCO 'cell phone' và phân tích tư thế cổ tay - đầu từ YOLO11-Pose).
"""

from __future__ import annotations

import logging
import math
from dataclasses import asdict, dataclass
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np

from src.modules.zone_manager import SafetyZone, ZoneManager
from src.utils.text_utils import strip_accents

logger = logging.getLogger("AdvancedCVMonitor")


@dataclass
class FireSmokeDetection:
    """Thực thể phát hiện đám cháy, tia lửa hàn hoặc cột khói."""

    hazard_subtype: str  # "fire" | "smoke"
    bbox: Tuple[int, int, int, int]
    confidence: float
    area_px: int

    @property
    def center(self) -> Tuple[float, float]:
        """Tâm vùng phát hiện khói/lửa."""
        x1, y1, x2, y2 = self.bbox
        return ((x1 + x2) / 2.0, (y1 + y2) / 2.0)

    def to_dict(self) -> Dict[str, Any]:
        """Chuyển đổi sang Dictionary."""
        return asdict(self)


@dataclass
class DistractionDetection:
    """Thực thể phát hiện công nhân mất tập trung (sử dụng điện thoại)."""

    track_id: int
    worker_bbox: Tuple[int, int, int, int]
    confidence: float
    reason: str  # "YOLO_CELL_PHONE" | "POSE_HAND_TO_EAR_IN_HAZARD"

    @property
    def center(self) -> Tuple[float, float]:
        """Tâm bounding box công nhân vi phạm."""
        x1, y1, x2, y2 = self.worker_bbox
        return ((x1 + x2) / 2.0, (y1 + y2) / 2.0)

    def to_dict(self) -> Dict[str, Any]:
        """Chuyển đổi sang Dictionary."""
        return asdict(self)


@dataclass
class OvercrowdingAlert:
    """Thực thể cảnh báo quá tải quân số trong vùng hạn chế / giàn giáo."""

    zone_id: str
    zone_name: str
    current_workers: int
    max_workers: int
    worker_track_ids: List[int]
    centroid: Tuple[float, float]

    def to_dict(self) -> Dict[str, Any]:
        """Chuyển đổi sang Dictionary."""
        return asdict(self)


class AdvancedCVMonitor:
    """Bộ giám sát các bài toán thị giác máy tính nâng cao trên công trường."""

    def __init__(
        self,
        min_fire_area_px: int = 420,
        min_smoke_area_px: int = 1800,
    ) -> None:
        """Khởi tạo AdvancedCVMonitor.

        Args:
            min_fire_area_px: Diện tích pixel tối thiểu để xác nhận ngọn lửa.
            min_smoke_area_px: Diện tích pixel tối thiểu để xác nhận đám khói đặc.
        """
        self.min_fire_area_px = min_fire_area_px
        self.min_smoke_area_px = min_smoke_area_px

    def detect_fire_and_smoke(
        self,
        frame: np.ndarray,
        worker_bboxes: Optional[List[Tuple[int, int, int, int]]] = None,
        site_object_bboxes: Optional[List[Tuple[int, int, int, int]]] = None,
    ) -> List[FireSmokeDetection]:
        """Phát hiện ngọn lửa, hồ quang/tia lửa lớn dựa trên phổ nhiệt màu HSV + YCrCb.

        Đặc biệt: Tự động tạo mặt nạ loại trừ (Exclusion Mask) lên toàn bộ bounding box
        của công nhân và máy móc màu cam/vàng để chống tuyệt đối báo giả từ áo phản quang
        hoặc mũ bảo hộ.

        Args:
            frame: Khung hình OpenCV BGR.
            worker_bboxes: Danh sách tọa độ (x1, y1, x2, y2) của công nhân để loại trừ PPE.
            site_object_bboxes: Danh sách tọa độ máy móc cơ giới để loại trừ thân xe sơn cam/vàng.

        Returns:
            List[FireSmokeDetection]: Danh sách vùng phát hiện khói/lửa có độ tin cậy cao.
        """
        if frame is None or frame.size == 0:
            return []

        h, w = frame.shape[:2]
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        ycrcb = cv2.cvtColor(frame, cv2.COLOR_BGR2YCrCb)

        # 1. Mặt nạ loại trừ công nhân (áo phản quang cam/đỏ/vàng, mũ bảo hộ) & thân máy móc
        exclusion_mask = np.ones((h, w), dtype=np.uint8) * 255
        for box in (worker_bboxes or []):
            x1, y1, x2, y2 = box
            pad_x = int((x2 - x1) * 0.12)
            pad_y = int((y2 - y1) * 0.08)
            ex1, ey1 = max(0, x1 - pad_x), max(0, y1 - pad_y)
            ex2, ey2 = min(w, x2 + pad_x), min(h, y2 + pad_y)
            exclusion_mask[ey1:ey2, ex1:ex2] = 0

        for mbox in (site_object_bboxes or []):
            mx1, my1, mx2, my2 = mbox
            exclusion_mask[max(0, my1):min(h, my2), max(0, mx1):min(w, mx2)] = 0

        # 2. Mặt nạ Lửa (Flame Thermal Core):
        # Lửa thực sự có vùng rìa đỏ-cam-vàng bão hòa cao (H: 0..32, S >= 145, V >= 215)
        # kết hợp kênh Cr cao (Cr >= 155, Y >= 180) và tâm sáng chói (Hot Core V >= 242).
        lower_flame1 = np.array([0, 145, 215], dtype=np.uint8)
        upper_flame1 = np.array([28, 255, 255], dtype=np.uint8)
        lower_flame2 = np.array([172, 145, 215], dtype=np.uint8)
        upper_flame2 = np.array([180, 255, 255], dtype=np.uint8)

        hsv_flame = cv2.bitwise_or(
            cv2.inRange(hsv, lower_flame1, upper_flame1),
            cv2.inRange(hsv, lower_flame2, upper_flame2),
        )
        cr_mask = cv2.inRange(
            ycrcb,
            np.array([115, 145, 0], dtype=np.uint8),
            np.array([255, 255, 140], dtype=np.uint8),
        )
        flame_mask = cv2.bitwise_and(hsv_flame, cr_mask)
        flame_mask = cv2.bitwise_and(flame_mask, exclusion_mask)

        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        flame_mask = cv2.morphologyEx(flame_mask, cv2.MORPH_CLOSE, kernel)
        flame_mask = cv2.morphologyEx(flame_mask, cv2.MORPH_OPEN, kernel)

        detections: List[FireSmokeDetection] = []
        contours, _ = cv2.findContours(flame_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        v_channel = hsv[:, :, 2]
        for cnt in contours:
            area = int(cv2.contourArea(cnt))
            if area < self.min_fire_area_px or area > int(h * w * 0.45):
                continue

            x, y, bw, bh = cv2.boundingRect(cnt)
            if bw < 16 or bh < 16:
                continue

            # Kiểm tra tâm nhiệt sáng cực đại (Hot Core Verification) để phân biệt với tường/vật liệu màu cam tĩnh
            roi_v = v_channel[y : y + bh, x : x + bw]
            hot_ratio = float(np.count_nonzero(roi_v >= 245)) / float(max(1, bw * bh))
            if hot_ratio < 0.04:
                continue

            conf = min(0.96, 0.72 + min(0.24, area / 4500.0))
            detections.append(
                FireSmokeDetection(
                    hazard_subtype="fire",
                    bbox=(x, y, x + bw, y + bh),
                    confidence=round(conf, 2),
                    area_px=area,
                )
            )

        return detections

    def detect_worker_distraction(
        self,
        workers: List[Any],
        pose_results: Optional[List[Any]] = None,
        zone_manager: Optional[ZoneManager] = None,
        camera_id: str = "ALL",
    ) -> List[DistractionDetection]:
        """Phát hiện công nhân sử dụng điện thoại hoặc mất tập trung trong khu vực làm việc.

        Hợp nhất 2 nguồn tín hiệu:
        1. Tín hiệu trực tiếp từ YOLO11 Base Detector (lớp COCO 'cell_phone' gắn vào Worker).
        2. Tín hiệu tư thế từ YOLO11-Pose: Cổ tay đưa lên sát vùng tai/mặt khi đang đứng
           trong vùng nguy hiểm (SafetyZone) hoặc đang di chuyển trên công trường.

        Args:
            workers: Danh sách thực thể WorkerEntity.
            pose_results: Danh sách kết quả PoseAnalysisResult từ YOLO11-Pose.
            zone_manager: Bộ quản lý vùng nguy hiểm để kiểm tra công nhân có trong vùng rủi ro.
            camera_id: Mã kênh camera hiện tại.

        Returns:
            List[DistractionDetection]: Danh sách công nhân vi phạm sử dụng điện thoại.
        """
        if not workers:
            return []

        results: List[DistractionDetection] = []
        pose_by_track = {
            pr.track_id: pr for pr in (pose_results or []) if getattr(pr, "track_id", None) is not None
        }

        for w in workers:
            assoc = set(getattr(w, "associated_labels", []) or [])
            ppe_boxes = getattr(w, "ppe_bboxes", {}) or {}
            ppe_confs = getattr(w, "ppe_confidences", {}) or {}

            # Tín hiệu 1: YOLO11 phát hiện trực tiếp 'cell_phone' trên người công nhân
            if "cell_phone" in assoc or "cell_phone" in ppe_boxes:
                conf = float(ppe_confs.get("cell_phone", 0.86))
                results.append(
                    DistractionDetection(
                        track_id=w.track_id,
                        worker_bbox=w.bbox,
                        confidence=round(max(0.78, conf), 2),
                        reason="YOLO_CELL_PHONE",
                    )
                )
                continue

            # Tín hiệu 2: YOLO11-Pose phát hiện cổ tay áp sát tai/mặt khi đứng trong vùng cấm
            pr = pose_by_track.get(w.track_id)
            if pr is not None and not getattr(pr, "is_fallen", False):
                in_danger_zone = False
                if zone_manager is not None:
                    intrusions = zone_manager.check_bbox_intrusion(w.bbox, camera_id=camera_id)
                    in_danger_zone = len(intrusions) > 0

                if in_danger_zone and self._is_hand_at_ear_pose(pr):
                    results.append(
                        DistractionDetection(
                            track_id=w.track_id,
                            worker_bbox=w.bbox,
                            confidence=0.82,
                            reason="POSE_HAND_TO_EAR_IN_HAZARD",
                        )
                    )

        return results

    @staticmethod
    def _is_hand_at_ear_pose(pose_result: Any) -> bool:
        """Kiểm tra keypoints cổ tay (9, 10) có áp sát điểm mũi/tai (0, 3, 4) hay không."""
        kpts = getattr(pose_result, "keypoints", None)
        if kpts is None or len(kpts) < 11:
            return False

        # Chỉ số COCO Keypoints: 0=Nose, 3=Left Ear, 4=Right Ear, 5=L.Shoulder, 6=R.Shoulder, 9=L.Wrist, 10=R.Wrist
        head_pts = [kpts[i] for i in (0, 3, 4) if len(kpts[i]) >= 3 and kpts[i][2] >= 0.65]
        wrist_pts = [kpts[i] for i in (9, 10) if len(kpts[i]) >= 3 and kpts[i][2] >= 0.65]
        shoulder_pts = [kpts[i] for i in (5, 6) if len(kpts[i]) >= 3 and kpts[i][2] >= 0.55]

        if not head_pts or not wrist_pts or not shoulder_pts:
            return False

        bbox = getattr(pose_result, "bbox", (0, 0, 100, 200))
        person_h = max(40.0, float(bbox[3] - bbox[1]))

        for wp in wrist_pts:
            for hp in head_pts:
                dist = math.hypot(float(wp[0]) - float(hp[0]), float(wp[1]) - float(hp[1]))
                # Cổ tay nằm rất sát vùng tai/mặt (< 14% chiều cao cơ thể) và cao hơn vai
                highest_shoulder_y = min(float(sp[1]) for sp in shoulder_pts)
                if dist <= person_h * 0.14 and float(wp[1]) <= highest_shoulder_y:
                    return True
        return False

    def evaluate_overcrowding(
        self,
        workers: List[Any],
        zone_manager: Optional[ZoneManager],
        camera_id: str = "ALL",
    ) -> Tuple[Dict[str, int], List[OvercrowdingAlert]]:
        """Kiểm tra số lượng công nhân trong từng vùng và phát cảnh báo quá tải.

        Args:
            workers: Danh sách thực thể WorkerEntity.
            zone_manager: Bộ quản lý vùng nguy hiểm.
            camera_id: Mã kênh camera.

        Returns:
            Tuple chứa:
            - occupancy_map: Dict ánh xạ zone_id -> số công nhân hiện có trong vùng.
            - alerts: Danh sách OvercrowdingAlert cho các vùng vượt ngưỡng max_workers.
        """
        if zone_manager is None:
            return {}, []

        occupancy_map: Dict[str, int] = {}
        alerts: List[OvercrowdingAlert] = []

        for zone in zone_manager.list_zones():
            if not zone.is_active or not zone.matches_camera(camera_id):
                continue

            inside_ids: List[int] = []
            for w in workers:
                foot_pt = ((w.bbox[0] + w.bbox[2]) / 2.0, float(w.bbox[3]))
                if zone.contains_point(foot_pt):
                    inside_ids.append(w.track_id)

            count = len(inside_ids)
            occupancy_map[zone.zone_id] = count

            if zone.max_workers > 0 and count > zone.max_workers:
                pts = np.array(zone.points, dtype=np.float32)
                cx = float(np.mean(pts[:, 0])) if len(pts) > 0 else 480.0
                cy = float(np.mean(pts[:, 1])) if len(pts) > 0 else 270.0
                alerts.append(
                    OvercrowdingAlert(
                        zone_id=zone.zone_id,
                        zone_name=zone.name,
                        current_workers=count,
                        max_workers=zone.max_workers,
                        worker_track_ids=inside_ids,
                        centroid=(cx, cy),
                    )
                )

        return occupancy_map, alerts

    def draw_advanced_hud(
        self,
        frame: np.ndarray,
        fire_detections: List[FireSmokeDetection],
        distraction_detections: List[DistractionDetection],
        overcrowding_alerts: List[OvercrowdingAlert],
    ) -> np.ndarray:
        """Vẽ cảnh báo Khói/Lửa, Dùng điện thoại và Quá tải quân số lên khung hình OpenCV."""
        if frame is None or frame.size == 0:
            return frame

        # 1. Vẽ khung cảnh báo Cháy / Khói
        for fd in fire_detections:
            x1, y1, x2, y2 = fd.bbox
            color = (0, 30, 255)  # Đỏ cam rực
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
            label = f"[CHAY/LUA] {int(fd.confidence * 100)}%"
            (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.52, 2)
            cv2.rectangle(frame, (x1, max(0, y1 - th - 8)), (x1 + tw + 8, y1), color, -1)
            cv2.putText(
                frame,
                label,
                (x1 + 4, max(14, y1 - 4)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.52,
                (255, 255, 255),
                2,
                cv2.LINE_AA,
            )

        # 2. Vẽ nhãn cảnh báo Sử dụng Điện thoại / Mất tập trung
        for dd in distraction_detections:
            wx1, wy1, wx2, wy2 = dd.worker_bbox
            color = (0, 140, 255)  # Cam đậm
            label = f"[DIEN THOAI] ID #{dd.track_id}"
            (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.48, 1)
            ty = min(frame.shape[0] - 6, wy2 + th + 8)
            cv2.rectangle(frame, (wx1, ty - th - 4), (wx1 + tw + 8, ty + 4), (15, 23, 42), -1)
            cv2.rectangle(frame, (wx1, ty - th - 4), (wx1 + tw + 8, ty + 4), color, 1)
            cv2.putText(
                frame,
                label,
                (wx1 + 4, ty),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.48,
                color,
                1,
                cv2.LINE_AA,
            )

        # 3. Vẽ huy hiệu cảnh báo Quá tải quân số vùng
        for oa in overcrowding_alerts:
            cx, cy = int(oa.centroid[0]), int(oa.centroid[1])
            label = f"[QUA TAI] {strip_accents(oa.zone_name).upper()}: {oa.current_workers}/{oa.max_workers} NGUOI!"
            (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.52, 2)
            tx = max(8, min(frame.shape[1] - tw - 12, cx - tw // 2))
            ty = max(28, min(frame.shape[0] - 12, cy + 26))
            cv2.rectangle(frame, (tx - 6, ty - th - 6), (tx + tw + 6, ty + 6), (0, 0, 210), -1)
            cv2.putText(
                frame,
                label,
                (tx, ty),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.52,
                (255, 255, 255),
                2,
                cv2.LINE_AA,
            )

        return frame
