"""Pydantic models cho module Quản lý Thư viện & Upload Video Demo."""

from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field


class VideoItemOut(BaseModel):
    """Thông tin chi tiết một tệp video demo công trường."""

    filename: str
    label: str
    path: str
    size_mb: float
    size_bytes: int = 0
    width: int = 0
    height: int = 0
    fps: float = 0.0
    duration_sec: float = 0.0
    is_builtin: bool = False
    uploaded_by: Optional[str] = None
    uploaded_at: Optional[str] = None
    description: str = ""


class VideoListResponse(BaseModel):
    """Phản hồi danh sách video công trường kèm giới hạn cấu hình upload."""

    status: str = "success"
    videos: List[VideoItemOut]
    max_upload_mb: int
    allowed_extensions: List[str]


class VideoUploadResponse(BaseModel):
    """Phản hồi sau khi tải lên video demo thành công."""

    status: str = "success"
    message: str
    video: VideoItemOut


class VideoUpdateRequest(BaseModel):
    """Yêu cầu cập nhật nhãn hiển thị hoặc mô tả cho video demo."""

    label: str = Field(..., min_length=1, max_length=120)
    description: Optional[str] = Field(default=None, max_length=400)
