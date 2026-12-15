"""Dịch vụ quản lý thư viện và tải lên video demo công trường từ trình duyệt.

Cung cấp các thao tác an toàn:
- Streaming ghi tệp theo từng khối (1MB) với giới hạn dung lượng.
- Xác thực khả năng giải mã thực sự bằng OpenCV (ngăn tệp giả mạo).
- Chống Path Traversal tuyệt đối, quản lý metadata trong configs/video_catalog.json.
- Bảo vệ các video mẫu mặc định của hệ thống khỏi thao tác xóa nhầm.
"""

from __future__ import annotations

import base64
import json
import logging
import os
import re
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
from fastapi import HTTPException, UploadFile, status

from src.utils.text_utils import strip_accents
from src.videos.models import VideoItemOut

logger = logging.getLogger("VideoLibraryService")

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ALLOWED_VIDEO_EXTENSIONS: Tuple[str, ...] = (".mp4", ".avi", ".mov", ".mkv", ".webm")
UPLOAD_CHUNK_SIZE = 1024 * 1024  # 1 MiB mỗi lần đọc/ghi

BUILTIN_CURATED_LABELS: Dict[str, str] = {
    "42926-434300944.mp4": "Khu A — Toàn Cảnh Sàn Thi Công Mái",
    "real_ppe_site_02.mp4": "Khu B — Cổng Kiểm Soát & Xe Cơ Giới",
    "67460-522170651_medium.mp4": "Khu C — Bãi Vật Liệu (Vi Phạm Không Mũ)",
    "real_ppe_site_03.mp4": "Khu D — Lắp Đặt Thiết Bị (Đạt Chuẩn PPE)",
    "real_ppe_site_01.mp4": "Khu E — Kiểm Định Kỹ Thuật Hiện Trường",
}

_FILENAME_SAFE_RE = re.compile(r"[^a-zA-Z0-9_-]+")


def _get_default_max_upload_mb() -> int:
    """Đọc giới hạn dung lượng video tải lên tối đa (MB) từ biến môi trường."""
    raw = os.getenv("MAX_VIDEO_UPLOAD_MB", "200").strip()
    try:
        val = int(raw)
    except ValueError:
        val = 200
    return max(5, min(val, 2048))


def _default_label_from_filename(filename: str) -> str:
    """Tạo nhãn hiển thị dễ đọc mặc định từ tên tệp video."""
    stem = Path(filename).stem
    cleaned = re.sub(r"[_-]+", " ", stem).strip()
    return cleaned.title() if cleaned else filename


