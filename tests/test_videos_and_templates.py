"""Unit & Integration Tests cho Thư viện Upload Video Demo và Mẫu Báo Cáo / Telegram."""

from __future__ import annotations

import io
import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

os.environ["DATABASE_MODE"] = "memory"
os.environ["SKIP_AI_MODEL_LOAD"] = "true"
os.environ["AUTH_REQUIRED"] = "true"
os.environ["SEED_DEMO_USERS"] = "true"
os.environ["JWT_SECRET_KEY"] = "unit-test-secret-key-minimum-32-bytes-long"

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import cv2
import numpy as np
import openpyxl
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.audit.repository import AuditLogRepository
from src.audit.service import AuditService, get_audit_service
from src.auth.repository import UserRepository, get_user_repository
from src.auth.router import router as auth_router
from src.db.connection import DatabaseManager
from src.templates.models import ReportColumnConfig, ReportTemplateConfig, TelegramTemplateConfig
from src.templates.router import router as templates_router
from src.templates.service import (
    TemplateConfigService,
    get_template_service,
    render_telegram_test_message,
    render_telegram_violation_message,
)
from src.utils.reporter import generate_violation_report
from src.videos.router import router as videos_router
from src.videos.service import VideoLibraryService, get_video_library_service


def _create_valid_test_video_bytes(filename_ext: str = ".avi") -> bytes:
    """Tạo một tệp video ngắn hợp lệ (6 khung hình BGR) bằng OpenCV để phục vụ test upload."""
    with tempfile.TemporaryDirectory() as tmpdir:
        out_path = Path(tmpdir) / f"sample{filename_ext}"
        fourcc = cv2.VideoWriter_fourcc(*("MJPG" if filename_ext == ".avi" else "mp4v"))
        writer = cv2.VideoWriter(str(out_path), fourcc, 15.0, (160, 120))
        for i in range(6):
            frame = np.full((120, 160, 3), (30 + i * 20, 110, 190), dtype=np.uint8)
            writer.write(frame)
        writer.release()
        return out_path.read_bytes()


