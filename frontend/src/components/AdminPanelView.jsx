import React, { useState, useEffect } from "react";
import {
  IconUsers,
  IconAuditLog,
  IconShieldLock,
  IconUpload,
  IconFileText,
} from "./Icons";
import UserManagementTab from "./UserManagementTab";
import AuditLogTab from "./AuditLogTab";
import VideoLibraryTab from "./VideoLibraryTab";
import TemplatesTab from "./TemplatesTab";

export default function AdminPanelView({
  initialTab = "users",
  initialTemplateSection = "report",
  navSeq = 0,
  onVideosChanged,
  onLaunchVideoOnCamera,
}) {
  const [activeTab, setActiveTab] = useState(initialTab);

  useEffect(() => {
    if (initialTab) {
      setActiveTab(initialTab);
    }
  }, [initialTab, navSeq]);

  return (
    <section className="analytics-workspace admin-workspace">
      <div className="workspace-header matrix-toolbar">
        <div className="toolbar-left">
          <div style={{ display: "flex", alignItems: "center", gap: "6px" }}>
            <IconShieldLock size={15} />
            <span>TRUNG TÂM QUẢN TRỊ HỆ THỐNG</span>
          </div>

          <div className="toolbar-divider" />

          <div className="layout-switcher" role="tablist" aria-label="Phân hệ quản trị">
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === "users"}
              className={`layout-btn ${activeTab === "users" ? "active" : ""}`}
              onClick={() => setActiveTab("users")}
            >
              <IconUsers size={13} />
              <span>Người Dùng (UC-11)</span>
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === "audit"}
              className={`layout-btn ${activeTab === "audit" ? "active" : ""}`}
              onClick={() => setActiveTab("audit")}
            >
              <IconAuditLog size={13} />
              <span>Kiểm Toán (UC-12)</span>
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === "videos"}
              className={`layout-btn ${activeTab === "videos" ? "active" : ""}`}
              onClick={() => setActiveTab("videos")}
            >
              <IconUpload size={13} />
              <span>Thư Viện Video Demo</span>
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === "templates"}
              className={`layout-btn ${activeTab === "templates" ? "active" : ""}`}
              onClick={() => setActiveTab("templates")}
            >
              <IconFileText size={13} />
              <span>Mẫu Báo Cáo & Telegram</span>
            </button>
          </div>
        </div>
      </div>

      <div className="admin-workspace-content">
        {activeTab === "users" && <UserManagementTab />}
        {activeTab === "audit" && <AuditLogTab />}
        {activeTab === "videos" && (
          <VideoLibraryTab
            onVideosChanged={onVideosChanged}
            onLaunchVideoOnCamera={onLaunchVideoOnCamera}
          />
        )}
        {activeTab === "templates" && (
          <TemplatesTab initialSection={initialTemplateSection} />
        )}
      </div>
    </section>
  );
}
