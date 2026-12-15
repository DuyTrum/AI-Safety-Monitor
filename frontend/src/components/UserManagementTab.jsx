import React, { useState, useEffect, useCallback } from "react";
import { apiFetch } from "../services/apiClient";
import { useAuth } from "../context/useAuth";
import {
  IconPlus,
  IconRefresh,
  IconKey,
  IconLock,
  IconUnlock,
  IconClose,
  IconCheckCircle,
  IconAlertTriangle,
  IconSearch,
} from "./Icons";

const ROLE_OPTIONS = [
  { value: "admin", label: "Quản trị viên Hệ thống (Admin)" },
  { value: "safety_officer", label: "Cán bộ An toàn (HSE)" },
  { value: "viewer", label: "Quản lý / Chỉ xem (Viewer)" },
];

function formatDateTime(isoStr) {
  if (!isoStr) return "Chưa đăng nhập";
  try {
    return new Date(isoStr).toLocaleString("vi-VN");
  } catch {
    return isoStr;
  }
}

export default function UserManagementTab() {
  const { user: currentUser } = useAuth();
  const [users, setUsers] = useState([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [search, setSearch] = useState("");
  const [roleFilter, setRoleFilter] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");
  const [banner, setBanner] = useState({ type: "", text: "" });

  // Create modal
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [createForm, setCreateForm] = useState({
    username: "",
    password: "",
    full_name: "",
    email: "",
    role: "safety_officer",
  });

  // Edit role/profile modal
  const [editingUser, setEditingUser] = useState(null);
  const [editForm, setEditForm] = useState({
    full_name: "",
    email: "",
    role: "safety_officer",
  });

  // Reset password modal
  const [resetTarget, setResetTarget] = useState(null);
  const [resetPassword, setResetPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const showFeedback = (type, text) => {
    setBanner({ type, text });
    if (type === "success") {
      setTimeout(() => {
        setBanner((prev) => (prev.text === text ? { type: "", text: "" } : prev));
      }, 3500);
    }
  };

  const fetchUsers = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams({ limit: "100", offset: "0" });
      if (search.trim()) params.set("search", search.trim());
      if (roleFilter !== "all") params.set("role", roleFilter);
      if (statusFilter === "active") params.set("is_active", "true");
      if (statusFilter === "inactive") params.set("is_active", "false");

      const res = await apiFetch(`/api/users?${params.toString()}`);
      if (res.ok) {
        const data = await res.json();
        setUsers(data.items || []);
        setTotal(data.total || 0);
      } else {
        const err = await res.json().catch(() => ({}));
        showFeedback("error", err.detail || "Không thể tải danh sách người dùng.");
      }
    } catch (err) {
      showFeedback("error", `Lỗi kết nối: ${err.message}`);
    } finally {
      setLoading(false);
    }
  }, [search, roleFilter, statusFilter]);

  useEffect(() => {
    fetchUsers();
  }, [fetchUsers]);

  const handleCreateUser = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      const res = await apiFetch("/api/users", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(createForm),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        showFeedback("error", data.detail || "Không thể tạo tài khoản.");
      } else {
        setShowCreateModal(false);
        setCreateForm({
          username: "",
          password: "",
          full_name: "",
          email: "",
          role: "safety_officer",
        });
        showFeedback("success", `Đã tạo tài khoản '${data.username}' thành công.`);
        fetchUsers();
      }
    } catch (err) {
      showFeedback("error", err.message);
    } finally {
      setSubmitting(false);
    }
  };

  const openEditModal = (u) => {
    setEditingUser(u);
    setEditForm({
      full_name: u.full_name || "",
      email: u.email || "",
      role: u.role,
    });
  };

  const handleUpdateUser = async (e) => {
    e.preventDefault();
    if (!editingUser) return;
    setSubmitting(true);
    try {
      const res = await apiFetch(`/api/users/${encodeURIComponent(editingUser.id)}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(editForm),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        showFeedback("error", data.detail || "Không thể cập nhật tài khoản.");
      } else {
        setEditingUser(null);
        showFeedback("success", `Đã cập nhật tài khoản '${data.username}'.`);
        fetchUsers();
      }
    } catch (err) {
      showFeedback("error", err.message);
    } finally {
      setSubmitting(false);
    }
  };

  const handleToggleActive = async (targetUser) => {
    const nextState = !targetUser.is_active;
    const actionLabel = nextState ? "mở khóa" : "vô hiệu hóa";
    if (
      !window.confirm(
        `Bạn có chắc muốn ${actionLabel} tài khoản '${targetUser.username}' không?`
      )
    ) {
      return;
    }

    try {
      const res = await apiFetch(
        `/api/users/${encodeURIComponent(targetUser.id)}/status`,
        {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ is_active: nextState }),
        }
      );
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        showFeedback("error", data.detail || "Không thể thay đổi trạng thái tài khoản.");
      } else {
        showFeedback(
          "success",
          nextState
            ? `Đã kích hoạt lại tài khoản '${targetUser.username}'.`
            : `Đã vô hiệu hóa tài khoản '${targetUser.username}'.`
        );
        fetchUsers();
      }
    } catch (err) {
      showFeedback("error", err.message);
    }
  };

  const handleResetPassword = async (e) => {
    e.preventDefault();
    if (!resetTarget) return;
    setSubmitting(true);
    try {
      const res = await apiFetch(
        `/api/users/${encodeURIComponent(resetTarget.id)}/reset-password`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ new_password: resetPassword }),
        }
      );
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        showFeedback("error", data.detail || "Không thể đặt lại mật khẩu.");
      } else {
        setResetTarget(null);
        setResetPassword("");
        showFeedback("success", data.message || "Đã đặt lại mật khẩu thành công.");
        fetchUsers();
      }
    } catch (err) {
      showFeedback("error", err.message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="admin-tab-body">
      <div className="admin-filter-bar">
        <div className="admin-filter-left">
          <div className="admin-search-wrap">
            <IconSearch size={13} />
            <input
              type="text"
              className="c-input admin-search-input"
              placeholder="Tìm theo tài khoản, họ tên, email..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>

          <select
            className="c-select"
            value={roleFilter}
            onChange={(e) => setRoleFilter(e.target.value)}
            aria-label="Lọc theo vai trò"
          >
            <option value="all">Mọi vai trò</option>
            {ROLE_OPTIONS.map((r) => (
              <option key={r.value} value={r.value}>
                {r.label}
              </option>
            ))}
          </select>

          <select
            className="c-select"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            aria-label="Lọc theo trạng thái"
          >
            <option value="all">Mọi trạng thái</option>
            <option value="active">Đang hoạt động</option>
            <option value="inactive">Đã vô hiệu hóa</option>
          </select>
        </div>

        <div className="admin-filter-right">
          <span className="analytics-sub-badge">{total} tài khoản</span>
          <button
            type="button"
            className="c-btn c-btn-ghost c-btn-xs"
            onClick={fetchUsers}
            disabled={loading}
          >
            <IconRefresh size={12} />
            <span>Làm mới</span>
          </button>
          <button
            type="button"
            className="c-btn c-btn-primary c-btn-xs"
            onClick={() => setShowCreateModal(true)}
          >
            <IconPlus size={12} />
            <span>Tạo Tài Khoản</span>
          </button>
        </div>
      </div>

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

      <div className="analytics-card admin-table-card">
        <div className="scorecard-table-wrap">
          <table className="scorecard-table">
            <thead>
              <tr>
                <th>Tài khoản</th>
                <th>Họ tên & Email</th>
                <th>Vai trò (RBAC)</th>
                <th>Trạng thái</th>
                <th>Đăng nhập cuối</th>
                <th style={{ textAlign: "right" }}>Thao tác</th>
              </tr>
            </thead>
            <tbody>
              {users.length === 0 ? (
                <tr>
                  <td colSpan={6} style={{ textAlign: "center", padding: "24px", color: "var(--text-dim)" }}>
                    {loading ? "Đang tải danh sách tài khoản..." : "Không có tài khoản nào khớp bộ lọc."}
                  </td>
                </tr>
              ) : (
                users.map((u) => {
                  const isSelf = currentUser?.id === u.id;
                  const isTempLocked =
                    u.locked_until && new Date(u.locked_until) > new Date();
                  return (
                    <tr key={u.id}>
                      <td>
                        <strong className="mono-cell">{u.username}</strong>
                        {isSelf && <span className="self-tag">Bạn</span>}
                        <div className="cell-sub-mono">{u.id}</div>
                      </td>
                      <td>
                        <div style={{ fontWeight: 600, color: "var(--text-head)" }}>
                          {u.full_name}
                        </div>
                        <div style={{ fontSize: "11px", color: "var(--text-dim)" }}>
                          {u.email || "—"}
                        </div>
                      </td>
                      <td>
                        <span className={`role-pill role-pill-${u.role}`}>
                          {u.role_label}
                        </span>
                      </td>
                      <td>
                        {!u.is_active ? (
                          <span className="audit-status-pill status-denied">
                            Vô hiệu hóa
                          </span>
                        ) : isTempLocked ? (
                          <span className="audit-status-pill status-failed">
                            Tạm khóa 5p
                          </span>
                        ) : (
                          <span className="audit-status-pill status-success">
                            Hoạt động
                          </span>
                        )}
                      </td>
                      <td className="mono-cell" style={{ fontSize: "11px", color: "var(--text-dim)" }}>
                        {formatDateTime(u.last_login_at)}
                      </td>
                      <td>
                        <div className="admin-row-actions">
                          <button
                            type="button"
                            className="c-btn c-btn-ghost c-btn-xs"
                            onClick={() => openEditModal(u)}
                          >
                            Sửa / Quyền
                          </button>
                          <button
                            type="button"
                            className="c-btn c-btn-ghost c-btn-xs"
                            onClick={() => {
                              setResetTarget(u);
                              setResetPassword("");
                            }}
                            title="Đặt lại mật khẩu mới"
                          >
                            <IconKey size={11} />
                            <span>Đặt lại MK</span>
                          </button>
                          <button
                            type="button"
                            className={`c-btn c-btn-xs ${
                              u.is_active ? "c-btn-ghost" : "c-btn-primary"
                            }`}
                            onClick={() => handleToggleActive(u)}
                            disabled={isSelf && u.is_active}
                            title={
                              isSelf && u.is_active
                                ? "Không thể tự khóa tài khoản đang đăng nhập"
                                : u.is_active
                                ? "Vô hiệu hóa tài khoản"
                                : "Kích hoạt lại tài khoản"
                            }
                          >
                            {u.is_active ? <IconLock size={11} /> : <IconUnlock size={11} />}
                            <span>{u.is_active ? "Khóa" : "Mở khóa"}</span>
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* MODAL TẠO TÀI KHOẢN */}
      {showCreateModal && (
        <div className="modal-overlay" onClick={() => setShowCreateModal(false)}>
          <div className="modal-box" onClick={(e) => e.stopPropagation()}>
            <div className="modal-head">
              <div className="modal-head-title">
                <IconPlus size={15} />
                <span>Tạo Tài Khoản Người Dùng Mới</span>
              </div>
              <button
                type="button"
                className="c-btn c-btn-ghost c-btn-icon-xs"
                onClick={() => setShowCreateModal(false)}
              >
                <IconClose size={14} />
              </button>
            </div>
            <form onSubmit={handleCreateUser}>
              <div className="modal-content">
                <div className="field-group">
                  <label className="field-label">Tên đăng nhập (3-50 ký tự)</label>
                  <input
                    type="text"
                    className="c-input"
                    style={{ width: "100%" }}
                    placeholder="VD: hse_nguyenvana"
                    value={createForm.username}
                    onChange={(e) =>
                      setCreateForm({ ...createForm, username: e.target.value })
                    }
                    required
                  />
                </div>
                <div className="field-group">
                  <label className="field-label">Mật khẩu khởi tạo (tối thiểu 8 ký tự, gồm chữ và số)</label>
                  <input
                    type="password"
                    className="c-input"
                    style={{ width: "100%" }}
                    placeholder="VD: Safety@2026"
                    value={createForm.password}
                    onChange={(e) =>
                      setCreateForm({ ...createForm, password: e.target.value })
                    }
                    minLength={8}
                    required
                  />
                </div>
                <div className="field-group">
                  <label className="field-label">Họ và tên</label>
                  <input
                    type="text"
                    className="c-input"
                    style={{ width: "100%" }}
                    placeholder="VD: Nguyễn Văn An"
                    value={createForm.full_name}
                    onChange={(e) =>
                      setCreateForm({ ...createForm, full_name: e.target.value })
                    }
                    required
                  />
                </div>
                <div className="field-group">
                  <label className="field-label">Email công việc (tùy chọn)</label>
                  <input
                    type="email"
                    className="c-input"
                    style={{ width: "100%" }}
                    placeholder="an.nguyen@congtruong.vn"
                    value={createForm.email}
                    onChange={(e) =>
                      setCreateForm({ ...createForm, email: e.target.value })
                    }
                  />
                </div>
                <div className="field-group">
                  <label className="field-label">Vai trò phân quyền (RBAC)</label>
                  <select
                    className="c-select"
                    style={{ width: "100%" }}
                    value={createForm.role}
                    onChange={(e) =>
                      setCreateForm({ ...createForm, role: e.target.value })
                    }
                  >
                    {ROLE_OPTIONS.map((r) => (
                      <option key={r.value} value={r.value}>
                        {r.label}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
              <div className="modal-foot">
                <button
                  type="button"
                  className="c-btn c-btn-ghost"
                  onClick={() => setShowCreateModal(false)}
                >
                  Hủy
                </button>
                <button
                  type="submit"
                  className="c-btn c-btn-primary"
                  disabled={submitting}
                >
                  {submitting ? "Đang tạo..." : "Tạo Tài Khoản"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL CẬP NHẬT HỒ SƠ & VAI TRÒ */}
      {editingUser && (
        <div className="modal-overlay" onClick={() => setEditingUser(null)}>
          <div className="modal-box" onClick={(e) => e.stopPropagation()}>
            <div className="modal-head">
              <div className="modal-head-title">
                <span>Cập Nhật Tài Khoản: {editingUser.username}</span>
              </div>
              <button
                type="button"
                className="c-btn c-btn-ghost c-btn-icon-xs"
                onClick={() => setEditingUser(null)}
              >
                <IconClose size={14} />
              </button>
            </div>
            <form onSubmit={handleUpdateUser}>
              <div className="modal-content">
                <div className="field-group">
                  <label className="field-label">Họ và tên</label>
                  <input
                    type="text"
                    className="c-input"
                    style={{ width: "100%" }}
                    value={editForm.full_name}
                    onChange={(e) =>
                      setEditForm({ ...editForm, full_name: e.target.value })
                    }
                    required
                  />
                </div>
                <div className="field-group">
                  <label className="field-label">Email</label>
                  <input
                    type="email"
                    className="c-input"
                    style={{ width: "100%" }}
                    value={editForm.email}
                    onChange={(e) =>
                      setEditForm({ ...editForm, email: e.target.value })
                    }
                  />
                </div>
                <div className="field-group">
                  <label className="field-label">Vai trò phân quyền (RBAC)</label>
                  <select
                    className="c-select"
                    style={{ width: "100%" }}
                    value={editForm.role}
                    onChange={(e) =>
                      setEditForm({ ...editForm, role: e.target.value })
                    }
                    disabled={currentUser?.id === editingUser.id}
                  >
                    {ROLE_OPTIONS.map((r) => (
                      <option key={r.value} value={r.value}>
                        {r.label}
                      </option>
                    ))}
                  </select>
                  {currentUser?.id === editingUser.id && (
                    <small style={{ color: "var(--text-dim)", fontSize: "11px" }}>
                      Không thể tự thay đổi vai trò của tài khoản Quản trị viên đang đăng nhập.
                    </small>
                  )}
                </div>
              </div>
              <div className="modal-foot">
                <button
                  type="button"
                  className="c-btn c-btn-ghost"
                  onClick={() => setEditingUser(null)}
                >
                  Hủy
                </button>
                <button
                  type="submit"
                  className="c-btn c-btn-primary"
                  disabled={submitting}
                >
                  {submitting ? "Đang lưu..." : "Lưu Thay Đổi"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL ĐẶT LẠI MẬT KHẨU */}
      {resetTarget && (
        <div className="modal-overlay" onClick={() => setResetTarget(null)}>
          <div className="modal-box" onClick={(e) => e.stopPropagation()}>
            <div className="modal-head">
              <div className="modal-head-title">
                <IconKey size={15} />
                <span>Đặt Lại Mật Khẩu: {resetTarget.username}</span>
              </div>
              <button
                type="button"
                className="c-btn c-btn-ghost c-btn-icon-xs"
                onClick={() => setResetTarget(null)}
              >
                <IconClose size={14} />
              </button>
            </div>
            <form onSubmit={handleResetPassword}>
              <div className="modal-content">
                <p className="modal-desc">
                  Thao tác này sẽ cập nhật mật khẩu mới, mở khóa tạm thời (nếu đang bị khóa do nhập sai) và thu hồi toàn bộ phiên cũ của <strong>{resetTarget.username}</strong>.
                </p>
                <div className="field-group">
                  <label className="field-label">Mật khẩu mới (tối thiểu 8 ký tự, gồm chữ và số)</label>
                  <input
                    type="password"
                    className="c-input"
                    style={{ width: "100%" }}
                    value={resetPassword}
                    onChange={(e) => setResetPassword(e.target.value)}
                    minLength={8}
                    required
                  />
                </div>
              </div>
              <div className="modal-foot">
                <button
                  type="button"
                  className="c-btn c-btn-ghost"
                  onClick={() => setResetTarget(null)}
                >
                  Hủy
                </button>
                <button
                  type="submit"
                  className="c-btn c-btn-primary"
                  disabled={submitting}
                >
                  {submitting ? "Đang đặt lại..." : "Xác Nhận Đặt Lại"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
