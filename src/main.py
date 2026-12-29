import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import cv2
import numpy as np
import json
import time
import uuid
import base64
import logging
import asyncio
import contextlib
import threading
from datetime import datetime, timezone
from typing import Dict, List, Any, Optional, Tuple
from psycopg2.extras import RealDictCursor

import torch
from fastapi import Depends, FastAPI, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from ultralytics import YOLO

from src.db.connection import DatabaseManager, get_database_manager
from src.audit import AuditAction, AuditStatus, get_audit_service
from src.audit.router import router as audit_router
from src.auth import (
    Role,
    UserOut,
    get_client_ip,
    get_current_user,
    get_user_agent,
    get_user_repository,
    require_roles,
    verify_websocket_ticket,
)
from src.auth.router import router as auth_router
from src.auth.security import is_auth_required
from src.templates.router import router as templates_router
from src.templates.router import set_report_preview_data_provider
from src.videos.router import router as videos_router

from src.utils.snapshot import save_violation_snapshot, SNAPSHOT_BASE_DIR
from src.utils.dvr_recorder import EventVideoRecorder
from src.utils.notifier import (
    send_violation_alert,
    send_test_telegram,
    load_notification_config,
    save_notification_config,
)
from src.utils.reporter import generate_violation_report
from src.utils.tracker import RobustViolationTracker, calculate_iou
from src.modules.zone_manager import ZoneManager, SafetyZone, ZoneType, ZoneSeverity
from src.modules.pose_engine import PoseEngine, PoseAnalysisResult
from src.modules.scaffold_harness_monitor import ScaffoldHarnessMonitor, HeightViolationType
from src.modules.risk_predictor import RiskPredictor, RiskLevel
from src.modules.physics_simulator import PhysicsSimulator, DroppedObjectSimulation, GhostFallSimulation
from src.modules.whatif_auditor import WhatIfAuditor, WhatIfScenario
from src.modules.relation_engine import SafetyRelationEngine, SafetyRelationTriplet, RelationHazardSeverity
from src.modules.worker_association import WorkerAssociationEngine, WorkerEntity, SiteObjectEntity
from src.modules.advanced_cv_monitor import AdvancedCVMonitor
from src.utils.text_utils import strip_accents, get_violation_vietnamese_label

# Cấu hình logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("SafetyMonitorBackend")

app = FastAPI(
    title="AI Safety Monitoring API",
    description="Backend API cho hệ thống giám sát an toàn lao động thời gian thực sử dụng YOLO11.",
    version="1.0.0"
)

