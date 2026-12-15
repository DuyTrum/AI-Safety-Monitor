"""Quản lý Connection Pool PostgreSQL dùng chung kèm chế độ In-Memory Fallback.

Cung cấp một `ThreadedConnectionPool` duy nhất cho toàn bộ các kho dữ liệu
(`ViolationDB`, `UserRepository`, `RefreshTokenRepository`, `AuditLogRepository`),
tự động rollback khi phát sinh ngoại lệ SQL để không làm bẩn kết nối trong pool.
"""

from __future__ import annotations

import contextlib
import logging
import os
import threading
from typing import Iterator, List, Optional

import psycopg2
from psycopg2 import pool as pg_pool

logger = logging.getLogger("DatabaseManager")


class DatabaseManager:
    """Quản lý kết nối PostgreSQL tập trung và trạng thái fallback trên RAM."""

    def __init__(
        self,
        db_url: Optional[str] = None,
        enable_db: Optional[bool] = None,
        minconn: int = 1,
        maxconn: int = 15,
    ) -> None:
        """Khởi tạo Connection Pool nếu kết nối được PostgreSQL.

        Args:
            db_url: Chuỗi kết nối PostgreSQL ưu tiên (mặc định đọc từ `DATABASE_URL`).
            enable_db: Cho phép kết nối DB. Nếu `False` hoặc `DATABASE_MODE=memory`,
                hệ thống chạy hoàn toàn ở chế độ In-Memory Fallback.
            minconn: Số kết nối tối thiểu trong pool.
            maxconn: Số kết nối tối đa trong pool.
        """
        env_mode = os.getenv("DATABASE_MODE", "auto").strip().lower()
        self._enable_db = (env_mode != "memory") if enable_db is None else bool(enable_db)
        self.db_url: Optional[str] = db_url or os.getenv("DATABASE_URL")
        self.candidate_urls: List[str] = [
            u
            for u in [
                self.db_url,
                "postgresql://postgres:postgres@127.0.0.1:5432/safety_monitor",
                "postgresql://postgres:postgres@127.0.0.1:5433/safety_monitor",
            ]
            if u
        ]
        self.use_db: bool = False
        self.pool: Optional[pg_pool.ThreadedConnectionPool] = None
        self._lock = threading.Lock()

        if self._enable_db:
            self._connect(minconn=minconn, maxconn=maxconn)
        else:
            logger.info("DatabaseManager chạy ở chế độ In-Memory (DATABASE_MODE=memory).")

    def _connect(self, minconn: int, maxconn: int) -> None:
        """Thử kết nối lần lượt theo danh sách chuỗi kết nối ứng viên."""
        for target_url in self.candidate_urls:
            candidate_pool: Optional[pg_pool.ThreadedConnectionPool] = None
            try:
                candidate_pool = pg_pool.ThreadedConnectionPool(
                    minconn=minconn,
                    maxconn=maxconn,
                    dsn=target_url,
                    connect_timeout=3,
                )
                conn = candidate_pool.getconn()
                try:
                    with conn.cursor() as cur:
                        cur.execute("SELECT 1;")
                finally:
                    candidate_pool.putconn(conn)

                self.db_url = target_url
                self.pool = candidate_pool
                self.use_db = True
                logger.info(
                    "Đã kết nối thành công PostgreSQL Connection Pool (maxconn=%d).",
                    maxconn,
                )
                return
            except Exception as exc:
                if candidate_pool is not None:
                    try:
                        candidate_pool.closeall()
                    except Exception:
                        pass
                logger.debug("Không thể kết nối tới %s: %s", target_url, exc)

        self.use_db = False
        logger.info(
            "Không tìm thấy PostgreSQL khả dụng: Hệ thống tự động sử dụng bộ nhớ tạm (In-Memory Fallback)."
        )

    @contextlib.contextmanager
    def connection_scope(self) -> Iterator[psycopg2.extensions.connection]:
        """Mượn kết nối từ pool, tự động rollback nếu xảy ra ngoại lệ SQL.

        Yields:
            psycopg2 connection sẵn sàng thực thi truy vấn.

        Raises:
            RuntimeError: Nếu DatabaseManager đang ở chế độ In-Memory Fallback.
        """
        if not self.use_db:
            raise RuntimeError("PostgreSQL chưa được kích hoạt (đang chạy In-Memory Fallback).")

        if self.pool is not None:
            conn = self.pool.getconn()
            try:
                yield conn
            except Exception:
                try:
                    conn.rollback()
                except Exception as rb_err:
                    logger.warning("Lỗi khi rollback giao dịch PostgreSQL: %s", rb_err)
                raise
            finally:
                self.pool.putconn(conn)
        else:
            conn = psycopg2.connect(self.db_url, connect_timeout=3)
            try:
                yield conn
            except Exception:
                try:
                    conn.rollback()
                except Exception:
                    pass
                raise
            finally:
                conn.close()

    def close(self) -> None:
        """Đóng toàn bộ kết nối trong pool khi tắt ứng dụng."""
        with self._lock:
            if self.pool is not None:
                try:
                    self.pool.closeall()
                except Exception as exc:
                    logger.debug("Lỗi đóng pool PostgreSQL: %s", exc)
                self.pool = None
            self.use_db = False


_DEFAULT_DB_MANAGER: Optional[DatabaseManager] = None
_MANAGER_LOCK = threading.Lock()


def get_database_manager() -> DatabaseManager:
    """Trả về thực thể singleton DatabaseManager dùng chung toàn ứng dụng."""
    global _DEFAULT_DB_MANAGER
    if _DEFAULT_DB_MANAGER is None:
        with _MANAGER_LOCK:
            if _DEFAULT_DB_MANAGER is None:
                _DEFAULT_DB_MANAGER = DatabaseManager()
    return _DEFAULT_DB_MANAGER