class TestVideoLibraryAPI(unittest.TestCase):
    """Kiểm thử toàn diện luồng upload multipart, metadata OpenCV, RBAC, thumbnail và xóa video."""

    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        root = Path(self.tmp_dir.name)
        self.videos_dir = root / "videos"
        self.catalog_path = root / "video_catalog.json"

        self.db_mgr = DatabaseManager(enable_db=False)
        self.user_repo = UserRepository(self.db_mgr, seed_defaults=True)
        self.audit_svc = AuditService(AuditLogRepository(self.db_mgr))
        self.video_svc = VideoLibraryService(
            videos_dir=self.videos_dir,
            catalog_path=self.catalog_path,
            max_upload_mb=5,
        )

        self.app = FastAPI()
        self.app.include_router(auth_router)
        self.app.include_router(videos_router)
        self.app.dependency_overrides[get_user_repository] = lambda: self.user_repo
        self.app.dependency_overrides[get_audit_service] = lambda: self.audit_svc
        self.app.dependency_overrides[get_video_library_service] = lambda: self.video_svc
        self.client = TestClient(self.app)

    def tearDown(self) -> None:
        self.tmp_dir.cleanup()

    def _auth_header(self, username: str, password: str) -> dict:
        res = self.client.post(
            "/api/auth/login",
            json={"username": username, "password": password},
        )
        self.assertEqual(res.status_code, 200, res.text)
        return {"Authorization": f"Bearer {res.json()['access_token']}"}

    def test_upload_list_thumbnail_update_delete_lifecycle(self) -> None:
        admin_h = self._auth_header("admin", "Admin@123")
        officer_h = self._auth_header("officer", "Officer@123")
        video_bytes = _create_valid_test_video_bytes(".avi")

        # 1. Cán bộ HSE không có quyền upload video -> 403
        forbid = self.client.post(
            "/api/videos/upload",
            files={"file": ("cong_truong.avi", video_bytes, "video/x-msvideo")},
            data={"label": "Khu thử nghiệm"},
            headers=officer_h,
        )
        self.assertEqual(forbid.status_code, 403)

        # 2. Admin upload tệp video hợp lệ -> 201 Created
        up = self.client.post(
            "/api/videos/upload",
            files={"file": ("Sàn Thi Công Tầng 2.avi", video_bytes, "video/x-msvideo")},
            data={
                "label": "Sàn Thi Công Tầng 2 — Demo PPE",
                "description": "Kịch bản kiểm tra mũ bảo hộ ca sáng",
            },
            headers=admin_h,
        )
        self.assertEqual(up.status_code, 201, up.text)
        body = up.json()
        self.assertEqual(body["status"], "success")
        vid = body["video"]
        self.assertEqual(vid["label"], "Sàn Thi Công Tầng 2 — Demo PPE")
        self.assertEqual(vid["width"], 160)
        self.assertEqual(vid["height"], 120)
        self.assertFalse(vid["is_builtin"])
        self.assertEqual(vid["uploaded_by"], "admin")
        saved_fname = vid["filename"]

        # 3. GET /api/videos trả về video vừa tải lên (mọi user đã đăng nhập đều xem được)
        listed = self.client.get("/api/videos", headers=officer_h)
        self.assertEqual(listed.status_code, 200)
        list_data = listed.json()
        self.assertEqual(list_data["max_upload_mb"], 5)
        self.assertTrue(any(v["filename"] == saved_fname for v in list_data["videos"]))

        # 4. GET thumbnail trả về base64 JPEG hợp lệ
        thumb = self.client.get(
            f"/api/videos/{saved_fname}/thumbnail",
            headers=officer_h,
        )
        self.assertEqual(thumb.status_code, 200)
        self.assertTrue(thumb.json()["thumbnail"].startswith("data:image/jpeg;base64,"))

        # 5. PATCH cập nhật nhãn hiển thị
        upd = self.client.patch(
            f"/api/videos/{saved_fname}",
            json={"label": "Cổng Nam Mới", "description": "Cập nhật mô tả"},
            headers=admin_h,
        )
        self.assertEqual(upd.status_code, 200)
        self.assertEqual(upd.json()["video"]["label"], "Cổng Nam Mới")

        # 6. DELETE xóa video thành công
        deleted = self.client.delete(
            f"/api/videos/{saved_fname}",
            headers=admin_h,
        )
        self.assertEqual(deleted.status_code, 200)
        self.assertFalse((self.videos_dir / saved_fname).exists())

        # 7. Kiểm tra Audit Log đã ghi đủ 3 sự kiện VIDEO_UPLOADED / VIDEO_UPDATED / VIDEO_DELETED
        _, logs = self.audit_svc.query_logs(resource_type="video", limit=20)
        actions = {log["action"] for log in logs}
        self.assertIn("VIDEO_UPLOADED", actions)
        self.assertIn("VIDEO_UPDATED", actions)
        self.assertIn("VIDEO_DELETED", actions)

    def test_upload_validation_rejects_bad_ext_corrupt_and_builtin_delete(self) -> None:
        admin_h = self._auth_header("admin", "Admin@123")

        # Đuôi tệp không hợp lệ
        bad_ext = self.client.post(
            "/api/videos/upload",
            files={"file": ("malware.exe", b"MZ\x90\x00", "application/octet-stream")},
            headers=admin_h,
        )
        self.assertEqual(bad_ext.status_code, 400)

        # Tệp giả mạo đuôi .mp4 nhưng OpenCV không đọc được
        corrupt = self.client.post(
            "/api/videos/upload",
            files={"file": ("fake.mp4", b"not-a-real-mp4-video-content", "video/mp4")},
            headers=admin_h,
        )
        self.assertEqual(corrupt.status_code, 400)
        # Không để lại tệp tạm .tmp trên đĩa
        self.assertEqual(list(self.videos_dir.glob("*.tmp")), [])

        # Tệp rỗng 0 byte
        empty = self.client.post(
            "/api/videos/upload",
            files={"file": ("empty.mp4", b"", "video/mp4")},
            headers=admin_h,
        )
        self.assertEqual(empty.status_code, 400)

        # Bảo vệ video mẫu hệ thống khỏi thao tác xóa
        builtin_file = self.videos_dir / "42926-434300944.mp4"
        builtin_file.write_bytes(_create_valid_test_video_bytes(".avi"))
        del_builtin = self.client.delete(
            "/api/videos/42926-434300944.mp4",
            headers=admin_h,
        )
        self.assertEqual(del_builtin.status_code, 400)
        self.assertTrue(builtin_file.exists())


