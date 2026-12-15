"""Unit & Integration Tests cho UC-11: Đăng nhập, Quản lý người dùng & Phân quyền RBAC."""

from __future__ import annotations

import os
import sys
import unittest
from unittest.mock import patch

# Thiết lập môi trường kiểm thử cô lập trên RAM và không nạp trọng số AI nặng
os.environ["DATABASE_MODE"] = "memory"
os.environ["SKIP_AI_MODEL_LOAD"] = "true"
os.environ["AUTH_REQUIRED"] = "true"
os.environ["SEED_DEMO_USERS"] = "true"
os.environ["JWT_SECRET_KEY"] = "unit-test-secret-key-minimum-32-bytes-long"

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.audit.repository import AuditLogRepository
from src.audit.service import AuditService, get_audit_service
from src.auth.dependencies import verify_websocket_ticket
from src.auth.models import Role
from src.auth.repository import UserRepository, get_user_repository
from src.auth.router import router as auth_router
from src.auth.security import (
    REFRESH_COOKIE_NAME,
    WsTicketStore,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from src.audit.router import router as audit_router
from src.db.connection import DatabaseManager


class TestAuthSecurityPrimitives(unittest.TestCase):
    """Kiểm thử các hàm mật mã cốt lõi: bcrypt, PyJWT và One-time WS Ticket."""

    def test_bcrypt_hash_and_verify(self) -> None:
        hashed = hash_password("Safety@2026")
        self.assertTrue(verify_password("Safety@2026", hashed))
        self.assertFalse(verify_password("WrongPass123", hashed))
        # Mật khẩu vượt 72 byte không làm crash verify_password
        self.assertFalse(verify_password("A" * 100, hashed))
        with self.assertRaises(ValueError):
            hash_password("A" * 80)

    def test_jwt_create_and_decode(self) -> None:
        token, expires_in = create_access_token(
            user_id="USR-TEST01",
            username="tester",
            role=Role.SAFETY_OFFICER.value,
            full_name="Test Officer",
        )
        self.assertGreaterEqual(expires_in, 300)
        decoded = decode_access_token(token)
        self.assertEqual(decoded["sub"], "USR-TEST01")
        self.assertEqual(decoded["username"], "tester")
        self.assertEqual(decoded["role"], Role.SAFETY_OFFICER.value)

    def test_ws_ticket_single_use(self) -> None:
        store = WsTicketStore(default_ttl=30)
        ticket, ttl = store.issue({"user_id": "USR-1", "username": "admin"})
        self.assertEqual(ttl, 30)
        first = store.consume(ticket)
        self.assertIsNotNone(first)
        self.assertEqual(first["user_id"], "USR-1")
        # Tiêu hủy ngay sau 1 lần sử dụng
        second = store.consume(ticket)
        self.assertIsNone(second)


class TestAuthAndUserManagementAPI(unittest.TestCase):
    """Kiểm thử toàn bộ luồng xác thực, xoay vòng token, khóa brute-force và CRUD người dùng."""

    def setUp(self) -> None:
        self.db_mgr = DatabaseManager(enable_db=False)
        self.user_repo = UserRepository(self.db_mgr, seed_defaults=True)
        self.audit_svc = AuditService(AuditLogRepository(self.db_mgr))

        self.test_app = FastAPI()
        self.test_app.include_router(auth_router)
        self.test_app.include_router(audit_router)
        self.test_app.dependency_overrides[get_user_repository] = lambda: self.user_repo
        self.test_app.dependency_overrides[get_audit_service] = lambda: self.audit_svc
        self.client = TestClient(self.test_app)

    def _login(self, username: str, password: str):
        return self.client.post(
            "/api/auth/login",
            json={"username": username, "password": password},
        )

    def test_login_refresh_rotation_and_logout(self) -> None:
        res = self._login("admin", "Admin@123")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn("access_token", data)
        self.assertEqual(data["user"]["role"], "admin")
        old_cookie = res.cookies.get(REFRESH_COOKIE_NAME)
        self.assertTrue(old_cookie)

        # Kiểm tra /api/auth/me với Bearer JWT
        me_res = self.client.get(
            "/api/auth/me",
            headers={"Authorization": f"Bearer {data['access_token']}"},
        )
        self.assertEqual(me_res.status_code, 200)
        self.assertEqual(me_res.json()["username"], "admin")

        # Refresh token rotation
        refresh_res = self.client.post("/api/auth/refresh")
        self.assertEqual(refresh_res.status_code, 200)
        new_cookie = refresh_res.cookies.get(REFRESH_COOKIE_NAME)
        self.assertNotEqual(old_cookie, new_cookie)

        # Thử dùng lại refresh token cũ đã bị thu hồi -> 401
        stale_client = TestClient(self.test_app)
        stale_client.cookies.set(REFRESH_COOKIE_NAME, old_cookie)
        stale_res = stale_client.post("/api/auth/refresh")
        self.assertEqual(stale_res.status_code, 401)

        # Đăng xuất -> thu hồi refresh token hiện tại
        new_token = refresh_res.json()["access_token"]
        logout_res = self.client.post(
            "/api/auth/logout",
            headers={"Authorization": f"Bearer {new_token}"},
        )
        self.assertEqual(logout_res.status_code, 200)
        after_logout = self.client.post("/api/auth/refresh")
        self.assertEqual(after_logout.status_code, 401)

    def test_bruteforce_lockout_and_admin_reset_unlock(self) -> None:
        for i in range(4):
            r = self._login("officer", "WrongPass99")
            self.assertEqual(r.status_code, 401, f"Lần {i + 1} phải trả về 401")

        # Lần thứ 5 -> 423 Locked
        r5 = self._login("officer", "WrongPass99")
        self.assertEqual(r5.status_code, 423)

        # Ngay cả đúng mật khẩu khi đang bị khóa cũng bị chặn 423
        r_locked = self._login("officer", "Officer@123")
        self.assertEqual(r_locked.status_code, 423)

        # Admin đăng nhập và đặt lại mật khẩu cho officer -> mở khóa tức thì
        admin_token = self._login("admin", "Admin@123").json()["access_token"]
        officer_row = self.user_repo.get_by_username("officer")
        reset_res = self.client.post(
            f"/api/users/{officer_row['id']}/reset-password",
            json={"new_password": "NewOfficer99"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        self.assertEqual(reset_res.status_code, 200)

        r_ok = self._login("officer", "NewOfficer99")
        self.assertEqual(r_ok.status_code, 200)

    def test_user_crud_and_last_admin_protection(self) -> None:
        admin_login = self._login("admin", "Admin@123").json()
        admin_token = admin_login["access_token"]
        admin_id = admin_login["user"]["id"]
        headers = {"Authorization": f"Bearer {admin_token}"}

        # Không được tự vô hiệu hóa chính mình
        self_lock = self.client.patch(
            f"/api/users/{admin_id}/status",
            json={"is_active": False},
            headers=headers,
        )
        self.assertEqual(self_lock.status_code, 400)

        # Tạo tài khoản mới
        create_res = self.client.post(
            "/api/users",
            json={
                "username": "hse_lan",
                "password": "HseUser123",
                "full_name": "Trần Thị Lan",
                "email": "lan@site.vn",
                "role": "safety_officer",
            },
            headers=headers,
        )
        self.assertEqual(create_res.status_code, 201)
        new_user_id = create_res.json()["id"]

        # Đăng nhập tài khoản mới và lấy token
        lan_token = self._login("hse_lan", "HseUser123").json()["access_token"]
        lan_headers = {"Authorization": f"Bearer {lan_token}"}

        # Safety Officer gọi /api/users -> 403 Forbidden và ghi nhận AUTHZ_FORBIDDEN vào Audit Log
        forbid_res = self.client.get("/api/users", headers=lan_headers)
        self.assertEqual(forbid_res.status_code, 403)

        # Admin khóa tài khoản hse_lan -> token đang dùng của hse_lan lập tức bị chặn 403
        disable_res = self.client.patch(
            f"/api/users/{new_user_id}/status",
            json={"is_active": False},
            headers=headers,
        )
        self.assertEqual(disable_res.status_code, 200)
        blocked_me = self.client.get("/api/auth/me", headers=lan_headers)
        self.assertEqual(blocked_me.status_code, 403)

        # Kiểm tra Audit Log đã ghi nhận sự kiện AUTHZ_FORBIDDEN
        _, denied_logs = self.audit_svc.query_logs(action="AUTHZ_FORBIDDEN")
        self.assertGreaterEqual(len(denied_logs), 1)
        self.assertEqual(denied_logs[0]["actor_username"], "hse_lan")
        self.assertEqual(denied_logs[0]["status"], "DENIED")

    def test_ws_ticket_endpoint_and_verification(self) -> None:
        token = self._login("officer", "Officer@123").json()["access_token"]
        res = self.client.post(
            "/api/auth/ws-ticket",
            headers={"Authorization": f"Bearer {token}"},
        )
        self.assertEqual(res.status_code, 200)
        ticket = res.json()["ticket"]
        ws_user = verify_websocket_ticket(ticket, user_repo=self.user_repo)
        self.assertIsNotNone(ws_user)
        self.assertEqual(ws_user.username, "officer")
        # Không thể dùng lại ticket lần 2
        self.assertIsNone(verify_websocket_ticket(ticket, user_repo=self.user_repo))


class TestMainAppRBACMatrix(unittest.TestCase):
    """Kiểm thử ma trận phân quyền RBAC trên các endpoint thực tế của `src.main.app`."""

    @classmethod
    def setUpClass(cls) -> None:
        import src.main as main_mod

        cls.main_mod = main_mod
        cls.client = TestClient(main_mod.app)

    def _get_token(self, username: str, password: str) -> str:
        res = self.client.post(
            "/api/auth/login",
            json={"username": username, "password": password},
        )
        self.assertEqual(res.status_code, 200, res.text)
        return res.json()["access_token"]

    def test_unauthenticated_blocked_while_health_public(self) -> None:
        health = self.client.get("/api/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.json()["status"], "ok")

        self.assertEqual(self.client.get("/api/stats").status_code, 401)
        self.assertEqual(self.client.get("/api/violations").status_code, 401)
        self.assertEqual(self.client.get("/api/audit-logs").status_code, 401)

    def test_rbac_enforcement_across_three_roles(self) -> None:
        # Thêm 1 bản ghi vi phạm mẫu vào bộ nhớ để kiểm thử UC-06
        sample_vio = self.main_mod.db.add_violation(
            violation_type="no-helmet",
            confidence=0.91,
            camera_id="CAM-01",
            camera_name="Khu A",
        )
        vio_id = sample_vio["id"]

        viewer_h = {"Authorization": f"Bearer {self._get_token('viewer', 'Viewer@123')}"}
        officer_h = {"Authorization": f"Bearer {self._get_token('officer', 'Officer@123')}"}
        admin_h = {"Authorization": f"Bearer {self._get_token('admin', 'Admin@123')}"}

        # 1. Viewer: xem được stats & violations, nhưng KHÔNG được đổi trạng thái vi phạm
        self.assertEqual(self.client.get("/api/stats", headers=viewer_h).status_code, 200)
        self.assertEqual(self.client.get("/api/violations", headers=viewer_h).status_code, 200)
        self.assertEqual(
            self.client.patch(
                f"/api/violations/{vio_id}/status",
                json={"status": "Reminded", "notes": "Test"},
                headers=viewer_h,
            ).status_code,
            403,
        )

        # 2. Safety Officer: ĐƯỢC cập nhật trạng thái vi phạm (UC-06), ghi nhận updated_by_username
        patch_res = self.client.patch(
            f"/api/violations/{vio_id}/status",
            json={"status": "Reminded", "notes": "Đã nhắc nhở đội mũ"},
            headers=officer_h,
        )
        self.assertEqual(patch_res.status_code, 200)
        self.assertEqual(patch_res.json()["updated_by_username"], "officer")

        # Safety Officer KHÔNG được xóa lịch sử vi phạm hoặc đổi cấu hình PPE / Zones / Audit Log
        self.assertEqual(self.client.delete("/api/violations", headers=officer_h).status_code, 403)
        self.assertEqual(self.client.get("/api/audit-logs", headers=officer_h).status_code, 403)
        self.assertEqual(
            self.client.post(
                "/api/zones",
                json={
                    "zone_id": "z_forbid",
                    "name": "Test",
                    "points": [[10, 10], [50, 10], [50, 50]],
                },
                headers=officer_h,
            ).status_code,
            403,
        )

        # 3. Admin: truy cập đầy đủ Audit Log & cấu hình (mock ghi đĩa để không sửa file config)
        with patch.object(self.main_mod, "save_notification_config", return_value=True):
            cfg_res = self.client.post(
                "/api/settings/notifications",
                json={
                    "telegram_enabled": True,
                    "telegram_bot_token": "99999:SUPER_SECRET_BOT_TOKEN",
                    "telegram_chat_id": "-100123",
                    "gemini_api_key": "AIzaSySUPER_SECRET_KEY",
                    "active_rules": {
                        "helmet": True,
                        "vest": True,
                        "boots": True,
                        "gloves": False,
                        "goggles": False,
                    },
                },
                headers=admin_h,
            )
            self.assertEqual(cfg_res.status_code, 200)

        # Kiểm tra Audit Log đã che mờ hoàn toàn secret token/api_key
        logs_res = self.client.get(
            "/api/audit-logs?resource_type=setting",
            headers=admin_h,
        )
        self.assertEqual(logs_res.status_code, 200)
        setting_logs = logs_res.json()["items"]
        self.assertGreaterEqual(len(setting_logs), 1)
        latest_new_val = setting_logs[0]["new_value"]
        self.assertEqual(latest_new_val["telegram_bot_token"], "***REDACTED***")
        self.assertEqual(latest_new_val["gemini_api_key"], "***REDACTED***")

        # Kiểm tra xóa lịch sử vi phạm bằng quyền Admin KHÔNG xóa bảng audit_logs
        del_res = self.client.delete("/api/violations", headers=admin_h)
        self.assertEqual(del_res.status_code, 200)
        verify_res = self.client.get("/api/audit-logs/verify", headers=admin_h)
        self.assertEqual(verify_res.status_code, 200)
        self.assertTrue(verify_res.json()["valid"])

    def test_websocket_rejects_missing_or_invalid_ticket(self) -> None:
        with self.client.websocket_connect("/api/ws/stream?source=mock&camera_id=CAM-T1") as ws:
            # Server phải đóng ngay kết nối với mã 4401
            msg = ws.receive()
            self.assertEqual(msg["type"], "websocket.close")
            self.assertEqual(msg["code"], 4401)


if __name__ == "__main__":
    unittest.main()
