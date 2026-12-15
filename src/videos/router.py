"""REST API Router quản lý Thư viện & Upload Video Demo từ trình duyệt."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile, status

from src.audit.models import AuditAction, AuditStatus
from src.audit.service import AuditService, get_audit_service
from src.auth.dependencies import (
    get_client_ip,
    get_current_user,
    get_user_agent,
    require_roles,
)
from src.auth.models import Role, UserOut
from src.videos.models import (
    VideoListResponse,
    VideoUpdateRequest,
    VideoUploadResponse,
)
from src.videos.service import (
    ALLOWED_VIDEO_EXTENSIONS,
    VideoLibraryService,
    get_video_library_service,
)

router = APIRouter(prefix="/api/videos", tags=["Video Library"])


@router.get("", response_model=VideoListResponse)
def list_available_videos(
    _: UserOut = Depends(get_current_user),
    video_service: VideoLibraryService = Depends(get_video_library_service),
) -> VideoListResponse:
    """Liệt kê toàn bộ video công trường (mẫu hệ thống & video quản trị viên đã tải lên)."""
    videos = video_service.list_videos()
    return VideoListResponse(
        status="success",
        videos=videos,
        max_upload_mb=video_service.max_upload_mb,
        allowed_extensions=list(ALLOWED_VIDEO_EXTENSIONS),
    )


@router.post(
    "/upload",
    response_model=VideoUploadResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_demo_video(
    request: Request,
    file: UploadFile = File(..., description="Tệp video demo (.mp4, .avi, .mov, .mkv, .webm)"),
    label: Optional[str] = Form(default=None, description="Tên hiển thị khu vực/kịch bản"),
    description: str = Form(default="", description="Mô tả ngắn nội dung video demo"),
    admin_user: UserOut = Depends(require_roles(Role.ADMIN)),
    video_service: VideoLibraryService = Depends(get_video_library_service),
    audit_service: AuditService = Depends(get_audit_service),
) -> VideoUploadResponse:
    """Tải lên tệp video demo từ trình duyệt bằng multipart/form-data (Chỉ Admin)."""
    saved_video = await video_service.save_uploaded_video(
        upload_file=file,
        label=label,
        description=description,
        uploaded_by=admin_user.username,
    )

    audit_service.record(
        action=AuditAction.VIDEO_UPLOADED,
        resource_type="video",
        resource_id=saved_video.filename,
        actor_id=admin_user.id,
        actor_username=admin_user.username,
        actor_role=admin_user.role.value,
        status=AuditStatus.SUCCESS,
        ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
        new_value={
            "filename": saved_video.filename,
            "label": saved_video.label,
            "size_mb": saved_video.size_mb,
            "resolution": f"{saved_video.width}x{saved_video.height}",
            "duration_sec": saved_video.duration_sec,
        },
        details=(
            f"Tải lên video demo '{saved_video.label}' ({saved_video.filename}, "
            f"{saved_video.size_mb} MB)."
        ),
    )

    return VideoUploadResponse(
        status="success",
        message=f"Đã tải lên video '{saved_video.label}' thành công.",
        video=saved_video,
    )


@router.patch("/{filename}")
def update_video_info(
    filename: str,
    payload: VideoUpdateRequest,
    request: Request,
    admin_user: UserOut = Depends(require_roles(Role.ADMIN)),
    video_service: VideoLibraryService = Depends(get_video_library_service),
    audit_service: AuditService = Depends(get_audit_service),
) -> dict:
    """Cập nhật nhãn hiển thị và mô tả của video demo (Chỉ Admin)."""
    updated_video, old_meta = video_service.update_video_metadata(
        filename=filename,
        label=payload.label,
        description=payload.description,
    )

    audit_service.record(
        action=AuditAction.VIDEO_UPDATED,
        resource_type="video",
        resource_id=updated_video.filename,
        actor_id=admin_user.id,
        actor_username=admin_user.username,
        actor_role=admin_user.role.value,
        status=AuditStatus.SUCCESS,
        ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
        old_value=old_meta,
        new_value={
            "label": updated_video.label,
            "description": updated_video.description,
        },
        details=f"Cập nhật nhãn video '{updated_video.filename}' thành '{updated_video.label}'.",
    )

    return {
        "status": "success",
        "message": "Đã cập nhật thông tin video demo.",
        "video": updated_video.model_dump(),
    }


@router.delete("/{filename}")
def delete_demo_video(
    filename: str,
    request: Request,
    admin_user: UserOut = Depends(require_roles(Role.ADMIN)),
    video_service: VideoLibraryService = Depends(get_video_library_service),
    audit_service: AuditService = Depends(get_audit_service),
) -> dict:
    """Xóa tệp video demo đã tải lên khỏi thư viện (Chỉ Admin)."""
    deleted_video = video_service.delete_video(filename)

    audit_service.record(
        action=AuditAction.VIDEO_DELETED,
        resource_type="video",
        resource_id=deleted_video.filename,
        actor_id=admin_user.id,
        actor_username=admin_user.username,
        actor_role=admin_user.role.value,
        status=AuditStatus.SUCCESS,
        ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
        old_value={
            "filename": deleted_video.filename,
            "label": deleted_video.label,
            "size_mb": deleted_video.size_mb,
        },
        details=f"Xóa video demo '{deleted_video.label}' ({deleted_video.filename}).",
    )

    return {
        "status": "success",
        "message": f"Đã xóa video '{deleted_video.label}'.",
        "filename": deleted_video.filename,
    }


@router.get("/{filename}/thumbnail")
def get_video_thumbnail(
    filename: str,
    _: UserOut = Depends(get_current_user),
    video_service: VideoLibraryService = Depends(get_video_library_service),
) -> dict:
    """Trích xuất khung hình đại diện JPEG dạng base64 để xem trước video demo."""
    thumb_data_url = video_service.get_thumbnail_data_url(filename)
    return {
        "status": "success",
        "filename": filename,
        "thumbnail": thumb_data_url,
    }