class TestTemplatesAndExportIntegration(unittest.TestCase):
    """Kiểm thử cấu hình Mẫu Xuất Báo Cáo & Mẫu Tin Nhắn Telegram cùng luồng xuất thực tế."""

    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        root = Path(self.tmp_dir.name)
        self.tpl_path = root / "templates.json"

        self.db_mgr = DatabaseManager(enable_db=False)
        self.user_repo = UserRepository(self.db_mgr, seed_defaults=True)
        self.audit_svc = AuditService(AuditLogRepository(self.db_mgr))
        self.tpl_svc = TemplateConfigService(config_path=self.tpl_path)

        self.app = FastAPI()
        self.app.include_router(auth_router)
        self.app.include_router(templates_router)
        self.app.dependency_overrides[get_user_repository] = lambda: self.user_repo
        self.app.dependency_overrides[get_audit_service] = lambda: self.audit_svc
        self.app.dependency_overrides[get_template_service] = lambda: self.tpl_svc
        self.client = TestClient(self.app)

    def tearDown(self) -> None:
        self.tmp_dir.cleanup()

    def _auth_header(self, username: str, password: str) -> dict:
        res = self.client.post(
            "/api/auth/login",
            json={"username": username, "password": password},
        )
        self.assertEqual(res.status_code, 200, res.text)
        return {"Authorization": f"Bearer {res.json()['access_token']}"}

    def test_telegram_template_safe_rendering_and_html_escape(self) -> None:
        cfg = TelegramTemplateConfig(
            system_name="Dự Án Cầu Vượt <A&B>",
            violation_template=(
                "{header}\n"
                "Khu vực: {camera_name} [{camera_id}]\n"
                "Lỗi: {violation_label} ({confidence}){track_line}\n"
                "Hệ thống: {system_name}\n"
                "Biến lạ: {not_defined} và dấu ngoặc { lẻ"
            ),
        )
        rendered = render_telegram_violation_message(
            template_cfg=cfg,
            violation_type="no-helmet",
            confidence=0.934,
            camera_id="CAM-07",
            camera_name="Khu <script> & B",
            track_id=19,
        )
        self.assertIn("Khu &lt;script&gt; &amp; B [CAM-07]", rendered)
        self.assertIn("Không đội mũ bảo hộ (93.4%)", rendered)
        self.assertIn("#19", rendered)
        self.assertIn("Dự Án Cầu Vượt &lt;A&amp;B&gt;", rendered)
        self.assertIn("{not_defined}", rendered)

        test_msg = render_telegram_test_message(cfg)
        self.assertIn("Dự Án Cầu Vượt &lt;A&amp;B&gt;", test_msg)

    def test_templates_api_crud_preview_and_reset(self) -> None:
        admin_h = self._auth_header("admin", "Admin@123")
        viewer_h = self._auth_header("viewer", "Viewer@123")

        # GET mặc định
        get_res = self.client.get("/api/templates", headers=viewer_h)
        self.assertEqual(get_res.status_code, 200)
        data = get_res.json()
        self.assertIn("report", data["templates"])
        self.assertIn("telegram", data["templates"])
        self.assertGreater(len(data["telegram_placeholders"]), 5)

        # Viewer không có quyền PUT -> 403
        forbid = self.client.put(
            "/api/templates",
            json={"report": data["templates"]["report"]},
            headers=viewer_h,
        )
        self.assertEqual(forbid.status_code, 403)

        # Admin cập nhật mẫu báo cáo & Telegram
        custom_report = dict(data["templates"]["report"])
        custom_report["report_title"] = "BÁO CÁO HSE NHÀ MÁY BẮC NINH"
        custom_report["organization_name"] = "Tập Đoàn Xây Dựng ABC"
        custom_report["header_bg_color"] = "#065F46"
        custom_report["filename_prefix"] = "HSE Bac Ninh!"
        custom_telegram = dict(data["templates"]["telegram"])
        custom_telegram["system_name"] = "HSE Bắc Ninh Monitor"

        put_res = self.client.put(
            "/api/templates",
            json={"report": custom_report, "telegram": custom_telegram},
            headers=admin_h,
        )
        self.assertEqual(put_res.status_code, 200, put_res.text)
        saved = put_res.json()["templates"]
        self.assertEqual(saved["report"]["report_title"], "BÁO CÁO HSE NHÀ MÁY BẮC NINH")
        self.assertEqual(saved["report"]["filename_prefix"], "hse_bac_ninh")
        self.assertEqual(saved["report"]["header_bg_color"], "#065F46")
        self.assertEqual(saved["telegram"]["system_name"], "HSE Bắc Ninh Monitor")

        # Preview Telegram bằng mẫu nháp
        prev_res = self.client.post(
            "/api/templates/telegram/preview",
            json={
                "telegram": saved["telegram"],
                "mode": "violation",
                "violation_type": "no-vest",
                "confidence": 0.91,
                "camera_id": "CAM-03",
                "camera_name": "Cổng Nhập Vật Tư",
                "track_id": 5,
            },
            headers=admin_h,
        )
        self.assertEqual(prev_res.status_code, 200)
        self.assertIn("HSE Bắc Ninh Monitor", prev_res.json()["rendered_html"])
        self.assertIn("Cổng Nhập Vật Tư", prev_res.json()["rendered_html"])

        # Gửi thử Telegram (mock _send_telegram_sync để không gọi mạng thật)
        with patch(
            "src.templates.router.send_test_telegram",
            return_value=(True, "Gửi thông báo Telegram thành công!"),
        ) as mock_send:
            test_res = self.client.post(
                "/api/templates/telegram/test",
                json={"telegram": saved["telegram"], "mode": "violation"},
                headers=admin_h,
            )
            self.assertEqual(test_res.status_code, 200)
            self.assertEqual(test_res.json()["status"], "success")
            mock_send.assert_called_once()

        # Xuất thử báo cáo Excel qua endpoint preview-export (ghi vào thư mục tạm)
        with patch("src.utils.reporter.REPORTS_DIR", str(Path(self.tmp_dir.name) / "reports")):
            exp_res = self.client.post(
                "/api/templates/report/preview-export",
                json={"report": saved["report"], "period": "all", "format": "excel"},
                headers=admin_h,
            )
            self.assertEqual(exp_res.status_code, 200)
            wb = openpyxl.load_workbook(io.BytesIO(exp_res.content))
            self.assertIn("Tổng Quan", wb.sheetnames)
            self.assertEqual(wb["Tổng Quan"]["A1"].value, "BÁO CÁO HSE NHÀ MÁY BẮC NINH")

        # Reset phần report về mặc định, giữ nguyên phần telegram
        reset_res = self.client.post(
            "/api/templates/reset",
            json={"section": "report"},
            headers=admin_h,
        )
        self.assertEqual(reset_res.status_code, 200)
        after_reset = reset_res.json()["templates"]
        self.assertEqual(
            after_reset["report"]["report_title"],
            "BÁO CÁO GIÁM SÁT AN TOÀN LAO ĐỘNG (HSE)",
        )
        self.assertEqual(after_reset["telegram"]["system_name"], "HSE Bắc Ninh Monitor")

    def test_reporter_applies_custom_columns_sheets_prefix_and_formats(self) -> None:
        custom_cfg = ReportTemplateConfig(
            report_title="BIÊN BẢN TUÂN THỦ CA ĐÊM",
            organization_name="Công Ty Điện Lực XYZ",
            site_name="Trạm Biến Áp 220kV",
            prepared_by="Kỹ sư Minh",
            footer_note="Tài liệu lưu hành nội bộ.",
            filename_prefix="hse_cadem",
            header_bg_color="#9F1239",
            sheet_summary_name="Tóm Tắt",
            sheet_details_name="Danh Sách Lỗi",
            sheet_stats_name="Phân Bổ",
            include_summary_sheet=True,
            include_stats_sheet=False,
            include_images=False,
            status_labels={"Pending": "Chưa xử lý ngay"},
            columns=[
                ReportColumnConfig(key="id", label="ID Sự Cố", enabled=True),
                ReportColumnConfig(key="camera", label="Vị Trí Camera", enabled=True),
                ReportColumnConfig(key="label", label="Mô Tả Vi Phạm", enabled=True),
                ReportColumnConfig(key="status", label="Tình Trạng", enabled=True),
                ReportColumnConfig(key="notes", label="Ghi Chú Cán Bộ", enabled=True),
                ReportColumnConfig(key="updated_by", label="Cán Bộ Xử Lý", enabled=True),
            ],
        )
        sample_violations = [
            {
                "id": "VIO-999",
                "timestamp": "2026-12-14T21:15:00",
                "camera_id": "CAM-05",
                "camera_name": "Khu Trạm Biến Áp",
                "type": "no-helmet",
                "confidence": 0.96,
                "status": "Pending",
                "notes": "Đã nhắc trực tiếp",
                "updated_by_username": "hse_minh",
                "snapshot_url": "",
            }
        ]
        stats = {"compliance_rate": 98.0, "alert_count": 1}

        # 1. Excel (.xlsx)
        xl_res = generate_violation_report(
            sample_violations, stats, period="all", file_format="excel", template_config=custom_cfg
        )
        try:
            self.assertTrue(xl_res["filename"].startswith("hse_cadem_all_"))
            wb = openpyxl.load_workbook(xl_res["file_path"])
            self.assertEqual(wb.sheetnames, ["Tóm Tắt", "Danh Sách Lỗi"])
            ws_det = wb["Danh Sách Lỗi"]
            self.assertIn("BIÊN BẢN TUÂN THỦ CA ĐÊM", ws_det["A1"].value)
            headers = [ws_det.cell(row=4, column=c).value for c in range(1, 7)]
            self.assertEqual(
                headers,
                [
                    "ID Sự Cố",
                    "Vị Trí Camera",
                    "Mô Tả Vi Phạm",
                    "Tình Trạng",
                    "Ghi Chú Cán Bộ",
                    "Cán Bộ Xử Lý",
                ],
            )
            self.assertEqual(ws_det.cell(row=5, column=4).value, "Chưa xử lý ngay")
            self.assertEqual(ws_det.cell(row=5, column=5).value, "Đã nhắc trực tiếp")
            self.assertEqual(ws_det.cell(row=5, column=6).value, "hse_minh")
            self.assertEqual(ws_det.cell(row=4, column=1).fill.start_color.rgb[-6:], "9F1239")
        finally:
            if os.path.exists(xl_res["file_path"]):
                os.remove(xl_res["file_path"])

        # 2. CSV (.csv)
        csv_res = generate_violation_report(
            sample_violations, stats, period="all", file_format="csv", template_config=custom_cfg
        )
        try:
            self.assertTrue(csv_res["filename"].startswith("hse_cadem_all_"))
            content = Path(csv_res["file_path"]).read_text(encoding="utf-8-sig")
            first_line = content.splitlines()[0]
            self.assertIn("ID Sự Cố", first_line)
            self.assertIn("Ghi Chú Cán Bộ", first_line)
            self.assertIn("Chưa xử lý ngay", content)
        finally:
            if os.path.exists(csv_res["file_path"]):
                os.remove(csv_res["file_path"])

        # 3. ZIP (.zip)
        zip_res = generate_violation_report(
            sample_violations, stats, period="all", file_format="zip", template_config=custom_cfg
        )
        try:
            self.assertTrue(zip_res["filename"].startswith("hse_cadem_all_"))
            with zipfile.ZipFile(zip_res["file_path"], "r") as zf:
                self.assertIn("hse_cadem_all.csv", zf.namelist())
        finally:
            if os.path.exists(zip_res["file_path"]):
                os.remove(zip_res["file_path"])


if __name__ == "__main__":
    unittest.main()
