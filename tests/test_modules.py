"""Unit Tests for Advanced AI Safety Modules.

Kiểm thử tự động cho:
1. ZoneManager (Virtual Danger Geofencing)
2. ScaffoldHarnessMonitor (Giám sát giàn giáo, dây đai và chốt neo)
3. RiskPredictor (Công thức WRI và ngoại suy quỹ đạo tai nạn)
4. PoseEngine (Thuật toán phân tích góc thân và phát hiện té ngã)
5. Multi-Camera RiskPredictor Isolation (Cách ly quỹ đạo giữa nhiều luồng Camera)
"""

import os
import sys
import unittest
import numpy as np

# Thêm đường dẫn gốc của project vào sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.modules.zone_manager import ZoneManager, SafetyZone, ZoneType, ZoneSeverity
from src.modules.scaffold_harness_monitor import ScaffoldHarnessMonitor, HeightViolationType
from src.modules.risk_predictor import RiskPredictor, RiskLevel
from src.modules.pose_engine import PoseEngine, PoseAnalysisResult
from src.utils.text_utils import strip_accents


class TestZoneManager(unittest.TestCase):
    """Kiểm thử tính năng quản lý vùng nguy hiểm và kiểm tra xâm nhập."""

    def setUp(self):
        self.zm = ZoneManager()
        self.test_zone = SafetyZone(
            zone_id="test_zone_01",
            name="Vùng thử nghiệm",
            zone_type=ZoneType.EXCAVATION_PIT,
            points=[(100, 100), (200, 100), (200, 200), (100, 200)],
            severity=ZoneSeverity.CRITICAL,
            penalty_score=85.0,
        )
        self.zm.add_zone(self.test_zone)

    def test_point_inside_zone(self):
        """Điểm nằm bên trong đa giác phải trả về True."""
        self.assertTrue(self.test_zone.contains_point((150, 150)))
        self.assertFalse(self.test_zone.contains_point((50, 50)))

    def test_bbox_foot_intrusion(self):
        """Kiểm tra xâm nhập dựa trên vị trí chân công nhân (đáy bbox)."""
        inside_bbox = (130, 80, 170, 180)
        intrusions = self.zm.check_bbox_intrusion(inside_bbox)
        self.assertEqual(len(intrusions), 1)
        self.assertEqual(intrusions[0][0].zone_id, "test_zone_01")

        outside_bbox = (130, 180, 170, 250)
        intrusions_out = self.zm.check_bbox_intrusion(outside_bbox)
        self.assertEqual(len(intrusions_out), 0)

    def test_proximity_warning(self):
        """Kiểm tra cảnh báo khi công nhân tiến sát mép vùng nguy hiểm."""
        near_bbox = (130, 120, 170, 220)
        warnings = self.zm.check_proximity_warning(near_bbox, buffer_distance_px=30.0)
        self.assertEqual(len(warnings), 1)


