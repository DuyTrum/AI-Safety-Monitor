import React, { useState } from "react";
import { apiFetch } from "../services/apiClient";
import { IconClose, IconKey, IconCheckCircle, IconAlertTriangle } from "./Icons";

export default function ChangePasswordModal({ isOpen, onClose }) {
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [feedback, setFeedback] = useState({ type: "", text: "" });

  if (!isOpen) return null;

  const handleClose = () => {
    setCurrentPassword("");
    setNewPassword("");
    setConfirmPassword("");
    setFeedback({ type: "", text: "" });
    onClose();
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (newPassword.length < 8) {
      setFeedback({ type: "error", text: "Mật khẩu mới phải có ít nhất 8 ký tự." });
      return;
    }
    if (newPassword !== confirmPassword) {
      setFeedback({ type: "error", text: "Xác nhận mật khẩu mới không trùng khớp." });
      return;
    }

    setSubmitting(true);
    setFeedback({ type: "", text: "" });
    try {
      const res = await apiFetch("/api/auth/change-password", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          current_password: currentPassword,
          new_password: newPassword,
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        setFeedback({
          type: "error",
          text: data.detail || "Không thể đổi mật khẩu.",
        });
      } else {
        setFeedback({
          type: "success",
          text: data.message || "Đã đổi mật khẩu thành công!",
        });
        setCurrentPassword("");
        setNewPassword("");
        setConfirmPassword("");
        setTimeout(() => handleClose(), 1200);
      }
    } catch (err) {
      setFeedback({ type: "error", text: err.message });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="modal-overlay" onClick={handleClose}>
      <div className="modal-box" onClick={(e) => e.stopPropagation()}>
        <div className="modal-head">
          <div className="modal-head-title">
            <IconKey size={15} />
            <span>Đổi Mật Khẩu Tài Khoản</span>
          </div>
          <button
            type="button"
            className="c-btn c-btn-ghost c-btn-icon-xs"
            onClick={handleClose}
            aria-label="Đóng"
          >
            <IconClose size={14} />
          </button>
        </div>

        <form onSubmit={handleSubmit}>
          <div className="modal-content">
            <div className="field-group">
              <label className="field-label" htmlFor="cp-current">
                Mật khẩu hiện tại
              </label>
              <input
                id="cp-current"
                type="password"
                className="c-input"
                style={{ width: "100%" }}
                value={currentPassword}
                onChange={(e) => setCurrentPassword(e.target.value)}
                required
              />
            </div>

            <div className="field-group">
              <label className="field-label" htmlFor="cp-new">
                Mật khẩu mới (tối thiểu 8 ký tự, gồm chữ và số)
              </label>
              <input
                id="cp-new"
                type="password"
                className="c-input"
                style={{ width: "100%" }}
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                minLength={8}
                required
              />
            </div>

            <div className="field-group">
              <label className="field-label" htmlFor="cp-confirm">
                Nhập lại mật khẩu mới
              </label>
              <input
                id="cp-confirm"
                type="password"
                className="c-input"
                style={{ width: "100%" }}
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                minLength={8}
                required
              />
            </div>

            {feedback.text && (
              <div
                className={
                  feedback.type === "error"
                    ? "login-error-banner"
                    : "admin-success-banner"
                }
              >
                {feedback.type === "error" ? (
                  <IconAlertTriangle size={14} />
                ) : (
                  <IconCheckCircle size={14} />
                )}
                <span>{feedback.text}</span>
              </div>
            )}
          </div>

          <div className="modal-foot">
            <button
              type="button"
              className="c-btn c-btn-ghost"
              onClick={handleClose}
            >
              Hủy
            </button>
            <button
              type="submit"
              className="c-btn c-btn-primary"
              disabled={submitting}
            >
              {submitting ? "Đang cập nhật..." : "Cập Nhật Mật Khẩu"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