class VideoLibraryService:
    """Quản lý lưu trữ, metadata và kiểm định tệp video demo trong `data/videos`."""

    def __init__(
        self,
        videos_dir: Optional[Path] = None,
        catalog_path: Optional[Path] = None,
        max_upload_mb: Optional[int] = None,
    ) -> None:
        env_videos_dir = os.getenv("VIDEOS_DIR", "").strip()
        env_catalog_path = os.getenv("VIDEO_CATALOG_PATH", "").strip()

        self.videos_dir = Path(
            videos_dir
            if videos_dir is not None
            else (Path(env_videos_dir) if env_videos_dir else PROJECT_ROOT / "data" / "videos")
        ).resolve()
        self.catalog_path = Path(
            catalog_path
            if catalog_path is not None
            else (
                Path(env_catalog_path)
                if env_catalog_path
                else PROJECT_ROOT / "configs" / "video_catalog.json"
            )
        ).resolve()
        self.max_upload_mb = (
            max(1, int(max_upload_mb))
            if max_upload_mb is not None
            else _get_default_max_upload_mb()
        )
        self._lock = threading.Lock()
        self.videos_dir.mkdir(parents=True, exist_ok=True)

    @property
    def max_upload_bytes(self) -> int:
        """Giới hạn dung lượng tải lên tối đa tính theo byte."""
        return self.max_upload_mb * 1024 * 1024

    def _load_catalog(self) -> Dict[str, Dict[str, Any]]:
        """Đọc tệp metadata JSON của thư viện video (không ném lỗi nếu chưa tồn tại)."""
        if not self.catalog_path.exists():
            return {}
        try:
            with self.catalog_path.open("r", encoding="utf-8") as fh:
                data = json.load(fh)
            videos_map = data.get("videos", {}) if isinstance(data, dict) else {}
            return videos_map if isinstance(videos_map, dict) else {}
        except Exception as exc:
            logger.error("Lỗi khi đọc video catalog %s: %s", self.catalog_path, exc)
            return {}

    def _save_catalog(self, catalog: Dict[str, Dict[str, Any]]) -> None:
        """Ghi nguyên tử tệp metadata JSON của thư viện video."""
        self.catalog_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self.catalog_path.with_suffix(".json.tmp")
        payload = {
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "videos": catalog,
        }
        with tmp_path.open("w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
        os.replace(tmp_path, self.catalog_path)

    def _resolve_safe_video_path(self, filename: str) -> Path:
        """Kiểm tra tên tệp hợp lệ và bảo vệ tuyệt đối chống Path Traversal."""
        raw = (filename or "").strip()
        if not raw or "/" in raw or "\\" in raw or raw in (".", ".."):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Tên tệp video không hợp lệ.",
            )
        candidate = (self.videos_dir / raw).resolve()
        try:
            if os.path.commonpath([str(self.videos_dir), str(candidate)]) != str(self.videos_dir):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Đường dẫn video nằm ngoài thư mục cho phép.",
                )
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Đường dẫn video không hợp lệ.",
            ) from exc

        if candidate.suffix.lower() not in ALLOWED_VIDEO_EXTENSIONS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Định dạng video không hỗ trợ. Chỉ chấp nhận: {', '.join(ALLOWED_VIDEO_EXTENSIONS)}",
            )
        return candidate

    def _build_safe_target_filename(self, original_filename: str) -> str:
        """Chuẩn hóa tên tệp video tải lên thành tên an toàn duy nhất trong `videos_dir`."""
        base_name = os.path.basename((original_filename or "").strip())
        if not base_name:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Thiếu tên tệp video tải lên.",
            )

        ext = Path(base_name).suffix.lower()
        if ext not in ALLOWED_VIDEO_EXTENSIONS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Định dạng '{ext or 'không xác định'}' không được hỗ trợ. "
                    f"Vui lòng chọn tệp: {', '.join(ALLOWED_VIDEO_EXTENSIONS)}"
                ),
            )

        ascii_stem = strip_accents(Path(base_name).stem)
        safe_stem = _FILENAME_SAFE_RE.sub("_", ascii_stem).strip("_-").lower()
        if not safe_stem:
            safe_stem = "demo_video"
        safe_stem = safe_stem[:64]

        candidate = f"{safe_stem}{ext}"
        if (self.videos_dir / candidate).exists() or candidate in BUILTIN_CURATED_LABELS:
            unique_tag = datetime.now().strftime("%Y%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:4]
            candidate = f"{safe_stem}_{unique_tag}{ext}"
        return candidate

    @staticmethod
    def probe_video_metadata(file_path: Path) -> Dict[str, Any]:
        """Kiểm định tệp video bằng OpenCV và trích xuất độ phân giải, FPS, thời lượng."""
        cap = cv2.VideoCapture(str(file_path))
        try:
            if not cap.isOpened():
                raise ValueError("OpenCV không thể mở luồng video từ tệp này.")

            ret, frame = cap.read()
            if not ret or frame is None or frame.size == 0:
                raise ValueError("Không thể giải mã khung hình hợp lệ từ tệp video.")

            height, width = frame.shape[:2]
            raw_fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
            fps = round(raw_fps, 2) if 0.5 <= raw_fps <= 240.0 else 0.0
            frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
            duration_sec = round(frame_count / fps, 1) if (fps > 0 and frame_count > 0) else 0.0

            return {
                "width": int(width),
                "height": int(height),
                "fps": fps,
                "duration_sec": duration_sec,
            }
        finally:
            cap.release()

    def _build_item(
        self,
        file_path: Path,
        catalog_entry: Optional[Dict[str, Any]] = None,
    ) -> VideoItemOut:
        """Tạo đối tượng `VideoItemOut` từ tệp trên đĩa và metadata catalog."""
        fname = file_path.name
        entry = catalog_entry or {}
        size_bytes = file_path.stat().st_size
        size_mb = round(size_bytes / (1024 * 1024), 2)
        is_builtin = fname in BUILTIN_CURATED_LABELS

        label = (
            str(entry.get("label") or "").strip()
            or BUILTIN_CURATED_LABELS.get(fname)
            or _default_label_from_filename(fname)
        )

        return VideoItemOut(
            filename=fname,
            label=label,
            path=f"data/videos/{fname}",
            size_mb=size_mb,
            size_bytes=size_bytes,
            width=int(entry.get("width") or 0),
            height=int(entry.get("height") or 0),
            fps=float(entry.get("fps") or 0.0),
            duration_sec=float(entry.get("duration_sec") or 0.0),
            is_builtin=is_builtin,
            uploaded_by=entry.get("uploaded_by"),
            uploaded_at=entry.get("uploaded_at"),
            description=str(entry.get("description") or ""),
        )

    def list_videos(self) -> List[VideoItemOut]:
        """Liệt kê toàn bộ video demo trong `data/videos` kèm metadata đã lưu."""
        if not self.videos_dir.exists():
            return []

        with self._lock:
            catalog = self._load_catalog()
            catalog_dirty = False
            disk_files = sorted(
                [
                    p
                    for p in self.videos_dir.iterdir()
                    if p.is_file()
                    and not p.name.endswith(".tmp")
                    and p.suffix.lower() in ALLOWED_VIDEO_EXTENSIONS
                ],
                key=lambda p: p.name.lower(),
            )

            items: List[VideoItemOut] = []
            for vf in disk_files:
                fname = vf.name
                entry = dict(catalog.get(fname, {}))
                # Trích xuất và cache thông số kỹ thuật nếu tệp chưa có metadata kích thước
                if not entry.get("width") or not entry.get("height"):
                    try:
                        meta = self.probe_video_metadata(vf)
                        entry.update(meta)
                        catalog[fname] = entry
                        catalog_dirty = True
                    except Exception as exc:
                        logger.warning("Không thể đọc metadata video %s: %s", fname, exc)
                items.append(self._build_item(vf, entry))

            if catalog_dirty:
                try:
                    self._save_catalog(catalog)
                except Exception as exc:
                    logger.warning("Không thể lưu cache metadata video: %s", exc)

        # Ưu tiên hiển thị video người dùng tải lên mới nhất trước, sau đó tới bộ video mẫu
        uploaded_items = [it for it in items if not it.is_builtin]
        uploaded_items.sort(key=lambda it: it.uploaded_at or "", reverse=True)
        builtin_order = list(BUILTIN_CURATED_LABELS.keys())
        builtin_items = [it for it in items if it.is_builtin]
        builtin_items.sort(
            key=lambda it: (
                builtin_order.index(it.filename)
                if it.filename in builtin_order
                else 999
            )
        )
        return uploaded_items + builtin_items

    async def save_uploaded_video(
        self,
        upload_file: UploadFile,
        label: Optional[str] = None,
        description: str = "",
        uploaded_by: str = "admin",
    ) -> VideoItemOut:
        """Nhận tệp video multipart theo từng khối 1MB, xác thực bằng OpenCV và lưu vào thư viện."""
        self.videos_dir.mkdir(parents=True, exist_ok=True)
        target_filename = self._build_safe_target_filename(upload_file.filename or "")
        target_path = self.videos_dir / target_filename
        temp_path = self.videos_dir / f".upload_{uuid.uuid4().hex}.tmp"

        total_bytes = 0
        try:
            with temp_path.open("wb") as out_fh:
                while True:
                    chunk = await upload_file.read(UPLOAD_CHUNK_SIZE)
                    if not chunk:
                        break
                    total_bytes += len(chunk)
                    if total_bytes > self.max_upload_bytes:
                        raise HTTPException(
                            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                            detail=(
                                f"Dung lượng tệp vượt quá giới hạn tối đa "
                                f"{self.max_upload_mb} MB."
                            ),
                        )
                    out_fh.write(chunk)

            if total_bytes == 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Tệp video tải lên bị rỗng (0 byte).",
                )

            try:
                meta = self.probe_video_metadata(temp_path)
            except Exception as exc:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        "Tệp không phải là video hợp lệ hoặc codec không thể giải mã "
                        f"({exc}). Vui lòng dùng định dạng MP4 (H.264), AVI, MOV hoặc WEBM."
                    ),
                ) from exc

            os.replace(temp_path, target_path)

            clean_label = (label or "").strip()[:120] or _default_label_from_filename(
                upload_file.filename or target_filename
            )
            clean_desc = (description or "").strip()[:400]
            uploaded_at = datetime.now(timezone.utc).isoformat()

            entry = {
                "label": clean_label,
                "description": clean_desc,
                "uploaded_by": uploaded_by,
                "uploaded_at": uploaded_at,
                "original_filename": os.path.basename(upload_file.filename or target_filename),
                **meta,
            }

            with self._lock:
                catalog = self._load_catalog()
                catalog[target_filename] = entry
                self._save_catalog(catalog)

            logger.info(
                "Người dùng '%s' đã tải lên video demo '%s' (%.2f MB, %dx%d).",
                uploaded_by,
                target_filename,
                total_bytes / (1024 * 1024),
                meta["width"],
                meta["height"],
            )
            return self._build_item(target_path, entry)
        except HTTPException:
            if temp_path.exists():
                try:
                    temp_path.unlink()
                except OSError:
                    pass
            raise
        except Exception as exc:
            if temp_path.exists():
                try:
                    temp_path.unlink()
                except OSError:
                    pass
            logger.error("Lỗi khi lưu video tải lên '%s': %s", target_filename, exc)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Không thể lưu tệp video trên máy chủ: {exc}",
            ) from exc
        finally:
            await upload_file.close()

    def update_video_metadata(
        self,
        filename: str,
        label: str,
        description: Optional[str] = None,
    ) -> Tuple[VideoItemOut, Dict[str, Any]]:
        """Cập nhật nhãn hiển thị và mô tả cho video demo (trả về bản mới & snapshot cũ)."""
        target_path = self._resolve_safe_video_path(filename)
        if not target_path.is_file():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy tệp video '{filename}'.",
            )

        clean_label = label.strip()[:120]
        if not clean_label:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Nhãn hiển thị của video không được để trống.",
            )

        with self._lock:
            catalog = self._load_catalog()
            old_entry = dict(catalog.get(target_path.name, {}))
            old_item = self._build_item(target_path, old_entry)

            new_entry = dict(old_entry)
            new_entry["label"] = clean_label
            if description is not None:
                new_entry["description"] = description.strip()[:400]
            catalog[target_path.name] = new_entry
            self._save_catalog(catalog)

        updated_item = self._build_item(target_path, new_entry)
        return updated_item, {"label": old_item.label, "description": old_item.description}

    def delete_video(self, filename: str) -> VideoItemOut:
        """Xóa một tệp video demo do người dùng tải lên (bảo vệ bộ video mẫu mặc định)."""
        target_path = self._resolve_safe_video_path(filename)
        if not target_path.is_file():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy tệp video '{filename}'.",
            )
        if target_path.name in BUILTIN_CURATED_LABELS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Không thể xóa video mẫu mặc định của hệ thống (đang dùng cho bộ 4 kênh mẫu).",
            )

        with self._lock:
            catalog = self._load_catalog()
            old_entry = catalog.pop(target_path.name, {})
            deleted_item = self._build_item(target_path, old_entry)
            try:
                target_path.unlink()
            except OSError as exc:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail=f"Không thể xóa tệp video trên đĩa: {exc}",
                ) from exc
            self._save_catalog(catalog)

        logger.info("Đã xóa video demo '%s'.", target_path.name)
        return deleted_item

    def get_thumbnail_data_url(self, filename: str, max_width: int = 420) -> str:
        """Trích xuất khung hình đại diện dạng base64 data URL cho video demo."""
        target_path = self._resolve_safe_video_path(filename)
        if not target_path.is_file():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy tệp video '{filename}'.",
            )

        cap = cv2.VideoCapture(str(target_path))
        try:
            if not cap.isOpened():
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Không thể đọc khung hình xem trước từ tệp video.",
                )
            total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
            sample_idx = min(15, max(0, total_frames // 5))
            if sample_idx > 0:
                cap.set(cv2.CAP_PROP_POS_FRAMES, sample_idx)
            ret, frame = cap.read()
            if not ret or frame is None:
                cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                ret, frame = cap.read()
            if not ret or frame is None:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Không thể trích xuất ảnh xem trước từ tệp video.",
                )

            h, w = frame.shape[:2]
            if w > max_width:
                scale = max_width / float(w)
                frame = cv2.resize(
                    frame,
                    (max_width, max(1, int(h * scale))),
                    interpolation=cv2.INTER_AREA,
                )

            ok, encoded = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
            if not ok:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="Không thể mã hóa ảnh xem trước JPEG.",
                )
            b64 = base64.b64encode(encoded.tobytes()).decode("utf-8")
            return f"data:image/jpeg;base64,{b64}"
        finally:
            cap.release()


_video_library_service: Optional[VideoLibraryService] = None


def get_video_library_service() -> VideoLibraryService:
    """Trả về singleton VideoLibraryService dùng chung toàn ứng dụng."""
    global _video_library_service
    if _video_library_service is None:
        _video_library_service = VideoLibraryService()
    return _video_library_service