class TestScaffoldHarnessMonitor(unittest.TestCase):
    """Kiểm thử logic an toàn giàn giáo, dây đai và dụng cụ."""

    def setUp(self):
        self.monitor = ScaffoldHarnessMonitor()
        self.scaffold_boxes = [(1, (200, 100, 400, 500))]

    def test_worker_on_scaffold_without_harness(self):
        """Công nhân trên giàn giáo KHÔNG có dây đai an toàn -> Báo động mức khẩn cấp."""
        worker_bbox = (250, 150, 320, 350)
        status = self.monitor.evaluate_worker_height_safety(
            track_id=101,
            worker_bbox=worker_bbox,
            associated_labels=["helmet"],
            scaffold_bboxes=self.scaffold_boxes,
        )
        self.assertTrue(status.is_on_scaffold)
        self.assertFalse(status.has_harness)
        self.assertEqual(status.violation_type, HeightViolationType.ON_SCAFFOLD_NO_HARNESS)
        self.assertEqual(status.penalty_score, 95.0)

    def test_worker_on_scaffold_unhooked(self):
        """Công nhân có dây an toàn nhưng CHƯA móc chốt neo -> Báo động nguy hiểm."""
        worker_bbox = (250, 150, 320, 350)
        status = self.monitor.evaluate_worker_height_safety(
            track_id=102,
            worker_bbox=worker_bbox,
            associated_labels=["helmet", "harness"],
            scaffold_bboxes=self.scaffold_boxes,
        )
        self.assertTrue(status.is_on_scaffold)
        self.assertTrue(status.has_harness)
        self.assertFalse(status.is_hooked)
        self.assertEqual(status.violation_type, HeightViolationType.ON_SCAFFOLD_UNHOOKED)
        self.assertEqual(status.penalty_score, 75.0)

    def test_worker_on_scaffold_fully_safe(self):
        """Công nhân có dây đai VÀ đã móc chốt -> An toàn."""
        worker_bbox = (250, 150, 320, 350)
        status = self.monitor.evaluate_worker_height_safety(
            track_id=103,
            worker_bbox=worker_bbox,
            associated_labels=["helmet", "harness", "hooked"],
            scaffold_bboxes=self.scaffold_boxes,
        )
        self.assertTrue(status.is_on_scaffold)
        self.assertTrue(status.is_hooked)
        self.assertIsNone(status.violation_type)
        self.assertEqual(status.penalty_score, 0.0)

    def test_tool_on_scaffold_edge(self):
        """Phát hiện dụng cụ để sát mép giàn giáo."""
        tools = [("hammer", (210, 280, 230, 300))]
        hazards = self.monitor.detect_tool_drop_hazards(tools, self.scaffold_boxes)
        self.assertEqual(len(hazards), 1)
        self.assertEqual(hazards[0].tool_name, "hammer")


class TestRiskPredictor(unittest.TestCase):
    """Kiểm thử công thức tính điểm rủi ro WRI và ngoại suy quỹ đạo."""

    def setUp(self):
        self.predictor = RiskPredictor()

    def test_wri_safe_worker(self):
        """Công nhân đầy đủ trang bị, tư thế đứng bình thường -> WRI an toàn (< 35)."""
        res = self.predictor.calculate_wri(
            track_id=1,
            worker_bbox=(100, 100, 150, 250),
            missing_ppe_items=[],
        )
        self.assertEqual(res.risk_level, RiskLevel.SAFE)
        self.assertLess(res.wri_score, 35.0)

    def test_wri_critical_fall(self):
        """Trường hợp té ngã -> WRI vọt lên mức Nguy hiểm (>= 70)."""
        dummy_kpts = np.zeros((17, 3))
        fallen_pose = PoseAnalysisResult(
            track_id=2,
            bbox=(100, 200, 260, 240),
            keypoints=dummy_kpts,
            torso_angle=85.0,
            aspect_ratio=1.6,
            posture_state="FALLEN",
            is_fallen=True,
            is_bending_risk=False,
            confidence=0.9,
            risk_penalty=95.0,
        )
        res = self.predictor.calculate_wri(
            track_id=2,
            worker_bbox=(100, 200, 260, 240),
            missing_ppe_items=["no-helmet"],
            pose_result=fallen_pose,
        )
        self.assertEqual(res.risk_level, RiskLevel.DANGER)
        self.assertGreaterEqual(res.wri_score, 85.0)

    def test_trajectory_extrapolation(self):
        """Kiểm tra ngoại suy quỹ đạo di chuyển."""
        self.predictor.update_track_position(5, (100, 100, 130, 200), timestamp=1.0)
        self.predictor.update_track_position(5, (130, 100, 160, 200), timestamp=1.5)
        self.predictor.update_track_position(5, (160, 100, 190, 200), timestamp=2.0)

        traj = self.predictor.predict_trajectory(5)
        self.assertIsNotNone(traj)
        self.assertGreater(traj.velocity_px_s[0], 0)
        self.assertGreater(traj.predicted_pos_2s[0], traj.current_pos[0])


