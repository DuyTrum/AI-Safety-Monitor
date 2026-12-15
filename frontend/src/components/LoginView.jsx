import React, { useState } from "react";
import { useAuth } from "../context/useAuth";
import {
  IconSafetyLogo,
  IconShieldLock,
  IconAlertTriangle,
  IconEye,
} from "./Icons";

const DEMO_ACCOUNTS = [
  {
    label: "Quản trị viên (Admin)",
    username: "admin",
    password: "Admin@123",
    badge: "ADMIN",
    desc: "Toàn quyền cấu hình, RBAC & Kiểm toán",
  },
  {
    label: "Cán bộ An toàn (HSE)",
    username: "officer",
    password: "Officer@123",
    badge: "HSE",
    desc: "Giám sát, xử lý vi phạm & xuất báo cáo",
  },
  {
    label: "Quản lý (Chỉ xem)",
    username: "viewer",
    password: "Viewer@123",
    badge: "VIEW",
    desc: "Xem trực tiếp, Heatmap & báo cáo",
  },
];

export default function LoginView() {
  const { login } = useAuth();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!username.trim() || !password) {
      setErrorMsg("Vui lòng nhập đầy đủ tên đăng nhập và mật khẩu.");
      return;
    }
    setSubmitting(true);
    setErrorMsg("");
    try {
      await login(username.trim(), password);
    } catch (err) {
      setErrorMsg(err.message || "Không thể đăng nhập vào máy chủ.");
    } finally {
      setSubmitting(false);
    }
  };

  const applyDemoCredentials = (acc) => {
    setUsername(acc.username);
    setPassword(acc.password);
    setErrorMsg("");
  };

  return (
    <div className="login-shell">
      <div className="login-card">
        <div className="login-brand-header">
          <div className="brand-icon login-brand-icon">
            <IconSafetyLogo size={24} />
          </div>
          <div>
            <h1 className="login-title">AI SAFETY MONITOR</h1>
            <p className="login-subtitle">
              Hệ thống Giám sát An toàn Lao động Đa Luồng & Kiểm Toán RBAC
            </p>
          </div>
        </div>

        <form className="login-form" onSubmit={handleSubmit}>
          <div className="field-group">
            <label className="field-label" htmlFor="login-username">
              Tên đăng nhập
            </label>
            <input
              id="login-username"
              name="username"
              type="text"
              autoComplete="username"
              className="c-input login-input"
              placeholder="VD: admin, officer..."
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              disabled={submitting}
              autoFocus
            />
          </div>

          <div className="field-group">
            <label className="field-label" htmlFor="login-password">
              Mật khẩu
            </label>
            <div className="login-password-wrap">
              <input
                id="login-password"
                name="password"
                type={showPassword ? "text" : "password"}
                autoComplete="current-password"
                className="c-input login-input"
                placeholder="Nhập mật khẩu tài khoản"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                disabled={submitting}
              />
              <button
                type="button"
                className="login-eye-btn"
                onClick={() => setShowPassword((prev) => !prev)}
                title={showPassword ? "Ẩn mật khẩu" : "Hiện mật khẩu"}
                aria-label={showPassword ? "Ẩn mật khẩu" : "Hiện mật khẩu"}
              >
                <IconEye size={14} />
              </button>
            </div>
          </div>

          {errorMsg && (
            <div className="login-error-banner" role="alert">
              <IconAlertTriangle size={15} />
              <span>{errorMsg}</span>
            </div>
          )}

          <button
            type="submit"
            className="c-btn c-btn-primary login-submit-btn"
            disabled={submitting}
          >
            <IconShieldLock size={15} />
            <span>{submitting ? "Đang xác thực..." : "Đăng Nhập Hệ Thống"}</span>
          </button>
        </form>

        <div className="login-demo-section">
          <div className="login-demo-heading">
            Tài khoản mẫu kiểm thử phân quyền (RBAC)
          </div>
          <div className="login-demo-grid">
            {DEMO_ACCOUNTS.map((acc) => (
              <button
                key={acc.username}
                type="button"
                className="login-demo-chip"
                onClick={() => applyDemoCredentials(acc)}
                title={`Điền nhanh ${acc.username} / ${acc.password}`}
              >
                <div className="login-demo-chip-top">
                  <span className={`role-pill role-pill-${acc.username === "admin" ? "admin" : acc.username === "officer" ? "safety_officer" : "viewer"}`}>
                    {acc.badge}
                  </span>
                  <strong>{acc.username}</strong>
                </div>
                <span className="login-demo-chip-desc">{acc.desc}</span>
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
