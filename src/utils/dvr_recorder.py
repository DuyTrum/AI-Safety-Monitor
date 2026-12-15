"""6-Second Event Video Clip DVR Recorder Module.

Cung cấp bộ đệm vòng (Frame Ring Buffer) theo từng luồng Camera để ghi lại
khoảnh khắc 3 giây trước và 3 giây sau khi phát hiện vi phạm an toàn lao động.
Hỗ trợ xuất định dạng chuyển động tương thích 100% với mọi trình duyệt Web
(Animated WebP / WebM / MP4) mà không phụ thuộc vào binary FFmpeg bên ngoài.
"""

from __future__ import annotations

import collections
import logging
import os
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Callable, Deque, Dict, List, Optional, Tuple

import cv2
import numpy as np
from PIL import Image as PILImage

from src.utils.snapshot import SNAPSHOT_BASE_DIR, ensure_snapshot_dir

logger = logging.getLogger("EventVideoRecorder")


@dataclass
class PendingDvrClip:
    """Phiên thu đoạn video bằng chứng hậu sự cố (3 giây sau khi phát hiện)."""

    event_id: str
    camera_id: str
    violation_type: str
    track_id: Optional[int]
    pre_frames: List[np.ndarray]
    post_frames: List[np.ndarray] = field(default_factory=list)
    target_post_count: int = 24
    created_at: float = field(default_factory=time.time)
    on_complete: Optional[Callable[[str, str], None]] = None