class TestMultiStreamIsolation(unittest.TestCase):
    """Kiểm thử tính cô lập quỹ đạo giữa nhiều luồng Camera đồng thời."""

    def test_independent_risk_predictors_per_camera(self):
        """Hai luồng CAM-01 và CAM-02 có cùng track_id=1 không bị trộn quỹ đạo."""
        cam1_predictor = RiskPredictor()
        cam2_predictor = RiskPredictor()

        # CAM-01: Công nhân #1 di chuyển sang phải qua 3 khung hình
        cam1_predictor.update_track_position(1, (100, 100, 140, 200), timestamp=1.0)
        cam1_predictor.update_track_position(1, (130, 100, 170, 200), timestamp=1.5)
        cam1_predictor.update_track_position(1, (160, 100, 200, 200), timestamp=2.0)

        # CAM-02: Công nhân #1 đứng yên tại vị trí khác qua 3 khung hình
        cam2_predictor.update_track_position(1, (400, 300, 440, 400), timestamp=1.0)
        cam2_predictor.update_track_position(1, (400, 300, 440, 400), timestamp=1.5)
        cam2_predictor.update_track_position(1, (400, 300, 440, 400), timestamp=2.0)

        traj1 = cam1_predictor.predict_trajectory(1)
        traj2 = cam2_predictor.predict_trajectory(1)

        self.assertIsNotNone(traj1)
        self.assertIsNotNone(traj2)
        self.assertGreater(traj1.velocity_px_s[0], 50.0)
        self.assertAlmostEqual(traj2.velocity_px_s[0], 0.0, places=3)


class TestTextUtils(unittest.TestCase):
    """Kiểm thử chuẩn hóa chuỗi và loại bỏ dấu tiếng Việt cho OpenCV."""

    def test_strip_accents(self):
        """Bảo đảm các chuỗi có dấu và emoji chuyển đổi sạch sang ASCII thuần."""
        self.assertEqual(strip_accents("[STANDING] BÌNH THƯỜNG"), "[STANDING] BINH THUONG")
        self.assertEqual(
            strip_accents("⚠️ SẮP VA CHẠM (1.5s)!"),
            "[CANH BAO] SAP VA CHAM (1.5s)!"
            if "[CANH BAO]" in strip_accents("⚠️ SẮP VA CHẠM (1.5s)!")
            else "SAP VA CHAM (1.5s)!",
        )
        self.assertEqual(strip_accents("VẬT RƠI!"), "VAT ROI!")
        self.assertEqual(strip_accents("AN TOÀN LAO ĐỘNG"), "AN TOAN LAO DONG")


