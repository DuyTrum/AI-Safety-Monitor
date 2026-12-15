import React, { useState, useEffect, useCallback, useRef } from "react";
import { apiFetch, uploadAuthFormData } from "../services/apiClient";
import {
  IconUpload,
  IconRefresh,
  IconSearch,
  IconTrash,
  IconPlay,
  IconEdit,
  IconClose,
  IconCheckCircle,
  IconAlertTriangle,
  IconVideoClip,
} from "./Icons";

function formatDuration(sec) {
  if (!sec || sec <= 0) return "—";
  const total = Math.round(sec);
  const mins = Math.floor(total / 60);
  const rem = total % 60;
  return `${String(mins).padStart(2, "0")}:${String(rem).padStart(2, "0")}`;
}

function formatDateTime(isoStr) {
  if (!isoStr) return "Mặc định hệ thống";
  try {
    return new Date(isoStr).toLocaleString("vi-VN");
  } catch {
    return isoStr;
  }
}

function deriveLabelFromFilename(name) {
  if (!name) return "";
  const stem = name.replace(/\.[^/.]+$/, "");
  return stem.replace(/[_-]+/g, " ").trim();
}

export default function VideoLibraryTab({
  onVideosChanged,
  onLaunchVideoOnCamera,
}) {
  const [videos, setVideos] = useState([]);
  const [maxUploadMb, setMaxUploadMb] = useState(200);
  const [allowedExts, setAllowedExts] = useState([".mp4", ".avi", ".mov", ".mkv", ".webm"]);
  const [loading, setLoading] = useState(false);
  const [search, setSearch] = useState("");
  const [sourceFilter, setSourceFilter] = useState("all");
  const [banner, setBanner] = useState({ type: "", text: "" });
  const [thumbnails, setThumbnails] = useState({});

  // Upload form state
  const fileInputRef = useRef(null);
  const [selectedFile, setSelectedFile] = useState(null);
  const [uploadLabel, setUploadLabel] = useState("");
  const [uploadDesc, setUploadDesc] = useState("");
  const [isDragging, setIsDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);

  // Edit metadata modal state
  const [editingVideo, setEditingVideo] = useState(null);
  const [editLabel, setEditLabel] = useState("");
  const [editDesc, setEditDesc] = useState("");
  const [savingEdit, setSavingEdit] = useState(false);

  const showFeedback = (type, text) => {
    setBanner({ type, text });
    if (type === "success") {
      setTimeout(() => {
        setBanner((prev) => (prev.text === text ? { type: "", text: "" } : prev));
      }, 4000);
    }
  };

  const fetchThumbnails = useCallback(async (videoItems) => {
    const missing = videoItems.filter((v) => v?.filename);
    for (const item of missing) {
      try {
        const res = await apiFetch(
          `/api/videos/${encodeURIComponent(item.filename)}/thumbnail`
        );
        if (res.ok) {
          const data = await res.json();
          if (data.thumbnail) {
            setThumbnails((prev) => ({ ...prev, [item.filename]: data.thumbnail }));
          }
        }
      } catch {
        // ignore thumbnail errors silently
      }
    }
  }, []);

  const fetchVideos = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiFetch("/api/videos");
      if (res.ok) {
        const data = await res.json();
        const list = data.videos || [];
        setVideos(list);
        if (data.max_upload_mb) setMaxUploadMb(data.max_upload_mb);
        if (Array.isArray(data.allowed_extensions) && data.allowed_extensions.length > 0) {
          setAllowedExts(data.allowed_extensions);
        }
        onVideosChanged?.(list);
        fetchThumbnails(list);
      } else {
        const err = await res.json().catch(() => ({}));
        showFeedback("error", err.detail || "Không thể tải danh sách thư viện video.");
      }
    } catch (err) {
      showFeedback("error", `Lỗi kết nối: ${err.message}`);
    } finally {
      setLoading(false);
    }
  }, [fetchThumbnails, onVideosChanged]);

  useEffect(() => {
    fetchVideos();
  }, [fetchVideos]);

  const validateAndSelectFile = (file) => {
    if (!file) return;
    const lowerName = file.name.toLowerCase();
    const hasValidExt = allowedExts.some((ext) => lowerName.endsWith(ext));
    if (!hasValidExt) {
      showFeedback(
        "error",
        `Định dạng tệp '${file.name}' chưa được hỗ trợ. Vui lòng chọn: ${allowedExts.join(", ")}.`
      );
      return;
    }
    const maxBytes = maxUploadMb * 1024 * 1024;
    if (file.size > maxBytes) {
      showFeedback(
        "error",
        `Tệp '${file.name}' (${(file.size / (1024 * 1024)).toFixed(1)} MB) vượt giới hạn tối đa ${maxUploadMb} MB.`
      );
      return;
    }
    setBanner({ type: "", text: "" });
    setSelectedFile(file);
    setUploadLabel((prev) => prev.trim() || deriveLabelFromFilename(file.name));
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setIsDragging(false);
    const file = e.dataTransfer?.files?.[0];
    if (file) validateAndSelectFile(file);
  };

  const handleUploadSubmit = async (e) => {
    e.preventDefault();
    if (!selectedFile) {
      showFeedback("error", "Vui lòng chọn một tệp video từ máy tính trước khi tải lên.");
      return;
    }
    setUploading(true);
    setUploadProgress(0);
    setBanner({ type: "", text: "" });

    try {
      const formData = new FormData();
      formData.append("file", selectedFile);
      formData.append("label", uploadLabel.trim() || deriveLabelFromFilename(selectedFile.name));
      formData.append("description", uploadDesc.trim());

      const result = await uploadAuthFormData("/api/videos/upload", formData, {
        onProgress: (pct) => setUploadProgress(pct),
      });

      if (!result.ok) {
        showFeedback(
          "error",
          result.data?.detail || `Tải lên thất bại (HTTP ${result.status}).`
        );
      } else {
        setSelectedFile(null);
        setUploadLabel("");
        setUploadDesc("");
        setUploadProgress(0);
        if (fileInputRef.current) fileInputRef.current.value = "";
        showFeedback(
          "success",
          result.data?.message || "Đã tải lên video demo thành công."
        );
        await fetchVideos();
      }
    } catch (err) {
      showFeedback("error", err.message || "Lỗi trong quá trình tải tệp lên.");
    } finally {
      setUploading(false);
    }
  };

  const openEditModal = (video) => {
    setEditingVideo(video);
    setEditLabel(video.label || "");
    setEditDesc(video.description || "");
  };

  const handleSaveEdit = async (e) => {
    e.preventDefault();
    if (!editingVideo) return;
    setSavingEdit(true);
    try {
      const res = await apiFetch(
        `/api/videos/${encodeURIComponent(editingVideo.filename)}`,
        {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            label: editLabel.trim(),
            description: editDesc.trim(),
          }),
        }
      );
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        showFeedback("error", data.detail || "Không thể cập nhật nhãn video.");
      } else {
        setEditingVideo(null);
        showFeedback("success", `Đã cập nhật nhãn cho '${editingVideo.filename}'.`);
        await fetchVideos();
      }
    } catch (err) {
      showFeedback("error", err.message);
    } finally {
      setSavingEdit(false);
    }
  };

  const handleDeleteVideo = async (video) => {
    if (video.is_builtin) return;
    if (
      !window.confirm(
        `Bạn có chắc chắn muốn xóa vĩnh viễn video '${video.label}' (${video.filename}) khỏi máy chủ không?`
      )
    ) {
      return;
    }
    try {
      const res = await apiFetch(
        `/api/videos/${encodeURIComponent(video.filename)}`,
        { method: "DELETE" }
      );
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        showFeedback("error", data.detail || "Không thể xóa video.");
      } else {
        showFeedback("success", data.message || `Đã xóa video '${video.label}'.`);
        await fetchVideos();
      }
    } catch (err) {
      showFeedback("error", err.message);
    }
  };

  const filteredVideos = videos.filter((v) => {
    if (sourceFilter === "uploaded" && v.is_builtin) return false;
    if (sourceFilter === "builtin" && !v.is_builtin) return false;
    if (search.trim()) {
      const q = search.trim().toLowerCase();
      return (
        String(v.label || "").toLowerCase().includes(q) ||
        String(v.filename || "").toLowerCase().includes(q) ||
        String(v.description || "").toLowerCase().includes(q)
      );
    }
    return true;
  });

  const uploadedCount = videos.filter((v) => !v.is_builtin).length;

  return (
    <div className="admin-tab-body">
      {/* KHỐI TẢI LÊN VIDEO DEMO TỪ TRÌNH DUYỆT */}
      <form className="video-upload-panel" onSubmit={handleUploadSubmit}>
        <div className="video-upload-head">
          <div>
            <h2 className="video-upload-title">Tải Lên Video Demo Từ Máy Tính</h2>
            <p className="video-upload-sub">
              Hỗ trợ {allowedExts.join(", ").toUpperCase()} · Tối đa{" "}
              <span className="mono-cell">{maxUploadMb} MB</span> · Tự động kiểm định codec qua OpenCV và nạp ngay vào danh sách nguồn Camera.
            </p>
          </div>
          {selectedFile && !uploading && (
            <button
              type="button"
              className="c-btn c-btn-ghost c-btn-xs"
              onClick={() => {
                setSelectedFile(null);
                setUploadLabel("");
                setUploadDesc("");
                if (fileInputRef.current) fileInputRef.current.value = "";
              }}
            >
              <IconClose size={12} />
              <span>Bỏ chọn tệp</span>
            </button>
          )}
        </div>

        <div className="video-upload-grid">
          <div
            className={`video-dropzone ${isDragging ? "is-dragging" : ""} ${
              selectedFile ? "has-file" : ""
            }`}
            onDragOver={(e) => {
              e.preventDefault();
              setIsDragging(true);
            }}
            onDragLeave={() => setIsDragging(false)}
            onDrop={handleDrop}
            onClick={() => !uploading && fileInputRef.current?.click()}
            role="button"
            tabIndex={0}
            onKeyDown={(e) => {
              if ((e.key === "Enter" || e.key === " ") && !uploading) {
                e.preventDefault();
                fileInputRef.current?.click();
              }
            }}
            aria-label="Chọn hoặc kéo thả tệp video demo vào đây"
          >
            <input
              ref={fileInputRef}
              type="file"
              accept={allowedExts.join(",") + ",video/*"}
              className="video-file-input-hidden"
              disabled={uploading}
              onChange={(e) => validateAndSelectFile(e.target.files?.[0])}
            />
            <div className="video-dropzone-icon">
              <IconUpload size={18} />
            </div>
            {selectedFile ? (
              <div className="video-dropzone-copy">
                <strong className="mono-cell">{selectedFile.name}</strong>
                <span>
                  {(selectedFile.size / (1024 * 1024)).toFixed(2)} MB · Nhấp để đổi tệp khác
                </span>
              </div>
            ) : (
              <div className="video-dropzone-copy">
                <strong>Kéo thả tệp video vào đây hoặc nhấp để chọn từ máy</strong>
                <span>Khuyến nghị MP4 (H.264) 720p–1080p để đạt tốc độ nhận diện YOLO11 tối ưu</span>
              </div>
            )}
          </div>

          <div className="video-upload-meta">
            <div className="field-group">
              <label className="field-label" htmlFor="video-upload-label">
                Tên khu vực / Nhãn hiển thị
              </label>
              <input
                id="video-upload-label"
                type="text"
                className="c-input"
                style={{ width: "100%" }}
                placeholder="VD: Cổng Bắc — Kiểm tra mũ & áo ca sáng"
                value={uploadLabel}
                onChange={(e) => setUploadLabel(e.target.value)}
                maxLength={120}
                disabled={uploading}
              />
            </div>

            <div className="field-group">
              <label className="field-label" htmlFor="video-upload-desc">
                Mô tả kịch bản demo (tùy chọn)
              </label>
              <input
                id="video-upload-desc"
                type="text"
                className="c-input"
                style={{ width: "100%" }}
                placeholder="VD: Góc quay giàn giáo tầng 4, kiểm tra thiếu dây đai an toàn..."
                value={uploadDesc}
                onChange={(e) => setUploadDesc(e.target.value)}
                maxLength={400}
                disabled={uploading}
              />
            </div>

            <div className="video-upload-actions">
              <button
                type="submit"
                className="c-btn c-btn-primary"
                disabled={uploading || !selectedFile}
              >
                <IconUpload size={13} />
                <span>
                  {uploading
                    ? uploadProgress < 100
                      ? `Đang tải lên ${uploadProgress}%...`
                      : "Đang kiểm định video..."
                    : "Tải Lên Thư Viện"}
                </span>
              </button>
            </div>
          </div>
        </div>

        {uploading && (
          <div className="video-progress-wrap" role="progressbar" aria-valuenow={uploadProgress} aria-valuemin={0} aria-valuemax={100}>
            <div className="video-progress-track">
              <div
                className="video-progress-fill"
                style={{ transform: `scaleX(${Math.max(0, Math.min(100, uploadProgress)) / 100})` }}
              />
            </div>
            <span className="mono-cell video-progress-text">
              {uploadProgress < 100
                ? `${uploadProgress}% — Đang truyền tệp tới máy chủ...`
                : "100% — Đang kiểm tra khung hình bằng OpenCV..."}
            </span>
          </div>
        )}
      </form>

      {banner.text && (
        <div
          className={
            banner.type === "error"
              ? "login-error-banner"
              : "admin-success-banner"
          }
        >
          {banner.type === "error" ? (
            <IconAlertTriangle size={14} />
          ) : (
            <IconCheckCircle size={14} />
          )}
          <span>{banner.text}</span>
        </div>
      )}

      {/* THANH LỌC THƯ VIỆN VIDEO */}
      <div className="admin-filter-bar">
        <div className="admin-filter-left">
          <div className="admin-search-wrap">
            <IconSearch size={13} />
            <input
              type="text"
              className="c-input admin-search-input"
              placeholder="Tìm tên khu vực, tên tệp..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          <select
            className="c-select"
            value={sourceFilter}
            onChange={(e) => setSourceFilter(e.target.value)}
            aria-label="Lọc nguồn video"
          >
            <option value="all">Tất cả video ({videos.length})</option>
            <option value="uploaded">Video đã tải lên ({uploadedCount})</option>
            <option value="builtin">Mẫu hệ thống ({videos.length - uploadedCount})</option>
          </select>
        </div>

        <div className="admin-filter-right">
          <span className="analytics-sub-badge">{filteredVideos.length} tệp video</span>
          <button
            type="button"
            className="c-btn c-btn-ghost c-btn-xs"
            onClick={fetchVideos}
            disabled={loading}
          >
            <IconRefresh size={12} />
            <span>Làm mới</span>
          </button>
        </div>
      </div>

      {/* BẢNG THƯ VIỆN VIDEO */}
      <div className="analytics-card admin-table-card">
        <div className="scorecard-table-wrap">
          <table className="scorecard-table">
            <thead>
              <tr>
                <th style={{ width: "120px" }}>Xem trước</th>
                <th>Tên khu vực & Tệp nguồn</th>
                <th>Thông số kỹ thuật</th>
                <th>Phân loại & Người tải</th>
                <th style={{ textAlign: "right" }}>Thao tác</th>
              </tr>
            </thead>
            <tbody>
              {filteredVideos.length === 0 ? (
                <tr>
                  <td
                    colSpan={5}
                    style={{ textAlign: "center", padding: "28px", color: "var(--text-dim)" }}
                  >
                    {loading
                      ? "Đang tải thư viện video..."
                      : "Chưa có tệp video nào khớp bộ lọc. Hãy tải lên video demo ở khung phía trên."}
                  </td>
                </tr>
              ) : (
                filteredVideos.map((video) => (
                  <tr key={video.filename}>
                    <td>
                      <div className="video-thumb-cell">
                        {thumbnails[video.filename] ? (
                          <img
                            src={thumbnails[video.filename]}
                            alt={video.label}
                            className="video-thumb-img"
                          />
                        ) : (
                          <div className="video-thumb-placeholder">
                            <IconVideoClip size={16} />
                          </div>
                        )}
                      </div>
                    </td>
                    <td>
                      <div style={{ fontWeight: 700, color: "var(--text-head)" }}>
                        {video.label}
                      </div>
                      <div className="cell-sub-mono">{video.path}</div>
                      {video.description && (
                        <div className="video-desc-line">{video.description}</div>
                      )}
                    </td>
                    <td>
                      <div className="video-spec-chips">
                        <span className="mono-cell video-spec-item">
                          {video.width > 0 && video.height > 0
                            ? `${video.width}×${video.height}`
                            : "—"}
                        </span>
                        <span className="mono-cell video-spec-item">
                          {video.fps > 0 ? `${Math.round(video.fps)} FPS` : "—"}
                        </span>
                        <span className="mono-cell video-spec-item">
                          {formatDuration(video.duration_sec)}
                        </span>
                        <span className="mono-cell video-spec-item">
                          {video.size_mb} MB
                        </span>
                      </div>
                    </td>
                    <td>
                      <div>
                        <span
                          className={`role-pill ${
                            video.is_builtin ? "role-pill-viewer" : "role-pill-admin"
                          }`}
                        >
                          {video.is_builtin ? "MẪU HỆ THỐNG" : "TẢI LÊN"}
                        </span>
                      </div>
                      <div className="cell-sub-mono" style={{ marginTop: "4px" }}>
                        {video.uploaded_by ? `@${video.uploaded_by} · ` : ""}
                        {formatDateTime(video.uploaded_at)}
                      </div>
                    </td>
                    <td>
                      <div className="admin-row-actions">
                        {onLaunchVideoOnCamera && (
                          <button
                            type="button"
                            className="c-btn c-btn-primary-soft c-btn-xs"
                            onClick={() => onLaunchVideoOnCamera(video)}
                            title="Mở ngay video này thành một kênh giám sát trên ma trận Camera"
                          >
                            <IconPlay size={10} />
                            <span>Phát Camera</span>
                          </button>
                        )}
                        <button
                          type="button"
                          className="c-btn c-btn-ghost c-btn-xs"
                          onClick={() => openEditModal(video)}
                        >
                          <IconEdit size={11} />
                          <span>Sửa nhãn</span>
                        </button>
                        <button
                          type="button"
                          className="c-btn c-btn-ghost c-btn-xs"
                          onClick={() => handleDeleteVideo(video)}
                          disabled={video.is_builtin}
                          title={
                            video.is_builtin
                              ? "Video mẫu mặc định được bảo vệ cho bộ 4 kênh mẫu"
                              : `Xóa tệp ${video.filename}`
                          }
                        >
                          <IconTrash size={11} />
                          <span>Xóa</span>
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* MODAL SỬA NHÃN & MÔ TẢ VIDEO */}
      {editingVideo && (
        <div className="modal-overlay" onClick={() => setEditingVideo(null)}>
          <div className="modal-box" onClick={(e) => e.stopPropagation()}>
            <div className="modal-head">
              <div className="modal-head-title">
                <IconEdit size={15} />
                <span>Chỉnh Sửa Thông Tin Video Demo</span>
              </div>
              <button
                type="button"
                className="c-btn c-btn-ghost c-btn-icon-xs"
                onClick={() => setEditingVideo(null)}
                aria-label="Đóng"
              >
                <IconClose size={14} />
              </button>
            </div>
            <form onSubmit={handleSaveEdit}>
              <div className="modal-content">
                <div className="field-group">
                  <label className="field-label">Tệp nguồn trên máy chủ</label>
                  <input
                    type="text"
                    className="c-input mono-cell"
                    style={{ width: "100%" }}
                    value={editingVideo.path}
                    disabled
                  />
                </div>
                <div className="field-group">
                  <label className="field-label">Tên khu vực / Nhãn hiển thị</label>
                  <input
                    type="text"
                    className="c-input"
                    style={{ width: "100%" }}
                    value={editLabel}
                    onChange={(e) => setEditLabel(e.target.value)}
                    maxLength={120}
                    required
                  />
                </div>
                <div className="field-group">
                  <label className="field-label">Mô tả kịch bản demo</label>
                  <textarea
                    className="c-input template-textarea"
                    rows={3}
                    style={{ width: "100%" }}
                    value={editDesc}
                    onChange={(e) => setEditDesc(e.target.value)}
                    maxLength={400}
                  />
                </div>
              </div>
              <div className="modal-foot">
                <button
                  type="button"
                  className="c-btn c-btn-ghost"
                  onClick={() => setEditingVideo(null)}
                >
                  Hủy
                </button>
                <button
                  type="submit"
                  className="c-btn c-btn-primary"
                  disabled={savingEdit}
                >
                  {savingEdit ? "Đang lưu..." : "Lưu Thông Tin"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
