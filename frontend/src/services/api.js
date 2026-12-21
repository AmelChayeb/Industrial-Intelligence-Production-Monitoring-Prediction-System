import axios from "axios";


const API_BASE_URL = process.env.REACT_APP_API_BASE_URL || "";
// Axios client with cookies enabled
const api = axios.create({
  baseURL: API_BASE_URL,
  withCredentials: true,
});

function getCsrfToken() {
  const match = document.cookie.match(/(?:^|;\s*)csrf_access_token=([^;]+)/);
  return match ? decodeURIComponent(match[1]) : null;
}

// Attach CSRF header
api.interceptors.request.use((config) => {
  const method = (config.method || "get").toUpperCase();
  if (method !== "GET" && method !== "HEAD" && method !== "OPTIONS") {
    const csrfToken = getCsrfToken();
    if (csrfToken) {
      config.headers["X-CSRF-TOKEN"] = csrfToken;
    }
  }
  return config;
});

// Handle expired sessions
api.interceptors.response.use(
  (response) => response,
  (error) => {
    const status = error?.response?.status;
    const isLoginCall = error?.config?.url?.includes("/api/auth/login");
    const isMeCall = error?.config?.url?.includes("/api/auth/me");
    const isLoginPage = window.location.pathname === "/login";
    if (status === 401 && !isLoginCall && !isMeCall && !isLoginPage) {
      window.dispatchEvent(new CustomEvent("session:expired"));
    }
    return Promise.reject(error);
  }
);

//Auth
export async function login(loginValue, password) {
  const res = await api.post("/api/auth/login", {
    login: loginValue,
    password,
  });
  return res.data;
}

export async function fetchMe() {
  const res = await api.get("/api/auth/me");
  return res.data;
}

export async function logout() {
  try {
    await api.post("/api/auth/logout");
  } catch {
    // ignore backend logout errors
  }
}

//Dashboard data
export async function fetchDailySummary(dateStr) {
  const res = await api.get("/api/warda/daily", {
    params: { date: dateStr },
  });
  return res.data;
}
//pdfgrafana
export function getGrafanaReportPdfUrl(uid, options = {}) {
  const suffix = uid ? `/grafana-report/${uid}.pdf` : "/grafana-report.pdf";
  const params = new URLSearchParams();

  Object.entries(options).forEach(([key, value]) => {
    if (value === undefined || value === null || value === "") {
      return;
    }
    params.set(key, value === true ? "1" : String(value));
  });

  const query = params.toString();
  return `${API_BASE_URL}/api/warda${suffix}${query ? `?${query}` : ""}`;
}

export async function fetchGrafanaDashboardVersions() {
  const res = await api.get("/api/warda/grafana-dashboards/version");
  return res.data;
}

export function warmGrafanaReportPdf(uid, options = {}) {
  const url = getGrafanaReportPdfUrl(uid, options);
  fetch(url, { method: "GET", credentials: "include" }).catch(() => {});
}

export async function preRenderGrafanaPanels(uid, options = {}) {
  try {
    await api.post(`/api/warda/grafana-report/${uid}/pre-render`, options);
  } catch {
    // best-effort — ignore errors
  }
}

export async function startGrafanaReportRender(uid, options = {}) {
  const res = await api.post(`/api/warda/grafana-report/${uid}/start`, options);
  return res.data;
}

export async function getGrafanaRenderJobStatus(jobId) {
  const res = await api.get(`/api/warda/grafana-render-job/${jobId}`);
  return res.data;
}

export function getGrafanaRenderJobDownloadUrl(jobId) {
  return `${API_BASE_URL}/api/warda/grafana-render-job/${jobId}/download`;
}

export async function fetchDashboardAlerts() {
  const res = await api.get("/api/warda/alerts");
  return res.data;
}

export default api;
