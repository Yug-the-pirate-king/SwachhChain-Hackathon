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
  reports: (status) => request(`/api/reports${status ? `?status=${status}` : ""}`),
  dashboard: () => request("/api/dashboard"),
  ledger: () => request("/api/ledger"),
  tamperDemo: () => request("/api/ledger/tamper-demo", { method: "POST" }),
  optimize: () => request("/api/routes/optimize", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" }),
  setStatus: (id, status) => request(`/api/reports/${id}/status`, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ status }) }),
  submit: (form) => request("/api/reports", { method: "POST", body: form }),
};