# Cấu hình CORS tường minh (hỗ trợ HttpOnly Cookie Refresh Token & Bearer Auth)
_raw_cors_origins = os.getenv(
    "CORS_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000",
)
CORS_ALLOWED_ORIGINS = [
    origin.strip() for origin in _raw_cors_origins.split(",") if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Khởi tạo hạ tầng CSDL dùng chung, Auth/RBAC (UC-11) và Audit Log (UC-12)
db_manager = get_database_manager()
user_repo = get_user_repository()
audit_service = get_audit_service()

app.include_router(auth_router)
app.include_router(audit_router)
app.include_router(videos_router)
app.include_router(templates_router)

# Mount thư mục phục vụ tải và hiển thị ảnh snapshot vi phạm
os.makedirs(SNAPSHOT_BASE_DIR, exist_ok=True)
app.mount("/static/snapshots", StaticFiles(directory=SNAPSHOT_BASE_DIR), name="snapshots")

# Định nghĩa các hằng số
MODEL_PATH = os.getenv("MODEL_PATH", "weights/best.pt")

UNSAFE_CLASSES = {
    "no-boots", "no-gloves", "no-goggles", "no-helmet", "no-vest",
    "fall_detected", "zone_intrusion", "on_scaffold_no_harness", "on_scaffold_unhooked", "tool_drop_hazard",
    "fire_smoke_detected", "zone_overcrowding", "phone_usage_hazard",
}
SAFE_CLASSES = {"boots", "gloves", "goggles", "helmet", "vest"}

# Tải mô hình YOLO & Bộ hợp nhất thực thể công trường (WorkerAssociationEngine)
BASE_MODEL_PATH = os.getenv("BASE_MODEL_PATH", "yolo11s.pt")
MACHINERY_MODEL_PATH = os.getenv("MACHINERY_MODEL_PATH", "weights/machinery_best.pt")

if not os.path.exists(MODEL_PATH):
    fallback_paths = [
        "weights/best.pt",
        "runs/detect/runs/detect/train_safety_150/weights/best.pt",
        "runs/detect/train_safety/weights/best.pt",
        "yolo11s.pt"
    ]
    for p in fallback_paths:
        if os.path.exists(p):
            MODEL_PATH = p
            break
    else:
        logger.warning(f"Không tìm thấy mô hình tại {MODEL_PATH}. Ultralytics sẽ tự động tải yolo11s.pt.")
        MODEL_PATH = "yolo11s.pt"

_SKIP_AI_MODEL_LOAD = os.getenv("SKIP_AI_MODEL_LOAD", "false").strip().lower() in (
    "1",
    "true",
    "yes",
)

if _SKIP_AI_MODEL_LOAD:
    worker_association = None
    model = None
    logger.info("Bỏ qua nạp trọng số AI nặng (SKIP_AI_MODEL_LOAD=true).")
else:
    try:
        device = "0" if torch.cuda.is_available() else "cpu"
        worker_association = WorkerAssociationEngine(
            ppe_model_path=MODEL_PATH,
            base_model_path=BASE_MODEL_PATH,
            world_model_path="yolov8s-worldv2.pt",
            machinery_model_path=MACHINERY_MODEL_PATH,
            enable_world_detector=False,
            device=device,
        )
        model = worker_association.ppe_model or worker_association.base_model
        logger.info(
            f"Đã khởi tạo thành công WorkerAssociationEngine "
            f"(PPE + Base + Machinery={worker_association.machinery_model is not None}) trên thiết bị {device}"
        )
    except Exception as e:
        logger.error(f"Lỗi khởi tạo WorkerAssociationEngine: {e}")
        worker_association = None
        model = None

# Khởi tạo các module an toàn mở rộng (Geofencing, Pose, Scaffold, Risk Engine, Physics Simulation, What-If Auditor, Relation Reasoning, Advanced CV & DVR)
zone_manager = ZoneManager("configs/zones.json")
pose_engine = PoseEngine(model_path="") if _SKIP_AI_MODEL_LOAD else PoseEngine(model_path="yolo11n-pose.pt")
scaffold_monitor = ScaffoldHarnessMonitor()
risk_predictor = RiskPredictor()
physics_simulator = PhysicsSimulator()
relation_engine = SafetyRelationEngine()
advanced_cv_monitor = AdvancedCVMonitor()
dvr_recorder = EventVideoRecorder(sample_fps=10.0, pre_seconds=3.0, post_seconds=3.0)

initial_cfg = load_notification_config()
whatif_auditor = WhatIfAuditor(
    gemini_api_key=initial_cfg.get("gemini_api_key", os.getenv("GEMINI_API_KEY", ""))
)

# Mô hình dữ liệu Pydantic
class ViolationEvent(BaseModel):
    id: str
    timestamp: str
    type: str
    label: Optional[str] = None
    confidence: float
    snapshot_url: Optional[str] = None
    video_url: Optional[str] = ""
    norm_x: float = 0.5
    norm_y: float = 0.5
    camera_id: str = "CAM-01"
    camera_name: str = "Khu vực chính"
    status: str = "Pending"
    notes: str = ""
    updated_by_id: Optional[str] = None
    updated_by_username: Optional[str] = None
    updated_at: Optional[str] = None


class ViolationStatusUpdateModel(BaseModel):
    status: str
    notes: Optional[str] = ""


class SystemStats(BaseModel):
    total_violations: int
    compliance_rate: float
    alert_count: int
    violations_today: int
    class_stats: Dict[str, int]
    category_stats: Dict[str, int] = {}


class NotificationSettingsModel(BaseModel):
    telegram_enabled: bool = False
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    webhook_enabled: bool = False
    webhook_url: str = ""
    gemini_api_key: str = ""
    vlm_provider: str = "offline_expert"
    snapshot_cooldown: int = 15
    notify_violations: List[str] = [
        "no-helmet", "no-vest", "no-gloves", "no-boots", "no-goggles",
        "fall_detected", "zone_intrusion", "on_scaffold_no_harness", "on_scaffold_unhooked", "tool_drop_hazard",
        "fire_smoke_detected", "zone_overcrowding", "phone_usage_hazard",
    ]
    active_rules: Dict[str, bool] = {
        "helmet": True,
        "vest": True,
        "boots": False,
        "gloves": False,
        "goggles": False
    }
    advanced_features: Dict[str, bool] = {
        "danger_zones_enabled": True,
        "fall_detection_enabled": True,
        "scaffold_harness_enabled": True,
        "risk_prediction_enabled": True,
        "physics_simulation_enabled": True,
        "drop_cone_enabled": True,
        "ghost_fall_enabled": True,
        "relation_reasoning_enabled": True,
        "clean_view_enabled": False,
        "draw_relation_arrows": True,
        "fire_smoke_enabled": True,
        "zone_occupancy_enabled": True,
        "distraction_detection_enabled": True,
    }


class ZoneModel(BaseModel):
    zone_id: str
    name: str
    zone_type: str = "restricted_access"
    points: List[List[int]]
    severity: str = "danger"
    is_active: bool = True
    penalty_score: float = 75.0
    camera_id: str = "ALL"
    max_workers: int = 0


class WhatIfRequest(BaseModel):
    violation_type: str
    context_data: Optional[Dict[str, Any]] = None
    image_base64: Optional[str] = None


class SimulationConfigModel(BaseModel):
    physics_simulation_enabled: Optional[bool] = None
    drop_cone_enabled: Optional[bool] = None
    ghost_fall_enabled: Optional[bool] = None
    gemini_api_key: Optional[str] = None
    vlm_provider: Optional[str] = None


class RelationVocabularyModel(BaseModel):
    vocabulary: List[str]


class TelegramTestRequest(BaseModel):
    token: Optional[str] = None
    chat_id: Optional[str] = None


VALID_VIOLATION_STATUSES = {"Pending", "Reminded", "Penalized", "False Positive"}


# Quản lý dữ liệu Vi phạm (Violations Database sử dụng PostgreSQL Connection Pool dùng chung + In-Memory Fallback)
class ViolationDB:
    """Quản lý việc lưu trữ và thống kê lịch sử vi phạm (PostgreSQL Pool dùng chung + In-memory fallback)."""

    def __init__(self, shared_db_manager: Optional[DatabaseManager] = None) -> None:
        self.db_manager = shared_db_manager or get_database_manager()
        self.db_url = self.db_manager.db_url
        self.use_db = self.db_manager.use_db
        self.pool = self.db_manager.pool
        self.memory_violations: List[Dict[str, Any]] = []
        self._lock = threading.Lock()
        self._init_db()

    @contextlib.contextmanager
    def _connection_scope(self):
        """Mượn và trả kết nối an toàn từ DatabaseManager dùng chung (tự rollback khi có lỗi)."""
        with self.db_manager.connection_scope() as conn:
            yield conn

    def _init_db(self) -> None:
        """Khởi tạo bảng violations, các cột truy vết xử lý UC-06 và B-Tree Indexes."""
        if not self.db_manager.use_db:
            self.use_db = False
            logger.info(
                "ViolationDB chạy ở chế độ Standalone Dev: Tự động sử dụng bộ nhớ tạm (In-memory Storage Fallback)."
            )
            return

        try:
            with self._connection_scope() as conn:
                with conn.cursor() as cur:
                    cur.execute("""
                        CREATE TABLE IF NOT EXISTS violations (
                            id VARCHAR(50) PRIMARY KEY,
                            timestamp TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
                            type VARCHAR(80) NOT NULL,
                            confidence REAL NOT NULL,
                            snapshot_url VARCHAR(255) DEFAULT '',
                            camera_id VARCHAR(50) DEFAULT 'CAM-01',
                            camera_name VARCHAR(100) DEFAULT 'Khu vực chính',
                            status VARCHAR(30) DEFAULT 'Pending',
                            notes TEXT DEFAULT ''
                        );
                    """)
                    cur.execute(
                        "ALTER TABLE violations ADD COLUMN IF NOT EXISTS snapshot_url VARCHAR(255) DEFAULT '';"
                    )
                    cur.execute(
                        "ALTER TABLE violations ADD COLUMN IF NOT EXISTS camera_id VARCHAR(50) DEFAULT 'CAM-01';"
                    )
                    cur.execute(
                        "ALTER TABLE violations ADD COLUMN IF NOT EXISTS camera_name VARCHAR(100) DEFAULT 'Khu vực chính';"
                    )
                    cur.execute(
                        "ALTER TABLE violations ADD COLUMN IF NOT EXISTS status VARCHAR(30) DEFAULT 'Pending';"
                    )
                    cur.execute(
                        "ALTER TABLE violations ADD COLUMN IF NOT EXISTS notes TEXT DEFAULT '';"
                    )
                    cur.execute(
                        "ALTER TABLE violations ADD COLUMN IF NOT EXISTS video_url VARCHAR(255) DEFAULT '';"
                    )
                    cur.execute(
                        "ALTER TABLE violations ADD COLUMN IF NOT EXISTS norm_x REAL DEFAULT 0.5;"
                    )
                    cur.execute(
                        "ALTER TABLE violations ADD COLUMN IF NOT EXISTS norm_y REAL DEFAULT 0.5;"
                    )
                    cur.execute(
                        "ALTER TABLE violations ADD COLUMN IF NOT EXISTS updated_by_id VARCHAR(50);"
                    )
                    cur.execute(
                        "ALTER TABLE violations ADD COLUMN IF NOT EXISTS updated_by_username VARCHAR(80);"
                    )
                    cur.execute(
                        "ALTER TABLE violations ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP WITH TIME ZONE;"
                    )
                    # Tạo B-Tree Indexes để tối ưu hóa truy vấn lọc và thống kê
                    cur.execute(
                        "CREATE INDEX IF NOT EXISTS idx_violations_timestamp ON violations (timestamp DESC);"
                    )
                    cur.execute(
                        "CREATE INDEX IF NOT EXISTS idx_violations_camera_ts ON violations (camera_id, timestamp DESC);"
                    )
                    cur.execute(
                        "CREATE INDEX IF NOT EXISTS idx_violations_type ON violations (type);"
                    )
                    cur.execute(
                        "CREATE INDEX IF NOT EXISTS idx_violations_status ON violations (status);"
                    )
                    conn.commit()
            self.use_db = True
            logger.info("Đã khởi tạo thành công bảng violations và 4 chỉ mục B-Tree trong PostgreSQL.")
        except Exception as e:
            self.use_db = False
            logger.error(f"Lỗi khởi tạo bảng violations trong PostgreSQL: {e}")

    def add_violation(
        self,
        violation_type: str,
        confidence: float,
        snapshot_url: str = "",
        camera_id: str = "CAM-01",
        camera_name: str = "Khu vực chính",
        video_url: str = "",
        norm_x: float = 0.5,
        norm_y: float = 0.5,
    ) -> Dict[str, Any]:
        """Thêm sự kiện vi phạm mới kèm định danh nguồn Camera, tọa độ không gian chuẩn hóa và trạng thái mặc định."""
        now = datetime.now()
        event_id = f"VIO-{int(time.time() * 1000)}-{uuid.uuid4().hex[:8].upper()}"
        safe_nx = round(max(0.05, min(0.95, float(norm_x))), 3)
        safe_ny = round(max(0.05, min(0.95, float(norm_y))), 3)
        event = {
            "id": event_id,
            "timestamp": now.isoformat(),
            "type": violation_type,
            "label": get_violation_vietnamese_label(violation_type),
            "confidence": round(float(confidence), 2),
            "snapshot_url": snapshot_url,
            "video_url": video_url or "",
            "norm_x": safe_nx,
            "norm_y": safe_ny,
            "camera_id": camera_id or "CAM-01",
            "camera_name": camera_name or "Khu vực chính",
            "status": "Pending",
            "notes": "",
        }

        with self._lock:
            self.memory_violations.insert(0, event)
            if len(self.memory_violations) > 1000:
                self.memory_violations.pop()

        if self.use_db:
            try:
                with self._connection_scope() as conn:
                    with conn.cursor() as cur:
                        cur.execute(
                            """
                            INSERT INTO violations
                            (id, timestamp, type, confidence, snapshot_url, video_url, norm_x, norm_y, camera_id, camera_name, status, notes)
                            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                            """,
                            (
                                event_id,
                                now,
                                violation_type,
                                confidence,
                                snapshot_url,
                                video_url or "",
                                safe_nx,
                                safe_ny,
                                event["camera_id"],
                                event["camera_name"],
                                "Pending",
                                "",
                            ),
                        )
                        conn.commit()
            except Exception as e:
                logger.error(f"Lỗi khi thêm vi phạm vào Postgres: {e}")
        return event

    def update_violation_video_url(self, violation_id: str, video_url: str) -> None:
        """Cập nhật đường dẫn đoạn băng bằng chứng DVR 6s sau khi thu hoàn tất 3s hậu sự cố."""
        with self._lock:
            for item in self.memory_violations:
                if item.get("id") == violation_id:
                    item["video_url"] = video_url
                    break

        if self.use_db:
            try:
                with self._connection_scope() as conn:
                    with conn.cursor() as cur:
                        cur.execute(
                            "UPDATE violations SET video_url = %s WHERE id = %s",
                            (video_url, violation_id),
                        )
                        conn.commit()
            except Exception as e:
                logger.error(f"Lỗi cập nhật video_url cho vi phạm {violation_id}: {e}")

    def get_violations(
        self,
        limit: int = 50,
        camera_id: Optional[str] = None,
        violation_type: Optional[str] = None,
        status: Optional[str] = None,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        """Lấy danh sách các sự kiện vi phạm (hỗ trợ lọc theo camera_id, loại lỗi, trạng thái và phân trang)."""
        safe_limit = max(1, min(int(limit), 1000))
        safe_offset = max(0, int(offset))

        if self.use_db:
            try:
                with self._connection_scope() as conn:
                    with conn.cursor(cursor_factory=RealDictCursor) as cur:
                        clauses = []
                        params: List[Any] = []
                        if camera_id and camera_id.lower() != "all":
                            clauses.append("camera_id = %s")
                            params.append(camera_id)
                        if violation_type and violation_type.lower() != "all":
                            clauses.append("type = %s")
                            params.append(violation_type)
                        if status and status.lower() != "all":
                            clauses.append("COALESCE(status, 'Pending') = %s")
                            params.append(status)

                        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
                        query = f"""
                            SELECT id, timestamp, type, confidence, snapshot_url,
                                   COALESCE(video_url, '') AS video_url,
                                   COALESCE(norm_x, 0.5) AS norm_x,
                                   COALESCE(norm_y, 0.5) AS norm_y,
                                   camera_id, camera_name,
                                   COALESCE(status, 'Pending') AS status, COALESCE(notes, '') AS notes,
                                   updated_by_id, updated_by_username, updated_at
                            FROM violations
                            {where_sql}
                            ORDER BY timestamp DESC
                            LIMIT %s OFFSET %s
                        """
                        params.extend([safe_limit, safe_offset])
                        cur.execute(query, tuple(params))
                        rows = cur.fetchall()
                        results = []
                        for row in rows:
                            results.append({
                                "id": row["id"],
                                "timestamp": row["timestamp"].isoformat(),
                                "type": row["type"],
                                "label": get_violation_vietnamese_label(row["type"]),
                                "confidence": round(float(row["confidence"]), 2),
                                "snapshot_url": row.get("snapshot_url", "") or "",
                                "video_url": row.get("video_url", "") or "",
                                "norm_x": round(float(row.get("norm_x", 0.5) or 0.5), 3),
                                "norm_y": round(float(row.get("norm_y", 0.5) or 0.5), 3),
                                "camera_id": row.get("camera_id") or "CAM-01",
                                "camera_name": row.get("camera_name") or "Khu vực chính",
                                "status": row.get("status") or "Pending",
                                "notes": row.get("notes") or "",
                                "updated_by_id": row.get("updated_by_id"),
                                "updated_by_username": row.get("updated_by_username"),
                                "updated_at": row["updated_at"].isoformat() if row.get("updated_at") else None,
                            })
                        return results
            except Exception as e:
                logger.error(f"Lỗi khi đọc danh sách vi phạm từ Postgres: {e}")

        with self._lock:
            items = list(self.memory_violations)

        if camera_id and camera_id.lower() != "all":
            items = [it for it in items if it.get("camera_id", "CAM-01") == camera_id]
        if violation_type and violation_type.lower() != "all":
            items = [it for it in items if it.get("type", "") == violation_type]
        if status and status.lower() != "all":
            items = [it for it in items if it.get("status", "Pending") == status]

        sliced = items[safe_offset : safe_offset + safe_limit]
        return [
            {
                **item,
                "label": item.get("label") or get_violation_vietnamese_label(item.get("type", "")),
                "video_url": item.get("video_url") or "",
                "norm_x": round(float(item.get("norm_x", 0.5) or 0.5), 3),
                "norm_y": round(float(item.get("norm_y", 0.5) or 0.5), 3),
                "camera_id": item.get("camera_id") or "CAM-01",
                "camera_name": item.get("camera_name") or "Khu vực chính",
                "status": item.get("status") or "Pending",
                "notes": item.get("notes") or "",
                "updated_by_id": item.get("updated_by_id"),
                "updated_by_username": item.get("updated_by_username"),
                "updated_at": item.get("updated_at"),
            }
            for item in sliced
        ]

    def get_violation_by_id(self, violation_id: str) -> Optional[Dict[str, Any]]:
        """Tìm chi tiết một bản ghi vi phạm theo ID (phục vụ truy vết trạng thái cũ cho Audit Log)."""
        if self.use_db:
            try:
                with self._connection_scope() as conn:
                    with conn.cursor(cursor_factory=RealDictCursor) as cur:
                        cur.execute(
                            """
                            SELECT id, timestamp, type, confidence, snapshot_url,
                                   COALESCE(video_url, '') AS video_url,
                                   COALESCE(norm_x, 0.5) AS norm_x,
                                   COALESCE(norm_y, 0.5) AS norm_y,
                                   camera_id, camera_name,
                                   COALESCE(status, 'Pending') AS status, COALESCE(notes, '') AS notes,
                                   updated_by_id, updated_by_username, updated_at
                            FROM violations
                            WHERE id = %s
                            LIMIT 1
                            """,
                            (violation_id,),
                        )
                        row = cur.fetchone()
                        if row:
                            return {
                                "id": row["id"],
                                "timestamp": row["timestamp"].isoformat(),
                                "type": row["type"],
                                "label": get_violation_vietnamese_label(row["type"]),
                                "confidence": round(float(row["confidence"]), 2),
                                "snapshot_url": row.get("snapshot_url", "") or "",
                                "video_url": row.get("video_url", "") or "",
                                "norm_x": round(float(row.get("norm_x", 0.5) or 0.5), 3),
                                "norm_y": round(float(row.get("norm_y", 0.5) or 0.5), 3),
                                "camera_id": row.get("camera_id") or "CAM-01",
                                "camera_name": row.get("camera_name") or "Khu vực chính",
                                "status": row.get("status") or "Pending",
                                "notes": row.get("notes") or "",
                                "updated_by_id": row.get("updated_by_id"),
                                "updated_by_username": row.get("updated_by_username"),
                                "updated_at": row["updated_at"].isoformat() if row.get("updated_at") else None,
                            }
            except Exception as e:
                logger.error(f"Lỗi tìm vi phạm {violation_id} từ Postgres: {e}")

        with self._lock:
            for item in self.memory_violations:
                if item.get("id") == violation_id:
                    return dict(item)
        return None

    def update_violation_status(
        self,
        violation_id: str,
        status: str,
        notes: str = "",
        updated_by_id: Optional[str] = None,
        updated_by_username: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """Cập nhật trạng thái xử lý của một bản ghi vi phạm kèm định danh cán bộ thao tác (UC-06)."""
        now_utc = datetime.now(timezone.utc)
        now_iso = now_utc.isoformat()
        updated_record: Optional[Dict[str, Any]] = None
        with self._lock:
            for item in self.memory_violations:
                if item.get("id") == violation_id:
                    item["status"] = status
                    item["notes"] = notes
                    item["updated_by_id"] = updated_by_id
                    item["updated_by_username"] = updated_by_username
                    item["updated_at"] = now_iso
                    updated_record = dict(item)
                    break

        if self.use_db:
            try:
                with self._connection_scope() as conn:
                    with conn.cursor(cursor_factory=RealDictCursor) as cur:
                        cur.execute(
                            """
                            UPDATE violations
                            SET status = %s,
                                notes = %s,
                                updated_by_id = %s,
                                updated_by_username = %s,
                                updated_at = %s
                            WHERE id = %s
                            RETURNING id, timestamp, type, confidence, snapshot_url,
                                      COALESCE(video_url, '') AS video_url,
                                      COALESCE(norm_x, 0.5) AS norm_x,
                                      COALESCE(norm_y, 0.5) AS norm_y,
                                      camera_id, camera_name, status, notes,
                                      updated_by_id, updated_by_username, updated_at
                            """,
                            (status, notes, updated_by_id, updated_by_username, now_utc, violation_id),
                        )
                        row = cur.fetchone()
                        conn.commit()
                        if row:
                            updated_record = {
                                "id": row["id"],
                                "timestamp": row["timestamp"].isoformat(),
                                "type": row["type"],
                                "label": get_violation_vietnamese_label(row["type"]),
                                "confidence": round(float(row["confidence"]), 2),
                                "snapshot_url": row.get("snapshot_url", "") or "",
                                "video_url": row.get("video_url", "") or "",
                                "norm_x": round(float(row.get("norm_x", 0.5) or 0.5), 3),
                                "norm_y": round(float(row.get("norm_y", 0.5) or 0.5), 3),
                                "camera_id": row.get("camera_id") or "CAM-01",
                                "camera_name": row.get("camera_name") or "Khu vực chính",
                                "status": row.get("status") or "Pending",
                                "notes": row.get("notes") or "",
                                "updated_by_id": row.get("updated_by_id"),
                                "updated_by_username": row.get("updated_by_username"),
                                "updated_at": row["updated_at"].isoformat() if row.get("updated_at") else None,
                            }
            except Exception as e:
                logger.error(f"Lỗi khi cập nhật trạng thái vi phạm {violation_id} trong Postgres: {e}")

        return updated_record

    def get_stats(self) -> Dict[str, Any]:
        """Tính toán thống kê hoạt động giám sát (loại trừ các bản ghi False Positive)."""
        class_stats: Dict[str, int] = {cls: 0 for cls in UNSAFE_CLASSES}
        category_stats = {"violation": 0, "hazard": 0, "notice": 0}

        def categorize(vtype: str) -> str:
            vt = vtype.lower()
            if (
                vt
                in {
                    "no-helmet",
                    "no-vest",
                    "on_scaffold_no_harness",
                    "zone_intrusion",
                    "fire_smoke_detected",
                    "zone_overcrowding",
                }
                or "fall" in vt
            ):
                return "violation"
            elif vt.startswith("relation_") or vt in {
                "tool_drop_hazard",
                "on_scaffold_unhooked",
                "phone_usage_hazard",
            }:
                return "hazard"
            else:
                return "notice"

        if self.use_db:
            try:
                with self._connection_scope() as conn:
                    with conn.cursor() as cur:
                        cur.execute(
                            "SELECT COUNT(*) FROM violations WHERE COALESCE(status, 'Pending') != 'False Positive'"
                        )
                        total = cur.fetchone()[0]

                        cur.execute(
                            """
                            SELECT type, COUNT(*)
                            FROM violations
                            WHERE COALESCE(status, 'Pending') != 'False Positive'
                            GROUP BY type
                            """
                        )
                        rows = cur.fetchall()
                        for v_type, count in rows:
                            class_stats[v_type] = count
                            cat = categorize(v_type)
                            category_stats[cat] += count

                        cur.execute(
                            """
                            SELECT COUNT(*)
                            FROM violations
                            WHERE timestamp >= CURRENT_DATE
                              AND COALESCE(status, 'Pending') != 'False Positive'
                            """
                        )
                        violations_today = cur.fetchone()[0]

                compliance_rate = (
                    100.0 if violations_today == 0 else max(50.0, 100.0 - (violations_today * 0.5))
                )
                return {
                    "total_violations": total,
                    "compliance_rate": round(compliance_rate, 1),
                    "alert_count": total,
                    "violations_today": violations_today,
                    "class_stats": class_stats,
                    "category_stats": category_stats,
                }
            except Exception as e:
                logger.error(f"Lỗi khi lấy thống kê từ Postgres: {e}")

        today_date = datetime.now().date()
        with self._lock:
            active_items = [
                it for it in self.memory_violations if it.get("status", "Pending") != "False Positive"
            ]

        total = len(active_items)
        violations_today = 0
        for item in active_items:
            v_type = item.get("type", "")
            class_stats[v_type] = class_stats.get(v_type, 0) + 1
            cat = categorize(v_type)
            category_stats[cat] += 1
            try:
                dt = datetime.fromisoformat(str(item.get("timestamp", "")).replace("Z", "+00:00"))
                if dt.tzinfo is not None:
                    dt = dt.astimezone().replace(tzinfo=None)
                if dt.date() == today_date:
                    violations_today += 1
            except Exception:
                violations_today += 1

        compliance_rate = (
            100.0 if violations_today == 0 else max(50.0, 100.0 - (violations_today * 0.5))
        )
        return {
            "total_violations": total,
            "compliance_rate": round(compliance_rate, 1),
            "alert_count": total,
            "violations_today": violations_today,
            "class_stats": class_stats,
            "category_stats": category_stats,
        }

    def clear(self) -> int:
        """Xóa sạch lịch sử vi phạm trong CSDL và dọn dẹp ảnh snapshot mồ côi. Trả về số bản ghi đã xóa."""
        with self._lock:
            deleted_count = len(self.memory_violations)
            self.memory_violations = []
        if self.use_db:
            try:
                with self._connection_scope() as conn:
                    with conn.cursor() as cur:
                        cur.execute("SELECT COUNT(*) FROM violations;")
                        deleted_count = int(cur.fetchone()[0])
                        cur.execute("TRUNCATE TABLE violations;")
                        conn.commit()
            except Exception as e:
                logger.error(f"Lỗi khi xóa bảng violations: {e}")

        # Dọn dẹp các tệp ảnh snapshot và băng DVR trong thư mục SNAPSHOT_BASE_DIR để tránh tệp mồ côi
        if os.path.exists(SNAPSHOT_BASE_DIR):
            for root_dir, _, files in os.walk(SNAPSHOT_BASE_DIR):
                for fname in files:
                    if fname.lower().endswith((".jpg", ".jpeg", ".png", ".webp", ".webm", ".mp4")):
                        try:
                            os.remove(os.path.join(root_dir, fname))
                        except OSError:
                            pass
        return deleted_count

    def get_spatial_analytics(
        self,
        camera_id: Optional[str] = None,
        period: str = "all",
    ) -> Dict[str, Any]:
        """Tổng hợp dữ liệu Bản đồ Nhiệt Rủi ro Không gian (Spatial Risk Heatmap), xu hướng ca trực và bảng xếp hạng kênh."""
        records = self.get_violations(limit=1000)
        active_records = [r for r in records if r.get("status") != "False Positive"]

        now = datetime.now()
        filtered_by_period = []
        for item in active_records:
            if period == "all":
                filtered_by_period.append(item)
                continue
            try:
                dt = datetime.fromisoformat(str(item.get("timestamp", "")).replace("Z", "+00:00"))
                if dt.tzinfo is not None:
                    dt = dt.astimezone().replace(tzinfo=None)
                delta_days = (now - dt).total_seconds() / 86400.0
                if period == "today" and dt.date() == now.date():
                    filtered_by_period.append(item)
                elif period == "week" and delta_days <= 7.0:
                    filtered_by_period.append(item)
                elif period == "month" and delta_days <= 30.0:
                    filtered_by_period.append(item)
            except Exception:
                filtered_by_period.append(item)

        target_records = [
            r
            for r in filtered_by_period
            if not camera_id or camera_id.lower() == "all" or r.get("camera_id") == camera_id
        ]

        # 1. Điểm nóng Bản đồ nhiệt (Spatial Heatmap Points)
        heatmap_points = []
        for idx, rec in enumerate(target_records):
            nx = float(rec.get("norm_x", 0.5) or 0.5)
            ny = float(rec.get("norm_y", 0.5) or 0.5)
            # Nếu là bản ghi cũ có tọa độ mặc định (0.5, 0.5), phân tán nhẹ theo hash ID để hiển thị trực quan
            if abs(nx - 0.5) < 0.002 and abs(ny - 0.5) < 0.002:
                h_val = hash(str(rec.get("id", idx)))
                nx = round(0.22 + ((h_val & 0xFF) / 255.0) * 0.56, 3)
                ny = round(0.28 + (((h_val >> 8) & 0xFF) / 255.0) * 0.52, 3)

            vtype = str(rec.get("type", ""))
            weight = 1.0
            if vtype in {"fall_detected", "fire_smoke_detected", "on_scaffold_no_harness", "zone_overcrowding"}:
                weight = 1.65
            elif vtype in {"no-helmet", "no-vest", "zone_intrusion"} or "collision" in vtype:
                weight = 1.25

            heatmap_points.append({
                "id": rec.get("id", f"pt-{idx}"),
                "x": nx,
                "y": ny,
                "weight": round(weight * float(rec.get("confidence", 0.85)), 2),
                "type": vtype,
                "label": rec.get("label") or get_violation_vietnamese_label(vtype),
                "camera_id": rec.get("camera_id", "CAM-01"),
                "camera_name": rec.get("camera_name", "Khu vực chính"),
                "timestamp": rec.get("timestamp", ""),
                "confidence": rec.get("confidence", 0.85),
                "snapshot_url": rec.get("snapshot_url", ""),
                "video_url": rec.get("video_url", ""),
            })

        # 2. Phân bố theo Ca làm việc & Khung giờ
        shift_stats = [
            {"shift": "Ca Sáng (06:00 - 14:00)", "code": "morning", "count": 0, "critical": 0},
            {"shift": "Ca Chiều (14:00 - 22:00)", "code": "afternoon", "count": 0, "critical": 0},
            {"shift": "Ca Đêm (22:00 - 06:00)", "code": "night", "count": 0, "critical": 0},
        ]
        hourly_buckets = {h: 0 for h in range(24)}

        for rec in target_records:
            hour = 9
            try:
                dt = datetime.fromisoformat(str(rec.get("timestamp", "")).replace("Z", "+00:00"))
                if dt.tzinfo is not None:
                    dt = dt.astimezone().replace(tzinfo=None)
                hour = dt.hour
            except Exception:
                pass
            hourly_buckets[hour] = hourly_buckets.get(hour, 0) + 1
            is_crit = str(rec.get("type", "")) in {
                "no-helmet", "no-vest", "fall_detected", "fire_smoke_detected",
                "zone_intrusion", "zone_overcrowding", "on_scaffold_no_harness",
            }
            if 6 <= hour < 14:
                shift_stats[0]["count"] += 1
                if is_crit:
                    shift_stats[0]["critical"] += 1
            elif 14 <= hour < 22:
                shift_stats[1]["count"] += 1
                if is_crit:
                    shift_stats[1]["critical"] += 1
            else:
                shift_stats[2]["count"] += 1
                if is_crit:
                    shift_stats[2]["critical"] += 1

        # 3. Phân nhóm Nguyên nhân gốc rễ (Root Cause Category Breakdown)
        category_breakdown = [
            {"key": "ppe", "label": "Thiếu Trang Bị PPE (Mũ/Áo/Ủng/Găng/Kính)", "count": 0, "color": "#e11d48"},
            {"key": "zone", "label": "Vùng Cấm & Quá Tải Quân Số", "count": 0, "color": "#d97706"},
            {"key": "height", "label": "Té Ngã, Giàn Giáo & Vật Rơi Trên Cao", "count": 0, "color": "#be123c"},
            {"key": "adv_cv", "label": "Khói/Lửa & Mất Tập Trung (Điện Thoại)", "count": 0, "color": "#2563eb"},
            {"key": "machinery", "label": "Xung Đột & Điểm Mù Xe Cơ Giới (TTC)", "count": 0, "color": "#059669"},
        ]
        for rec in target_records:
            vt = str(rec.get("type", "")).lower()
            if vt.startswith("no-"):
                category_breakdown[0]["count"] += 1
            elif vt in {"zone_intrusion", "zone_overcrowding"}:
                category_breakdown[1]["count"] += 1
            elif vt in {"fall_detected", "on_scaffold_no_harness", "on_scaffold_unhooked", "tool_drop_hazard"}:
                category_breakdown[2]["count"] += 1
            elif vt in {"fire_smoke_detected", "phone_usage_hazard"}:
                category_breakdown[3]["count"] += 1
            else:
                category_breakdown[4]["count"] += 1

        # 4. Bảng xếp hạng an toàn theo từng kênh Camera (Camera Scorecard)
        cam_groups: Dict[str, Dict[str, Any]] = {}
        for rec in filtered_by_period:
            cid = rec.get("camera_id") or "CAM-01"
            cname = rec.get("camera_name") or "Khu vực chính"
            entry = cam_groups.setdefault(
                cid,
                {
                    "camera_id": cid,
                    "camera_name": cname,
                    "total_violations": 0,
                    "pending_count": 0,
                    "resolved_count": 0,
                    "dvr_clips_count": 0,
                    "type_counts": {},
                },
            )
            entry["total_violations"] += 1
            if rec.get("status", "Pending") == "Pending":
                entry["pending_count"] += 1
            else:
                entry["resolved_count"] += 1
            if rec.get("video_url"):
                entry["dvr_clips_count"] += 1
            vt = rec.get("type", "no-helmet")
            entry["type_counts"][vt] = entry["type_counts"].get(vt, 0) + 1

        camera_scorecard = []
        for cid, info in sorted(cam_groups.items()):
            top_v = "Không có"
            if info["type_counts"]:
                top_key = max(info["type_counts"].items(), key=lambda kv: kv[1])[0]
                top_v = get_violation_vietnamese_label(top_key)
            comp_score = round(max(45.0, 100.0 - info["total_violations"] * 1.4), 1)
            camera_scorecard.append({
                "camera_id": cid,
                "camera_name": info["camera_name"],
                "total_violations": info["total_violations"],
                "pending_count": info["pending_count"],
                "resolved_count": info["resolved_count"],
                "dvr_clips_count": info["dvr_clips_count"],
                "compliance_score": comp_score,
                "top_violation": top_v,
            })

        return {
            "status": "success",
            "total_analyzed": len(target_records),
            "heatmap_points": heatmap_points,
            "shift_stats": shift_stats,
            "hourly_distribution": [
                {"hour": f"{h:02d}:00", "count": hourly_buckets[h]} for h in range(6, 22)
            ],
            "category_breakdown": category_breakdown,
            "camera_scorecard": camera_scorecard,
        }


db = ViolationDB(shared_db_manager=db_manager)
set_report_preview_data_provider(
    lambda: (db.get_violations(limit=500), db.get_stats())
)

# Bộ nhớ đệm (In-Memory Cache) và Registry quản lý các luồng Camera đang hoạt động
_CONFIG_CACHE: Dict[str, Any] = {"data": None, "ts": 0.0}
_STATS_CACHE: Dict[str, Any] = {"data": None, "ts": 0.0}
_POSE_FRAME_COUNTERS: Dict[str, int] = {}
_POSE_CACHE_BY_CAM: Dict[str, List[PoseAnalysisResult]] = {}
_STREAM_HUD_CACHE: Dict[str, Dict[str, Any]] = {}
_ACTIVE_RISK_PREDICTORS: Dict[str, RiskPredictor] = {}


def get_cached_notification_config(ttl: float = 2.0) -> Dict[str, Any]:
    """Lấy cấu hình từ RAM (TTL 2 giây) để không đọc đĩa trên mỗi frame."""
    now = time.time()
    if _CONFIG_CACHE["data"] is None or (now - _CONFIG_CACHE["ts"]) > ttl:
        _CONFIG_CACHE["data"] = load_notification_config()
        _CONFIG_CACHE["ts"] = now
    return _CONFIG_CACHE["data"]


def invalidate_runtime_caches() -> None:
    """Làm mới bộ nhớ đệm khi có thay đổi cấu hình hoặc ghi nhận vi phạm mới."""
    _CONFIG_CACHE["ts"] = 0.0
    _STATS_CACHE["ts"] = 0.0


def get_cached_stats(ttl: float = 2.0) -> Dict[str, Any]:
    """Lấy thống kê từ RAM (TTL 2 giây) phục vụ truyền tải WebSocket tốc độ cao."""
    now = time.time()
    if _STATS_CACHE["data"] is None or (now - _STATS_CACHE["ts"]) > ttl:
        _STATS_CACHE["data"] = db.get_stats()
        _STATS_CACHE["ts"] = now
    return _STATS_CACHE["data"]


# REST Endpoints
@app.get("/api/health")
def health_check():
    """Kiểm tra trạng thái hoạt động của máy chủ API và hạ tầng lưu trữ."""
    return {
        "status": "ok",
        "auth_required": is_auth_required(),
        "database": "postgresql" if db_manager.use_db else "memory",
    }


@app.get("/api/stats", response_model=SystemStats)
def get_stats(_: UserOut = Depends(get_current_user)):
    """Lấy dữ liệu thống kê giám sát an toàn lao động."""
    return db.get_stats()


@app.get("/api/violations", response_model=List[ViolationEvent])
def get_violations(
    limit: int = Query(50, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    camera_id: Optional[str] = None,
    violation_type: Optional[str] = None,
    status: Optional[str] = None,
    _: UserOut = Depends(get_current_user),
):
    """Lấy danh sách các sự kiện vi phạm (hỗ trợ lọc theo camera, loại vi phạm, trạng thái và phân trang)."""
    return db.get_violations(
        limit=limit,
        camera_id=camera_id,
        violation_type=violation_type,
        status=status,
        offset=offset,
    )


@app.patch("/api/violations/{violation_id}/status", response_model=ViolationEvent)
def update_violation_status_endpoint(
    violation_id: str,
    payload: ViolationStatusUpdateModel,
    request: Request,
    current_user: UserOut = Depends(require_roles(Role.ADMIN, Role.SAFETY_OFFICER)),
):
    """Cập nhật trạng thái xử lý của một sự cố vi phạm (UC-06: Admin & Cán bộ An toàn)."""
    if payload.status not in VALID_VIOLATION_STATUSES:
        raise HTTPException(
            status_code=400,
            detail=f"Trạng thái không hợp lệ. Chỉ chấp nhận: {sorted(VALID_VIOLATION_STATUSES)}",
        )
    before = db.get_violation_by_id(violation_id)
    updated = db.update_violation_status(
        violation_id=violation_id,
        status=payload.status,
        notes=payload.notes or "",
        updated_by_id=current_user.id,
        updated_by_username=current_user.username,
    )
    if not updated:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy bản ghi vi phạm {violation_id}")

    audit_service.record(
        action=AuditAction.VIOLATION_STATUS_UPDATED,
        resource_type="violation",
        resource_id=violation_id,
        actor_id=current_user.id,
        actor_username=current_user.username,
        actor_role=current_user.role.value,
        status=AuditStatus.SUCCESS,
        ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
        old_value={
            "status": before.get("status") if before else None,
            "notes": before.get("notes") if before else "",
        },
        new_value={"status": updated["status"], "notes": updated["notes"]},
        details=(
            f"Cập nhật trạng thái vi phạm {violation_id} từ "
            f"{before.get('status') if before else 'Pending'} sang {updated['status']}."
        ),
    )
    invalidate_runtime_caches()
    return updated


@app.delete("/api/violations")
def clear_violations(
    request: Request,
    admin_user: UserOut = Depends(require_roles(Role.ADMIN)),
):
    """Xóa toàn bộ lịch sử cảnh báo vi phạm (Chỉ Quản trị viên; không xóa bảng audit_logs)."""
    deleted_count = db.clear()
    invalidate_runtime_caches()
    audit_service.record(
        action=AuditAction.VIOLATIONS_CLEARED,
        resource_type="violation",
        resource_id="ALL",
        actor_id=admin_user.id,
        actor_username=admin_user.username,
        actor_role=admin_user.role.value,
        status=AuditStatus.SUCCESS,
        ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
        old_value={"total_violations": deleted_count},
        new_value={"total_violations": 0},
        details=f"Quản trị viên đã xóa sạch {deleted_count} bản ghi vi phạm và ảnh/DVR đính kèm.",
    )
    return {"status": "success", "message": "Đã xóa sạch lịch sử vi phạm.", "deleted_count": deleted_count}


@app.get("/api/reports/export")
def export_report(
    request: Request,
    period: str = "today",
    format: str = "excel",
    current_user: UserOut = Depends(get_current_user),
):
    """Xuất báo cáo vi phạm an toàn lao động kèm ảnh minh chứng (.xlsx, .zip hoặc .csv)."""
    safe_period = period if period in {"today", "week", "month", "all"} else "all"
    safe_format = format if format in {"excel", "zip", "csv"} else "excel"
    violations = db.get_violations(limit=5000)
    stats = db.get_stats()
    result = generate_violation_report(violations, stats, period=safe_period, file_format=safe_format)
    file_path = result["file_path"]
    filename = result["filename"]

    if not os.path.exists(file_path):
        raise HTTPException(status_code=500, detail="Không thể tạo tệp báo cáo")

    audit_service.record(
        action=AuditAction.REPORT_EXPORTED,
        resource_type="report",
        resource_id=filename,
        actor_id=current_user.id,
        actor_username=current_user.username,
        actor_role=current_user.role.value,
        status=AuditStatus.SUCCESS,
        ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
        new_value={"period": safe_period, "format": safe_format, "filename": filename},
        details=f"Xuất báo cáo an toàn kỳ '{safe_period}' định dạng {safe_format.upper()}.",
    )

    lower_name = filename.lower()
    if lower_name.endswith(".xlsx"):
        media_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    elif lower_name.endswith(".zip"):
        media_type = "application/zip"
    else:
        media_type = "text/csv"
    return FileResponse(file_path, filename=filename, media_type=media_type)


@app.get("/api/settings/notifications", response_model=NotificationSettingsModel)
def get_notification_settings(_: UserOut = Depends(get_current_user)):
    """Lấy cấu hình thông báo hiện tại (che dấu các khóa bí mật)."""
    return load_notification_config(mask_secrets=True)


@app.post("/api/settings/notifications")
def update_notification_settings(
    settings: NotificationSettingsModel,
    request: Request,
    admin_user: UserOut = Depends(require_roles(Role.ADMIN)),
):
    """Cập nhật cấu hình quy tắc PPE, tính năng AI và thông báo Telegram / Webhook (Chỉ Admin)."""
    old_cfg = load_notification_config(mask_secrets=True)
    payload = settings.model_dump() if hasattr(settings, "model_dump") else settings.dict()
    success = save_notification_config(payload)
    invalidate_runtime_caches()
    if success:
        fresh_cfg = load_notification_config(mask_secrets=False)
        whatif_auditor.set_api_key(fresh_cfg.get("gemini_api_key", ""))
        physics_simulator.is_enabled = bool(
            fresh_cfg.get("advanced_features", {}).get("physics_simulation_enabled", True)
        )

    ppe_changed = old_cfg.get("active_rules") != payload.get("active_rules")
    action_type = (
        AuditAction.PPE_RULES_UPDATED
        if ppe_changed and old_cfg.get("telegram_enabled") == payload.get("telegram_enabled")
        else AuditAction.NOTIFICATION_SETTINGS_UPDATED
    )
    audit_service.record(
        action=action_type,
        resource_type="setting",
        resource_id="configs/settings.json",
        actor_id=admin_user.id,
        actor_username=admin_user.username,
        actor_role=admin_user.role.value,
        status=AuditStatus.SUCCESS if success else AuditStatus.FAILED,
        ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
        old_value=old_cfg,
        new_value=payload,
        details=(
            "Cập nhật quy tắc kiểm tra trang bị bảo hộ PPE."
            if action_type == AuditAction.PPE_RULES_UPDATED
            else "Cập nhật cấu hình kênh cảnh báo và tính năng AI."
        ),
    )

    if success:
        return {"status": "success", "message": "Đã lưu cấu hình thông báo mới."}
    return {"status": "error", "message": "Lỗi khi lưu cấu hình."}


@app.post("/api/settings/notifications/test-telegram")
def test_telegram_notification(
    request: Request,
    req: Optional[TelegramTestRequest] = None,
    admin_user: UserOut = Depends(require_roles(Role.ADMIN)),
):
    """Kiểm tra kết nối và gửi tin nhắn thử nghiệm tới Telegram Bot (Chỉ Admin)."""
    token = req.token if req else None
    chat_id = req.chat_id if req else None
    success, message = send_test_telegram(token=token, chat_id=chat_id)

    audit_service.record(
        action=AuditAction.TELEGRAM_TEST_SENT,
        resource_type="setting",
        resource_id="telegram",
        actor_id=admin_user.id,
        actor_username=admin_user.username,
        actor_role=admin_user.role.value,
        status=AuditStatus.SUCCESS if success else AuditStatus.FAILED,
        ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
        new_value={"chat_id": chat_id or "(from_config)", "result": message},
        details=f"Kiểm thử gửi tin nhắn Telegram: {message}",
    )
    if success:
        return {"status": "success", "message": message}
    return {"status": "error", "message": message}


# API Quản lý Vùng Nguy hiểm Ảo (Geofencing Zones) & Đánh giá Rủi ro
@app.get("/api/zones")
def get_zones(_: UserOut = Depends(get_current_user)):
    """Lấy danh sách các vùng nguy hiểm đang được cấu hình."""
    return {"status": "success", "zones": [z.to_dict() for z in zone_manager.list_zones()]}


@app.post("/api/zones")
def add_or_update_zone(
    zone_req: ZoneModel,
    request: Request,
    admin_user: UserOut = Depends(require_roles(Role.ADMIN)),
):
    """Thêm hoặc cập nhật một vùng nguy hiểm ảo (Chỉ Admin)."""
    if len(zone_req.points) < 3:
        raise HTTPException(status_code=400, detail="Đa giác vùng nguy hiểm phải có ít nhất 3 đỉnh.")
    existing = zone_manager.get_zone(zone_req.zone_id)
    old_zone = existing.to_dict() if existing else None

    data = zone_req.model_dump() if hasattr(zone_req, "model_dump") else zone_req.dict()
    new_zone = SafetyZone.from_dict(data)
    zone_manager.add_zone(new_zone)
    zone_manager.save_to_file("configs/zones.json")

    audit_service.record(
        action=AuditAction.ZONE_SAVED,
        resource_type="zone",
        resource_id=new_zone.zone_id,
        actor_id=admin_user.id,
        actor_username=admin_user.username,
        actor_role=admin_user.role.value,
        status=AuditStatus.SUCCESS,
        ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
        old_value=old_zone,
        new_value=new_zone.to_dict(),
        details=f"Lưu vùng nguy hiểm '{new_zone.name}' ({new_zone.zone_id}) cho kênh {new_zone.camera_id}.",
    )
    return {"status": "success", "zone": new_zone.to_dict()}


@app.delete("/api/zones/{zone_id}")
def delete_zone(
    zone_id: str,
    request: Request,
    admin_user: UserOut = Depends(require_roles(Role.ADMIN)),
):
    """Xóa một vùng nguy hiểm ảo (Chỉ Admin)."""
    existing = zone_manager.get_zone(zone_id)
    old_zone = existing.to_dict() if existing else None
    removed = zone_manager.remove_zone(zone_id)
    if removed:
        zone_manager.save_to_file("configs/zones.json")
        audit_service.record(
            action=AuditAction.ZONE_DELETED,
            resource_type="zone",
            resource_id=zone_id,
            actor_id=admin_user.id,
            actor_username=admin_user.username,
            actor_role=admin_user.role.value,
            status=AuditStatus.SUCCESS,
            ip_address=get_client_ip(request),
            user_agent=get_user_agent(request),
            old_value=old_zone,
            details=f"Xóa vùng nguy hiểm {zone_id}.",
        )
        return {"status": "success", "message": f"Đã xóa vùng {zone_id}"}
    return {"status": "error", "message": "Không tìm thấy vùng cần xóa"}


@app.patch("/api/zones/{zone_id}/toggle")
def toggle_zone_active(
    zone_id: str,
    request: Request,
    admin_user: UserOut = Depends(require_roles(Role.ADMIN)),
):
    """Bật/tắt nhanh trạng thái kích hoạt giám sát của một vùng nguy hiểm (Chỉ Admin)."""
    z = zone_manager.get_zone(zone_id)
    if z is None:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy vùng {zone_id}")
    old_active = z.is_active
    z.is_active = not z.is_active
    zone_manager.save_to_file("configs/zones.json")

    audit_service.record(
        action=AuditAction.ZONE_TOGGLED,
        resource_type="zone",
        resource_id=zone_id,
        actor_id=admin_user.id,
        actor_username=admin_user.username,
        actor_role=admin_user.role.value,
        status=AuditStatus.SUCCESS,
        ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
        old_value={"is_active": old_active},
        new_value={"is_active": z.is_active},
        details=f"{'Kích hoạt' if z.is_active else 'Tạm tắt'} vùng nguy hiểm '{z.name}' ({zone_id}).",
    )
    return {"status": "success", "zone": z.to_dict()}


@app.get("/api/cameras/{camera_id}/reference-frame")
def get_camera_reference_frame(
    camera_id: str,
    source: Optional[str] = None,
    _: UserOut = Depends(get_current_user),
):
    """Lấy khung hình tham chiếu kích thước chuẩn 960x540 cho Trình Vẽ Vùng Đa Giác & Bản Đồ Nhiệt."""
    frame = dvr_recorder.get_latest_frame(camera_id)

    if frame is None and source:
        allowed_data_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "data"))
        abs_candidate = os.path.abspath(source)
        try:
            is_within_data = os.path.commonpath([abs_candidate, allowed_data_dir]) == allowed_data_dir
        except ValueError:
            is_within_data = False

        if is_within_data and os.path.exists(abs_candidate):
            cap = cv2.VideoCapture(abs_candidate)
            if cap.isOpened():
                cap.set(cv2.CAP_PROP_POS_FRAMES, 12)
                ret, frm = cap.read()
                if not ret:
                    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    ret, frm = cap.read()
                if ret and frm is not None:
                    frame = frm
                cap.release()

    if frame is None:
        sample_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "data", "sample_images"))
        if os.path.exists(sample_dir):
            imgs = sorted([f for f in os.listdir(sample_dir) if f.lower().endswith((".jpg", ".png", ".jpeg"))])
            if imgs:
                frame = cv2.imread(os.path.join(sample_dir, imgs[0]))

    if frame is None:
        frame = np.zeros((540, 960, 3), dtype=np.uint8)
        frame[:] = (22, 30, 46)

    frame_std = cv2.resize(frame, (960, 540), interpolation=cv2.INTER_AREA)
    _, buf = cv2.imencode(".jpg", frame_std, [int(cv2.IMWRITE_JPEG_QUALITY), 82])
    b64 = base64.b64encode(buf).decode("utf-8")
    return {
        "status": "success",
        "camera_id": camera_id,
        "width": 960,
        "height": 540,
        "frame": f"data:image/jpeg;base64,{b64}",
    }


