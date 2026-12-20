import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Activity, AlertTriangle, ArrowDownRight, ArrowRight, ArrowUpRight, BadgeCheck, Bell, BrainCircuit, Camera, Check,
  CheckCircle2, ChevronDown, CircleHelp, Clock3, CloudRain, Coins, Download, FileCheck2, FileImage,
  Filter, Fingerprint, Layers, Leaf, LoaderCircle, MapPin, Menu, Navigation, PackageCheck, Plus, QrCode, Recycle, RefreshCw,
  Route, Scale, ShieldCheck, Sparkles, Trash2, Truck, Upload, X, Zap,
} from "lucide-react";
import { api } from "./api";
import MapView from "./MapView";

const NAV = [
  { id: "overview", label: "Command center", icon: Activity },
  { id: "fraud", label: "Fraud & audit", icon: AlertTriangle, alertBadge: true },
  { id: "passports", label: "Waste passports", icon: PackageCheck },
  { id: "report", label: "Report waste", icon: Camera },
  { id: "collector", label: "Collector desk", icon: Truck, badge: "3" },
  { id: "model", label: "AI model lab", icon: BrainCircuit },
  { id: "taco", label: "TACO litter lab", icon: Layers },
  { id: "ledger", label: "Trust ledger", icon: Fingerprint },
];
const categoryTone = { Plastic: "coral", Wet: "green", Dry: "blue", Hazardous: "violet", "E-waste": "teal" };
const ALLOWED_IMAGE_TYPES = new Set(["image/jpeg", "image/jpg", "image/png", "image/webp"]);

function formatTime(value) {
  const date = new Date(value);
  const minutes = Math.max(0, Math.floor((Date.now() - date.getTime()) / 60000));
  return minutes < 60 ? `${minutes}m ago` : `${Math.floor(minutes / 60)}h ago`;
}

function shortCategory(category) {
  return { Plastic: "PL", Wet: "WT", Dry: "DR", Hazardous: "HZ", "E-waste": "EW" }[category] || "DR";
}

const PRIORITY_RANK = { high: 0, medium: 1, low: 2 };
const RECOVERY_OPTIONS = [
  "Compost Plant",
  "MRF / Plastic Recycler",
  "Dry Waste Recovery",
  "Authorized Hazmat Facility",
  "Authorized E-waste Facility",
];
const DEFAULT_DEST_BY_CAT = {
  Wet: "Compost Plant",
  Plastic: "MRF / Plastic Recycler",
  Dry: "Dry Waste Recovery",
  Hazardous: "Authorized Hazmat Facility",
  "E-waste": "Authorized E-waste Facility",
};
const REPORT_COPY = {
  en: {
    kicker: "CITIZEN REPORT",
    title: "Make your street part of the solution.",
    sub: "Your report helps collection teams act faster. Add a clear photo and pin the location.",
    photoLabel: "Waste photo",
    req: "Required",
    opt: "Optional",
    drop: "Drop your photo here, or",
    browse: "browse",
    photoHint: "JPG, PNG or WEBP · Max 8 MB",
    ready: "Photo ready",
    change: "Change photo",
    catLabel: "Correct the model",
    catAuto: "Use local model prediction",
    descLabel: "Description",
    descPh: "What did you spot?",
    citizenLabel: "Your name",
    volLabel: "Your volume estimate",
    volHint: "Optional · the model does not measure volume",
    notSure: "Not sure",
    locLabel: "Pin the location",
    useLoc: "Use my location",
    noteLead: "Local model, human verified.",
    noteBody: "Low-confidence predictions go to a collector. Duplicate photos are blocked automatically.",
    credits: "Earn +2 now · +8 on verified cleanup",
    submit: "Submit report",
    asideKicker: "SECURELOOP · INDIA'S GROWTH",
    asideTitle: "A cleaner city starts with",
    asideEm: "verified action.",
    asideBody: "Every verified pickup earns green credits, diverts waste from landfills, and enters a tamper-evident ledger.",
  },
  hi: {
    kicker: "नागरिक रिपोर्ट",
    title: "अपने मोहल्ले को स्वच्छ बनाने में मदद करें।",
    sub: "आपकी रिपोर्ट सफाई टीम को तेज़ी से कार्रवाई करने में मदद करती है। फ़ोटो और लोकेशन जोड़ें।",
    photoLabel: "कचरे की फ़ोटो",
    req: "आवश्यक",
    opt: "वैकल्पिक",
    drop: "फ़ोटो यहाँ डालें, या",
    browse: "चुनें",
    photoHint: "JPG, PNG या WEBP · अधिकतम 8 MB",
    ready: "फ़ोटो तैयार",
    change: "फ़ोटो बदलें",
    catLabel: "मॉडल श्रेणी सुधारें",
    catAuto: "लोकल AI पहचान का उपयोग करें",
    descLabel: "विवरण",
    descPh: "आपने क्या देखा?",
    citizenLabel: "आपका नाम",
    volLabel: "अनुमानित मात्रा",
    volHint: "वैकल्पिक · मॉडल मात्रा नहीं मापता",
    notSure: "निश्चित नहीं",
    locLabel: "लोकेशन पिन करें",
    useLoc: "मेरी लोकेशन लें",
    noteLead: "लोकल AI, मानव सत्यापित।",
    noteBody: "कम भरोसे वाले अनुमान कलेक्टर जांचते हैं। डुप्लिकेट फ़ोटो स्वतः रोके जाते हैं।",
    credits: "अभी +2 क्रेडिट · सफाई के बाद +8 क्रेडिट",
    submit: "रिपोर्ट भेजें",
    asideKicker: "सिक्योरलूप · स्वच्छ भारत",
    asideTitle: "स्वच्छ शहर की शुरुआत",
    asideEm: "सत्यापित कदम से।",
    asideBody: "हर सत्यापित सफाई ग्रीन क्रेडिट देती है, कचरा रीसाइकल करती है और SHA-256 लेज़र में दर्ज होती है।",
  },
};

function isAllowedImage(file) {
  return Boolean(file && ALLOWED_IMAGE_TYPES.has((file.type || "").toLowerCase()));
}

