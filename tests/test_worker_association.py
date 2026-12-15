"""Unit Tests for Worker-Centric Entity Association & Site Object Perception.

Kiểm thử tự động cho:
1. WorkerEntity & SiteObjectEntity: Thuộc tính hình học, tuân thủ PPE và chuyển đổi dictionary.
2. WorkerAssociationEngine._associate_ppe_to_workers: Gắn kết PPE theo giải phẫu cơ thể người.
3. WorkerAssociationEngine._extract_site_objects: Trích xuất máy móc và cấu trúc từ vùng Geofencing.
4. Kinematic & Velocity Tracking: Đo lường vận tốc và chuyển động.
5. Tích hợp quan hệ với SafetyRelationEngine: Nhận diện điểm mù, va chạm sớm (TTC) và giàn giáo.
"""

import os
import sys
import unittest
import numpy as np

# Thêm đường dẫn gốc vào sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.modules.machinery_verifier import (
    SiteMachineryVerifier,
    compute_worker_cover_ratio,
    deduplicate_machinery_detections,
    get_machinery_hud_label,
    normalize_machinery_label,
)
from src.modules.worker_association import (
    WorkerEntity,
    SiteObjectEntity,
    WorkerAssociationEngine,
)
from src.modules.relation_engine import (
    SafetyRelationEngine,
    SafetyRelationTriplet,
    RelationHazardSeverity,
)
from src.modules.zone_manager import ZoneManager, SafetyZone, ZoneType, ZoneSeverity