@app.get("/api/analytics/heatmap")
def get_analytics_heatmap(
    camera_id: Optional[str] = Query(None),
    period: str = Query("all"),
    _: UserOut = Depends(get_current_user),
):
    """Lấy dữ liệu phân tích Bản đồ Nhiệt Rủi ro (Spatial Heatmap), xu hướng ca trực và xếp hạng khu vực."""
    analytics = db.get_spatial_analytics(camera_id=camera_id, period=period)
    zones = [
        z.to_dict()
        for z in zone_manager.list_zones()
        if not camera_id or camera_id.lower() == "all" or z.matches_camera(camera_id)
    ]
    analytics["zones"] = zones
    return analytics


@app.get("/api/risk/summary")
def get_risk_summary(_: UserOut = Depends(get_current_user)):
    """Lấy báo cáo tổng hợp các tính năng an toàn dự đoán và WRI thời gian thực từ các luồng Camera."""
    total_workers = 0
    max_wri = 0.0
    for cam_id, hud_state in list(_STREAM_HUD_CACHE.items()):
        assessments = hud_state.get("risk_assessments") or []
        total_workers += len(assessments)
        for r in assessments:
            if r.wri_score > max_wri:
                max_wri = r.wri_score

    return {
        "status": "success",
        "active_zones_count": len([z for z in zone_manager.list_zones() if z.is_active]),
        "active_streams_count": len(_ACTIVE_RISK_PREDICTORS),
        "total_workers": total_workers,
        "max_wri": round(max_wri, 1),
        "features": {
            "pose_estimation": pose_engine.model is not None,
            "danger_geofencing": True,
            "scaffold_monitoring": True,
            "predictive_wri": True,
            "physics_simulation": True,
            "what_if_auditor": True,
        },
    }