function App() {
  const [page, setPage] = useState("overview");
  const [reports, setReports] = useState([]);
  const [stats, setStats] = useState(null);
  const [ledger, setLedger] = useState(null);
  const [modelInfo, setModelInfo] = useState(null);
  const [sensorFeed, setSensorFeed] = useState(null);
  const [fraudData, setFraudData] = useState(null);
  const [passportsData, setPassportsData] = useState(null);
  const [monsoonData, setMonsoonData] = useState(null);
  const [rainfallMm, setRainfallMm] = useState(45);
  const [demoResult, setDemoResult] = useState({ ghost: null, legit: null });
  const [route, setRoute] = useState(null);
  const [role, setRole] = useState("Municipal");
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState(null);
  const [busy, setBusy] = useState("");
  const [tamper, setTamper] = useState(null);
  const [mobileMenu, setMobileMenu] = useState(false);
  const [focusedReport, setFocusedReport] = useState(null);
  const [focusedFromQr, setFocusedFromQr] = useState(false);
  const [detailModal, setDetailModal] = useState(null);
  const [binPrefill, setBinPrefill] = useState("");
  const [collectTarget, setCollectTarget] = useState(null);

  const refresh = useCallback(async () => {
    try {
      const [allReports, dashboard, chain, localModel, telemetry, fraud, passports, monsoon] = await Promise.all([
        api.reports(),
        api.dashboard(),
        api.ledger(),
        api.modelInfo(),
        api.sensors(),
        api.fraudOverview(),
        api.passports(),
        api.monsoonRisk(rainfallMm),
      ]);
      setReports(allReports);
      setStats(dashboard);
      setLedger(chain);
      setModelInfo(localModel);
      setSensorFeed(telemetry);
      setFraudData(fraud);
      setPassportsData(passports);
      setMonsoonData(monsoon);
    } catch (error) {
      setNotice({ kind: "error", text: `${error.message} Is the FastAPI server running on port 8000?` });
    } finally {
      setLoading(false);
    }
  }, [rainfallMm]);

  const openReportDetail = useCallback(async (reportId, fromQr = false) => {
    setFocusedReport(reportId);
    setFocusedFromQr(fromQr);
    try {
      const detail = await api.report(reportId);
      setDetailModal(detail);
    } catch (error) {
      setNotice({ kind: "error", text: error.message });
    }
  }, []);

  useEffect(() => { refresh(); }, [refresh]);
  useEffect(() => {
    const timer = window.setInterval(() => {
      api.sensors().then(setSensorFeed).catch(() => {});
    }, 5000);
    return () => window.clearInterval(timer);
  }, []);
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const reportId = params.get("report");
    const binId = params.get("bin");
    const ward = params.get("ward");
    if (reportId) {
      setPage("overview");
      openReportDetail(reportId, true);
    } else if (binId) {
      setBinPrefill(`Bin ${binId}${ward ? ` (${ward})` : ""} overflow reported via QR`);
      setPage("report");
    }
  }, [openReportDetail]);
  useEffect(() => {
    if (!notice) return;
    const timer = window.setTimeout(() => setNotice(null), 5000);
    return () => window.clearTimeout(timer);
  }, [notice]);

  const openReports = useMemo(() => reports.filter((report) => report.status !== "collected"), [reports]);
  const reportOverflow = (bin) => {
    setBinPrefill(`Overflow reported from ${bin.id} · ${bin.ward}`);
    setPage("report");
  };
  const updateStatus = async (report, status) => {
    if (status === "collected") {
      setCollectTarget(report);
      return;
    }
    setBusy(report.id);
    try {
      await api.setStatus(report.id, status);
      setNotice({ kind: "success", text: "Pickup verified and recorded in the trust ledger." });
      await refresh();
      if (detailModal?.report?.id === report.id) {
        api.report(report.id).then(setDetailModal).catch(() => {});
      }
    } catch (error) { setNotice({ kind: "error", text: error.message }); }
    finally { setBusy(""); }
  };
  const submitCollectionProof = async (report, formData) => {
    setBusy(report.id);
    try {
      const res = await api.collectWithProof(report.id, formData);
      setCollectTarget(null);
      if (res.audit_status === "audit_hold") {
        setNotice({ kind: "error", text: `Claim flagged for municipal audit (risk ${res.risk_score}/100). Credits & Waste Passport held.` });
      } else {
        setNotice({ kind: "success", text: `Proof verified · Waste Passport ${res.passport?.passport_id || ""} issued & +8 credits released.` });
      }
      await refresh();
      if (detailModal?.report?.id === report.id) {
        api.report(report.id).then(setDetailModal).catch(() => {});
      }
      if (route) {
        api.optimize().then(setRoute).catch(() => setRoute(null));
      }
    } catch (error) { setNotice({ kind: "error", text: error.message }); }
    finally { setBusy(""); }
  };
  const confirmCleanup = async (reportId) => {
    setBusy(reportId);
    try {
      await api.confirmCleanup(reportId);
      setNotice({ kind: "success", text: "Cleanup confirmed by citizen. +2 verification credits awarded." });
      await refresh();
      const updated = await api.report(reportId);
      setDetailModal(updated);
    } catch (error) { setNotice({ kind: "error", text: error.message }); }
    finally { setBusy(""); }
  };
  const disputeCleanup = async (reportId, reason) => {
    setBusy(reportId);
    try {
      await api.disputeCleanup(reportId, { resident: "Nearby Resident", reason });
      setNotice({ kind: "error", text: "Community dispute logged. Claim moved to municipal audit hold." });
      await refresh();
      const updated = await api.report(reportId);
      setDetailModal(updated);
    } catch (error) { setNotice({ kind: "error", text: error.message }); }
    finally { setBusy(""); }
  };
  const resolveAudit = async (reportId, decision) => {
    setBusy(reportId);
    try {
      await api.auditReport(reportId, { decision, auditor: "Meena Shah (Auditor)", note: decision === "approve" ? "Evidence reviewed & approved" : "Claim rejected; reopened for valid pickup" });
      setNotice({ kind: decision === "approve" ? "success" : "error", text: decision === "approve" ? `Audit approved for ${reportId}. Waste Passport issued.` : `Claim rejected for ${reportId}. Spot reopened.` });
      await refresh();
    } catch (error) { setNotice({ kind: "error", text: error.message }); }
    finally { setBusy(""); }
  };
  const confirmFacility = async (passportId, payload) => {
    setBusy(passportId);
    try {
      await api.receivePassport(passportId, payload);
      setNotice({ kind: "success", text: `Facility receipt confirmed for ${passportId}. Recovery metrics updated.` });
      await refresh();
    } catch (error) { setNotice({ kind: "error", text: error.message }); }
    finally { setBusy(""); }
  };
  const runJudgeDemo = async (kind) => {
    setBusy(`demo-${kind}`);
    try {
      const res = kind === "ghost" ? await api.simulateGhostPickup() : await api.simulateLegitPickup();
      setDemoResult((prev) => ({ ...prev, [kind]: res }));
      setNotice({
        kind: kind === "ghost" ? "error" : "success",
        text: kind === "ghost"
          ? `[SIMULATED] Ghost-pickup flagged (risk ${res.risk.risk_score}/100) and held for audit.`
          : `[SIMULATED] Legitimate pickup verified -> Passport ${res.passport?.passport_id} confirmed at MRF.`,
      });
      await refresh();
    } catch (error) { setNotice({ kind: "error", text: error.message }); }
    finally { setBusy(""); }
  };
  const changeRainfall = async (mm) => {
    setRainfallMm(mm);
    try {
      setMonsoonData(await api.monsoonRisk(mm));
    } catch { /* ignore transient slider fetch errors */ }
  };
  const optimize = async () => {
    setBusy("route");
    try {
      const value = await api.optimize();
      setRoute(value);
      setNotice({ kind: "success", text: `Pickup order ready · ${value.distance_km} km estimated` });
    } catch (error) { setNotice({ kind: "error", text: error.message }); }
    finally { setBusy(""); }
  };
  const runTamperDemo = async () => {
    setBusy("tamper");
    try {
      const value = await api.tamperDemo();
      setTamper(value);
      setNotice({ kind: value.tampering_detected ? "success" : "error", text: value.tampering_detected ? "Tampering detected. Original ledger remains intact." : "Tamper test did not detect a change." });
    } catch (error) { setNotice({ kind: "error", text: error.message }); }
    finally { setBusy(""); }
  };

  const pageTitle = NAV.find((item) => item.id === page)?.label || "Command center";
  const todayLabel = useMemo(
    () => new Date().toLocaleDateString("en-US", { weekday: "long", day: "numeric", month: "long", year: "numeric" }).toUpperCase(),
    [],
  );
  return (
    <div className="app-shell">
      <aside className={`sidebar ${mobileMenu ? "sidebar-open" : ""}`}>
        <div className="brand-lockup">
          <div className="brand-mark"><Leaf size={20} strokeWidth={2.6} /></div>
          <div><div className="brand-name">swachh<span>chain</span></div><div className="brand-caption">SECURELOOP · MUMBAI</div></div>
          <button className="icon-button mobile-close" onClick={() => setMobileMenu(false)} aria-label="Close menu"><X size={18} /></button>
        </div>
        <div className="city-select"><div className="city-avatar">M</div><div className="city-copy"><span>ACTIVE CITY</span><strong>Mumbai, MH</strong></div><ChevronDown size={15} /></div>
        <div className="nav-caption">WORKSPACE</div>
        <nav className="side-nav">
          {NAV.map(({ id, label, icon: Icon, badge, alertBadge }) => (
            <button key={id} className={`nav-item ${page === id ? "active" : ""}`} onClick={() => { setPage(id); setMobileMenu(false); }}>
              <Icon size={18} strokeWidth={1.9} /><span>{label}</span>
              {badge && <span className="nav-badge">{openReports.length || badge}</span>}
              {alertBadge && (stats?.audit_hold_count ?? 0) > 0 && <span className="nav-badge">{stats.audit_hold_count}</span>}
            </button>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="sidebar-impact"><div className="impact-top"><div className="impact-icon"><Leaf size={16} /></div><span>CIRCULAR IMPACT</span><ArrowUpRight size={14} /></div><strong>{stats?.diverted_kg ?? 0} <small>kg diverted</small></strong><div className="impact-foot"><span className="impact-dot" /> {stats?.co2_avoided_kg ?? 0} kg CO₂e avoided</div></div>
          <button className="help-link" onClick={() => setPage("ledger")}><CircleHelp size={17} /> Audit &amp; verification <ArrowRight size={14} /></button>
          <div className="profile-row"><div className="profile-avatar">MS</div><div className="profile-name"><strong>Meena Shah</strong><span>{stats?.citizen_level?.title || "Ward coordinator"}</span></div><button className="icon-button" aria-label="Profile options" onClick={() => setPage("overview")}><ChevronDown size={15} /></button></div>
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <button className="icon-button menu-trigger" onClick={() => setMobileMenu(true)} aria-label="Open menu"><Menu size={20} /></button>
          <div className="breadcrumb"><span>Workspace</span><span className="crumb-slash">/</span><strong>{pageTitle}</strong></div>
          <div className="topbar-right">
            <div className="live-indicator"><i /> SECURELOOP LIVE <span className="live-sim-tag">SIM FEED</span></div>
            <div className="role-select"><span>Viewing as</span><select value={role} onChange={(event) => { const nextRole = event.target.value; setRole(nextRole); setPage(nextRole === "Citizen" ? "report" : nextRole === "Collector" ? "collector" : "overview"); }} aria-label="Choose view"><option>Municipal</option><option>Collector</option><option>Citizen</option></select><ChevronDown size={14} /></div>
            <button className="notification-button" aria-label="Notifications"><Bell size={18} /><i /></button>
            <div className="top-avatar">MS</div>
          </div>
        </header>

        <div className="page-content">
          <div className="page-heading">
            <div><div className="eyebrow"><span className="eyebrow-line" /> {todayLabel} <span className="weather">· &nbsp;☀ 28°C</span></div><h1>{page === "overview" ? "Good morning, Meena" : pageTitle}<span className="heading-sparkle">✳</span></h1><p>{page === "overview" ? "Here’s what’s happening across your city today." : page === "report" ? "Spot waste. Snap it. Help your neighbourhood stay clean." : page === "collector" ? "Verify pickups and keep every handover accountable." : page === "model" ? "Run your own waste classifier locally—no cloud AI or API key." : page === "taco" ? "Explore TACO’s real ground-truth litter instances and segmentation masks." : "A transparent, tamper-evident history of every handover."}</p></div>
            <div className="heading-actions"><button className="button button-quiet" onClick={refresh}><RefreshCw size={15} className={loading ? "spin" : ""} /> Refresh</button>{page === "overview" && <button className="button button-primary" aria-label="New report" onClick={() => setPage("report")}><Plus size={17} /> New report</button>}</div>
          </div>

          {focusedReport && <div className="focus-banner"><QrCode size={18} /><span>{focusedFromQr ? "QR verification opened for " : "Inspecting report "}<strong>{focusedReport}</strong>.</span><button type="button" className="focus-open" onClick={() => openReportDetail(focusedReport, focusedFromQr)}>View proof</button><button onClick={() => { setFocusedReport(null); setFocusedFromQr(false); setDetailModal(null); window.history.replaceState({}, "", window.location.pathname); }} aria-label="Dismiss"><X size={16} /></button></div>}

          {page === "overview" && <Overview reports={reports} stats={stats} route={route} openReports={openReports} sensors={sensorFeed?.bins || []} sensorFeed={sensorFeed} monsoon={monsoonData || stats?.monsoon} rainfallMm={rainfallMm} onRainfall={changeRainfall} onReportBin={reportOverflow} onOptimize={optimize} busy={busy} selectedId={focusedReport} onSelect={(id) => openReportDetail(id, false)} onNavigate={setPage} />}
          {page === "fraud" && <FraudAuditView fraudData={fraudData} demoResult={demoResult} onRunDemo={runJudgeDemo} onAudit={resolveAudit} onInspect={(id) => openReportDetail(id, false)} busy={busy} />}
          {page === "passports" && <WastePassportsView data={passportsData} onReceive={confirmFacility} onInspect={(id) => openReportDetail(id, false)} busy={busy} />}
          {page === "report" && <ReportForm initialDescription={binPrefill} onDone={async (result) => { const review = result.prediction.review_required; setBinPrefill(""); setNotice({ kind: "success", text: `${result.report.id} submitted · ${review ? "needs collector review" : `${result.prediction.category} detected locally`} · +${result.credits_earned} credits (+${result.pending_credits} on collection)` }); await refresh(); setPage("overview"); }} onError={(text) => setNotice({ kind: "error", text })} />}
          {page === "model" && <ModelLab modelInfo={modelInfo} onModelInfo={setModelInfo} onError={(text) => setNotice({ kind: "error", text })} onNavigate={setPage} />}
          {page === "taco" && <TacoLab onError={(text) => setNotice({ kind: "error", text })} />}
          {page === "collector" && <CollectorDesk reports={openReports} sensors={sensorFeed?.bins || []} onUpdate={updateStatus} busy={busy} onOptimize={optimize} route={route} selectedId={focusedReport} onInspect={(id) => openReportDetail(id, false)} />}
          {page === "ledger" && <LedgerView ledger={ledger} tamper={tamper} onTamper={runTamperDemo} busy={busy} />}
        </div>
        <footer className="footer"><span>© 2026 SwachhChain 2.0 · Proof-of-Outcome &amp; Municipal Fraud Intelligence</span><span><span className="footer-lock"><ShieldCheck size={13} /> SHA-256 secured</span><span className="footer-dot">·</span> OpenStreetMap</span></footer>
      </main>
      {detailModal && <ReportDetailModal detail={detailModal} onConfirm={confirmCleanup} onDispute={disputeCleanup} busy={busy} onClose={() => setDetailModal(null)} />}
      {collectTarget && <CollectProofModal report={collectTarget} busy={busy === collectTarget.id} onSubmit={(fd) => submitCollectionProof(collectTarget, fd)} onClose={() => setCollectTarget(null)} />}
      {notice && <div className={`toast toast-${notice.kind}`}><span className="toast-icon">{notice.kind === "success" ? <CheckCircle2 size={18} /> : <CircleHelp size={18} />}</span><span>{notice.text}</span><button onClick={() => setNotice(null)} aria-label="Dismiss notification"><X size={16} /></button></div>}
    </div>
  );
}

function Overview({ reports, stats, route, openReports, sensors, sensorFeed, monsoon, rainfallMm, onRainfall, onReportBin, onOptimize, busy, selectedId, onSelect, onNavigate }) {
  const [heatmapOn, setHeatmapOn] = useState(true);
  const [queueFilter, setQueueFilter] = useState("all");
  const totalReports = stats?.total_reports || 0;
  const categoryData = [
    { name: "Plastic", tone: "coral", color: "#e9805b", count: stats?.categories?.Plastic || 0 },
    { name: "Wet", tone: "green", color: "#8cb970", count: stats?.categories?.Wet || 0 },
    { name: "Dry", tone: "blue", color: "#779dc1", count: stats?.categories?.Dry || 0 },
    { name: "Hazardous", tone: "violet", color: "#a092c6", count: stats?.categories?.Hazardous || 0 },
    { name: "E-waste", tone: "teal", color: "#59b3a2", count: stats?.categories?.["E-waste"] || 0 },
  ].map((item) => ({
    ...item,
    exactPercent: totalReports ? (item.count * 100) / totalReports : 0,
    percent: totalReports ? Math.round((item.count * 100) / totalReports) : 0,
  }));
  let stopAt = 0;
  const donutStops = categoryData.map((item) => {
    const start = stopAt;
    stopAt = Math.min(100, stopAt + item.exactPercent);
    return `${item.color} ${start.toFixed(2)}% ${stopAt.toFixed(2)}%`;
  }).join(", ");
  const donutBackground = totalReports ? `conic-gradient(${donutStops})` : "#edf0eb";
  const statusData = [
    { label: "Awaiting pickup", key: "reported", tone: "progress-orange" },
    { label: "Verified by team", key: "verified", tone: "progress-yellow" },
    { label: "Collected", key: "collected", tone: "progress-green" },
  ];
  const statsCards = [
    { label: "Proof & Audit", value: stats?.audit_hold_count ?? 0, change: "Held for review", icon: AlertTriangle, tone: "peach", hint: "fraud & dispute triage" },
    { label: "Waste Passports", value: `${stats?.total_recovered_kg ?? 0} kg`, change: `${stats?.passports_verified ?? 0} batches verified`, icon: PackageCheck, tone: "lime", hint: "facility-confirmed recovery" },
    { label: "Successfully diverted", value: `${stats?.diversion_rate ?? 0}%`, change: `${stats?.co2_avoided_kg ?? 0} kg CO₂e`, icon: Leaf, tone: "mint", hint: `${stats?.diverted_kg ?? 0} kg diverted` },
    { label: "Green credits", value: stats?.citizen_credits ?? "—", change: stats?.citizen_level?.title || "Eco Scout", icon: Coins, tone: "lavender", hint: `${stats?.verified_cleanups ?? 0} citizen confirmed` },
  ];
  const filteredQueue = openReports
    .filter((r) => queueFilter === "all" || r.status === queueFilter)
    .sort((a, b) => (PRIORITY_RANK[a.priority] ?? 1) - (PRIORITY_RANK[b.priority] ?? 1));
  const displayReports = filteredQueue.slice(0, 4);
  const wardScores = stats?.ward_scores || [];
  const circularStreams = Object.entries(stats?.circular_streams || {});
  const segregation = stats?.segregation_leaderboard || [];
  const monsoonWards = monsoon?.wards || [];
  const cycleFilter = () => setQueueFilter((cur) => (cur === "all" ? "reported" : cur === "reported" ? "verified" : "all"));
  const downloadCategoriesCsv = () => {
    const csv = ["category,count,percent", ...categoryData.map((c) => `${c.name},${c.count},${c.percent}`)].join("\n");
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "swachhchain-categories.csv";
    link.click();
    URL.revokeObjectURL(url);
  };
  return <>
    <section className="secureloop-hero">
      <div className="secureloop-hero-copy">
        <div className="secureloop-theme-label"><ShieldCheck size={14} /> HACKATHON THEME · SECURELOOP</div>
        <h2>Trust the proof.<br /><span>Optimize the work.</span></h2>
        <p>SecureLoop bridges trust, efficiency and sustainability for India’s growth—connecting citizen evidence, efficient collection and measurable circular recovery for Swachh Bharat.</p>
        <div className="secureloop-cycle"><span>REPORT</span><i>→</i><span>VERIFY</span><i>→</i><span>RECOVER</span><i>→</i><span>PROVE</span></div>
      </div>
      <div className="secureloop-pillars">
        <div><div className="pillar-icon pillar-trust"><Fingerprint size={17} /></div><span>01 · TRUST</span><strong>SHA-256 chain<br />+ scan-to-verify QR</strong></div>
        <div><div className="pillar-icon pillar-efficiency"><Route size={17} /></div><span>02 · EFFICIENCY</span><strong>Local AI triage<br />+ optimized pickups</strong></div>
        <div><div className="pillar-icon pillar-sustainability"><Recycle size={17} /></div><span>03 · SUSTAINABILITY</span><strong>Recovery destinations<br />+ CO₂e impact</strong></div>
      </div>
    </section>
    <section className="stats-grid">{statsCards.map(({ label, value, change, icon: Icon, tone, hint }) => <article className="stat-card" key={label}><div className="stat-card-top"><span>{label}</span><div className={`stat-icon ${tone}`}><Icon size={17} /></div></div><div className="stat-value">{value}</div><div className="stat-bottom"><span className={tone === "peach" ? "text-orange" : "text-positive"}>{change}</span><span>{hint}</span></div></article>)}</section>
    <section className="overview-grid">
      <article className="panel map-panel"><div className="panel-head"><div><div className="section-kicker">CITY PULSE <span className="pulse-dot" /></div><h2>Waste hotspots</h2><p>Live citizen reports &amp; spatial clusters across Mumbai</p></div><button className="button button-small button-quiet" onClick={onOptimize} disabled={busy === "route"}>{busy === "route" ? <LoaderCircle size={15} className="spin" /> : <Route size={15} />} Optimize route</button></div>
        <div className="map-legend"><span><i className="legend-red" /> Needs pickup</span><span><i className="legend-amber" /> Verified</span><span><i className="legend-green" /> Collected</span><span><i className="legend-sensor" /> IoT bin</span><button type="button" className="map-control-label map-toggle-btn" onClick={() => setHeatmapOn((v) => !v)} aria-pressed={heatmapOn}>HEATMAP <span className={heatmapOn ? "toggle-on" : "toggle-off"}>{heatmapOn ? "ON" : "OFF"}</span></button></div>
        <MapView reports={reports} sensors={sensors} route={route} clusters={stats?.clusters || []} heat={heatmapOn} selectedId={selectedId} onSelectReport={onSelect} className="overview-map" />
        <div className="map-foot"><span><MapPin size={14} /> {reports.length} reports · {sensors.length} simulated bins · {stats?.clusters?.length ?? 0} clusters</span><button onClick={onOptimize}>View optimized route <ArrowRight size={14} /></button></div>
      </article>
      <article className="panel activity-panel"><div className="panel-head activity-heading"><div><div className="section-kicker">RISK-TRIAGED QUEUE <span className="count-pill">{filteredQueue.length}</span></div><h2>Pickup queue</h2><p>{queueFilter === "all" ? "Sorted by hazard & volume priority" : `Filtered: ${queueFilter}`}</p></div><button className="more-button" aria-label="Filter reports" title="Cycle queue filter" onClick={cycleFilter}><Filter size={17} /></button></div>
        <div className="queue-list">{displayReports.map((report) => <div className={`queue-item ${report.status === "reported" ? "queue-priority" : ""} ${selectedId === report.id ? "queue-focused" : ""}`} key={report.id} onClick={() => onSelect(report.id)}><div className={`queue-category ${categoryTone[report.category] || "green"}`}>{shortCategory(report.category)}</div><div className="queue-detail"><div className="queue-title-line"><strong>{report.description || `${report.category} waste pickup`}</strong>{report.priority === "high" && <span className="priority-pill">HIGH</span>}<span className={`status-chip ${report.status}`}>{report.status === "reported" ? "New" : "Verified"}</span></div><div className="queue-meta"><span><MapPin size={12} /> {report.id}</span><i>·</i><span>{report.ward || "Ward G/North"}</span><i>·</i><span>{formatTime(report.created_at)}</span></div></div><button className="queue-arrow" onClick={(event) => { event.stopPropagation(); onSelect(report.id); }} aria-label={`Open ${report.id}`}><ArrowUpRight size={16} /></button></div>)}</div>
        <button className="panel-bottom-link" onClick={() => onNavigate("collector")}>Open collector desk <ArrowRight size={15} /></button>
      </article>
    </section>
    <section className="panel sensor-panel">
      <div className="panel-head sensor-panel-head">
        <div><div className="section-kicker">PFA IOT SIMULATOR · TELEMETRY LOOP <span className="pulse-dot" /></div><h2>Bin fill &amp; pickup signals</h2><p>{sensorFeed?.mode || "Simulated fill-level feed · no physical hardware connected"}</p></div>
        <div className="sensor-feed-status"><span className="sensor-feed-dot" /> {sensorFeed?.hardware_connected ? "HARDWARE CONNECTED" : "SIMULATED FEED"}<small>{sensorFeed?.critical_count || 0} critical · {sensorFeed?.pickup_count || 0} route candidates</small></div>
      </div>
      <div className="sensor-grid">{sensors.map((bin) => <article className={`sensor-card sensor-${bin.status}`} key={bin.id}>
        <div className="sensor-card-top"><div className={`sensor-bin-icon sensor-icon-${bin.status}`}><Trash2 size={16} /></div><span className={`sensor-state sensor-state-${bin.status}`}>{bin.status}</span></div>
        <strong>{bin.id}</strong><small>{bin.ward}</small>
        <div className="sensor-fill-row"><span>{bin.stream} stream</span><b>{Math.round(bin.fill_pct)}%</b></div>
        <div className="sensor-fill-track"><i className={`sensor-fill-${bin.status}`} style={{ width: `${bin.fill_pct}%` }} /></div>
        <button type="button" className="sensor-report-link" onClick={() => onReportBin(bin)}>{bin.pickup_required ? "Report overflow" : "Report bin issue"} <ArrowRight size={13} /></button>
      </article>)}</div>
    </section>
    <section className="lower-grid">
      <article className="panel chart-panel"><div className="panel-head chart-head"><div><div className="section-kicker">CIRCULAR RECOVERY</div><h2>Material diversion &amp; progress</h2></div><span className="period-select">{stats?.diverted_kg ?? 0} kg</span></div><div className="chart-summary"><strong>{stats?.collected_volume_l ?? 0} <small>L recovered</small></strong><span className="chart-growth"><CheckCircle2 size={12} /> {stats?.co2_avoided_kg ?? 0} kg CO₂e saved</span></div><div className="progress-list">{statusData.map((item) => { const count = stats?.status_counts?.[item.key] || 0; const width = totalReports ? Math.round(count * 100 / totalReports) : 0; return <div className="progress-row" key={item.key}><span>{item.label}</span><div className="progress-track"><i className={item.tone} style={{ width: `${width}%` }} /></div><strong>{count}</strong></div>; })}</div>{circularStreams.length > 0 && <div className="stream-pills">{circularStreams.map(([dest, cnt]) => <span key={dest}>{dest}: <strong>{cnt}</strong></span>)}</div>}</article>
      <article className="panel category-panel"><div className="panel-head"><div><div className="section-kicker">WASTE COMPOSITION</div><h2>Reported categories</h2></div><button className="more-button" aria-label="Download category CSV" onClick={downloadCategoriesCsv}><Download size={16} /></button></div><div className="category-donut-wrap"><div className="category-donut" style={{ background: donutBackground }}><div><strong>{totalReports}</strong><span>reports</span></div></div><div className="category-legend">{categoryData.map(({ name, tone, count, percent }) => <div key={name}><span><i className={`dot-${tone}`} />{name}</span><strong>{count}<small> · {percent}%</small></strong></div>)}</div></div></article>
    </section>
    <section className="lower-grid secureloop-grid">
      <article className="panel ward-panel"><div className="panel-head"><div><div className="section-kicker">SWACHH SURVEKSHAN · ULB VIEW</div><h2>Ward cleanliness scores</h2></div><span className="period-select">{wardScores.length} wards</span></div><div className="ward-list">{wardScores.map((w) => <div className="ward-row" key={w.ward}><span>{w.ward}</span><div className="progress-track"><i className="progress-green" style={{ width: `${w.score}%` }} /></div><strong>{w.score}%</strong></div>)}</div></article>
      <article className="panel ward-panel"><div className="panel-head"><div><div className="section-kicker">SEGREGATION BEHAVIOUR INTELLIGENCE</div><h2>Consistency &amp; credits</h2></div><span className="period-select">Quality-scored</span></div><div className="leader-list">{segregation.map((entry, idx) => <div className="leader-row" key={entry.citizen}><span className="leader-rank">#{idx + 1}</span><strong>{entry.citizen}</strong><span className="consistency-pill">{entry.consistency_score}% sorting</span><span>{entry.points} pts</span></div>)}</div></article>
    </section>
    <section className="panel monsoon-panel">
      <div className="panel-head monsoon-head">
        <div><div className="section-kicker"><CloudRain size={12} /> PREDICTIVE OVERFLOW &amp; MONSOON RISK (MUMBAI)</div><h2>Drain blockage &amp; flood-risk intelligence</h2><p>{monsoon?.model_note || "Simulated rainfall + open Plastic/Wet drain sensitivity"}</p></div>
        <label className="rainfall-slider"><span>Rainfall: <strong>{rainfallMm} mm/day</strong></span><input type="range" min="0" max="150" step="5" value={rainfallMm} onChange={(e) => onRainfall(Number(e.target.value))} /></label>
      </div>
      <div className="monsoon-grid">{monsoonWards.map((w) => (
        <article className={`monsoon-card risk-${w.risk_level.toLowerCase()}`} key={w.ward}>
          <div className="monsoon-card-top"><strong>{w.ward}</strong><span className={`risk-badge risk-badge-${w.risk_level.toLowerCase()}`}>{w.risk_level} · {w.risk_score}/100</span></div>
          <small>{w.drain_zone}</small>
          <div className="monsoon-meta"><span>{w.open_reports} open ({w.open_volume_l} L)</span><span>~{w.predicted_overflow_hours}h window</span></div>
          <p>{w.recommended_action}</p>
        </article>
      ))}</div>
    </section>
    {route && <div className="route-banner"><div className="route-banner-icon"><Navigation size={18} /></div><div><strong>Optimized pickup route ready</strong><span>{route.stop_ids?.length ?? route.report_ids.length} stops · {route.sensor_ids?.length || 0} bins · {route.distance_km} km · ~{route.duration_min} min · {route.fuel_saved_l} L fuel saved ({route.method})</span></div><span className="route-saving"><ArrowDownRight size={15} /> {route.savings_percent}%</span><button onClick={() => onNavigate("collector")}>Open route <ArrowRight size={15} /></button></div>}
    <div className="source-note"><Sparkles size={14} /><span>SecureLoop closes citizen reporting, local CPU AI, circular recovery proof, and SHA-256 verification.</span></div>
  </>;
}

function ReportForm({ initialDescription = "", onDone, onError }) {
  const [lang, setLang] = useState("en");
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState("");
  const [location, setLocation] = useState({ lat: "19.0176", lng: "72.8562" });
  const [category, setCategory] = useState("");
  const [citizen, setCitizen] = useState("Meena Shah");
  const [volumeL, setVolumeL] = useState("15");
  const [description, setDescription] = useState(initialDescription);
  const [submitting, setSubmitting] = useState(false);
  const t = REPORT_COPY[lang];
  useEffect(() => { if (initialDescription) setDescription(initialDescription); }, [initialDescription]);
  useEffect(() => { return () => { if (preview) URL.revokeObjectURL(preview); }; }, [preview]);
  const chooseFile = (selected) => {
    if (!selected) return;
    if (!isAllowedImage(selected)) { onError("Choose a JPG, PNG or WEBP photo."); return; }
    if (preview) URL.revokeObjectURL(preview);
    setFile(selected);
    setPreview(URL.createObjectURL(selected));
  };
  const useLocation = () => {
    if (!navigator.geolocation) { onError("Location is not available in this browser."); return; }
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => setLocation({ lat: coords.latitude.toFixed(6), lng: coords.longitude.toFixed(6) }),
      () => onError("Location access was denied. You can still edit the coordinates."),
      { enableHighAccuracy: true, timeout: 10000 },
    );
  };
  const parsedLat = Number(location.lat);
  const parsedLng = Number(location.lng);
  const coordsValid = Number.isFinite(parsedLat) && Number.isFinite(parsedLng) && parsedLat >= -90 && parsedLat <= 90 && parsedLng >= -180 && parsedLng <= 180;
  const submit = async (event) => {
    event.preventDefault();
    if (!file) { onError("Add a photo before submitting your report."); return; }
    if (!coordsValid) { onError("Enter valid latitude (-90 to 90) and longitude (-180 to 180)."); return; }
    setSubmitting(true);
    const form = new FormData();
    form.append("image", file);
    form.append("lat", String(parsedLat));
    form.append("lng", String(parsedLng));
    form.append("volume_l", volumeL);
    form.append("description", description);
    form.append("selected_category", category);
    form.append("citizen", citizen.trim() || "Meena Shah");
    try { await onDone(await api.submit(form)); }
    catch (error) { onError(error.message); }
    finally { setSubmitting(false); }
  };
  return <section className="report-layout"><div className="panel report-panel"><div className="form-title"><div className="section-kicker">{t.kicker} <span className="step-label"><button type="button" className="lang-toggle" onClick={() => setLang((cur) => (cur === "en" ? "hi" : "en"))}>{lang === "en" ? "हिंदी में देखें" : "Switch to English"}</button></span></div><h2>{t.title}</h2><p>{t.sub}</p></div>
    <form onSubmit={submit}><label className="field-label">{t.photoLabel} <span>{t.req}</span></label><label className={`upload-zone ${preview ? "has-preview" : ""}`}>{preview ? <><img src={preview} alt="Selected waste report" /><div className="preview-overlay"><span><CheckCircle2 size={16} /> {t.ready}</span><span>{t.change}</span></div></> : <><div className="upload-icon"><Upload size={21} /></div><strong>{t.drop} <em>{t.browse}</em></strong><span>{t.photoHint}</span></>}<input type="file" accept="image/jpeg,image/png,image/webp" capture="environment" onChange={(event) => { chooseFile(event.target.files?.[0]); event.target.value = ""; }} /></label>
      <div className="form-row"><label className="field-wrap"><span className="field-label">{t.catLabel} <small>{t.opt}</small></span><select className="text-field" value={category} onChange={(event) => setCategory(event.target.value)}><option value="">{t.catAuto}</option><option>Wet</option><option>Dry</option><option>Plastic</option><option>Hazardous</option><option>E-waste</option></select></label><label className="field-wrap"><span className="field-label">{t.citizenLabel} <small>{t.opt}</small></span><input className="text-field" value={citizen} maxLength={80} onChange={(event) => setCitizen(event.target.value)} placeholder="Meena Shah" /></label></div>
      <label className="field-wrap" style={{ display: "block", marginTop: "14px" }}><span className="field-label">{t.descLabel} <small>{t.opt}</small></span><input className="text-field" value={description} maxLength={500} onChange={(event) => setDescription(event.target.value)} placeholder={t.descPh} /></label>
      <label className="volume-field"><span className="field-label">{t.volLabel} <small>{t.volHint}</small></span><div className="volume-control"><input type="range" min="0" max="100" step="5" value={volumeL} onChange={(event) => setVolumeL(event.target.value)} /><strong>{Number(volumeL) ? `${volumeL} L` : t.notSure}</strong></div></label>
      <div className="field-label location-label">{t.locLabel} <span>{t.req}</span></div><div className="location-box"><div className="location-icon"><MapPin size={18} /></div><div className="coordinates"><strong>{coordsValid ? `${parsedLat.toFixed(5)}° N · ${parsedLng.toFixed(5)}° E` : "Enter valid coordinates"}</strong><small>Mumbai, Maharashtra (editable below)</small></div><button type="button" className="button button-outline location-button" onClick={useLocation}><Navigation size={15} /> {t.useLoc}</button></div>
      <div className="coord-inputs"><label className="field-wrap"><span className="field-label">Latitude</span><input type="number" step="any" min="-90" max="90" className="text-field" value={location.lat} onChange={(event) => setLocation((prev) => ({ ...prev, lat: event.target.value }))} /></label><label className="field-wrap"><span className="field-label">Longitude</span><input type="number" step="any" min="-180" max="180" className="text-field" value={location.lng} onChange={(event) => setLocation((prev) => ({ ...prev, lng: event.target.value }))} /></label></div>
      <div className="review-note"><ShieldCheck size={17} /><span><strong>{t.noteLead}</strong> {t.noteBody}</span></div>
      <div className="form-actions"><span><Coins size={16} /> <strong>{t.credits}</strong></span><button className="button button-primary submit-button" disabled={submitting}>{submitting ? <LoaderCircle className="spin" size={17} /> : <><FileCheck2 size={17} /> {t.submit}</>} {!submitting && <ArrowRight size={16} />}</button></div>
    </form></div><aside className="report-aside"><div className="aside-illustration"><div className="illustration-orbit orbit-one" /><div className="illustration-orbit orbit-two" /><div className="illustration-leaf"><Leaf size={48} /></div><span className="float-chip chip-one"><Check size={13} /> Verified pickup</span><span className="float-chip chip-two">+10 <Coins size={13} /></span></div><div className="aside-copy"><div className="section-kicker">{t.asideKicker}</div><h3>{t.asideTitle} <em>{t.asideEm}</em></h3><p>{t.asideBody}</p></div><div className="aside-stat"><div><strong>+2 / +8</strong><span>two-step trust credits</span></div><div><strong>SHA-256</strong><span>tamper-evident proof</span></div></div><div className="privacy-copy"><ShieldCheck size={15} /> Your location is used only to coordinate cleanup.</div></aside></section>;
}

function ModelLab({ modelInfo, onModelInfo, onError, onNavigate }) {
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState("");
  const [prediction, setPrediction] = useState(null);
  const [history, setHistory] = useState([]);
  const [running, setRunning] = useState(false);
  useEffect(() => () => { if (preview) URL.revokeObjectURL(preview); }, [preview]);

  const selectImage = (selected) => {
    if (!selected) return;
    if (!isAllowedImage(selected)) { onError("Choose a JPG, PNG or WEBP image."); return; }
    if (preview) URL.revokeObjectURL(preview);
    setFile(selected);
    setPreview(URL.createObjectURL(selected));
    setPrediction(null);
  };
  const runDemo = async () => {
    if (!file) { onError("Choose a photo to run through the local model."); return; }
    setRunning(true);
    try {
      const result = await api.predict(file);
      setPrediction(result.prediction);
      onModelInfo(result.model);
      setHistory((items) => [{
        name: file.name,
        category: result.prediction.category,
        confidence: result.prediction.confidence,
        inference: result.prediction.inference_ms,
        review: result.prediction.review_required,
      }, ...items].slice(0, 5));
    } catch (error) { onError(error.message); }
    finally { setRunning(false); }
  };
  const activeClasses = modelInfo?.classes || ["Dry", "Hazardous", "Plastic", "Wet"];
  const classReference = [
    { name: "Wet", tone: "green", example: activeClasses.includes("Hazardous") ? "Mixed trash · residual waste" : "Organic · food waste" },
    { name: "Dry", tone: "blue", example: "Paper · cardboard" },
    { name: "Plastic", tone: "coral", example: "Bottles · wrappers" },
    { name: "Hazardous", tone: "violet", example: "Glass · metal (legacy label)" },
    { name: "E-waste", tone: "violet", example: "Electronics · circuit boards" },
  ];
  const classExamples = activeClasses.map((name) => classReference.find((item) => item.name === name) || {
    name, tone: "green", example: "Custom trained class",
  });
  const hasEwasteClass = activeClasses.includes("E-waste");

  return <div className="model-lab">
    <section className={`model-status-panel panel ${modelInfo?.ready ? "model-ready" : "model-missing"}`}>
      <div className="model-status-mark">{modelInfo?.ready ? <BrainCircuit size={22} /> : <CircleHelp size={22} />}</div>
      <div className="model-status-copy"><div className="section-kicker">{modelInfo?.ready ? "LOCAL MODEL READY" : "MODEL NEEDS SETUP"}</div><h2>{modelInfo?.name || "SwachhChain Waste Classifier"}</h2><p>{modelInfo?.ready ? modelInfo.model_loaded ? "Running locally. Uploaded lab photos are not saved as reports." : "Weights are ready offline; the first test initializes the CPU model. Lab photos are not saved." : modelInfo?.error || "Install the CPU PyTorch dependencies to enable local predictions."}</p></div>
      <div className="model-meta-pills"><span><i /> No API key</span><span><ShieldCheck size={13} /> Offline inference</span></div>
    </section>
    <div className="model-lab-grid">
      <section className="panel model-test-panel">
        <div className="panel-head"><div><div className="section-kicker">DEMO 01 · LIVE INFERENCE</div><h2>Test a waste photo</h2><p>Choose a real photo and run it through your bundled weights.</p></div><span className="local-chip"><i /> LOCAL</span></div>
        <label className={`model-upload ${preview ? "model-upload-preview" : ""}`}>
          {preview ? <><img src={preview} alt="Image selected for local model test" /><span className="model-upload-overlay"><FileImage size={14} /> {file?.name} · click to change</span></> : <><div className="upload-icon"><Upload size={20} /></div><strong>Choose a photo to test</strong><span>Image stays on your local API · max 8 MB</span></>}
          <input type="file" accept="image/jpeg,image/png,image/webp" capture="environment" onChange={(event) => { selectImage(event.target.files?.[0]); event.target.value = ""; }} />
        </label>
        <button className="button button-primary model-run-button" disabled={!modelInfo?.ready || running || !file} onClick={runDemo}>{running ? <LoaderCircle size={16} className="spin" /> : <Sparkles size={16} />} {running ? "Running local inference…" : "Run my model"} <ArrowRight size={15} /></button>
        {prediction && <div className={`prediction-result ${prediction.review_required ? "prediction-review" : ""}`}>
          <div className="prediction-top"><div><div className="section-kicker">MODEL PREDICTION</div><h3>{prediction.category}</h3></div><div className="prediction-score"><strong>{Math.round(prediction.confidence * 100)}%</strong><span>confidence</span></div></div>
          <div className="prediction-badges"><span><Zap size={12} /> {prediction.inference_ms} ms</span><span><BrainCircuit size={12} /> MobileNetV2 · CPU/local</span></div>
          <div className="probability-list">{Object.entries(prediction.probabilities).sort((a, b) => b[1] - a[1]).map(([name, score]) => <div className="probability-row" key={name}><span>{name}</span><div><i style={{ width: `${Math.max(2, score * 100)}%` }} /></div><strong>{Math.round(score * 100)}%</strong></div>)}</div>
          <div className="prediction-note">{prediction.review_required ? <><CircleHelp size={15} /><span>Below the 60% confidence threshold — send this to a person for review.</span></> : <><CheckCircle2 size={15} /><span>Above the demo confidence threshold. Collector verification is still required.</span></>}</div>
        </div>}
      </section>
      <aside className="model-side-stack">
        <section className="panel model-card-panel"><div className="section-kicker">MODEL CARD</div><h2>Our model, our weights.</h2><p>Fine-tuned MobileNetV2 checkpoint bundled with this app. Prediction works without calling an external AI service.</p><div className="model-specs"><div><span>Architecture</span><strong>{modelInfo?.architecture || "MobileNetV2"}</strong></div><div><span>Checkpoint</span><strong>{modelInfo?.weights_mb ? `${modelInfo.weights_mb} MB` : "bundled locally"}</strong></div><div><span>Inference device</span><strong>{modelInfo?.device || "CPU"}</strong></div><div><span>Review threshold</span><strong>60%</strong></div>{modelInfo?.validation_accuracy != null && <div><span>Saved validation accuracy</span><strong>{Math.round(modelInfo.validation_accuracy * 100)}%</strong></div>}{modelInfo?.test_accuracy != null && <div><span>Saved held-out test accuracy</span><strong>{Math.round(modelInfo.test_accuracy * 100)}%</strong></div>}</div></section>
        <section className="panel model-classes-panel"><div className="panel-head"><div><div className="section-kicker">DEMO 02 · CLASS COVERAGE</div><h2>What it knows</h2></div><span className="class-count">{classExamples.length} classes</span></div><div className="model-class-list">{classExamples.map((item) => <div key={item.name}><span className={`queue-category ${item.tone}`}>{shortCategory(item.name)}</span><span><strong>{item.name}</strong><small>{item.example}</small></span><CheckCircle2 size={15} /></div>)}</div><div className="model-limitation"><CircleHelp size={15} /><span><strong>Known boundary:</strong> {hasEwasteClass ? "Non-waste is not a trained class." : "E-waste is not currently a trained class."} Low-confidence inputs go to human review; do not interpret this model as a non-waste detector.</span></div></section>
      </aside>
    </div>
    <section className="panel model-history-panel"><div className="panel-head"><div><div className="section-kicker">DEMO 03 · SESSION HISTORY</div><h2>Recent test runs</h2><p>Temporary browser session only. These test images are not uploaded to the report database.</p></div><button className="button button-outline" onClick={() => setHistory([])} disabled={!history.length}>Clear history</button></div>{history.length ? <div className="model-history-list">{history.map((item, index) => <div key={`${item.name}-${index}`}><div className={`queue-category ${categoryTone[item.category] || "violet"}`}>{item.category.slice(0, 2).toUpperCase()}</div><span className="history-filename">{item.name}</span><strong>{item.category}</strong><span>{Math.round(item.confidence * 100)}% confidence</span><span>{item.inference} ms</span><span className={item.review ? "history-review" : "history-pass"}>{item.review ? "Review" : "Passed gate"}</span></div>)}</div> : <div className="history-empty"><Activity size={17} /><span>Run the same or different photos to compare predictions here.</span></div>}</section>
    <div className="model-bottom-note"><ShieldCheck size={15} /><span>Submitting a citizen report also uses this local model. The model predicts a waste class; people verify reports and pickups.</span><button className="panel-bottom-link" onClick={() => onNavigate("report")}>Try report flow <ArrowRight size={14} /></button></div>
  </div>;
}

function tacoColor(name) {
  const palette = ["#25b7a7", "#f58258", "#a084d4", "#e4bc4e", "#54a2dc", "#e26079"];
  let hash = 0;
  for (const char of name) hash = (hash * 31 + char.charCodeAt(0)) >>> 0;
  return palette[hash % palette.length];
}

function TacoAnnotationPreview({ sample }) {
  return <div className="taco-image-frame" style={{ aspectRatio: `${sample.width} / ${sample.height}` }}>
    <img src={sample.image_url} alt={`TACO scene showing ${sample.highlight_class}`} loading="lazy" referrerPolicy="no-referrer" onError={(event) => { event.currentTarget.style.opacity = "0"; }} />
    <svg viewBox={`0 0 ${sample.width} ${sample.height}`} preserveAspectRatio="none" role="img" aria-label="Ground-truth TACO segmentation masks">
      {sample.annotations.map((annotation, index) => {
        const color = tacoColor(annotation.category);
        const [x, y, width, height] = annotation.bbox;
        return <g key={`${annotation.category}-${index}`} className="taco-gt-object">
          {(annotation.polygons || []).map((polygon, polygonIndex) => <polygon key={polygonIndex} points={polygon.reduce((pairs, coordinate, pointIndex) => {
            if (pointIndex % 2 === 0) pairs.push(`${coordinate},${polygon[pointIndex + 1]}`);
            return pairs;
          }, []).join(" ")} fill={color} fillOpacity=".16" stroke={color} strokeWidth={Math.max(3, sample.width * 0.0022)} />)}
          <rect x={x} y={y} width={width} height={height} fill="none" stroke={color} strokeWidth={Math.max(2, sample.width * 0.0016)} />
          {index < 4 && <text x={x} y={Math.max(22, y - 5)} fill={color} fontSize={Math.max(25, sample.width * 0.018)} fontWeight="700">{annotation.category}</text>}
        </g>;
      })}
    </svg>
    <span className="taco-ground-truth-tag">TACO GROUND TRUTH</span>
  </div>;
}

function TacoPredictionPreview({ imageUrl, prediction }) {
  return <div className="taco-prediction-frame" style={{ aspectRatio: `${prediction.width} / ${prediction.height}` }}>
    <img src={imageUrl} alt="Image analyzed by the local TACO detector" />
    <svg viewBox={`0 0 ${prediction.width} ${prediction.height}`} preserveAspectRatio="none" role="img" aria-label="Local TACO detector predictions">
      {prediction.detections.map((item, index) => {
        const color = tacoColor(item.class_name);
        const [x, y, width, height] = item.box;
        return <g key={`${item.class_name}-${index}`}>
          {item.polygon?.length > 2 && <polygon points={item.polygon.map(([px, py]) => `${px},${py}`).join(" ")} fill={color} fillOpacity=".2" stroke={color} strokeWidth={Math.max(3, prediction.width * .0025)} />}
          <rect x={x} y={y} width={width - x} height={height - y} fill="none" stroke={color} strokeWidth={Math.max(3, prediction.width * .002)} />
          <text x={x} y={Math.max(24, y - 5)} fill={color} fontSize={Math.max(24, prediction.width * .018)} fontWeight="700">{item.class_name} {Math.round(item.confidence * 100)}%</text>
        </g>;
      })}
    </svg>
  </div>;
}

function TacoLab({ onError }) {
  const [summary, setSummary] = useState(null);
  const [samples, setSamples] = useState([]);
  const [detector, setDetector] = useState(null);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState("All examples");
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState("");
  const [prediction, setPrediction] = useState(null);
  const [predicting, setPredicting] = useState(false);
  const [loadError, setLoadError] = useState("");

  useEffect(() => {
    let active = true;
    Promise.all([api.tacoSummary(), api.tacoSamples(10), api.tacoModelInfo()])
      .then(([stats, examples, model]) => {
        if (!active) return;
        setSummary(stats);
        setSamples(examples.samples || []);
        setDetector(model);
      })
      .catch((error) => setLoadError(error.message))
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);
  useEffect(() => () => { if (preview) URL.revokeObjectURL(preview); }, [preview]);

  const chooseFile = (chosen) => {
    if (!chosen) return;
    if (!isAllowedImage(chosen)) { onError("Choose a JPG, PNG or WEBP image."); return; }
    if (preview) URL.revokeObjectURL(preview);
    setFile(chosen);
    setPreview(URL.createObjectURL(chosen));
    setPrediction(null);
  };
  const runDetection = async () => {
    if (!file) { onError("Choose a street-litter photo first."); return; }
    setPredicting(true);
    try {
      const result = await api.tacoPredict(file);
      setPrediction(result);
      setDetector((current) => ({ ...current, available: true, model_loaded: true, classes: result.classes || current?.classes }));
    } catch (error) {
      onError(error.message);
    } finally {
      setPredicting(false);
    }
  };
  const sourceClasses = summary?.top_categories?.map((item) => item.name) || [];
  const visibleSamples = samples.filter((sample) => filter === "All examples" || sample.annotations.some((item) => item.category === filter));

  return <div className="taco-lab">
    <section className="taco-hero">
      <div>
        <div className="taco-kicker"><Layers size={15} /> DATASET LAB · FIELD LITTER, NOT BIN SORTING</div>
        <h2>See the litter.<br /><span>Seal the whole loop.</span></h2>
        <p>TACO adds real-world, object-level litter evidence—where an item is, what it is, and its boundary. Pair it with SecureLoop’s local report classifier, trusted pickup proof and circular recovery.</p>
        <div className="taco-hero-tags"><span>COCO instance masks</span><span>60 source labels</span><span>MIT code · cite dataset</span></div>
      </div>
      <div className="taco-stats">{[
        ["Images", summary?.images ?? "—"],
        ["Litter instances", summary?.instances?.toLocaleString() ?? "—"],
        ["Labeled scenes", summary?.annotated_images?.toLocaleString() ?? "—"],
        ["Fine labels", summary?.source_classes ?? "—"],
      ].map(([label, value]) => <div key={label}><strong>{value}</strong><span>{label}</span></div>)}</div>
    </section>

    <section className="taco-lab-grid">
      <article className="panel taco-gallery-panel">
        <div className="panel-head"><div><div className="section-kicker">DEMO 01 · ANNOTATION EXPLORER</div><h2>Field litter with its real mask</h2><p>These outlines are TACO ground-truth annotations—not predictions from an untrained model.</p></div><span className="taco-source-chip">TACO · 2019</span></div>
        <div className="taco-filter-row"><button className={filter === "All examples" ? "active" : ""} onClick={() => setFilter("All examples")}>All examples</button>{sourceClasses.slice(0, 8).map((name) => <button key={name} className={filter === name ? "active" : ""} onClick={() => setFilter(name)}>{name}</button>)}</div>
        {loading ? <div className="taco-loading"><LoaderCircle className="spin" size={18} /> Reading the bundled COCO annotations…</div> : loadError ? <div className="taco-loading taco-load-error">{loadError}</div> : visibleSamples.length ? <div className="taco-gallery-grid">{visibleSamples.map((sample) => <article className="taco-sample-card" key={sample.id}>
          <TacoAnnotationPreview sample={sample} />
          <div className="taco-sample-meta"><div><strong>{sample.highlight_class}</strong><span>{sample.instance_count} labeled instances · image #{sample.id}</span></div><span className="taco-map-tag">{sample.annotations.find((item) => item.category === sample.highlight_class)?.mapped_class || "Litter"}</span></div>
          <a className="taco-original-link" href={sample.image_url} target="_blank" rel="noreferrer">Open source preview <ArrowUpRight size={12} /></a>
        </article>)}</div> : <div className="taco-loading">No remote thumbnail is available for this filter.</div>}
        <p className="taco-attribution">Source: TACO COCO annotations. Preview images load from the original TACO image host; they are not copied into this app. See dataset citation and image-use terms before redistribution.</p>
      </article>

      <aside className="taco-side-stack">
        <section className="panel taco-taxonomy-panel"><div className="section-kicker">DEMO 02 · MATERIAL MAP</div><h2>Fine labels → recovery streams</h2><p>TACO’s granular litter taxonomy helps teams move from a field sighting to a useful cleanup and sorting plan.</p><div className="taco-group-list">{(summary?.mapped_groups || []).slice(0, 8).map((group) => <div key={group.name}><span><i style={{ background: tacoColor(group.name) }} />{group.name}</span><strong>{group.count.toLocaleString()}</strong></div>)}</div><div className="taco-taxonomy-note"><ShieldCheck size={14} /> Source labels stay visible; mapped labels are a planning aid, not model predictions.</div></section>

        <section className={`panel taco-model-panel ${detector?.available ? "taco-model-ready" : "taco-model-pending"}`}>
          <div className="taco-model-head"><div><div className="section-kicker">DEMO 03 · LOCAL INSTANCE SEGMENTATION</div><h2>{detector?.available ? "Run your TACO detector" : "Train the TACO detector"}</h2></div><span className={`taco-model-status ${detector?.available ? "ready" : ""}`}>{detector?.available ? "WEIGHTS READY" : "WEIGHTS NEEDED"}</span></div>
          <p>{detector?.available ? "Upload a new street photo. YOLO-seg runs locally and returns item masks, labels and confidence." : "This parent folder has annotations but no TACO detector weights. Train with the Kaggle guide, then add best.pt to enable local predictions."}</p>
          <label className={`taco-upload ${preview ? "has-preview" : ""}`}>{preview ? <><img src={preview} alt="Local TACO detector input" /><span><FileImage size={13} /> {file?.name}</span></> : <><Upload size={18} /><strong>Choose a street-litter photo</strong><small>JPG, PNG or WEBP · stays on this API</small></>}<input type="file" accept="image/jpeg,image/png,image/webp" onChange={(event) => { chooseFile(event.target.files?.[0]); event.target.value = ""; }} /></label>
          <button className="button button-primary taco-run-button" disabled={!detector?.available || !file || predicting} onClick={runDetection}>{predicting ? <LoaderCircle size={15} className="spin" /> : <Sparkles size={15} />} {predicting ? "Segmenting locally…" : "Run TACO detector"}</button>
          {prediction && <><TacoPredictionPreview imageUrl={preview} prediction={prediction} /><div className="taco-prediction-summary"><strong>{prediction.count} litter instances</strong><span>{prediction.inference_ms} ms · {prediction.source}</span>{prediction.detections.slice(0, 5).map((item, index) => <div key={`${item.class_name}-${index}`}><span>{item.class_name}</span><b>{Math.round(item.confidence * 100)}%</b></div>)}</div></>}
          {!detector?.available && <details className="taco-training-steps">
            <summary>Train this detector on Kaggle · no model API key</summary>
            <ol>
              <li>Attach this project’s <code>annotations.json</code>, <code>map_10.csv</code> and <code>prepare_taco_yolo.py</code> as Kaggle inputs. Enable Internet and a GPU.</li>
              <li>Run the converter to fetch TACO preview images and build image-level train/validation/test splits.</li>
              <li>Train <code>yolo11n-seg.pt</code>, evaluate the held-out test set, then download <code>best.pt</code> and its class manifest.</li>
            </ol>
            <a className="taco-guide-link" href={`${api.base}/api/taco/guide`} target="_blank" rel="noreferrer">Read the complete Kaggle guide <ArrowRight size={13} /></a>
            <a className="taco-guide-link" href="https://www.kaggle.com/" target="_blank" rel="noreferrer">Open Kaggle Notebook <ArrowRight size={13} /></a>
          </details>}
        </section>
      </aside>
    </section>

    <section className="taco-footer-note"><ShieldCheck size={16} /><div><strong>How this completes SecureLoop</strong><span>TACO identifies litter objects and context; the city classifier still handles broad waste reports. Use each for its intended job, then link the pickup, recovery destination and before/after proof to the SHA-256 ledger.</span></div></section>
  </div>;
}

function CollectorDesk({ reports, sensors = [], onUpdate, busy, onOptimize, route, selectedId, onInspect }) {
  const [filter, setFilter] = useState("all");
  const [heatOn, setHeatOn] = useState(true);
  const visible = reports
    .filter((report) => filter === "all" || report.status === filter)
    .sort((a, b) => (PRIORITY_RANK[a.priority] ?? 1) - (PRIORITY_RANK[b.priority] ?? 1));
  return <div className="collector-layout"><section className="collector-main"><div className="collector-toolbar"><div className="filter-tabs">{[["all", "All open"], ["reported", "Needs pickup"], ["verified", "Verified"]].map(([id, label]) => <button key={id} className={filter === id ? "selected" : ""} onClick={() => setFilter(id)}>{label}<span>{id === "all" ? reports.length : reports.filter((item) => item.status === id).length}</span></button>)}</div><button className="button button-primary" onClick={onOptimize} disabled={busy === "route"}>{busy === "route" ? <LoaderCircle size={15} className="spin" /> : <Route size={15} />} Plan pickup route</button></div>
    {route && <div className="route-mini"><Navigation size={17} /><div><strong>{route.stop_ids?.length ?? route.report_ids.length} stops · {route.distance_km} km · ~{route.duration_min} min</strong><span>{route.sensor_ids?.length || 0} IoT bins · {route.fuel_saved_l} L fuel saved · {route.method}</span></div><span className="route-saving">{route.savings_percent}% saved</span></div>}
     <div className="collector-list">{visible.map((report) => <article className={`panel collector-card ${selectedId === report.id ? "queue-focused" : ""}`} key={report.id}><div className="collector-card-top"><div className={`queue-category ${categoryTone[report.category] || "green"}`}>{shortCategory(report.category)}</div><div className="collector-copy"><div className="collector-title"><strong>{report.description || `${report.category} waste reported`}</strong>{report.priority === "high" && <span className="priority-pill">HIGH</span>}<span className={`status-chip ${report.status}`}>{report.status === "reported" ? "Needs pickup" : "Verified"}</span></div><div className="queue-meta"><span>{report.id}</span><i>·</i><span>{report.ward || "Ward G/North"}</span><i>·</i><span>{formatTime(report.created_at)}</span><i>·</i><span>{report.citizen}</span></div><div className="collector-location"><MapPin size={13} /> {Number(report.lat).toFixed(4)}, {Number(report.lng).toFixed(4)} <span>·</span> {report.classification_source === "demo seed" ? "Seeded demo record" : report.classification_source}{report.confidence != null && <> · {Math.round(report.confidence * 100)}% confidence</>}</div></div><button className="icon-button" aria-label={`Open ${report.id}`} onClick={() => onInspect(report.id)}><ArrowUpRight size={17} /></button></div>{report.image_url && <img className="collector-photo" src={`${api.base}${report.image_url}`} alt="Reported waste" loading="lazy" />}<div className="collector-card-bottom"><span><Fingerprint size={14} /> Ledger linked · {report.id}</span><div>{report.status === "reported" ? <button className="button button-outline" disabled={busy === report.id} onClick={() => onUpdate(report, "verified")}>{busy === report.id ? <LoaderCircle size={15} className="spin" /> : <BadgeCheck size={15} />} Verify pickup</button> : <button className="button button-primary" disabled={busy === report.id} onClick={() => onUpdate(report, "collected")}>{busy === report.id ? <LoaderCircle size={15} className="spin" /> : <Camera size={15} />} Collect with proof</button>}</div></div></article>)}</div>
     {!visible.length && <div className="empty-state panel"><CheckCircle2 size={28} /><strong>All caught up</strong><span>No reports in this queue right now.</span></div>}</section><aside className="collector-map panel"><div className="panel-head"><div><div className="section-kicker">YOUR ZONE · IoT + CITIZENS</div><h2>G/North Ward route</h2></div><button className="more-button" aria-label="Toggle heatmap" title="Toggle heatmap" onClick={() => setHeatOn((v) => !v)}><Filter size={16} /></button></div><MapView reports={reports} sensors={sensors} route={route} heat={heatOn} selectedId={selectedId} onSelectReport={onInspect} className="collector-map-canvas" /><div className="collector-map-foot"><span><span className="pulse-dot" /> {reports.length} reports · {sensors.filter((bin) => bin.pickup_required).length} bin stops</span><span>Mumbai, MH</span></div></aside></div>;
}

function CollectProofModal({ report, busy, onSubmit, onClose }) {
  const [collector, setCollector] = useState("Ravi Kumar");
  const [destination, setDestination] = useState(DEFAULT_DEST_BY_CAT[report.category] || "Dry Waste Recovery");
  const defaultKg = String(Math.max(3, Math.round((report.volume_l || 15) * 0.28)));
  const [claimedKg, setClaimedKg] = useState(defaultKg);
  const [colLat, setColLat] = useState(String(report.lat));
  const [colLng, setColLng] = useState(String(report.lng));
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState("");
  useEffect(() => () => { if (preview) URL.revokeObjectURL(preview); }, [preview]);
  const handleSubmit = (event) => {
    event.preventDefault();
    const form = new FormData();
    form.append("collector", collector.trim() || "Ravi Kumar");
    form.append("recovery_destination", destination);
    if (claimedKg !== "") form.append("claimed_kg", claimedKg);
    if (colLat !== "") form.append("collector_lat", colLat);
    if (colLng !== "") form.append("collector_lng", colLng);
    if (file) form.append("image", file);
    onSubmit(form);
  };
  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="detail-modal panel" onClick={(event) => event.stopPropagation()}>
        <button className="modal-close" onClick={onClose} aria-label="Close collection modal"><X size={18} /></button>
        <div className="section-kicker">MULTI-LAYER PROOF OF PICKUP · {report.id}</div>
        <h3>Log weight, GPS, cleanup proof &amp; facility</h3>
        <form onSubmit={handleSubmit}>
          <div className="form-row" style={{ marginTop: "8px" }}>
            <label className="field-wrap"><span className="field-label">Collector</span><input className="text-field" value={collector} onChange={(e) => setCollector(e.target.value)} /></label>
            <label className="field-wrap"><span className="field-label">Claimed weight (kg)</span><input type="number" step="0.1" min="0" max="2000" className="text-field" value={claimedKg} onChange={(e) => setClaimedKg(e.target.value)} /></label>
          </div>
          <div className="form-row" style={{ marginTop: "10px" }}>
            <label className="field-wrap"><span className="field-label">Collector GPS Lat</span><input type="number" step="any" className="text-field" value={colLat} onChange={(e) => setColLat(e.target.value)} /></label>
            <label className="field-wrap"><span className="field-label">Collector GPS Lng</span><input type="number" step="any" className="text-field" value={colLng} onChange={(e) => setColLng(e.target.value)} /></label>
          </div>
          <label className="field-wrap" style={{ display: "block", marginTop: "10px" }}><span className="field-label">Circular destination</span><select className="text-field" value={destination} onChange={(e) => setDestination(e.target.value)}>{RECOVERY_OPTIONS.map((opt) => <option key={opt}>{opt}</option>)}</select></label>
          <label className="field-label" style={{ marginTop: "12px" }}>After-cleanup photo <small>Optional · perceptual dHash + SHA-256 checked</small></label>
          <label className={`upload-zone ${preview ? "has-preview" : ""}`} style={{ height: "120px" }}>
            {preview ? <img src={preview} alt="After cleanup preview" /> : <><div className="upload-icon"><Camera size={19} /></div><strong>Attach clean-site photo</strong><span>JPG, PNG or WEBP</span></>}
            <input type="file" accept="image/jpeg,image/png,image/webp" capture="environment" onChange={(e) => {
              const chosen = e.target.files?.[0];
              if (chosen && isAllowedImage(chosen)) {
                if (preview) URL.revokeObjectURL(preview);
                setFile(chosen);
                setPreview(URL.createObjectURL(chosen));
              }
              e.target.value = "";
            }} />
          </label>
          <div className="form-actions">
            <span><ShieldCheck size={15} /> Mints <strong>Waste Passport</strong> if checks pass</span>
            <button className="button button-primary" disabled={busy}>{busy ? <LoaderCircle size={15} className="spin" /> : <Check size={15} />} Submit proof</button>
          </div>
        </form>
      </div>
    </div>
  );
}

function LedgerView({ ledger, tamper, onTamper, busy }) {
  const blocks = ledger?.blocks || [];
  const [qrReport, setQrReport] = useState("");
  const [showBinQr, setShowBinQr] = useState(false);
  return <div className="ledger-layout"><section className="ledger-main panel"><div className="ledger-summary"><div className="ledger-status-icon"><ShieldCheck size={23} /></div><div><div className="section-kicker">CHAIN INTEGRITY</div><h2>{ledger?.valid ? "All records are verified" : "Integrity check failed"}</h2><p>Each handover links to the previous record using SHA-256.</p></div><div className={`integrity-pill ${ledger?.valid ? "" : "integrity-error"}`}><i /> {ledger?.valid ? "CHAIN INTACT" : "CHECK REQUIRED"}</div></div><div className="ledger-actions"><div><strong>{ledger?.total_blocks ?? "—"} <small>audit blocks</small></strong><span>Append-only · Locally verifiable</span></div><button className="button button-outline" onClick={onTamper} disabled={busy === "tamper"}>{busy === "tamper" ? <LoaderCircle size={15} className="spin" /> : <Zap size={15} />} Run tamper test</button></div>
    {tamper && <div className={`tamper-result ${tamper.tampering_detected ? "" : "tamper-fail"}`}><ShieldCheck size={18} /><div><strong>{tamper.tampering_detected ? "Tampering successfully detected" : "Tamper detection failed"}</strong><span>The modified copy failed verification. The real chain was not changed.</span></div><span className="tamper-label">DEMO CHECK</span></div>}
    <div className="section-kicker block-heading">RECENT HANDOVERS</div><div className="block-list">{[...blocks].reverse().slice(0, 12).map((block, index) => { let payload = {}; try { payload = JSON.parse(block.payload); } catch { /* malformed block remains visible */ } return <article className="block-row" key={`${block.id}-${index}`}><div className={`block-event-icon ${block.event_type === "report_submitted" ? "event-report" : block.event_type === "report_verified" ? "event-verify" : "event-collected"}`}>{block.event_type === "report_submitted" ? <FileImage size={16} /> : block.event_type === "report_verified" ? <BadgeCheck size={16} /> : block.event_type === "citizen_confirmed" ? <CheckCircle2 size={16} /> : <Truck size={16} />}</div><div className="block-main"><div><strong>{block.event_type.replaceAll("_", " ")}</strong><span className="block-id">{block.report_id}</span></div><small>{block.timestamp ? formatTime(block.timestamp) : "Demo record"} {payload.category ? `· ${payload.category} waste` : payload.recovery_destination ? `· ${payload.recovery_destination}` : payload.collector ? `· ${payload.collector}` : ""}</small><div className="hash-preview"><span>HASH</span><code>{block.hash?.slice(0, 19)}…{block.hash?.slice(-7)}</code><span className="link-icon">↳ linked to prev</span></div></div><div className="block-proof"><CheckCircle2 size={15} /><span>Verified</span><button className="qr-mini" title="Show QR for this report" onClick={() => setQrReport(block.report_id)}><QrCode size={15} /></button></div></article>; })}</div></section><aside className="ledger-aside"><div className="panel trust-panel"><div className="trust-graphic"><div className="trust-ring ring-a" /><div className="trust-ring ring-b" /><div className="trust-core"><Fingerprint size={31} /></div><span className="trust-pip pip-a" /><span className="trust-pip pip-b" /><span className="trust-pip pip-c" /></div><div className="section-kicker">TRANSPARENCY BY DESIGN</div><h3>Trust you can <em>verify.</em></h3><p>Every report, circular transfer, and citizen sign-off is sealed into a SHA-256 chain.</p><div className="trust-checks"><span><CheckCircle2 size={15} /> No blockchain fees</span><span><CheckCircle2 size={15} /> Before/after hash proof</span><span><CheckCircle2 size={15} /> Tamper test built in</span></div></div><div className="panel qr-panel"><div className="qr-panel-icon"><QrCode size={20} /></div><div><strong>Scan to verify a report</strong><span>Generate a QR for the latest handover.</span></div><button aria-label="Show latest QR code" onClick={() => { const latest = blocks[blocks.length - 1]?.report_id; if (latest) setQrReport(latest); }}><ArrowRight size={16} /></button></div><div className="panel qr-panel"><div className="qr-panel-icon"><MapPin size={20} /></div><div><strong>Public Ward Bin QR</strong><span>Print QR for Dadar G/North checkpoint bins.</span></div><button aria-label="Show public bin QR" onClick={() => setShowBinQr(true)}><ArrowRight size={16} /></button></div></aside>
    {qrReport && <div className="modal-backdrop" onClick={() => setQrReport("")}><div className="qr-modal panel" onClick={(event) => event.stopPropagation()}><button className="modal-close" onClick={() => setQrReport("")} aria-label="Close QR modal"><X size={18} /></button><div className="section-kicker">REPORT PROOF</div><h3>{qrReport}</h3><p>Scan to open this report on a phone.</p><img src={`${api.base}/api/reports/${qrReport}/qr`} alt={`QR code for ${qrReport}`} /><a className="button button-outline" href={`${api.base}/api/reports/${qrReport}/qr`} download={`${qrReport}-qr.png`}><Download size={15} /> Download QR</a></div></div>}
    {showBinQr && <div className="modal-backdrop" onClick={() => setShowBinQr(false)}><div className="qr-modal panel" onClick={(event) => event.stopPropagation()}><button className="modal-close" onClick={() => setShowBinQr(false)} aria-label="Close bin QR modal"><X size={18} /></button><div className="section-kicker">PUBLIC CHECKPOINT QR</div><h3>BIN-GN-01</h3><p>Citizens scan this bin QR to report overflow in 2 taps.</p><img src={`${api.base}/api/bins/BIN-GN-01/qr`} alt="Public Ward Bin QR" /><a className="button button-outline" href={`${api.base}/api/bins/BIN-GN-01/qr`} download="BIN-GN-01-qr.png"><Download size={15} /> Download Bin QR</a></div></div>}
  </div>;
}

function FraudAuditView({ fraudData, demoResult, onRunDemo, onAudit, onInspect, busy }) {
  const summary = fraudData?.summary || {};
  const queue = fraudData?.audit_queue || [];
  const contractors = fraudData?.contractors || [];
  return (
    <div className="fraud-layout">
      <section className="panel demo-judge-panel">
        <div className="panel-head">
          <div>
            <div className="section-kicker"><AlertTriangle size={12} /> SIMULATED DEMO · CONTROLLED JUDGE SCENARIO</div>
            <h2>Ghost-pickup vs. Legitimate pickup contrast</h2>
            <p>High risk scores trigger human municipal audit — never an automatic finding of fraud. Simulated records are explicitly tagged.</p>
          </div>
          <span className="sim-pill">SIMULATED DEMO</span>
        </div>
        <div className="demo-actions-row">
          <button className="button button-outline" disabled={busy === "demo-ghost"} onClick={() => onRunDemo("ghost")}>
            {busy === "demo-ghost" ? <LoaderCircle size={15} className="spin" /> : <AlertTriangle size={15} />} Simulate Ghost-Pickup (500 kg · Bad GPS · Near-Dup Photo)
          </button>
          <button className="button button-primary" disabled={busy === "demo-legit"} onClick={() => onRunDemo("legit")}>
            {busy === "demo-legit" ? <LoaderCircle size={15} className="spin" /> : <PackageCheck size={15} />} Contrast: Legitimate Pickup → Waste Passport
          </button>
        </div>
        {(demoResult.ghost || demoResult.legit) && (
          <div className="demo-compare-grid">
            {demoResult.ghost && (
              <div className="demo-case demo-case-flag">
                <div className="demo-case-head"><strong>Ghost-Pickup Claim ({demoResult.ghost.report.id})</strong><span className="risk-badge risk-badge-critical">Risk {demoResult.ghost.risk.risk_score}/100 · AUDIT HOLD</span></div>
                <p>{demoResult.ghost.risk.decision}</p>
                <div className="flag-list">{demoResult.ghost.risk.flags.map((f, i) => <div className="flag-item" key={i}><strong>{f.signal.replaceAll("_", " ")}</strong><span>{f.detail}</span></div>)}</div>
              </div>
            )}
            {demoResult.legit && (
              <div className="demo-case demo-case-ok">
                <div className="demo-case-head"><strong>Legitimate Pickup ({demoResult.legit.report.id})</strong><span className="risk-badge risk-badge-low">Risk {demoResult.legit.risk.risk_score}/100 · VERIFIED</span></div>
                <p>Passed GPS ({demoResult.legit.risk.gps_distance_m} m), perceptual dHash, and weight norm checks.</p>
                {demoResult.legit.passport && <div className="passport-mini"><strong>Waste Passport {demoResult.legit.passport.passport_id}</strong><span>{demoResult.legit.passport.incoming_kg} kg in → {demoResult.legit.passport.outgoing_kg} kg recovered ({demoResult.legit.passport.processing_loss_pct}% loss) at {demoResult.legit.passport.facility_name}</span></div>}
              </div>
            )}
          </div>
        )}
      </section>

      <div className="fraud-grid">
        <section className="panel audit-panel">
          <div className="panel-head">
            <div><div className="section-kicker">HUMAN-IN-THE-LOOP TRIAGE</div><h2>Municipal audit queue</h2><p>{summary.audit_holds ?? 0} held · {summary.disputed ?? 0} community disputes · {summary.approved ?? 0} approved</p></div>
          </div>
          {queue.length ? (
            <div className="audit-list">{queue.map((item) => (
              <article className="audit-card" key={item.id}>
                <div className="audit-card-top">
                  <div><strong>{item.id} · {item.description}</strong>{item.is_simulated && <span className="sim-pill">SIMULATED</span>}</div>
                  <span className={`risk-badge ${item.risk_score >= 45 ? "risk-badge-critical" : "risk-badge-moderate"}`}>Risk {item.risk_score}/100 · {item.audit_status}</span>
                </div>
                <div className="flag-list">{(item.risk_flags || []).map((f, idx) => <div className="flag-item" key={idx}><strong>{f.signal.replaceAll("_", " ")}</strong><span>{f.detail}</span></div>)}</div>
                <div className="audit-actions">
                  <button className="button button-quiet button-small" onClick={() => onInspect(item.id)}>Inspect proof</button>
                  {item.audit_status === "audit_hold" && <>
                    <button className="button button-outline button-small" disabled={busy === item.id} onClick={() => onAudit(item.id, "reject")}>Reject &amp; reopen</button>
                    <button className="button button-primary button-small" disabled={busy === item.id} onClick={() => onAudit(item.id, "approve")}>Approve &amp; issue passport</button>
                  </>}
                </div>
              </article>
            ))}</div>
          ) : (
            <div className="empty-state"><CheckCircle2 size={26} /><strong>No claims currently held for audit</strong><span>Run the simulated ghost-pickup scenario above or submit flagged proof to test.</span></div>
          )}
        </section>

        <aside className="panel contractor-panel">
          <div className="panel-head"><div><div className="section-kicker">CONTRACTOR INTELLIGENCE</div><h2>Reliability scores</h2><p>Verification rate, audit holds &amp; disputes</p></div></div>
          <div className="contractor-list">{contractors.map((c) => (
            <div className="contractor-row" key={c.contractor}>
              <div><strong>{c.contractor}</strong><small>{c.total_jobs} jobs · {c.audit_holds} holds · {c.disputes} disputes</small></div>
              <div className="contractor-score"><strong>{c.reliability_score}/100</strong><span className={`tier-pill tier-${c.tier.toLowerCase().replace(/\s+/g, "-")}`}>{c.tier}</span></div>
            </div>
          ))}</div>
        </aside>
      </div>
    </div>
  );
}

function WastePassportsView({ data, onReceive, onInspect, busy }) {
  const summary = data?.summary || {};
  const passports = data?.passports || [];
  const [receiving, setReceiving] = useState(null);
  const [outgoingKg, setOutgoingKg] = useState("");
  const [verifier, setVerifier] = useState("Dadar MRF Gate Supervisor");
  const openReceive = (p) => {
    setReceiving(p);
    setOutgoingKg(String(Math.round(p.incoming_kg * 0.91 * 10) / 10));
  };
  return (
    <div className="passport-view">
      <section className="stats-grid">
        <article className="stat-card"><div className="stat-card-top"><span>Total batches</span><div className="stat-icon lime"><PackageCheck size={17} /></div></div><div className="stat-value">{summary.total_batches ?? 0}</div><div className="stat-bottom"><span className="text-positive">{summary.in_transit ?? 0} in transit</span><span>digital batch IDs</span></div></article>
        <article className="stat-card"><div className="stat-card-top"><span>Facility verified</span><div className="stat-icon mint"><CheckCircle2 size={17} /></div></div><div className="stat-value">{summary.verified_batches ?? 0}</div><div className="stat-bottom"><span className="text-positive">Gate signed</span><span>SHA-256 confirmed</span></div></article>
        <article className="stat-card"><div className="stat-card-top"><span>Net recovered</span><div className="stat-icon lavender"><Scale size={17} /></div></div><div className="stat-value">{summary.total_recovered_kg ?? 0} kg</div><div className="stat-bottom"><span className="text-positive">from {summary.total_incoming_kg ?? 0} kg</span><span>accounted outcome</span></div></article>
        <article className="stat-card"><div className="stat-card-top"><span>Processing loss</span><div className="stat-icon peach"><Recycle size={17} /></div></div><div className="stat-value">{summary.avg_loss_pct ?? 0}%</div><div className="stat-bottom"><span className="text-orange">Sorting / moisture</span><span>verified batches</span></div></article>
      </section>
      <div className="passport-grid">{passports.map((p) => (
        <article className="panel passport-card" key={p.passport_id}>
          <div className="passport-head">
            <div><div className="section-kicker">{p.passport_id} · {p.category}</div><h3>{p.facility_name}</h3></div>
            <div className="passport-badges">{p.is_simulated && <span className="sim-pill">SIMULATED</span>}<span className={`status-chip ${p.status === "received_verified" ? "collected" : "verified"}`}>{p.status === "received_verified" ? "Verified at facility" : "In transit"}</span></div>
          </div>
          <div className="passport-flow">
            <div><small>INCOMING</small><strong>{p.incoming_kg} kg</strong></div>
            <span>→</span>
            <div><small>RECOVERED</small><strong>{p.outgoing_kg != null ? `${p.outgoing_kg} kg` : "Pending"}</strong></div>
            <span>·</span>
            <div><small>LOSS</small><strong>{p.processing_loss_pct != null ? `${p.processing_loss_pct}%` : "—"}</strong></div>
          </div>
          <div className="passport-foot">
            <button className="button button-quiet button-small" onClick={() => onInspect(p.report_id)}>Report {p.report_id}</button>
            {p.status !== "received_verified" ? (
              <button className="button button-primary button-small" onClick={() => openReceive(p)}>Confirm facility receipt</button>
            ) : (
              <small className="verified-by"><CheckCircle2 size={13} /> {p.verified_by}</small>
            )}
          </div>
        </article>
      ))}</div>
      {receiving && (
        <div className="modal-backdrop" onClick={() => setReceiving(null)}>
          <div className="detail-modal panel" onClick={(e) => e.stopPropagation()}>
            <button className="modal-close" onClick={() => setReceiving(null)} aria-label="Close receipt modal"><X size={18} /></button>
            <div className="section-kicker">FACILITY ACKNOWLEDGMENT · {receiving.passport_id}</div>
            <h3>Confirm recovered weight at {receiving.facility_name}</h3>
            <form onSubmit={(e) => {
              e.preventDefault();
              onReceive(receiving.passport_id, { outgoing_kg: Number(outgoingKg), verifier, notes: "Weighed and logged at facility gate." }).then(() => setReceiving(null));
            }}>
              <div className="form-row" style={{ marginTop: "10px" }}>
                <label className="field-wrap"><span className="field-label">Incoming weight</span><input className="text-field" disabled value={`${receiving.incoming_kg} kg`} /></label>
                <label className="field-wrap"><span className="field-label">Outgoing recovered (kg)</span><input type="number" step="0.1" min="0" max={receiving.incoming_kg} className="text-field" value={outgoingKg} onChange={(e) => setOutgoingKg(e.target.value)} /></label>
              </div>
              <label className="field-wrap" style={{ display: "block", marginTop: "10px" }}><span className="field-label">Facility verifier</span><input className="text-field" value={verifier} onChange={(e) => setVerifier(e.target.value)} /></label>
              <div className="form-actions">
                <span><ShieldCheck size={15} /> Seals <strong>facility_confirmed</strong> block</span>
                <button className="button button-primary" disabled={busy === receiving.passport_id}>{busy === receiving.passport_id ? <LoaderCircle size={15} className="spin" /> : <Check size={15} />} Verify receipt</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

function ReportDetailModal({ detail, onConfirm, onDispute, busy, onClose }) {
  const { report, ledger_blocks: blocks = [], passport } = detail;
  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="detail-modal panel" onClick={(event) => event.stopPropagation()}>
        <button className="modal-close" onClick={onClose} aria-label="Close report details"><X size={18} /></button>
        <div className="section-kicker">SECURELOOP PROOF · {report.id}</div>
        <h3>{report.description || `${report.category} waste report`}</h3>
        <div className="detail-meta">
          <span className={`status-chip ${report.status}`}>{report.status}</span>
          <span>{report.category}</span>
          <span>{report.ward || "Ward G/North"}</span>
          {report.recovery_destination && <span className="dest-pill">{report.recovery_destination}</span>}
          {report.risk_score > 0 && <span className={`risk-badge ${report.risk_score >= 45 ? "risk-badge-critical" : "risk-badge-moderate"}`}>Risk {report.risk_score}/100</span>}
        </div>
        {(report.gps_distance_m != null || report.claimed_kg != null || passport) && (
          <div className="proof-strip">
            {report.gps_distance_m != null && <span>GPS Δ {report.gps_distance_m} m</span>}
            {report.claimed_kg != null && <span>Claimed {report.claimed_kg} kg</span>}
            {passport && <span>Passport {passport.passport_id} ({passport.status === "received_verified" ? `${passport.outgoing_kg} kg recovered` : "in transit"})</span>}
          </div>
        )}
        {(report.risk_flags || []).length > 0 && (
          <div className="flag-list" style={{ marginBottom: "10px" }}>
            {report.risk_flags.map((f, idx) => <div className="flag-item" key={idx}><strong>{f.signal.replaceAll("_", " ")}</strong><span>{f.detail}</span></div>)}
          </div>
        )}
        {(report.image_url || report.cleanup_image_url) && (
          <div className={`before-after ${report.image_url && report.cleanup_image_url ? "two-photos" : ""}`}>
            {report.image_url && <div><small>BEFORE (REPORTED)</small><img className="detail-photo" src={`${api.base}${report.image_url}`} alt={`${report.id} before`} /></div>}
            {report.cleanup_image_url && <div><small>AFTER (CLEANED)</small><img className="detail-photo" src={`${api.base}${report.cleanup_image_url}`} alt={`${report.id} after`} /></div>}
          </div>
        )}
        <div className="detail-chain">
          <div className="section-kicker">LEDGER TRAIL ({blocks.length} BLOCKS)</div>
          {blocks.map((block) => (
            <div className="detail-block" key={block.id}>
              <strong>{block.event_type.replaceAll("_", " ")}</strong>
              <code>{block.hash.slice(0, 14)}…{block.hash.slice(-6)}</code>
            </div>
          ))}
        </div>
        {report.status === "collected" && (
          <div className="confirm-bar" style={{ gap: "8px", flexWrap: "wrap" }}>
            {report.citizen_confirmed ? (
              <span className="confirmed-pill"><CheckCircle2 size={15} /> Citizen confirmed clean · Loop closed</span>
            ) : (
              <button className="button button-primary button-small" disabled={busy === report.id} onClick={() => onConfirm(report.id)}>
                {busy === report.id ? <LoaderCircle size={15} className="spin" /> : <CheckCircle2 size={15} />} Citizen confirm clean (+2)
              </button>
            )}
            <button className="button button-outline button-small" disabled={busy === report.id} onClick={() => onDispute(report.id, "Waste still present at location")}>
              <AlertTriangle size={14} /> Dispute claim ({report.dispute_count || 0})
            </button>
          </div>
        )}
        <div className="detail-actions">
          <img className="detail-qr" src={`${api.base}/api/reports/${report.id}/qr`} alt={`QR for ${report.id}`} />
          <a className="button button-outline" href={`${api.base}/api/reports/${report.id}/qr`} download={`${report.id}-qr.png`}><Download size={15} /> Download QR</a>
        </div>
      </div>
    </div>
  );
}

export default App;