class TestWorkerAssociation(unittest.TestCase):
    """Kiểm thử tính năng cho WorkerAssociationEngine."""

    def setUp(self):
        # Khởi tạo engine ở chế độ giả lập không tải nặng weights hay CLIP
        self.engine = WorkerAssociationEngine(
            ppe_model_path="non_existent_ppe.pt",
            base_model_path="non_existent_base.pt",
            machinery_model_path="non_existent_machinery.pt",
            enable_world_detector=False,
            enable_clip_verifier=False,
            device="cpu",
        )

    def test_worker_entity_properties(self):
        """Kiểm tra các thuộc tính hình học và trạng thái an toàn của WorkerEntity."""
        worker = WorkerEntity(
            track_id=1,
            bbox=(100, 100, 200, 300),
            confidence=0.92,
            ppe_status={"helmet": True, "vest": True, "boots": True, "gloves": False, "goggles": False},
            missing_ppe=[],
        )
        self.assertEqual(worker.center, (150.0, 200.0))
        self.assertEqual(worker.feet_pos, (150.0, 300.0))
        self.assertTrue(worker.is_compliant)

        # Vi phạm thiếu mũ
        worker.missing_ppe.append("no-helmet")
        self.assertFalse(worker.is_compliant)

        data = worker.to_dict()
        self.assertEqual(data["track_id"], 1)
        self.assertIn("center", data)
        self.assertFalse(data["is_compliant"])

    def test_site_object_entity_properties(self):
        """Kiểm tra phân loại và thuộc tính của SiteObjectEntity."""
        truck = SiteObjectEntity(
            object_id=1,
            label="truck",
            bbox=(300, 200, 600, 450),
            confidence=0.88,
        )
        self.assertTrue(truck.is_machinery)
        self.assertFalse(truck.is_structure)
        self.assertEqual(truck.center, (450.0, 325.0))

        scaffold = SiteObjectEntity(
            object_id=2,
            label="scaffold",
            bbox=(50, 50, 250, 500),
            confidence=0.95,
        )
        self.assertTrue(scaffold.is_structure)
        self.assertFalse(scaffold.is_machinery)

    def test_associate_ppe_to_workers_anatomical(self):
        """Kiểm tra gắn kết PPE vào vùng đầu, thân và chân của công nhân."""
        raw_workers = [
            ((100, 100, 200, 400), "worker", 0.90),  # Worker #1 (chiều cao h=300, y1=100..400)
        ]
        raw_ppe = [
            ((120, 105, 180, 160), "helmet", 0.95),      # Mũ ở vùng đầu (y=105..160)
            ((115, 180, 185, 280), "no-vest", 0.85),     # Vi phạm không áo ở vùng thân (y=180..280)
            ((120, 350, 180, 395), "boots", 0.90),       # Ủng ở vùng chân (y=350..395)
        ]
        active_rules = {"helmet": True, "vest": True, "boots": True, "gloves": False, "goggles": False}

        workers = self.engine._associate_ppe_to_workers(raw_workers, raw_ppe, active_rules)
        self.assertEqual(len(workers), 1)

        w = workers[0]
        self.assertEqual(w.track_id, 1)
        self.assertTrue(w.ppe_status["helmet"])
        self.assertFalse(w.ppe_status["vest"])
        self.assertTrue(w.ppe_status["boots"])
        self.assertIn("no-vest", w.missing_ppe)
        self.assertFalse(w.is_compliant)

    def test_inferred_worker_fallback(self):
        """Kiểm tra cơ chế suy luận công nhân giả định khi base detector không bắt được person."""
        raw_workers = []  # Không có người phát hiện được
        raw_ppe = [
            ((100, 100, 150, 150), "no-helmet", 0.88),
            ((95, 160, 155, 240), "vest", 0.92),
        ]
        active_rules = {"helmet": True, "vest": True}

        workers = self.engine._associate_ppe_to_workers(raw_workers, raw_ppe, active_rules)
        self.assertEqual(len(workers), 1)
        self.assertIn("no-helmet", workers[0].missing_ppe)
        self.assertTrue(workers[0].ppe_status["vest"])

    def test_extract_site_objects_from_zones(self):
        """Kiểm tra trích xuất máy móc và giàn giáo từ ZoneManager."""
        raw_site_objects = [
            ((400, 200, 700, 450), "truck", 0.85),
        ]
        zone_mgr = ZoneManager()
        # Thêm vùng giàn giáo
        zone_mgr.add_zone(
            SafetyZone(
                zone_id="scaffold_01",
                name="Giàn giáo A",
                zone_type=ZoneType.SCAFFOLD_DROP_ZONE,
                points=[(50, 50), (200, 50), (200, 400), (50, 400)],
            )
        )

        objects = self.engine._extract_site_objects(raw_site_objects, zone_mgr)
        self.assertEqual(len(objects), 2)

        truck_obj = next(o for o in objects if o.label == "truck")
        self.assertEqual(truck_obj.source, "detector")

        scaffold_obj = next(o for o in objects if o.label == "scaffold")
        self.assertEqual(scaffold_obj.source, "geofence_zone")

    def test_relation_integration_with_kinematic_ttc(self):
        """Kiểm tra suy luận quan hệ an toàn và dự báo va chạm sớm TTC giữa Worker và Xe tải."""
        relation_engine = SafetyRelationEngine(device="cpu")
        dummy_frame = np.zeros((480, 640, 3), dtype=np.uint8)

        # Worker đang đi sang phải
        worker = WorkerEntity(
            track_id=1,
            bbox=(100, 200, 160, 350),
            confidence=0.92,
            velocity=(40.0, 0.0),
            speed=40.0,
            is_moving=True,
        )

        # Xe tải đang đi sang trái hướng về phía Worker (đối đầu)
        truck = SiteObjectEntity(
            object_id=2,
            label="truck",
            bbox=(220, 180, 420, 360),
            confidence=0.89,
            velocity=(-50.0, 0.0),
            speed=50.0,
            is_moving=True,
        )

        triplets = relation_engine.infer_from_entities(dummy_frame, [worker], [truck])
        self.assertGreater(len(triplets), 0)

        # Kiểm tra phát hiện va chạm sớm TTC
        collision_trip = next((t for t in triplets if t.is_hazard), None)
        self.assertIsNotNone(collision_trip)
        self.assertEqual(collision_trip.hazard_severity, RelationHazardSeverity.CRITICAL)
        self.assertTrue("collision" in collision_trip.predicate or "blind spot" in collision_trip.predicate or "path of" in collision_trip.predicate)

    def test_confidence_conflict_resolution_and_temporal_smoothing(self):
        """Kiểm tra ưu tiên độ tin cậy (chống đèn trần ghi đè mũ) và bộ lọc chống nhấp nháy PPE."""
        raw_workers = [((100, 100, 220, 420), "worker", 0.94)]
        # Giả lập phát hiện mũ 0.85 trước, nhưng phía sau có 1 hộp nhiễu no-helmet 0.32
        raw_ppe = [
            ((125, 105, 195, 165), "helmet", 0.85),
            ((120, 95, 200, 160), "no-helmet", 0.32),
            ((115, 190, 205, 320), "vest", 0.90),
        ]
        rules = {"helmet": True, "vest": True, "boots": False, "gloves": False, "goggles": False}

        workers = self.engine._associate_ppe_to_workers(raw_workers, raw_ppe, rules)
        self.assertEqual(len(workers), 1)
        self.assertTrue(workers[0].ppe_status["helmet"])
        self.assertTrue(workers[0].ppe_status["vest"])
        self.assertNotIn("no-helmet", workers[0].missing_ppe)

        # Kiểm tra làm mượt theo thời gian (Temporal Hysteresis) qua 3 khung hình
        self.engine.apply_temporal_smoothing(workers, rules, camera_id="CAM-TEST")
        self.engine.apply_temporal_smoothing(workers, rules, camera_id="CAM-TEST")

        # Khung hình thứ 3 công nhân quay đầu làm mất dấu mũ tạm thời 1 frame
        flicker_worker = WorkerEntity(
            track_id=1,
            bbox=(100, 100, 220, 420),
            confidence=0.92,
            ppe_status={"helmet": False, "vest": True, "boots": False, "gloves": False, "goggles": False},
            missing_ppe=[],
        )
        self.engine.apply_temporal_smoothing([flicker_worker], rules, camera_id="CAM-TEST")
        self.assertTrue(flicker_worker.ppe_status["helmet"])
        self.assertEqual(len(flicker_worker.missing_ppe), 0)

    def test_machinery_label_normalization_and_hud_labels(self):
        """Kiểm tra chuẩn hóa nhãn từ trọng số chuyên dụng và nhãn hiển thị HUD tiếng Việt."""
        self.assertEqual(normalize_machinery_label("excavators"), "excavator")
        self.assertEqual(normalize_machinery_label("dump_truck"), "truck")
        self.assertEqual(normalize_machinery_label("wheel_loader"), "loader")
        self.assertEqual(normalize_machinery_label("car"), "vehicle")

        # Đảm bảo các lớp không phải xe/máy móc bị loại để không trùng lặp PPE/Base detector
        for non_mach in ("person", "helmet", "no_vest", "barricade", "dumpster", "safety_net"):
            self.assertIsNone(normalize_machinery_label(non_mach))

        self.assertEqual(get_machinery_hud_label("excavator"), "MAY XUC")
        self.assertEqual(get_machinery_hud_label("truck"), "XE TAI")
        self.assertEqual(get_machinery_hud_label("loader"), "XE XUC LAT")
        self.assertEqual(get_machinery_hud_label("vehicle"), "XE CO GIOI")

    def test_machinery_worker_overlap_and_nested_deduplication(self):
        """Kiểm tra lọc hộp ôm công nhân, mảnh mép khung hình và khử hộp con lồng nhau."""
        verifier = SiteMachineryVerifier(enable_clip=False, device="cpu")
        frame_shape = (540, 960, 3)

        worker_boxes = [(200, 180, 290, 400), (285, 190, 360, 405)]
        false_rebar_box = (195, 185, 365, 405)  # Bị công nhân chiếm > 70% diện tích
        self.assertGreater(compute_worker_cover_ratio(false_rebar_box, worker_boxes), 0.65)

        valid_excavator = (460, 120, 740, 430)
        nested_boom_box = (520, 140, 650, 360)  # Lồng bên trong hộp máy xúc
        edge_sliver = (0, 200, 70, 480)  # Mảnh cắt mép trái
        tiny_box = (780, 300, 815, 340)  # Quá nhỏ

        cands = [
            (false_rebar_box, "excavators", 0.68),
            (edge_sliver, "excavators", 0.35),
            (tiny_box, "dump_truck", 0.65),
            (valid_excavator, "excavators", 0.72),
            (nested_boom_box, "excavators", 0.64),
        ]
        filtered = verifier.filter_geometric_candidates(cands, worker_boxes, frame_shape)
        self.assertEqual(len(filtered), 1)
        self.assertEqual(filtered[0][0], valid_excavator)
        self.assertEqual(filtered[0][1], "excavator")

        # Kiểm tra dedup theo IoS trực tiếp: hộp toàn thân (conf thấp hơn chút) phải thắng hộp con cần gầu
        deduped = deduplicate_machinery_detections([
            (valid_excavator, "excavator", 0.38),
            (nested_boom_box, "excavator", 0.51),
        ])
        self.assertEqual(len(deduped), 1)
        self.assertEqual(deduped[0][0], valid_excavator)

    def test_machinery_fallback_floor_and_stream_stabilization(self):
        """Kiểm tra ngưỡng fallback không CLIP, lọc chớp nhoáng 1 khung hình và giữ ổn định luồng."""
        dummy_frame = np.zeros((540, 960, 3), dtype=np.uint8)
        verifier = SiteMachineryVerifier(enable_clip=False, fallback_min_conf=0.48, device="cpu")

        # Khi không có CLIP, đề xuất dưới 0.48 (như hòm vật tư 0.42) bị chặn
        verified_low = verifier.verify_proposals(
            dummy_frame,
            [((550, 220, 760, 450), "dump_truck", 0.42)],
            worker_boxes=[],
            now=100.0,
        )
        self.assertEqual(verified_low, [])

        cam = "CAM-STAB-TEST"
        exc_box = (260, 60, 560, 480)
        # Khung 1 (tách biệt) hoặc tín hiệu mạnh: đi qua để thiết lập mốc khung > 1
        _ = self.engine._stabilize_machinery_stream(cam, [], frame_idx=1, now=10.0)

        # Khung 2: nhiễu yếu 1 lần (conf=0.30) không được xuất ngay
        out_spike = self.engine._stabilize_machinery_stream(
            cam, [((600, 200, 740, 350), "loader", 0.30)], frame_idx=2, now=10.1
        )
        self.assertEqual(out_spike, [])

        # Khung 3 & 4: máy xúc thật xuất hiện liên tiếp >= 2 khung hình -> được xác nhận
        _ = self.engine._stabilize_machinery_stream(
            cam, [(exc_box, "excavator", 0.34)], frame_idx=3, now=10.2
        )
        out_confirmed = self.engine._stabilize_machinery_stream(
            cam, [(exc_box, "excavator", 0.38)], frame_idx=4, now=10.3
        )
        self.assertEqual(len(out_confirmed), 1)
        self.assertEqual(out_confirmed[0][1], "excavator")

        # Khung 5: bị rào chắn khuất trong 0.5s (< 1.2s holdover) -> vẫn giữ ổn định
        out_held = self.engine._stabilize_machinery_stream(
            cam, [], frame_idx=5, now=10.8, holdover_seconds=1.2
        )
        self.assertEqual(len(out_held), 1)

        # Reset trạng thái camera xóa sạch bộ nhớ luồng
        self.engine.reset_camera_state(cam)
        self.assertNotIn(cam, self.engine.machinery_stream_memory)


if __name__ == "__main__":
    unittest.main()