# API Mô phỏng Tai nạn & Trợ lý What-If Safety Auditor
@app.post("/api/simulation/what-if")
def generate_what_if_scenario(
    req: WhatIfRequest,
    _: UserOut = Depends(get_current_user),
):
    """Phân tích kịch bản tai nạn What-If (Offline Expert System hoặc Gemini VLM)."""
    try:
        cfg = load_notification_config(mask_secrets=False)
        whatif_auditor.set_api_key(cfg.get("gemini_api_key", ""))
        use_vlm = str(cfg.get("vlm_provider", "offline_expert")).strip().lower() == "gemini"
        scenario = whatif_auditor.generate_scenario(
            violation_type=req.violation_type,
            context_data=req.context_data,
            image_base64=req.image_base64,
            use_vlm=use_vlm,
        )
        return {"status": "success", "scenario": scenario.to_dict()}
    except Exception as e:
        logger.error(f"Lỗi phân tích kịch bản What-If: {e}")
        return {"status": "error", "message": str(e)}


@app.get("/api/simulation/config")
def get_simulation_config(_: UserOut = Depends(get_current_user)):
    """Lấy thông tin cấu hình mô phỏng vật lý và VLM."""
    cfg = load_notification_config()
    adv = cfg.get("advanced_features", {})
    return {
        "physics_simulation_enabled": adv.get("physics_simulation_enabled", True),
        "drop_cone_enabled": adv.get("drop_cone_enabled", True),
        "ghost_fall_enabled": adv.get("ghost_fall_enabled", True),
        "vlm_provider": cfg.get("vlm_provider", "offline_expert"),
        "has_gemini_key": bool(whatif_auditor.gemini_api_key),
    }