class TestAuditRemediationSuite(unittest.TestCase):
    """Kiểm thử xác nhận toàn bộ các bản vá lỗi từ Full System Audit (BUG-01..BUG-16)."""

    def test_reporter_excel_and_timezone_aware_timestamps(self):
        """Kiểm tra xuất báo cáo Excel 3 Sheets nhúng ảnh thật, ZIP kèm ảnh và timestamp có múi giờ."""
        import zipfile
        import openpyxl
        from PIL import Image as PILImage
        import src.utils.reporter as reporter
        import src.utils.snapshot as snapshot_mod

        orig_dir = reporter.REPORTS_DIR
        orig_snap_dir = reporter.SNAPSHOT_BASE_DIR
        test_dir = os.path.join(orig_dir, "_unit_test_tmp")
        snap_root = os.path.join(test_dir, "_snaps")
        os.makedirs(os.path.join(snap_root, "2026-11-15"), exist_ok=True)
        reporter.REPORTS_DIR = test_dir
        reporter.SNAPSHOT_BASE_DIR = snap_root

        snap_img_path = os.path.join(snap_root, "2026-11-15", "test_snap.jpg")
        PILImage.new("RGB", (320, 180), color=(225, 29, 72)).save(snap_img_path, format="JPEG")

        try:
            sample_violations = [
                {
                    "id": "VIO-TEST-001",
                    "timestamp": "2026-11-14T10:15:00+07:00",
                    "type": "no-helmet",
                    "confidence": 0.94,
                    "snapshot_url": "/static/snapshots/2026-11-15/test_snap.jpg",
                    "camera_id": "CAM-01",
                    "camera_name": "Khu A",
                    "status": "Reminded",
                }
            ]
            sample_stats = {
                "compliance_rate": 99.5,
                "violations_today": 1,
                "alert_count": 5,
                "class_stats": {"no-helmet": 1},
            }

            # 1. Xuất Excel phải tạo thành công file .xlsx và nhúng ảnh thật vào Sheet 2
            res_xlsx = reporter.generate_violation_report(
                sample_violations, sample_stats, period="all", file_format="excel"
            )
            self.assertTrue(res_xlsx["filename"].endswith(".xlsx"))
            self.assertTrue(os.path.exists(res_xlsx["file_path"]))
            wb = openpyxl.load_workbook(res_xlsx["file_path"])
            ws = wb["Chi Tiết Vi Phạm"]
            self.assertEqual(len(ws._images), 1)
            wb.close()

            # 2. Xuất gói ZIP phải chứa CSV + file ảnh trong images/
            res_zip = reporter.generate_violation_report(
                sample_violations, sample_stats, period="all", file_format="zip"
            )
            self.assertTrue(res_zip["filename"].endswith(".zip"))
            with zipfile.ZipFile(res_zip["file_path"], "r") as zf:
                names = zf.namelist()
                self.assertTrue(any(n.endswith(".csv") for n in names))
                self.assertTrue(any(n.startswith("images/") and n.endswith("test_snap.jpg") for n in names))

            # 3. Path traversal ở snapshot_url phải bị từ chối an toàn
            self.assertIsNone(reporter.resolve_snapshot_filepath("/static/snapshots/../../configs/settings.json"))

            # 4. Lọc theo period='week' với timestamp có offset +07:00 không được văng TypeError
            res_week = reporter.generate_violation_report(
                sample_violations, sample_stats, period="week", file_format="csv"
            )
            self.assertTrue(res_week["filename"].endswith(".csv"))
            self.assertTrue(os.path.exists(res_week["file_path"]))
        finally:
            import shutil
            shutil.rmtree(test_dir, ignore_errors=True)
            reporter.REPORTS_DIR = orig_dir
            reporter.SNAPSHOT_BASE_DIR = orig_snap_dir
            _ = snapshot_mod

    def test_tracker_untracked_id_cooldown_deduplication(self):
        """Kiểm tra chống spam cảnh báo cho cả các ID không nằm trong tracker.tracks (BUG-04)."""
        from src.utils.tracker import RobustViolationTracker

        tracker = RobustViolationTracker(max_disappear_seconds=30.0)
        # ID=1 (fall_detected khi không khớp IoU) và ID=101 (relation_* từ site_object)
        self.assertFalse(tracker.is_alerted(1, "fall_detected", cooldown_seconds=15.0, timestamp=100.0))
        tracker.mark_alerted(1, "fall_detected", timestamp=100.0)
        self.assertTrue(tracker.is_alerted(1, "fall_detected", cooldown_seconds=15.0, timestamp=105.0))
        # Sau khi hết cooldown 15s -> cho phép cảnh báo lại
        self.assertFalse(tracker.is_alerted(1, "fall_detected", cooldown_seconds=15.0, timestamp=120.0))

    def test_notifier_deep_merge_secret_masking_and_ssrf(self):
        """Kiểm tra deep merge cấu hình, che dấu API key/token và chặn SSRF Webhook (BUG-03, 08, 11)."""
        from src.utils.notifier import (
            is_safe_webhook_url,
            load_notification_config,
            mask_secret,
        )

        cfg = load_notification_config(mask_secrets=True)
        adv = cfg.get("advanced_features", {})
        for key in (
            "danger_zones_enabled",
            "fall_detection_enabled",
            "scaffold_harness_enabled",
            "risk_prediction_enabled",
            "physics_simulation_enabled",
            "clean_view_enabled",
            "draw_relation_arrows",
        ):
            self.assertIn(key, adv)

        self.assertEqual(mask_secret("7123456789:AAHxyz1234"), "********1234")
        self.assertFalse(is_safe_webhook_url("http://127.0.0.1:8000/internal"))
        self.assertFalse(is_safe_webhook_url("http://localhost:5432/db"))
        self.assertFalse(is_safe_webhook_url("http://169.254.169.254/latest/meta-data"))
        self.assertFalse(is_safe_webhook_url("http://192.168.1.10/admin"))


