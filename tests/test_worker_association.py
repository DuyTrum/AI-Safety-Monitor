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
        # Khởi tạo engine ở chế độ giả lập không tải nặng weights
        self.engine = WorkerAssociationEngine(
            ppe_model_path="non_existent_ppe.pt",
            base_model_path="non_existent_base.pt",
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


if __name__ == "__main__":
    unittest.main()