@app.post("/api/simulation/config")
def update_simulation_config(
    sim_cfg: SimulationConfigModel,
    request: Request,
    admin_user: UserOut = Depends(require_roles(Role.ADMIN)),
):
    """Cập nhật tham số mô phỏng và khóa API Gemini (Chỉ Admin)."""
    cfg = load_notification_config()
    old_sim_snapshot = {
        "physics_simulation_enabled": cfg.get("advanced_features", {}).get("physics_simulation_enabled", True),
        "drop_cone_enabled": cfg.get("advanced_features", {}).get("drop_cone_enabled", True),
        "ghost_fall_enabled": cfg.get("advanced_features", {}).get("ghost_fall_enabled", True),
        "vlm_provider": cfg.get("vlm_provider", "offline_expert"),
    }
    if "advanced_features" not in cfg:
        cfg["advanced_features"] = {}

    if sim_cfg.physics_simulation_enabled is not None:
        cfg["advanced_features"]["physics_simulation_enabled"] = sim_cfg.physics_simulation_enabled
        physics_simulator.is_enabled = sim_cfg.physics_simulation_enabled

    if sim_cfg.drop_cone_enabled is not None:
        cfg["advanced_features"]["drop_cone_enabled"] = sim_cfg.drop_cone_enabled

    if sim_cfg.ghost_fall_enabled is not None:
        cfg["advanced_features"]["ghost_fall_enabled"] = sim_cfg.ghost_fall_enabled

    if sim_cfg.gemini_api_key is not None:
        cfg["gemini_api_key"] = sim_cfg.gemini_api_key
        whatif_auditor.set_api_key(sim_cfg.gemini_api_key)

    if sim_cfg.vlm_provider is not None:
        cfg["vlm_provider"] = sim_cfg.vlm_provider

    success = save_notification_config(cfg)
    invalidate_runtime_caches()

    audit_service.record(
        action=AuditAction.SIMULATION_CONFIG_UPDATED,
        resource_type="setting",
        resource_id="simulation_config",
        actor_id=admin_user.id,
        actor_username=admin_user.username,
        actor_role=admin_user.role.value,
        status=AuditStatus.SUCCESS if success else AuditStatus.FAILED,
        ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
        old_value=old_sim_snapshot,
        new_value=sim_cfg.model_dump(exclude_none=True),
        details="Cập nhật cấu hình mô phỏng vật lý và trợ lý VLM.",
    )
    if success:
        return {"status": "success", "message": "Đã lưu cấu hình mô phỏng mới."}
    return {"status": "error", "message": "Lỗi lưu cấu hình mô phỏng."}