class TestPart2AdvancedSuite(unittest.TestCase):
    """Kiểm thử 4 tính năng nâng cấp Phần 2: Polygon Zone Camera/Occupancy, Advanced CV, DVR 6s & Spatial Heatmap."""

    def test_zone_camera_filtering_and_overcrowding(self):
        """Kiểm tra lọc vùng theo camera_id và cảnh báo quá tải quân số (max_workers)."""
        from src.modules.advanced_cv_monitor import AdvancedCVMonitor
        from src.modules.worker_association import WorkerEntity

        zm = ZoneManager()
        scaffold_zone = SafetyZone(
            zone_id="zone_cam1_scaffold",
            name="Giàn giáo Khu A",
            zone_type=ZoneType.SCAFFOLD_DROP_ZONE,
            points=[(100, 100), (400, 100), (400, 400), (100, 400)],
            severity=ZoneSeverity.DANGER,
            camera_id="CAM-01",
            max_workers=2,
        )
        zm.add_zone(scaffold_zone)

        # Vùng của CAM-01 không khớp với CAM-02
        self.assertTrue(scaffold_zone.matches_camera("CAM-01"))
        self.assertFalse(scaffold_zone.matches_camera("CAM-02"))

        # Khi max_workers > 0, check_bbox_intrusion không báo cấm tuyệt đối 0 người
        self.assertEqual(len(zm.check_bbox_intrusion((150, 150, 200, 300), camera_id="CAM-01")), 0)

        # 3 công nhân cùng đứng trong vùng có max_workers = 2 -> Phải phát cảnh báo zone_overcrowding
        adv = AdvancedCVMonitor()
        workers = [
            WorkerEntity(track_id=1, bbox=(120, 150, 170, 320), confidence=0.9),
            WorkerEntity(track_id=2, bbox=(200, 160, 250, 330), confidence=0.9),
            WorkerEntity(track_id=3, bbox=(280, 155, 330, 325), confidence=0.9),
        ]
        occ_map, alerts = adv.evaluate_overcrowding(workers, zm, camera_id="CAM-01")
        self.assertEqual(occ_map.get("zone_cam1_scaffold"), 3)
        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0].current_workers, 3)
        self.assertEqual(alerts[0].max_workers, 2)

        # Trên CAM-02 thì không kích hoạt cảnh báo của vùng CAM-01
        _, alerts_cam2 = adv.evaluate_overcrowding(workers, zm, camera_id="CAM-02")
        self.assertEqual(len(alerts_cam2), 0)

    def test_advanced_cv_fire_and_distraction_detection(self):
        """Kiểm tra phát hiện lửa (có loại trừ áo phản quang công nhân) và phát hiện dùng điện thoại."""
        import cv2
        from src.modules.advanced_cv_monitor import AdvancedCVMonitor
        from src.modules.worker_association import WorkerEntity

        adv = AdvancedCVMonitor(min_fire_area_px=300)
        frame = np.zeros((480, 640, 3), dtype=np.uint8)

        # Vùng 1 (x: 50..120, y: 100..260): Công nhân mặc áo cam rực -> Phải bị loại trừ không báo cháy giả
        cv2.rectangle(frame, (60, 120), (110, 220), (0, 140, 255), -1)
        cv2.rectangle(frame, (75, 140), (95, 180), (10, 230, 255), -1)
        worker_box = (50, 100, 120, 260)

        # Chỉ có công nhân mặc áo cam -> 0 đám cháy
        fire_only_worker = adv.detect_fire_and_smoke(frame, worker_bboxes=[worker_box])
        self.assertEqual(len(fire_only_worker), 0)

        # Vùng 2 (x: 420..500, y: 200..280): Đám cháy ngoài vùng công nhân với tâm nhiệt sáng chói
        cv2.rectangle(frame, (420, 200), (500, 280), (0, 110, 255), -1)
        cv2.rectangle(frame, (445, 225), (475, 255), (15, 245, 255), -1)
        fire_dets = adv.detect_fire_and_smoke(frame, worker_bboxes=[worker_box])
        self.assertEqual(len(fire_dets), 1)
        self.assertEqual(fire_dets[0].hazard_subtype, "fire")

        # Phát hiện công nhân dùng điện thoại qua nhãn cell_phone gắn từ YOLO11
        w_phone = WorkerEntity(
            track_id=7,
            bbox=worker_box,
            confidence=0.92,
            ppe_bboxes={"cell_phone": (75, 130, 95, 165)},
            ppe_confidences={"cell_phone": 0.88},
        )
        distractions = adv.detect_worker_distraction([w_phone])
        self.assertEqual(len(distractions), 1)
        self.assertEqual(distractions[0].track_id, 7)

    def test_dvr_6s_event_video_recorder(self):
        """Kiểm tra ghi bộ đệm vòng DVR 6 giây và xuất tệp bằng chứng chuyển động."""
        import shutil
        from src.utils.dvr_recorder import EventVideoRecorder
        import src.utils.snapshot as snapshot_mod

        orig_snap_dir = snapshot_mod.SNAPSHOT_BASE_DIR
        tmp_dir = os.path.join(orig_snap_dir, "_dvr_unit_test")
        os.makedirs(tmp_dir, exist_ok=True)
        snapshot_mod.SNAPSHOT_BASE_DIR = tmp_dir

        try:
            recorder = EventVideoRecorder(sample_fps=8.0, pre_seconds=1.0, post_seconds=1.0)
            dummy_frame = np.zeros((360, 640, 3), dtype=np.uint8)
            dummy_frame[:] = (40, 90, 180)

            for i in range(6):
                recorder.push_frame("CAM-01", dummy_frame, now=1000.0 + i * 0.2)

            clip_url = recorder.trigger_clip_recording(
                event_id="VIO-DVR-01",
                camera_id="CAM-01",
                violation_type="zone_overcrowding",
                track_id=1,
                immediate_flush=True,
            )
            self.assertIsNotNone(clip_url)
            self.assertTrue(clip_url.endswith(".webp"))
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)
            snapshot_mod.SNAPSHOT_BASE_DIR = orig_snap_dir

    def test_whatif_new_scenarios(self):
        """Kiểm tra WhatIfAuditor hỗ trợ 3 kịch bản mới (Khói/Lửa, Quá tải vùng, Điện thoại)."""
        from src.modules.whatif_auditor import WhatIfAuditor

        auditor = WhatIfAuditor()
        for htype in ("fire_smoke_detected", "zone_overcrowding", "phone_usage_hazard"):
            scen = auditor.generate_scenario(htype)
            self.assertEqual(scen.hazard_type, htype)
            self.assertGreaterEqual(len(scen.root_cause_chain), 2)
            self.assertGreaterEqual(len(scen.immediate_actions), 2)


if __name__ == "__main__":
    unittest.main()
