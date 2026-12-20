const API = import.meta.env.VITE_API_URL || "http://localhost:8000";

async function request(path, options = {}) {
  const response = await fetch(`${API}${path}`, options);
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail || "Something went wrong. Please try again.");
  }
  return response.json();
}

export const api = {
  base: API,
  reports: (status) => request(`/api/reports${status ? `?status=${encodeURIComponent(status)}` : ""}`),
  report: (id) => request(`/api/reports/${encodeURIComponent(id)}`),
  dashboard: () => request("/api/dashboard"),
  sensors: () => request("/api/sensors"),
  ledger: () => request("/api/ledger"),
  modelInfo: () => request("/api/model/info"),
  predict: (file) => {
    const form = new FormData();
    form.append("image", file);
    return request("/api/model/predict", { method: "POST", body: form });
  },
  tamperDemo: () => request("/api/ledger/tamper-demo", { method: "POST" }),
  optimize: () => request("/api/routes/optimize", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" }),
  setStatus: (id, status) => request(`/api/reports/${id}/status`, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ status }) }),
  collectWithProof: (id, form) => request(`/api/reports/${encodeURIComponent(id)}/collect`, { method: "POST", body: form }),
  confirmCleanup: (id) => request(`/api/reports/${encodeURIComponent(id)}/confirm`, { method: "POST" }),
  submit: (form) => request("/api/reports", { method: "POST", body: form }),
};