# API Quản lý Từ vựng Quan hệ Thị giác (Scene Graph Vocabulary)
@app.get("/api/relations/vocabulary")
def get_relation_vocabulary(_: UserOut = Depends(get_current_user)):
    """Lấy danh mục từ vựng quan hệ an toàn hiện tại."""
    return {
        "status": "success",
        "vocabulary": relation_engine.vocabulary,
        "is_deep_learning_active": relation_engine.is_deep_learning_active,
        "model_name": relation_engine.model_name,
        "device": relation_engine.device,
    }


@app.post("/api/relations/vocabulary")
def update_relation_vocabulary(
    data: RelationVocabularyModel,
    request: Request,
    admin_user: UserOut = Depends(require_roles(Role.ADMIN)),
):
    """Cập nhật từ vựng quan hệ an toàn tùy biến cho RelateAnything (Chỉ Admin)."""
    old_vocab = list(relation_engine.vocabulary)
    relation_engine.set_vocabulary(data.vocabulary)

    audit_service.record(
        action=AuditAction.RELATION_VOCAB_UPDATED,
        resource_type="setting",
        resource_id="relation_vocabulary",
        actor_id=admin_user.id,
        actor_username=admin_user.username,
        actor_role=admin_user.role.value,
        status=AuditStatus.SUCCESS,
        ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
        old_value={"count": len(old_vocab), "vocabulary": old_vocab[:20]},
        new_value={"count": len(relation_engine.vocabulary), "vocabulary": relation_engine.vocabulary[:20]},
        details=f"Cập nhật bộ từ vựng quan hệ Scene Graph ({len(relation_engine.vocabulary)} mục).",
    )
    return {
        "status": "success",
        "message": "Đã cập nhật danh mục từ vựng quan hệ an toàn.",
        "vocabulary": relation_engine.vocabulary,
    }


# Quản lý WebSocket Streams
class ConnectionManager:
    """Quản lý các kết nối WebSocket của máy khách."""
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        logger.info("Máy khách đã kết nối WebSocket.")

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
            logger.info("Máy khách đã ngắt kết nối WebSocket.")

    async def send_json(self, message: Dict[str, Any], websocket: WebSocket):
        await websocket.send_json(message)

manager = ConnectionManager()


