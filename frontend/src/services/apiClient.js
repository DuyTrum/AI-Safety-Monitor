/**
 * Centralized authenticated HTTP & WebSocket ticket client for AI Safety Monitor.
 * Keeps Access JWT strictly in memory (never in localStorage) and relies on
 * HttpOnly Refresh Cookie for silent session renewal.
 */

export const API_BASE =
  import.meta.env.VITE_API_URL ||
  `${window.location.protocol}//${window.location.hostname || "localhost"}:8000`;

export const WS_BASE =
  import.meta.env.VITE_WS_URL ||
  `${window.location.protocol === "https:" ? "wss:" : "ws:"}//${
    window.location.hostname || "localhost"
  }:8000`;

let _accessToken = null;
let _onTokenRefreshed = null;
let _onAuthLost = null;
let _refreshInFlight = null;

export function setAuthAccessToken(token) {
  _accessToken = token || null;
}

export function getAuthAccessToken() {
  return _accessToken;
}

export function registerAuthHandlers({ onTokenRefreshed, onAuthLost }) {
  _onTokenRefreshed = onTokenRefreshed || null;
  _onAuthLost = onAuthLost || null;
}

function buildUrl(pathOrUrl) {
  if (!pathOrUrl) return API_BASE;
  if (/^https?:\/\//i.test(pathOrUrl)) return pathOrUrl;
  return `${API_BASE}${pathOrUrl.startsWith("/") ? "" : "/"}${pathOrUrl}`;
}

export async function refreshAccessToken() {
  if (_refreshInFlight) return _refreshInFlight;

  _refreshInFlight = (async () => {
    try {
      const res = await fetch(buildUrl("/api/auth/refresh"), {
        method: "POST",
        credentials: "include",
      });
      if (!res.ok) {
        _accessToken = null;
        return null;
      }
      const data = await res.json();
      if (data?.access_token) {
        _accessToken = data.access_token;
        if (_onTokenRefreshed) _onTokenRefreshed(data);
        return data;
      }
      return null;
    } catch {
      return null;
    } finally {
      _refreshInFlight = null;
    }
  })();

  return _refreshInFlight;
}

/**
 * Authenticated fetch wrapper with automatic single retry after silent token refresh.
 */
export async function apiFetch(pathOrUrl, options = {}) {
  const { skipAuthRetry = false, headers: customHeaders = {}, ...rest } = options;
  const targetUrl = buildUrl(pathOrUrl);

  const headers = new Headers(customHeaders);
  if (_accessToken && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${_accessToken}`);
  }

  let response = await fetch(targetUrl, {
    ...rest,
    headers,
    credentials: "include",
  });

  const isAuthEndpoint =
    targetUrl.includes("/api/auth/login") ||
    targetUrl.includes("/api/auth/refresh");

  if (response.status === 401 && !skipAuthRetry && !isAuthEndpoint) {
    const refreshed = await refreshAccessToken();
    if (refreshed?.access_token) {
      const retryHeaders = new Headers(customHeaders);
      retryHeaders.set("Authorization", `Bearer ${refreshed.access_token}`);
      response = await fetch(targetUrl, {
        ...rest,
        headers: retryHeaders,
        credentials: "include",
      });
    } else if (_onAuthLost) {
      _onAuthLost();
    }
  }

  return response;
}

/**
 * Request a short-lived single-use WebSocket ticket (30s TTL) to avoid placing JWT in URLs.
 */
export async function requestWsTicket() {
  const res = await apiFetch("/api/auth/ws-ticket", { method: "POST" });
  if (!res.ok) {
    throw new Error("Không thể cấp vé kết nối luồng camera (chưa đăng nhập hoặc hết phiên).");
  }
  const data = await res.json();
  return data.ticket;
}

/**
 * Extract download filename from Content-Disposition header.
 */
function parseFilenameFromDisposition(disposition, fallbackFilename) {
  let filename = fallbackFilename;
  const utf8Match = (disposition || "").match(/filename\*=UTF-8''([^;]+)/i);
  const asciiMatch = (disposition || "").match(/filename="?([^";]+)"?/i);
  if (utf8Match?.[1]) {
    filename = decodeURIComponent(utf8Match[1]);
  } else if (asciiMatch?.[1]) {
    filename = asciiMatch[1];
  }
  return filename;
}

/**
 * Trigger browser download for an authenticated response blob.
 */
async function triggerBlobDownload(res, fallbackFilename) {
  if (!res.ok) {
    let errDetail = `Lỗi tải tệp (HTTP ${res.status})`;
    try {
      const errData = await res.json();
      if (errData?.detail) errDetail = errData.detail;
    } catch {
      // ignore json parse failure
    }
    throw new Error(errDetail);
  }

  const blob = await res.blob();
  const filename = parseFilenameFromDisposition(
    res.headers.get("content-disposition"),
    fallbackFilename
  );

  const blobUrl = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = blobUrl;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  setTimeout(() => URL.revokeObjectURL(blobUrl), 1500);
  return filename;
}

/**
 * Download an authenticated binary file (Excel/ZIP/CSV) via fetch + Blob URL.
 */
export async function downloadAuthFile(pathOrUrl, fallbackFilename = "export.csv") {
  const res = await apiFetch(pathOrUrl, { method: "GET" });
  return triggerBlobDownload(res, fallbackFilename);
}

/**
 * Download an authenticated binary file from a JSON POST endpoint (e.g. report template preview).
 */
export async function downloadAuthFilePost(
  pathOrUrl,
  payload,
  fallbackFilename = "preview.xlsx"
) {
  const res = await apiFetch(pathOrUrl, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload || {}),
  });
  return triggerBlobDownload(res, fallbackFilename);
}

/**
 * Upload multipart/form-data via XHR with real-time upload progress and silent 401 token refresh retry.
 */
export async function uploadAuthFormData(pathOrUrl, formData, { onProgress } = {}) {
  const sendOnce = (token) =>
    new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open("POST", buildUrl(pathOrUrl), true);
      xhr.withCredentials = true;
      if (token) {
        xhr.setRequestHeader("Authorization", `Bearer ${token}`);
      }

      xhr.upload.onprogress = (ev) => {
        if (onProgress && ev.lengthComputable && ev.total > 0) {
          onProgress(Math.min(100, Math.round((ev.loaded / ev.total) * 100)));
        }
      };

      xhr.onload = () => {
        let data = {};
        try {
          data = xhr.responseText ? JSON.parse(xhr.responseText) : {};
        } catch {
          data = { detail: xhr.responseText || `HTTP ${xhr.status}` };
        }
        resolve({
          ok: xhr.status >= 200 && xhr.status < 300,
          status: xhr.status,
          data,
        });
      };

      xhr.onerror = () => {
        reject(new Error("Lỗi kết nối máy chủ trong quá trình tải tệp lên."));
      };

      xhr.send(formData);
    });

  let result = await sendOnce(_accessToken);
  if (result.status === 401) {
    const refreshed = await refreshAccessToken();
    if (refreshed?.access_token) {
      result = await sendOnce(refreshed.access_token);
    } else if (_onAuthLost) {
      _onAuthLost();
    }
  }
  return result;
}
