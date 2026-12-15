import React, {
  useState,
  useEffect,
  useCallback,
  useMemo,
} from "react";
import {
  apiFetch,
  refreshAccessToken,
  registerAuthHandlers,
  setAuthAccessToken,
} from "../services/apiClient";
import { AuthContext } from "./useAuth";

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [accessToken, setAccessToken] = useState(null);
  const [authLoading, setAuthLoading] = useState(true);
  const [authRequired, setAuthRequired] = useState(true);

  const clearSession = useCallback(() => {
    setAuthAccessToken(null);
    setAccessToken(null);
    setUser(null);
  }, []);

  const applyTokenPayload = useCallback((data) => {
    if (data?.access_token) {
      setAuthAccessToken(data.access_token);
      setAccessToken(data.access_token);
    }
    if (data?.user) {
      setUser(data.user);
    }
  }, []);

  useEffect(() => {
    registerAuthHandlers({
      onTokenRefreshed: applyTokenPayload,
      onAuthLost: clearSession,
    });
  }, [applyTokenPayload, clearSession]);

  // Khôi phục phiên đăng nhập tự động khi tải lại trang (qua HttpOnly Refresh Cookie)
  useEffect(() => {
    let mounted = true;

    async function bootstrapSession() {
      try {
        const healthRes = await apiFetch("/api/health", { skipAuthRetry: true });
        if (healthRes.ok) {
          const health = await healthRes.json();
          if (mounted && health.auth_required === false) {
            setAuthRequired(false);
            const meRes = await apiFetch("/api/auth/me", { skipAuthRetry: true });
            if (mounted && meRes.ok) {
              setUser(await meRes.json());
            }
            if (mounted) setAuthLoading(false);
            return;
          }
        }
      } catch {
        // Backend chưa sẵn sàng hoặc đang khởi động
      }

      const refreshed = await refreshAccessToken();
      if (mounted) {
        if (refreshed?.user) {
          applyTokenPayload(refreshed);
        } else {
          clearSession();
        }
        setAuthLoading(false);
      }
    }

    bootstrapSession();
    return () => {
      mounted = false;
    };
  }, [applyTokenPayload, clearSession]);

  const login = useCallback(
    async (username, password) => {
      const res = await apiFetch("/api/auth/login", {
        method: "POST",
        skipAuthRetry: true,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username, password }),
      });

      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data.detail || "Đăng nhập thất bại. Vui lòng kiểm tra lại thông tin.");
      }

      applyTokenPayload(data);
      return data.user;
    },
    [applyTokenPayload]
  );

  const logout = useCallback(async () => {
    try {
      await apiFetch("/api/auth/logout", {
        method: "POST",
        skipAuthRetry: true,
      });
    } catch {
      // Bỏ qua lỗi mạng khi đăng xuất
    } finally {
      clearSession();
    }
  }, [clearSession]);

  const hasRole = useCallback(
    (...roles) => {
      if (!user?.role) return false;
      return roles.includes(user.role);
    },
    [user]
  );

  const value = useMemo(
    () => ({
      user,
      accessToken,
      authLoading,
      authRequired,
      isAuthenticated: Boolean(user),
      isAdmin: user?.role === "admin",
      canHandleViolations:
        user?.role === "admin" || user?.role === "safety_officer",
      hasRole,
      login,
      logout,
    }),
    [user, accessToken, authLoading, authRequired, hasRole, login, logout]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