def process_frame(
    frame: cv2.Mat,
    tracker: Optional[RobustViolationTracker] = None,
    active_rules: Optional[Dict[str, bool]] = None,
    advanced_features: Optional[Dict[str, bool]] = None,
    risk_predictor_instance: Optional[RiskPredictor] = None,
    camera_id: str = "CAM-01",
) -> tuple[cv2.Mat, List[str], Dict[str, bool], List[tuple[str, float, int, bool]], Dict[str, Any], Dict[str, Any]]:
    """Chạy suy luận YOLO11, ước lượng tư thế YOLO-Pose, kiểm soát vùng nguy hiểm và mô phỏng vật lý tai nạn.

    Args:
        frame: Ảnh gốc từ camera (OpenCV Mat).
        tracker: Bộ theo dõi đối tượng Spatial-Temporal RobustViolationTracker.
        active_rules: Dictionary cấu hình bật/tắt các quy định bảo hộ.
        advanced_features: Dictionary cấu hình bật/tắt các tính năng nâng cao.
        risk_predictor_instance: Bộ dự đoán rủi ro riêng của từng luồng camera.
        camera_id: Mã định danh luồng camera để cô lập bộ nhớ đệm và lịch sử PPE.

    Returns:
        frame_out: Ảnh đã được vẽ bounding box, skeleton, zones, risk HUD và physics simulation.
        violations: Danh sách các lớp vi phạm phát hiện trong frame.
        current_detections: Trạng thái an toàn của từng loại trang bị.
        raw_violations: Danh sách tuple chứa (class_name, confidence, track_id, is_already_alerted).
        risk_summary: Báo cáo phân bố rủi ro an toàn lao động thời gian thực.
        simulation_summary: Dữ liệu mô phỏng vật lý nón rơi và bóng ma trượt ngã.
    """
    if active_rules is None:
        config = load_notification_config()
        active_rules = config.get("active_rules", {
            "helmet": True, "vest": True, "boots": False, "gloves": False, "goggles": False
        })

    if advanced_features is None:
        config = load_notification_config()
        advanced_features = config.get("advanced_features", {
            "danger_zones_enabled": True,
            "fall_detection_enabled": True,
            "scaffold_harness_enabled": True,
            "risk_prediction_enabled": True,
            "physics_simulation_enabled": True,
            "drop_cone_enabled": True,
            "ghost_fall_enabled": True,
            "relation_reasoning_enabled": True,
        })

    current_detections = {
        "helmet": False,
        "vest": False,
        "gloves": False,
        "boots": False,
        "goggles": False
    }

    default_risk_summary = {
        "total_tracked": 0,
        "safe_count": 0,
        "warning_count": 0,
        "danger_count": 0,
        "average_wri": 0.0,
        "assessments": [],
    }

    default_simulation_summary = {
        "physics_enabled": False,
        "drop_cones_count": 0,
        "ghost_falls_count": 0,
        "active_simulations": [],
    }

    if frame is None or frame.size == 0:
        return frame, [], current_detections, [], default_risk_summary, default_simulation_summary

    h_frame_cur, w_frame_cur = frame.shape[:2]
    violation_coords: Dict[Tuple[int, str], Tuple[float, float]] = {}

    def _record_norm_coord(tid_val: int, vtype_val: str, cx_px: float, cy_px: float) -> None:
        nx = max(0.04, min(0.96, float(cx_px) / float(max(1, w_frame_cur))))
        ny = max(0.04, min(0.96, float(cy_px) / float(max(1, h_frame_cur))))
        violation_coords[(tid_val, vtype_val)] = (round(nx, 3), round(ny, 3))

    # 2. Hợp nhất nhận diện đa thực thể: Worker, Site Objects (máy móc, giàn giáo) và PPE
    workers: List[WorkerEntity] = []
    site_objects: List[SiteObjectEntity] = []
    raw_ppe_detections = []

    if worker_association is not None:
        workers, site_objects, raw_ppe_detections = worker_association.detect_and_associate(
            frame=frame,
            zone_manager=zone_manager if advanced_features.get("danger_zones_enabled", True) else None,
            active_rules=active_rules,
            timestamp=time.time(),
            camera_id=camera_id,
        )
    elif model is not None:
        try:
            results = model(frame, conf=0.25, verbose=False)
            if results and len(results) > 0:
                boxes = results[0].boxes
                for box in boxes:
                    x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())
                    conf = float(box.conf[0])
                    class_id = int(box.cls[0])
                    class_name = model.names[class_id]
                    base_rule = class_name.replace("no-", "")
                    if active_rules.get(base_rule, True):
                        raw_ppe_detections.append(((x1, y1, x2, y2), class_name, conf))
        except Exception as e:
            logger.error(f"Lỗi suy luận YOLO: {e}")

    # 3. Cập nhật qua Spatial-Temporal Tracker để gán ID bền vững cho từng Worker
    if tracker is not None and workers:
        raw_worker_boxes = [(w.bbox, "worker", w.confidence) for w in workers]
        tracked_workers = tracker.update(raw_worker_boxes, timestamp=time.time())
        for tid, tbox, _, _, is_alerted in tracked_workers:
            for w in workers:
                if calculate_iou(w.bbox, tbox) > 0.30:
                    w.track_id = tid
                    w.is_alerted = is_alerted
                    break

        # Sau khi có Track ID ổn định, áp dụng bộ lọc ổn định trạng thái PPE (Temporal Hysteresis)
        # và cập nhật lại động học theo đúng Track ID
        if worker_association is not None:
            worker_association.apply_temporal_smoothing(workers, active_rules, camera_id=camera_id)
            worker_association._update_kinematics(workers, site_objects, time.time(), camera_id=camera_id)

    # Cập nhật trạng thái an toàn trang bị (current_detections)
    for w in workers:
        for ppe_rule, has_it in w.ppe_status.items():
            if has_it and ppe_rule in current_detections:
                current_detections[ppe_rule] = True

    violations = []
    raw_violations = []

    # Thu thập vi phạm PPE từ từng công nhân
    for w in workers:
        wcx, wcy = w.feet_pos
        for missing_item in w.missing_ppe:
            violations.append(missing_item)
            raw_violations.append((missing_item, w.confidence, w.track_id, w.is_alerted))
            _record_norm_coord(w.track_id, missing_item, wcx, wcy)

    # 3.5. Đếm quân số vùng & Vẽ các vùng nguy hiểm ảo (Geofencing Zones + Occupancy)
    occupancy_map: Dict[str, int] = {}
    overcrowding_alerts = []
    if advanced_features.get("zone_occupancy_enabled", True):
        occupancy_map, overcrowding_alerts = advanced_cv_monitor.evaluate_overcrowding(
            workers=workers,
            zone_manager=zone_manager,
            camera_id=camera_id,
        )
        for oa_idx, oa in enumerate(overcrowding_alerts):
            tid_oa = oa.worker_track_ids[0] if oa.worker_track_ids else (700 + oa_idx)
            violations.append("zone_overcrowding")
            raw_violations.append(("zone_overcrowding", 0.94, tid_oa, False))
            _record_norm_coord(tid_oa, "zone_overcrowding", oa.centroid[0], oa.centroid[1])

    if advanced_features.get("danger_zones_enabled", True):
        frame = zone_manager.draw_zones_on_frame(
            frame,
            camera_id=camera_id,
            occupancy_map=occupancy_map,
        )

    # 4. Phân tích tư thế và phát hiện Té ngã (YOLO11-Pose) — giãn nhịp mỗi 3 chu kỳ AI khi chạy stream để tối ưu FPS
    pose_results = []
    if advanced_features.get("fall_detection_enabled", True) and pose_engine.model is not None and workers:
        tracked_boxes = [(w.track_id, w.bbox) for w in workers]
        if tracker is not None:
            p_cnt = _POSE_FRAME_COUNTERS.get(camera_id, 0) + 1
            _POSE_FRAME_COUNTERS[camera_id] = p_cnt
            if p_cnt % 3 == 1 or camera_id not in _POSE_CACHE_BY_CAM:
                pose_results = pose_engine.analyze_frame(frame, tracked_person_bboxes=tracked_boxes)
                _POSE_CACHE_BY_CAM[camera_id] = pose_results
            else:
                pose_results = _POSE_CACHE_BY_CAM.get(camera_id, [])
        else:
            pose_results = pose_engine.analyze_frame(frame, tracked_person_bboxes=tracked_boxes)

        if not advanced_features.get("clean_view_enabled", True):
            frame = pose_engine.draw_pose_on_frame(frame, pose_results)
        for pr in pose_results:
            if pr.is_fallen:
                tid = pr.track_id or 1
                violations.append("fall_detected")
                raw_violations.append(("fall_detected", pr.confidence, tid, False))
                bx1, by1, bx2, by2 = pr.bbox
                _record_norm_coord(tid, "fall_detected", (bx1 + bx2) / 2.0, (by1 + by2) / 2.0)

    # 5. Kiểm tra Xâm nhập Vùng nguy hiểm ảo (theo vị trí công nhân)
    if advanced_features.get("danger_zones_enabled", True):
        for w in workers:
            intrusions = zone_manager.check_bbox_intrusion(w.bbox, camera_id=camera_id)
            if intrusions:
                violations.append("zone_intrusion")
                raw_violations.append(("zone_intrusion", 0.95, w.track_id, w.is_alerted))
                wcx, wcy = w.feet_pos
                _record_norm_coord(w.track_id, "zone_intrusion", wcx, wcy)

    # 5.2. Bài toán AI Thị giác Nâng cao: Phát hiện Khói/Lửa & Mất tập trung (Sử dụng điện thoại)
    fire_detections = []
    if advanced_features.get("fire_smoke_enabled", True):
        fire_detections = advanced_cv_monitor.detect_fire_and_smoke(
            frame=frame,
            worker_bboxes=[w.bbox for w in workers],
            site_object_bboxes=[obj.bbox for obj in site_objects],
        )
        for f_idx, fd in enumerate(fire_detections):
            ftid = 800 + f_idx
            violations.append("fire_smoke_detected")
            raw_violations.append(("fire_smoke_detected", fd.confidence, ftid, False))
            fcx, fcy = fd.center
            _record_norm_coord(ftid, "fire_smoke_detected", fcx, fcy)

    distraction_detections = []
    if advanced_features.get("distraction_detection_enabled", True) and workers:
        distraction_detections = advanced_cv_monitor.detect_worker_distraction(
            workers=workers,
            pose_results=pose_results,
            zone_manager=zone_manager if advanced_features.get("danger_zones_enabled", True) else None,
            camera_id=camera_id,
        )
        for dd in distraction_detections:
            violations.append("phone_usage_hazard")
            raw_violations.append(("phone_usage_hazard", dd.confidence, dd.track_id, False))
            dcx, dcy = dd.center
            _record_norm_coord(dd.track_id, "phone_usage_hazard", dcx, dcy)

    if fire_detections or distraction_detections or overcrowding_alerts:
        frame = advanced_cv_monitor.draw_advanced_hud(
            frame,
            fire_detections=fire_detections,
            distraction_detections=distraction_detections,
            overcrowding_alerts=overcrowding_alerts,
        )

    # 5.5. Phân tích Quan hệ Ngữ cảnh Thị giác (Scene Graph) & Dự báo Tai nạn Sớm (Collision TTC, Blind Spot)
    relation_triplets = []
    if advanced_features.get("relation_reasoning_enabled", True) and (len(workers) + len(site_objects)) >= 2:
        relation_triplets = relation_engine.infer_from_entities(frame, workers, site_objects)
        if relation_triplets:
            if advanced_features.get("draw_relation_arrows", False):
                frame = relation_engine.draw_relations_on_frame(frame, relation_triplets)
            for trip in relation_triplets:
                if trip.is_hazard:
                    haz_type = f"relation_{trip.predicate.lower().replace(' ', '_')}"
                    violations.append(haz_type)
                    raw_violations.append((haz_type, trip.confidence, trip.subject_id, False))

    # 6. Giám sát An toàn Giàn giáo, Thang và Dây đai an toàn
    scaffold_statuses = []
    if advanced_features.get("scaffold_harness_enabled", True):
        scaffold_boxes = []
        for obj in site_objects:
            if obj.is_structure:
                scaffold_boxes.append((obj.object_id, obj.bbox))
        for z_idx, z in enumerate(zone_manager.list_zones()):
            is_scaffold_zone = (
                z.zone_type == ZoneType.SCAFFOLD_DROP_ZONE
                or "scaffold" in z.zone_id.lower()
                or "scaffold" in z.name.lower()
                or "giàn giáo" in z.name.lower()
            )
            if z.is_active and is_scaffold_zone and len(z.points) >= 3:
                pts = np.array(z.points)
                sx1, sy1 = int(pts[:, 0].min()), int(pts[:, 1].min())
                sx2, sy2 = int(pts[:, 0].max()), int(pts[:, 1].max())
                scaffold_boxes.append((z_idx + 1, (sx1, sy1, sx2, sy2)))

        for w in workers:
            st = scaffold_monitor.evaluate_worker_height_safety(
                w.track_id,
                w.bbox,
                w.associated_labels,
                scaffold_boxes,
                relation_triplets=relation_triplets,
            )
            scaffold_statuses.append(st)
            if st.violation_type:
                vtype = st.violation_type.value
                violations.append(vtype)
                raw_violations.append((vtype, 0.90, w.track_id, w.is_alerted))

        if scaffold_boxes and raw_ppe_detections:
            tool_hazards = scaffold_monitor.detect_tool_drop_hazards(
                raw_ppe_detections, scaffold_boxes
            )
            for th_idx, th in enumerate(tool_hazards):
                vtype_th = HeightViolationType.TOOL_DROP_HAZARD.value
                t_conf = th.get("confidence", 0.85) if isinstance(th, dict) else 0.85
                t_sid = th.get("scaffold_id", 1) if isinstance(th, dict) else (900 + th_idx)
                violations.append(vtype_th)
                raw_violations.append((vtype_th, t_conf, t_sid, False))
                t_bbox = th.get("tool_bbox") if isinstance(th, dict) else getattr(th, "tool_bbox", None)
                if t_bbox and len(t_bbox) == 4:
                    _record_norm_coord(t_sid, vtype_th, (t_bbox[0] + t_bbox[2]) / 2.0, (t_bbox[1] + t_bbox[3]) / 2.0)

    # 7. Tính toán Chỉ số Rủi ro Công nhân Động (WRI)
    risk_assessments = []
    active_risk_predictor = risk_predictor_instance or risk_predictor
    if advanced_features.get("risk_prediction_enabled", True):
        for w in workers:
            pr = next((p for p in pose_results if p.track_id == w.track_id), None)
            hs = next((s for s in scaffold_statuses if s.track_id == w.track_id), None)
            intrusions = zone_manager.check_bbox_intrusion(w.bbox)

            wri_res = active_risk_predictor.calculate_wri(
                track_id=w.track_id,
                worker_bbox=w.bbox,
                missing_ppe_items=w.missing_ppe,
                pose_result=pr,
                height_status=hs,
                intrusions=intrusions,
                zone_manager=zone_manager,
                relation_triplets=relation_triplets,
            )
            risk_assessments.append(wri_res)

    # 8. Vẽ Bounding Box và HUD cho Công nhân và Vật thể công trường (Hợp nhất 1 HUD duy nhất, không chồng lấn)
    if worker_association is not None and (workers or site_objects):
        clean_mode = advanced_features.get("clean_view_enabled", True)
        frame = worker_association.draw_perception_hud(
            frame,
            workers,
            site_objects,
            risk_assessments=risk_assessments,
            clean_mode=clean_mode,
        )

    risk_summary = {
        "total_tracked": len(risk_assessments),
        "safe_count": len([r for r in risk_assessments if r.risk_level == RiskLevel.SAFE]),
        "warning_count": len([r for r in risk_assessments if r.risk_level == RiskLevel.WARNING]),
        "danger_count": len([r for r in risk_assessments if r.risk_level == RiskLevel.DANGER]),
        "average_wri": round(
            sum(r.wri_score for r in risk_assessments) / max(1, len(risk_assessments)), 1
        ) if risk_assessments else 0.0,
        "assessments": [
            {
                "track_id": r.track_id,
                "wri": r.wri_score,
                "level": r.risk_level.value,
                "tags": r.active_hazard_tags,
                "recommendation": r.recommendation,
            }
            for r in risk_assessments
        ],
    }

    # 9. Mô phỏng Vật lý Tai nạn Thời gian thực (Drop Cone & Ghost Fall Trajectory)
    drop_simulations = []
    ghost_simulations = []
    if advanced_features.get("physics_simulation_enabled", True):
        all_worker_boxes = [(w.track_id, w.bbox) for w in workers]
        h_frame = frame.shape[0]

        # A. Chiếu Nón Nguy Hiểm Rơi (Hazard Drop Cone) nếu có công nhân trên cao hoặc cảnh báo vật rơi
        if advanced_features.get("drop_cone_enabled", True):
            for st in scaffold_statuses:
                if st.is_on_scaffold or st.violation_type:
                    wx1, wy1, wx2, wy2 = st.worker_bbox
                    sim_tool_box = (wx1, max(0, wy1 - 25), min(frame.shape[1], wx1 + 35), wy1)
                    drop_sim = physics_simulator.simulate_dropped_tool(
                        tool_bbox=sim_tool_box,
                        frame_height=h_frame,
                        tool_name="tool_generic",
                        worker_bboxes=all_worker_boxes,
                    )
                    drop_simulations.append(drop_sim)
                    break

        # B. Quét nguy cơ trượt ngã (Ghost Fall Trajectory)
        if advanced_features.get("ghost_fall_enabled", True):
            for pr in pose_results:
                if pr.is_bending_risk or pr.is_fallen or pr.torso_angle > 35.0:
                    ghost_sim = physics_simulator.simulate_worker_ghost_fall(
                        track_id=pr.track_id or 1,
                        worker_bbox=pr.bbox,
                        frame_height=h_frame,
                        fall_cause="POSTURE_LOSS" if not pr.is_fallen else "FALLEN_IMPACT",
                    )
                    ghost_simulations.append(ghost_sim)
                    break

        frame = physics_simulator.draw_physics_hud(frame, drop_simulations, ghost_simulations)

    simulation_summary = {
        "physics_enabled": advanced_features.get("physics_simulation_enabled", True),
        "drop_cones_count": len(drop_simulations),
        "ghost_falls_count": len(ghost_simulations),
        "active_simulations": [
            {
                "type": "drop_cone",
                "label": d.source_label,
                "height_m": d.estimated_height_m,
                "mass_kg": d.object_mass_kg,
                "impact_joules": d.impact_energy_joules,
                "velocity_kmh": d.impact_velocity_kmh,
                "severity": d.severity.value,
                "workers_at_risk": d.workers_at_risk,
            }
            for d in drop_simulations
        ] + [
            {
                "type": "ghost_fall",
                "track_id": g.track_id,
                "cause": g.fall_cause,
                "time_to_impact": g.time_to_impact_s,
                "impact_joules": g.simulated_impact_joules,
            }
            for g in ghost_simulations
        ],
    }

    # Lưu lại trạng thái thực thể mới nhất theo camera_id để nội suy mượt ở các frame trung gian (30 FPS)
    _STREAM_HUD_CACHE[camera_id] = {
        "workers": workers,
        "site_objects": site_objects,
        "risk_assessments": risk_assessments,
        "clean_mode": advanced_features.get("clean_view_enabled", True),
        "violation_coords": violation_coords,
        "occupancy_map": occupancy_map,
        "draw_zones": advanced_features.get("danger_zones_enabled", True),
    }

    return frame, violations, current_detections, raw_violations, risk_summary, simulation_summary


