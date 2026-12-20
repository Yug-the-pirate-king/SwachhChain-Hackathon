const API = import.meta.env.VITE_API_URL || (import.meta.env.DEV ? "" : "http://localhost:8000");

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
  tacoSummary: () => request("/api/taco/summary"),
  tacoSamples: (limit = 10) => request(`/api/taco/samples?limit=${limit}`),
  tacoModelInfo: () => request("/api/taco/model-info"),
  tacoPredict: (file) => {
    const form = new FormData();
    form.append("image", file);
    return request("/api/taco/predict", { method: "POST", body: form });
  },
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
  disputeCleanup: (id, body) => request(`/api/reports/${encodeURIComponent(id)}/dispute`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  auditReport: (id, body) => request(`/api/reports/${encodeURIComponent(id)}/audit`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  fraudOverview: () => request("/api/fraud/overview"),
  passports: () => request("/api/passports"),
  receivePassport: (id, body) => request(`/api/passports/${encodeURIComponent(id)}/receive`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  monsoonRisk: (rainfallMm = 45) => request(`/api/risk/monsoon?rainfall_mm=${encodeURIComponent(rainfallMm)}`),
  simulateGhostPickup: () => request("/api/demo/ghost-pickup", { method: "POST" }),
  simulateLegitPickup: () => request("/api/demo/legitimate-pickup", { method: "POST" }),
  submit: (form) => request("/api/reports", { method: "POST", body: form }),
};
