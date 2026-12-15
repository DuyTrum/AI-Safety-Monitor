"""Unit & Integration Tests cho UC-12: Nhật ký Kiểm toán Hệ thống (Audit Log)."""

from __future__ import annotations

import os
import sys
import unittest

os.environ["DATABASE_MODE"] = "memory"

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.audit.models import AuditAction, AuditStatus
from src.audit.repository import AuditLogRepository
from src.audit.sanitizer import REDACTED_PLACEHOLDER, sanitize_audit_payload
from src.audit.service import AuditService
from src.db.connection import DatabaseManager


class TestAuditSanitizer(unittest.TestCase):
    """Kiểm thử bộ lọc che mờ dữ liệu bí mật trước khi ghi vào Audit Log."""

    def test_redacts_nested_secrets_and_url_credentials(self) -> None:
        raw_payload = {
            "username": "admin",
            "password": "PlainTextPassword123",
            "nested": {
                "telegram_bot_token": "123456:ABC-DEF",
                "gemini_api_key": "AIzaSySecretKey123456",
                "rtsp_url": "rtsp://admin:SuperPass@192.168.1.50:554/stream1",
                "safe_flag": True,
            },
            "large_blob": "X" * 3000,
        }
        cleaned = sanitize_audit_payload(raw_payload)
        self.assertEqual(cleaned["username"], "admin")
        self.assertEqual(cleaned["password"], REDACTED_PLACEHOLDER)
        self.assertEqual(cleaned["nested"]["telegram_bot_token"], REDACTED_PLACEHOLDER)
        self.assertEqual(cleaned["nested"]["gemini_api_key"], REDACTED_PLACEHOLDER)
        self.assertEqual(
            cleaned["nested"]["rtsp_url"],
            "rtsp://***:***@192.168.1.50:554/stream1",
        )
        self.assertTrue(cleaned["nested"]["safe_flag"])
        self.assertIn("truncated", cleaned["large_blob"])


class TestAuditLogRepositoryAndService(unittest.TestCase):
    """Kiểm thử lưu trữ append-only, lọc đa tiêu chí, chuỗi băm SHA-256 và xuất CSV/Excel."""

    def setUp(self) -> None:
        self.db_mgr = DatabaseManager(enable_db=False)
        self.repo = AuditLogRepository(self.db_mgr)
        self.service = AuditService(self.repo)
        self._created_files = []

    def tearDown(self) -> None:
        for fpath in self._created_files:
            if os.path.exists(fpath):
                try:
                    os.remove(fpath)
                except OSError:
                    pass

    def test_hash_chain_integrity_and_tamper_detection(self) -> None:
        e1 = self.service.record(
            action=AuditAction.AUTH_LOGIN_SUCCESS,
            resource_type="auth",
            actor_username="admin",
            actor_role="admin",
            details="Đăng nhập phiên 1",
        )
        e2 = self.service.record(
            action=AuditAction.VIOLATION_STATUS_UPDATED,
            resource_type="violation",
            resource_id="VIO-001",
            actor_username="officer",
            actor_role="safety_officer",
            old_value={"status": "Pending"},
            new_value={"status": "Penalized"},
            details="Lập biên bản vi phạm",
        )
        e3 = self.service.record(
            action=AuditAction.ZONE_TOGGLED,
            resource_type="zone",
            resource_id="zone_01",
            actor_username="admin",
            actor_role="admin",
            old_value={"is_active": False},
            new_value={"is_active": True},
            details="Kích hoạt vùng cấm",
        )

        self.assertIsNotNone(e1)
        self.assertIsNotNone(e2)
        self.assertIsNotNone(e3)
        self.assertEqual(e2["prev_hash"], e1["entry_hash"])
        self.assertEqual(e3["prev_hash"], e2["entry_hash"])

        # Chuỗi băm gốc phải hợp lệ
        ok_check = self.service.verify_integrity()
        self.assertTrue(ok_check["valid"])
        self.assertEqual(ok_check["checked_count"], 3)

        # Giả lập kẻ gian sửa trực tiếp nội dung bản ghi #2 trong kho lưu trữ
        self.repo._mem_logs[1]["details"] = "Bản ghi bị chỉnh sửa trái phép!"
        tampered = self.service.verify_integrity()
        self.assertFalse(tampered["valid"])
        self.assertEqual(tampered["broken_at_id"], 2)

    def test_multicriteria_filtering_and_pagination(self) -> None:
        self.service.record(
            action=AuditAction.AUTH_LOGIN_SUCCESS,
            resource_type="auth",
            actor_username="admin",
            actor_role="admin",
            status=AuditStatus.SUCCESS,
            details="Admin login",
        )
        self.service.record(
            action=AuditAction.AUTH_LOGIN_FAILED,
            resource_type="auth",
            actor_username="hacker",
            actor_role="anonymous",
            status=AuditStatus.FAILED,
            details="Sai mật khẩu",
        )
        self.service.record(
            action=AuditAction.VIOLATION_STATUS_UPDATED,
            resource_type="violation",
            resource_id="VIO-999",
            actor_username="officer",
            actor_role="safety_officer",
            status=AuditStatus.SUCCESS,
            details="Cập nhật VIO-999",
        )

        total_failed, failed_items = self.service.query_logs(status="FAILED")
        self.assertEqual(total_failed, 1)
        self.assertEqual(failed_items[0]["actor_username"], "hacker")

        total_search, search_items = self.service.query_logs(search="VIO-999")
        self.assertEqual(total_search, 1)
        self.assertEqual(search_items[0]["resource_id"], "VIO-999")

        total_all, page1 = self.service.query_logs(limit=2, offset=0)
        _, page2 = self.service.query_logs(limit=2, offset=2)
        self.assertEqual(total_all, 3)
        self.assertEqual(len(page1), 2)
        self.assertEqual(len(page2), 1)

    def test_export_csv_and_excel(self) -> None:
        self.service.record(
            action=AuditAction.USER_CREATED,
            resource_type="user",
            resource_id="USR-123",
            actor_username="admin",
            actor_role="admin",
            new_value={"username": "officer2", "role": "safety_officer"},
            details="Tạo tài khoản cán bộ an toàn ca chiều",
        )
        _, entries = self.service.query_logs(limit=50)

        csv_info = self.service.export_logs(entries, file_format="csv")
        self._created_files.append(csv_info["file_path"])
        self.assertTrue(os.path.exists(csv_info["file_path"]))
        with open(csv_info["file_path"], "r", encoding="utf-8-sig") as f:
            content = f.read()
        self.assertIn("USER_CREATED", content)
        self.assertIn("USR-123", content)

        xlsx_info = self.service.export_logs(entries, file_format="excel")
        self._created_files.append(xlsx_info["file_path"])
        self.assertTrue(os.path.exists(xlsx_info["file_path"]))
        self.assertGreater(os.path.getsize(xlsx_info["file_path"]), 1000)


if __name__ == "__main__":
    unittest.main()