def render_cached_hud_on_frame(frame: cv2.Mat, camera_id: str) -> cv2.Mat:
    """Vẽ nhanh lớp phủ HUD từ kết quả theo dõi gần nhất (< 1ms) cho các khung hình hiển thị trung gian."""
    if frame is None or worker_association is None:
        return frame
    cached = _STREAM_HUD_CACHE.get(camera_id)
    if not cached:
        return frame
    if cached.get("draw_zones", True):
        frame = zone_manager.draw_zones_on_frame(
            frame,
            camera_id=camera_id,
            occupancy_map=cached.get("occupancy_map"),
        )
    workers = cached.get("workers", [])
    site_objects = cached.get("site_objects", [])
    if not workers and not site_objects:
        return frame
    return worker_association.draw_perception_hud(
        frame,
        workers,
        site_objects,
        risk_assessments=cached.get("risk_assessments"),
        clean_mode=cached.get("clean_mode", True),
    )


@app.websocket("/api/ws/stream")
async def websocket_stream(
    websocket: WebSocket,
    source: str = "0",
    camera_id: str = "CAM-01",
    camera_name: str = "Khu vực chính",
    ticket: Optional[str] = None,
):
    """WebSocket endpoint truyền trực tiếp video/webcam với xác thực One-Time WS Ticket & Decoupled AI Stride.

    Phát luồng video mượt ở tốc độ gốc (24-30 FPS) trong khi chạy suy luận YOLO bất đồng bộ
    qua ThreadPool, giúp loại bỏ hoàn toàn hiện tượng giật cục cả trên video tệp lẫn camera thực.
    """
    ws_user = verify_websocket_ticket(ticket, user_repo=user_repo)
    if ws_user is None:
        await websocket.accept()
        await websocket.close(
            code=4401,
            reason="Vé xác thực WebSocket không hợp lệ hoặc đã hết hạn.",
        )
        logger.warning(f"[{camera_id}] Từ chối kết nối WebSocket không có vé xác thực hợp lệ.")
        return

    await manager.connect(websocket)
    logger.info(f"[{camera_id}] Người dùng '{ws_user.username}' ({ws_user.role.value}) đã kết nối luồng camera.")

    tracker = RobustViolationTracker(max_disappear_seconds=30.0)
    stream_risk_predictor = RiskPredictor()
    _ACTIVE_RISK_PREDICTORS[camera_id] = stream_risk_predictor
    if worker_association is not None:
        worker_association.reset_camera_state(camera_id)

    is_live_camera = False
    if source.isdigit():
        video_source: Any = int(source)
        is_live_camera = True
        logger.info(f"[{camera_id}] Khởi chạy luồng trực tiếp từ Webcam ID: {video_source}")
    elif source.lower().startswith(("rtsp://", "http://", "https://", "rtmp://")):
        video_source = source
        is_live_camera = True
        logger.info(f"[{camera_id}] Khởi chạy luồng trực tiếp từ Camera IP: {video_source}")
    elif source == "mock":
        video_source = "mock"
        logger.info(f"[{camera_id}] Khởi chạy luồng ảnh giả lập (Mock Stream).")
    else:
        allowed_data_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "data"))
        abs_candidate = os.path.abspath(source)
        try:
            is_within_data = os.path.commonpath([abs_candidate, allowed_data_dir]) == allowed_data_dir
        except ValueError:
            is_within_data = False

        if not is_within_data:
            logger.warning(
                f"[{camera_id}] Từ chối đường dẫn video nằm ngoài thư mục data/ (Path Traversal Protection): {source}"
            )
            video_source = "mock"
        elif not os.path.exists(abs_candidate):
            logger.warning(f"[{camera_id}] Không tìm thấy video: {abs_candidate}.")
            video_source = "mock"
        else:
            video_source = abs_candidate
            logger.info(f"[{camera_id}] Khởi chạy luồng từ video tệp: {video_source}")

    cap = None
    mock_images = []
    mock_idx = 0

    if video_source != "mock":
        if isinstance(video_source, int):
            cap = cv2.VideoCapture(video_source, cv2.CAP_DSHOW)
            if not cap.isOpened():
                cap = cv2.VideoCapture(video_source)
        else:
            cap = cv2.VideoCapture(video_source)

        if cap.isOpened():
            if is_live_camera:
                # Khóa bộ đệm = 1 khung hình cho Camera thực (Webcam / RTSP) để luôn lấy frame mới nhất, chống trễ hình
                cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        else:
            logger.error(f"[{camera_id}] Không thể mở nguồn video/webcam: {video_source}")
    else:
        candidate_dirs = [
            "data/sample_images",
            "data/ppe_dataset/test/images",
            "data/test/images",
        ]
        for cdir in candidate_dirs:
            if os.path.exists(cdir):
                found = [
                    os.path.join(cdir, f)
                    for f in os.listdir(cdir)
                    if f.lower().endswith((".jpg", ".png", ".jpeg"))
                ]
                if found:
                    mock_images = found
                    break

    frame_idx = 0
    ema_fps = 26.0
    last_violations: List[str] = []
    last_detections: Dict[str, bool] = {
        "helmet": False, "vest": False, "gloves": False, "boots": False, "goggles": False
    }
    last_risk_summary: Dict[str, Any] = {
        "total_tracked": 0, "safe_count": 0, "warning_count": 0, "danger_count": 0, "average_wri": 0.0, "assessments": []
    }
    last_sim_summary: Dict[str, Any] = {
        "physics_enabled": False, "drop_cones_count": 0, "ghost_falls_count": 0, "active_simulations": []
    }

    try:
        while True:
            loop_start = time.time()
            frame = None
            native_fps = 25.0

            if cap is not None and cap.isOpened():
                ret, frame = cap.read()
                if not ret:
                    if isinstance(video_source, str) and not is_live_camera:
                        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                        continue
                    else:
                        break

                native_fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
                if native_fps > 45.0:
                    cap.grab()
                    native_fps = native_fps / 2.0
            elif mock_images:
                img_path = mock_images[mock_idx % len(mock_images)]
                frame = cv2.imread(img_path)
                mock_idx += 1
                await asyncio.sleep(1.0)
            else:
                await websocket.send_json({
                    "camera_id": camera_id,
                    "error": "Không thể kết nối tới nguồn Camera này. Vui lòng kiểm tra thiết bị hoặc chọn luồng khác.",
                })
                break

            if frame is None:
                await asyncio.sleep(0.01)
                continue

            frame_idx += 1

            # Chuẩn hóa kích thước xử lý 960px (nhanh gấp 1.8x so với 1280px nhưng vẫn giữ rõ chi tiết mũ/áo)
            h, w = frame.shape[:2]
            if w > 960:
                scale = 960.0 / w
                frame = cv2.resize(frame, (960, int(h * scale)), interpolation=cv2.INTER_AREA)

            current_config = get_cached_notification_config()
            active_rules = current_config.get("active_rules", {
                "helmet": True, "vest": True, "boots": False, "gloves": False, "goggles": False
            })
            advanced_features = current_config.get("advanced_features", {
                "danger_zones_enabled": False,
                "fall_detection_enabled": True,
                "scaffold_harness_enabled": False,
                "risk_prediction_enabled": True,
                "draw_relation_arrows": False,
                "clean_view_enabled": True,
            })

            # Tách nhịp suy luận AI (Decoupled AI Stride):
            # Chạy YOLO đầy đủ mỗi 2 frame (hoặc 3 frame khi mở >= 2 luồng camera cùng lúc),
            # các frame xen kẽ được vẽ mượt từ kết quả tracking mới nhất (< 1ms) để giữ video luôn đạt 25-30 FPS
            active_streams = max(1, len(manager.active_connections))
            ai_stride = 2 if active_streams == 1 else 3
            run_ai_this_frame = (frame_idx == 1) or (frame_idx % ai_stride == 0)

            if run_ai_this_frame:
                (
                    frame_processed,
                    last_violations,
                    last_detections,
                    raw_violations,
                    last_risk_summary,
                    last_sim_summary,
                ) = await asyncio.to_thread(
                    process_frame,
                    frame,
                    tracker,
                    active_rules,
                    advanced_features,
                    stream_risk_predictor,
                    camera_id,
                )

                cooldown_sec = float(current_config.get("snapshot_cooldown", 15))
                seen_in_frame = set()
                unalerted_violations = []
                for v_type, conf, tid, is_alerted in raw_violations:
                    if (tid, v_type) in seen_in_frame:
                        continue
                    if not is_alerted and not tracker.is_alerted(
                        tid, v_type, cooldown_seconds=cooldown_sec
                    ):
                        seen_in_frame.add((tid, v_type))
                        unalerted_violations.append((v_type, conf, tid))

                if unalerted_violations:
                    v_coords_map = (
                        _STREAM_HUD_CACHE.get(camera_id, {}).get("violation_coords") or {}
                    )
                    for v_type, v_conf, tid in unalerted_violations:
                        tracker.mark_alerted(tid, v_type)
                        snap_info = await asyncio.to_thread(
                            save_violation_snapshot, frame_processed, v_type, v_conf, tid
                        )
                        snap_url = snap_info.get("relative_url", "")
                        snap_file = snap_info.get("file_path", "")
                        nx, ny = v_coords_map.get((tid, v_type), (0.5, 0.5))
                        new_event = await asyncio.to_thread(
                            db.add_violation,
                            v_type,
                            v_conf,
                            snap_url,
                            camera_id,
                            camera_name,
                            "",
                            nx,
                            ny,
                        )
                        dvr_recorder.trigger_clip_recording(
                            event_id=new_event["id"],
                            camera_id=camera_id,
                            violation_type=v_type,
                            track_id=tid,
                            on_complete=db.update_violation_video_url,
                        )
                        logger.info(
                            f"🚨 [{camera_id}] Đối tượng ID #{tid} vi phạm {v_type} ({v_conf:.2f}) tại ({nx:.2f}, {ny:.2f})."
                        )
                        asyncio.create_task(
                            send_violation_alert(
                                v_type,
                                v_conf,
                                snap_file,
                                tid,
                                camera_id=camera_id,
                                camera_name=camera_name,
                            )
                        )
                    invalidate_runtime_caches()
            else:
                frame_processed = render_cached_hud_on_frame(frame, camera_id)

            # Đẩy khung hình đã xử lý vào bộ đệm vòng DVR 6 giây (3s Pre-Event + 3s Post-Event)
            dvr_recorder.push_frame(camera_id, frame_processed)

            # Nén khung hình đầu ra ở 768px (JPEG quality 72) giúp truyền qua WebSocket cực nhanh
            hp, wp = frame_processed.shape[:2]
            if wp > 768:
                s_out = 768.0 / wp
                frame_out_ws = cv2.resize(frame_processed, (768, int(hp * s_out)), interpolation=cv2.INTER_AREA)
            else:
                frame_out_ws = frame_processed

            _, buffer = cv2.imencode(".jpg", frame_out_ws, [int(cv2.IMWRITE_JPEG_QUALITY), 72])
            jpg_as_text = base64.b64encode(buffer).decode("utf-8")

            target_fps = min(30.0, max(24.0, native_fps))
            work_elapsed = time.time() - loop_start
            sleep_needed = max(0.002, (1.0 / target_fps) - work_elapsed)
            if cap is not None:
                await asyncio.sleep(sleep_needed)

            total_frame_time = max(0.001, time.time() - loop_start)
            instant_fps = min(30.0, 1.0 / total_frame_time)
            ema_fps = 0.82 * ema_fps + 0.18 * instant_fps

            cached_stats = await asyncio.to_thread(get_cached_stats)
            message = {
                "camera_id": camera_id,
                "camera_name": camera_name,
                "fps": round(ema_fps, 1),
                "frame": f"data:image/jpeg;base64,{jpg_as_text}",
                "violations": last_violations,
                "current_detections": last_detections,
                "active_rules": active_rules,
                "advanced_features": advanced_features,
                "risk_summary": last_risk_summary,
                "simulation_summary": last_sim_summary,
                "stats": cached_stats,
            }
            await manager.send_json(message, websocket)

    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception as e:
        logger.error(f"[{camera_id}] Lỗi xảy ra trong luồng truyền WebSocket: {e}")
        manager.disconnect(websocket)
    finally:
        dvr_recorder.flush_camera_tasks(camera_id)
        _ACTIVE_RISK_PREDICTORS.pop(camera_id, None)
        if cap is not None:
            cap.release()
            logger.info(f"[{camera_id}] Đã giải phóng OpenCV VideoCapture.")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