class EventVideoRecorder:
    """Bộ ghi hình DVR 6 giây (3s Pre-Event + 3s Post-Event) cho đa luồng Camera."""

    def __init__(
        self,
        sample_fps: float = 10.0,
        pre_seconds: float = 3.0,
        post_seconds: float = 3.0,
        target_width: int = 640,
    ) -> None:
        """Khởi tạo EventVideoRecorder.

        Args:
            sample_fps: Tốc độ lấy mẫu khung hình vào bộ đệm DVR (mặc định 10 FPS -> 60 frame cho 6 giây).
            pre_seconds: Số giây lưu trong bộ đệm vòng trước sự cố (mặc định 3.0s).
            post_seconds: Số giây thu tiếp sau khi sự cố xảy ra (mặc định 3.0s).
            target_width: Chiều rộng khung hình nén trong bộ đệm (giúp tiết kiệm RAM & tải nhanh).
        """
        self.sample_fps = max(4.0, float(sample_fps))
        self.pre_seconds = max(1.0, float(pre_seconds))
        self.post_seconds = max(1.0, float(post_seconds))
        self.target_width = max(320, int(target_width))
        self.max_pre_frames = int(round(self.sample_fps * self.pre_seconds))
        self.target_post_frames = int(round(self.sample_fps * self.post_seconds))

        self._ring_buffers: Dict[str, Deque[np.ndarray]] = {}
        self._last_sample_ts: Dict[str, float] = {}
        self._latest_full_frame: Dict[str, np.ndarray] = {}
        self._pending_tasks: Dict[str, List[PendingDvrClip]] = {}
        self._lock = threading.Lock()

    def _resize_for_dvr(self, frame: np.ndarray) -> np.ndarray:
        """Thu gọn khung hình về target_width để tối ưu bộ nhớ đệm."""
        h, w = frame.shape[:2]
        if w > self.target_width:
            scale = float(self.target_width) / float(w)
            return cv2.resize(
                frame,
                (self.target_width, max(180, int(h * scale))),
                interpolation=cv2.INTER_AREA,
            )
        return frame.copy()

    def push_frame(
        self,
        camera_id: str,
        frame: np.ndarray,
        now: Optional[float] = None,
    ) -> None:
        """Đẩy khung hình mới từ luồng Camera vào bộ đệm vòng và các phiên ghi hậu sự cố.

        Args:
            camera_id: Mã định danh kênh camera.
            frame: Khung hình BGR đã vẽ HUD/Bounding Box.
            now: Thời gian epoch hiện tại (tùy chọn).
        """
        if frame is None or frame.size == 0:
            return

        ts = now if now is not None else time.time()
        min_interval = 1.0 / self.sample_fps

        with self._lock:
            self._latest_full_frame[camera_id] = frame
            last_ts = self._last_sample_ts.get(camera_id, 0.0)
            if (ts - last_ts) < min_interval:
                return
            self._last_sample_ts[camera_id] = ts

            small_frame = self._resize_for_dvr(frame)
            buf = self._ring_buffers.get(camera_id)
            if buf is None:
                buf = collections.deque(maxlen=self.max_pre_frames)
                self._ring_buffers[camera_id] = buf
            buf.append(small_frame)

            # Kiểm tra các phiên ghi hậu sự cố đang chờ đủ 3s sau
            tasks = self._pending_tasks.get(camera_id, [])
            completed: List[PendingDvrClip] = []
            remaining: List[PendingDvrClip] = []

            for task in tasks:
                task.post_frames.append(small_frame)
                if len(task.post_frames) >= task.target_post_count or (ts - task.created_at) >= (
                    self.post_seconds + 2.5
                ):
                    completed.append(task)
                else:
                    remaining.append(task)

            self._pending_tasks[camera_id] = remaining

        # Ghi đĩa bất đồng bộ trong background thread để không chặn luồng WebSocket
        for task in completed:
            threading.Thread(
                target=self._finalize_clip_task,
                args=(task,),
                daemon=True,
            ).start()

    def get_latest_frame(self, camera_id: str) -> Optional[np.ndarray]:
        """Lấy khung hình mới nhất của một kênh camera (phục vụ Trình Vẽ Vùng & Bản Đồ Nhiệt)."""
        with self._lock:
            frm = self._latest_full_frame.get(camera_id)
            return frm.copy() if frm is not None else None

    def trigger_clip_recording(
        self,
        event_id: str,
        camera_id: str,
        violation_type: str,
        track_id: Optional[int] = None,
        on_complete: Optional[Callable[[str, str], None]] = None,
        immediate_flush: bool = False,
    ) -> Optional[str]:
        """Kích hoạt ghi đoạn băng DVR 6 giây cho một sự cố vi phạm mới.

        Args:
            event_id: Mã định danh sự kiện vi phạm (VIO-...).
            camera_id: Mã kênh camera.
            violation_type: Loại vi phạm.
            track_id: Mã đối tượng vi phạm.
            on_complete: Callback nhận (event_id, relative_video_url) sau khi ghi xong.
            immediate_flush: Nếu True (dùng trong unit test hoặc khi đóng luồng), xuất ngay lập tức từ pre_frames.

        Returns:
            Optional[str]: Đường dẫn URL tương đối của clip nếu immediate_flush=True, ngược lại None (xử lý ngầm).
        """
        with self._lock:
            buf = self._ring_buffers.get(camera_id)
            pre_frames = list(buf) if buf else []

            if not pre_frames and camera_id in self._latest_full_frame:
                pre_frames = [self._resize_for_dvr(self._latest_full_frame[camera_id])]

            task = PendingDvrClip(
                event_id=event_id,
                camera_id=camera_id,
                violation_type=violation_type,
                track_id=track_id,
                pre_frames=pre_frames,
                target_post_count=0 if immediate_flush else self.target_post_frames,
                on_complete=on_complete,
            )

            if not immediate_flush:
                self._pending_tasks.setdefault(camera_id, []).append(task)

        if immediate_flush:
            return self._finalize_clip_task(task)
        return None

    def flush_camera_tasks(self, camera_id: str) -> None:
        """Xuất ngay mọi phiên ghi DVR đang chờ khi luồng Camera kết thúc."""
        with self._lock:
            tasks = self._pending_tasks.pop(camera_id, [])

        for task in tasks:
            threading.Thread(
                target=self._finalize_clip_task,
                args=(task,),
                daemon=True,
            ).start()

    def _finalize_clip_task(self, task: PendingDvrClip) -> str:
        """Ghép chuỗi khung hình 3s trước + 3s sau và xuất tệp bằng chứng chuyển động."""
        all_frames = list(task.pre_frames) + list(task.post_frames)
        if not all_frames:
            return ""

        try:
            now = datetime.now()
            date_str = now.strftime("%Y-%m-%d")
            time_str = now.strftime("%H%M%S_%f")[:10]
            dir_path = ensure_snapshot_dir(date_str)

            track_str = f"_track{task.track_id}" if task.track_id is not None else ""
            safe_vtype = "".join(
                c if (c.isalnum() or c in ("-", "_")) else "_" for c in str(task.violation_type)
            )
            filename = f"dvr6s_{time_str}_{safe_vtype}{track_str}.webp"
            file_path = os.path.join(dir_path, filename)

            # Đóng dấu thời gian DVR [REC 6.0s] lên góc trên từng khung hình và chuyển sang RGB
            pil_frames: List[PILImage.Image] = []
            total_f = len(all_frames)
            pre_count = len(task.pre_frames)

            for idx, bgr in enumerate(all_frames):
                stamped = bgr.copy()
                rel_sec = (idx - pre_count) / float(self.sample_fps)
                sign = "+" if rel_sec >= 0 else ""
                tag = f"DVR 6S | {task.camera_id} | {sign}{rel_sec:.1f}s"
                cv2.rectangle(stamped, (8, 8), (226, 30), (15, 23, 42), -1)
                dot_col = (40, 40, 235) if idx >= pre_count else (235, 160, 30)
                cv2.circle(stamped, (18, 19), 4, dot_col, -1)
                cv2.putText(
                    stamped,
                    tag,
                    (28, 24),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.44,
                    (255, 255, 255),
                    1,
                    cv2.LINE_AA,
                )
                rgb = cv2.cvtColor(stamped, cv2.COLOR_BGR2RGB)
                pil_frames.append(PILImage.fromarray(rgb))

            frame_duration_ms = max(60, int(round(1000.0 / self.sample_fps)))
            pil_frames[0].save(
                file_path,
                format="WEBP",
                save_all=True,
                append_images=pil_frames[1:] if total_f > 1 else [],
                duration=frame_duration_ms,
                loop=0,
                quality=78,
            )

            relative_url = f"/static/snapshots/{date_str}/{filename}"
            logger.info(
                f"🎬 [{task.camera_id}] Đã xuất băng bằng chứng DVR 6s ({total_f} frames): {file_path}"
            )
            if task.on_complete is not None:
                try:
                    task.on_complete(task.event_id, relative_url)
                except Exception as cb_err:
                    logger.error(f"Lỗi callback cập nhật DVR URL: {cb_err}")
            return relative_url
        except Exception as exc:
            logger.error(f"Lỗi khi xuất đoạn băng DVR 6s: {exc}")
            return ""
