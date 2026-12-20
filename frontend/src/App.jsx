import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Activity, ArrowDownRight, ArrowRight, ArrowUpRight, BadgeCheck, Bell, Camera, Check,
  CheckCircle2, ChevronDown, CircleHelp, Clock3, Coins, Download, FileCheck2, FileImage,
  Filter, Fingerprint, Leaf, LoaderCircle, MapPin, Menu, Navigation, Plus, QrCode, RefreshCw,
  Route, ShieldCheck, Sparkles, Truck, Upload, X, Zap,
} from "lucide-react";
import { api } from "./api";
import MapView from "./MapView";

const NAV = [
  { id: "overview", label: "Command center", icon: Activity },
  { id: "report", label: "Report waste", icon: Camera },
  { id: "collector", label: "Collector desk", icon: Truck, badge: "3" },
  { id: "ledger", label: "Trust ledger", icon: Fingerprint },
];
const categoryTone = { Plastic: "coral", Wet: "green", Dry: "blue", "E-waste": "violet" };

function formatTime(value) {
  const date = new Date(value);
  const minutes = Math.max(0, Math.floor((Date.now() - date.getTime()) / 60000));
  return minutes < 60 ? `${minutes}m ago` : `${Math.floor(minutes / 60)}h ago`;
}

function App() {
  const [page, setPage] = useState("overview");
  const [reports, setReports] = useState([]);
  const [stats, setStats] = useState(null);
  const [ledger, setLedger] = useState(null);
  const [route, setRoute] = useState(null);
  const [role, setRole] = useState("Municipal");
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState(null);
  const [busy, setBusy] = useState("");
  const [tamper, setTamper] = useState(null);
  const [mobileMenu, setMobileMenu] = useState(false);
  const [focusedReport, setFocusedReport] = useState(null);

  const refresh = useCallback(async () => {
    try {
      const [allReports, dashboard, chain] = await Promise.all([api.reports(), api.dashboard(), api.ledger()]);
      setReports(allReports);
      setStats(dashboard);
      setLedger(chain);
    } catch (error) {
      setNotice({ kind: "error", text: `${error.message} Is the FastAPI server running on port 8000?` });
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { refresh(); }, [refresh]);
  useEffect(() => {
    const reportId = new URLSearchParams(window.location.search).get("report");
    if (reportId) { setFocusedReport(reportId); setPage("overview"); }
  }, []);
  useEffect(() => {
    if (!notice) return;
    const timer = window.setTimeout(() => setNotice(null), 5000);
    return () => window.clearTimeout(timer);
  }, [notice]);

  const openReports = useMemo(() => reports.filter((report) => report.status !== "collected"), [reports]);
  const updateStatus = async (report, status) => {
    setBusy(report.id);
    try {
      await api.setStatus(report.id, status);
      setNotice({ kind: "success", text: status === "verified" ? "Pickup verified and recorded in the trust ledger." : "Collection confirmed. A new audit block was added." });
      await refresh();
    } catch (error) { setNotice({ kind: "error", text: error.message }); }
    finally { setBusy(""); }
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
  return (
    <div className="app-shell">
      <aside className={`sidebar ${mobileMenu ? "sidebar-open" : ""}`}>
        <div className="brand-lockup">
          <div className="brand-mark"><Leaf size={20} strokeWidth={2.6} /></div>
          <div><div className="brand-name">swachh<span>chain</span></div><div className="brand-caption">CLEANER CITIES, TOGETHER</div></div>
          <button className="icon-button mobile-close" onClick={() => setMobileMenu(false)} aria-label="Close menu"><X size={18} /></button>
        </div>
        <div className="city-select"><div className="city-avatar">B</div><div className="city-copy"><span>ACTIVE CITY</span><strong>Bareilly, UP</strong></div><ChevronDown size={15} /></div>
        <div className="nav-caption">WORKSPACE</div>
        <nav className="side-nav">
          {NAV.map(({ id, label, icon: Icon, badge }) => (
            <button key={id} className={`nav-item ${page === id ? "active" : ""}`} onClick={() => { setPage(id); setMobileMenu(false); }}>
              <Icon size={18} strokeWidth={1.9} /><span>{label}</span>{badge && <span className="nav-badge">{openReports.length || badge}</span>}
            </button>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="sidebar-impact"><div className="impact-top"><div className="impact-icon"><Leaf size={16} /></div><span>WARD IMPACT</span><ArrowUpRight size={14} /></div><strong>2.4 <small>tonnes</small></strong><div className="impact-foot"><span className="impact-dot" /> 18% more diverted this week</div></div>
          <button className="help-link"><CircleHelp size={17} /> Help & support <ArrowRight size={14} /></button>
          <div className="profile-row"><div className="profile-avatar">MS</div><div className="profile-name"><strong>Meena Shah</strong><span>Ward coordinator</span></div><button className="icon-button" aria-label="Profile options"><ChevronDown size={15} /></button></div>
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <button className="icon-button menu-trigger" onClick={() => setMobileMenu(true)} aria-label="Open menu"><Menu size={20} /></button>
          <div className="breadcrumb"><span>Workspace</span><span className="crumb-slash">/</span><strong>{pageTitle}</strong></div>
          <div className="topbar-right">
            <div className="live-indicator"><i /> SYSTEM LIVE</div>
            <div className="role-select"><span>Viewing as</span><select value={role} onChange={(event) => { const nextRole = event.target.value; setRole(nextRole); setPage(nextRole === "Citizen" ? "report" : nextRole === "Collector" ? "collector" : "overview"); }} aria-label="Choose view"><option>Municipal</option><option>Collector</option><option>Citizen</option></select><ChevronDown size={14} /></div>
            <button className="notification-button" aria-label="Notifications"><Bell size={18} /><i /></button>
            <div className="top-avatar">MS</div>
          </div>
        </header>

        <div className="page-content">
          <div className="page-heading">
            <div><div className="eyebrow"><span className="eyebrow-line" /> SUNDAY, 20 DECEMBER 2026 <span className="weather">· &nbsp;☀ 28°C</span></div><h1>{page === "overview" ? "Good morning, Meena" : pageTitle}<span className="heading-sparkle">✳</span></h1><p>{page === "overview" ? "Here’s what’s happening across your city today." : page === "report" ? "Spot waste. Snap it. Help your neighbourhood stay clean." : page === "collector" ? "Verify pickups and keep every handover accountable." : "A transparent, tamper-evident history of every handover."}</p></div>
            <div className="heading-actions"><button className="button button-quiet" onClick={refresh}><RefreshCw size={15} className={loading ? "spin" : ""} /> Refresh</button>{page === "overview" && <button className="button button-primary" onClick={() => setPage("report")}><Plus size={17} /> New report</button>}</div>
          </div>

          {focusedReport && <div className="focus-banner"><QrCode size={18} /><span>QR verification opened for <strong>{focusedReport}</strong>. The report is highlighted below.</span><button onClick={() => { setFocusedReport(null); window.history.replaceState({}, "", window.location.pathname); }} aria-label="Dismiss"><X size={16} /></button></div>}

          {page === "overview" && <Overview reports={reports} stats={stats} route={route} openReports={openReports} onOptimize={optimize} busy={busy} onVerify={(report) => updateStatus(report, "verified")} onSelect={setFocusedReport} onNavigate={setPage} />}
          {page === "report" && <ReportForm onDone={async (result) => { const review = result.report.classification_source.startsWith("manual review"); setNotice({ kind: "success", text: `${result.report.id} submitted · ${review ? "needs collector review" : `${result.report.category} detected`} · +${result.credits_earned} green credits` }); await refresh(); setPage("overview"); }} onError={(text) => setNotice({ kind: "error", text })} />}
          {page === "collector" && <CollectorDesk reports={openReports} onUpdate={updateStatus} busy={busy} onOptimize={optimize} route={route} />}
          {page === "ledger" && <LedgerView ledger={ledger} tamper={tamper} onTamper={runTamperDemo} busy={busy} onQr={(report) => setFocusedReport(report.id)} />}
        </div>
        <footer className="footer"><span>© 2026 SwachhChain · Built for cleaner neighbourhoods</span><span><span className="footer-lock"><ShieldCheck size={13} /> SHA-256 secured</span><span className="footer-dot">·</span> OpenStreetMap</span></footer>
      </main>
      {notice && <div className={`toast toast-${notice.kind}`}><span className="toast-icon">{notice.kind === "success" ? <CheckCircle2 size={18} /> : <CircleHelp size={18} />}</span><span>{notice.text}</span><button onClick={() => setNotice(null)} aria-label="Dismiss notification"><X size={16} /></button></div>}
    </div>
  );
}

function Overview({ reports, stats, route, openReports, onOptimize, busy, onSelect, onNavigate }) {
  const totalReports = stats?.total_reports || 0;
  const categoryData = [
    { name: "Plastic", tone: "coral", color: "#e9805b", count: stats?.categories?.Plastic || 0 },
    { name: "Wet", tone: "green", color: "#8cb970", count: stats?.categories?.Wet || 0 },
    { name: "Dry", tone: "blue", color: "#779dc1", count: stats?.categories?.Dry || 0 },
    { name: "E-waste", tone: "violet", color: "#a092c6", count: stats?.categories?.["E-waste"] || 0 },
  ].map((item) => ({ ...item, percent: totalReports ? Math.round(item.count * 100 / totalReports) : 0 }));
  let stopAt = 0;
  const donutStops = categoryData.map((item) => {
    const start = stopAt;
    stopAt += item.percent;
    return `${item.color} ${start}% ${stopAt}%`;
  }).join(", ");
  const donutBackground = totalReports ? `conic-gradient(${donutStops})` : "#edf0eb";
  const statusData = [
    { label: "Awaiting pickup", key: "reported", tone: "progress-orange" },
    { label: "Verified by team", key: "verified", tone: "progress-yellow" },
    { label: "Collected", key: "collected", tone: "progress-green" },
  ];
  const statsCards = [
    { label: "Reports today", value: stats?.total_reports ?? "—", change: "+12.8%", icon: FileCheck2, tone: "lime", hint: "vs. last week" },
    { label: "Awaiting pickup", value: stats?.awaiting_pickup ?? "—", change: "Needs action", icon: Clock3, tone: "peach", hint: "across 4 wards" },
    { label: "Successfully diverted", value: `${stats?.diversion_rate ?? 0}%`, change: `${stats?.collected ?? 0} pickups`, icon: Leaf, tone: "mint", hint: "of all reports" },
    { label: "Green credits earned", value: stats?.citizen_credits ?? "—", change: "+10 today", icon: Coins, tone: "lavender", hint: "community total" },
  ];
  const displayReports = openReports.slice(0, 4);
  return <>
    <section className="stats-grid">{statsCards.map(({ label, value, change, icon: Icon, tone, hint }) => <article className="stat-card" key={label}><div className="stat-card-top"><span>{label}</span><div className={`stat-icon ${tone}`}><Icon size={17} /></div></div><div className="stat-value">{value}</div><div className="stat-bottom"><span className={tone === "peach" ? "text-orange" : "text-positive"}>{change}</span><span>{hint}</span></div></article>)}</section>
    <section className="overview-grid">
      <article className="panel map-panel"><div className="panel-head"><div><div className="section-kicker">CITY PULSE <span className="pulse-dot" /></div><h2>Waste hotspots</h2><p>Live citizen reports across Bareilly</p></div><button className="button button-small button-quiet" onClick={onOptimize} disabled={busy === "route"}>{busy === "route" ? <LoaderCircle size={15} className="spin" /> : <Route size={15} />} Optimize route</button></div>
        <div className="map-legend"><span><i className="legend-red" /> Needs pickup</span><span><i className="legend-amber" /> Verified</span><span><i className="legend-green" /> Collected</span><span className="map-control-label">HEATMAP <span className="toggle-on">ON</span></span></div>
        <MapView reports={reports} route={route} className="overview-map" />
        <div className="map-foot"><span><MapPin size={14} /> Showing {reports.length} reported locations</span><button onClick={onOptimize}>View optimized route <ArrowRight size={14} /></button></div>
      </article>
      <article className="panel activity-panel"><div className="panel-head activity-heading"><div><div className="section-kicker">NEEDS ATTENTION <span className="count-pill">{openReports.length}</span></div><h2>Pickup queue</h2><p>Reports waiting for your team</p></div><button className="more-button" aria-label="Filter reports"><Filter size={17} /></button></div>
        <div className="queue-list">{displayReports.map((report, index) => <div className={`queue-item ${report.status === "reported" ? "queue-priority" : ""}`} key={report.id} onClick={() => onSelect(report.id)}><div className={`queue-category ${categoryTone[report.category] || "green"}`}>{report.category === "Plastic" ? "PL" : report.category === "Wet" ? "WT" : report.category === "E-waste" ? "EW" : "DR"}</div><div className="queue-detail"><div className="queue-title-line"><strong>{report.description || `${report.category} waste pickup`}</strong><span className={`status-chip ${report.status}`}>{report.status === "reported" ? "New" : "Verified"}</span></div><div className="queue-meta"><span><MapPin size={12} /> {report.id}</span><i>·</i><span>{formatTime(report.created_at)}</span></div></div><button className="queue-arrow" onClick={(event) => { event.stopPropagation(); onSelect(report.id); }} aria-label={`Open ${report.id}`}><ArrowUpRight size={16} /></button></div>)}</div>
        <button className="panel-bottom-link" onClick={() => onNavigate("collector")}>Open collector desk <ArrowRight size={15} /></button>
      </article>
    </section>
    <section className="lower-grid">
      <article className="panel chart-panel"><div className="panel-head chart-head"><div><div className="section-kicker">LIVE OPERATIONS</div><h2>Collection progress</h2></div><span className="period-select">All reports</span></div><div className="chart-summary"><strong>{stats?.collected_volume_l ?? 0} <small>L est.</small></strong><span className="chart-growth"><CheckCircle2 size={12} /> {stats?.collected ?? 0} complete</span><span className="chart-sub">visual volume estimate</span></div><div className="progress-list">{statusData.map((item) => { const count = stats?.status_counts?.[item.key] || 0; const width = totalReports ? Math.round(count * 100 / totalReports) : 0; return <div className="progress-row" key={item.key}><span>{item.label}</span><div className="progress-track"><i className={item.tone} style={{ width: `${width}%` }} /></div><strong>{count}</strong></div>; })}</div></article>
      <article className="panel category-panel"><div className="panel-head"><div><div className="section-kicker">WASTE COMPOSITION</div><h2>Reported categories</h2></div><button className="more-button" aria-label="Category breakdown"><Download size={16} /></button></div><div className="category-donut-wrap"><div className="category-donut" style={{ background: donutBackground }}><div><strong>{totalReports}</strong><span>reports</span></div></div><div className="category-legend">{categoryData.map(({ name, tone, count, percent }) => <div key={name}><span><i className={`dot-${tone}`} />{name}</span><strong>{count}<small> · {percent}%</small></strong></div>)}</div></div></article>
    </section>
    {route && <div className="route-banner"><div className="route-banner-icon"><Navigation size={18} /></div><div><strong>Optimized pickup route ready</strong><span>{route.report_ids.length} stops · {route.distance_km} km estimated · {route.method}</span></div><span className="route-saving"><ArrowDownRight size={15} /> {route.savings_percent}%</span><button onClick={() => onNavigate("collector")}>Open route <ArrowRight size={15} /></button></div>}
    <div className="source-note"><Sparkles size={14} /><span>AI-assisted reports are reviewed by a human before collection. Route distance is an estimate.</span><button><CircleHelp size={14} /></button></div>
  </>;
}

function ReportForm({ onDone, onError }) {
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState("");
  const [location, setLocation] = useState({ lat: "28.3642", lng: "79.4301" });
  const [category, setCategory] = useState("");
  const [description, setDescription] = useState("");
  const [submitting, setSubmitting] = useState(false);
  useEffect(() => { return () => { if (preview) URL.revokeObjectURL(preview); }; }, [preview]);
  const chooseFile = (selected) => {
    if (!selected) return;
    if (!selected.type.startsWith("image/")) { onError("Choose a JPG, PNG or WEBP photo."); return; }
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
  const submit = async (event) => {
    event.preventDefault();
    if (!file) { onError("Add a photo before submitting your report."); return; }
    setSubmitting(true);
    const form = new FormData();
    form.append("image", file);
    form.append("lat", location.lat);
    form.append("lng", location.lng);
    form.append("description", description);
    form.append("selected_category", category);
    form.append("citizen", "Meena Shah");
    try { await onDone(await api.submit(form)); }
    catch (error) { onError(error.message); }
    finally { setSubmitting(false); }
  };
  return <section className="report-layout"><div className="panel report-panel"><div className="form-title"><div className="section-kicker">CITIZEN REPORT <span className="step-label">01 / 02</span></div><h2>Make your street part of the solution.</h2><p>Your report helps collection teams act faster. Add a clear photo and pin the location.</p></div>
    <form onSubmit={submit}><label className="field-label">Waste photo <span>Required</span></label><label className={`upload-zone ${preview ? "has-preview" : ""}`}>{preview ? <><img src={preview} alt="Selected waste report" /><div className="preview-overlay"><span><CheckCircle2 size={16} /> Photo ready</span><span>Change photo</span></div></> : <><div className="upload-icon"><Upload size={21} /></div><strong>Drop your photo here, or <em>browse</em></strong><span>JPG, PNG or WEBP · Max 8 MB</span></>}<input type="file" accept="image/jpeg,image/png,image/webp" capture="environment" onChange={(event) => chooseFile(event.target.files?.[0])} /></label>
      <div className="form-row"><label className="field-wrap"><span className="field-label">Waste type <small>Optional</small></span><select className="text-field" value={category} onChange={(event) => setCategory(event.target.value)}><option value="">Let AI suggest / review manually</option><option>Wet</option><option>Dry</option><option>Plastic</option><option>E-waste</option></select></label><label className="field-wrap"><span className="field-label">Description <small>Optional</small></span><input className="text-field" value={description} maxLength={500} onChange={(event) => setDescription(event.target.value)} placeholder="What did you spot?" /></label></div>
      <div className="field-label location-label">Pin the location <span>Required</span></div><div className="location-box"><div className="location-icon"><MapPin size={18} /></div><div className="coordinates"><strong>{Number(location.lat).toFixed(5)}° N <span>·</span> {Number(location.lng).toFixed(5)}° E</strong><small>Bareilly, Uttar Pradesh</small></div><button type="button" className="button button-outline location-button" onClick={useLocation}><Navigation size={15} /> Use my location</button></div>
      <div className="review-note"><ShieldCheck size={17} /><span><strong>Human-verified, always.</strong> If AI is unavailable, your report is flagged for a collector to review.</span></div>
      <div className="form-actions"><span><Coins size={16} /> Earn <strong>+10 green credits</strong></span><button className="button button-primary submit-button" disabled={submitting}>{submitting ? <LoaderCircle className="spin" size={17} /> : <><FileCheck2 size={17} /> Submit report</>} {!submitting && <ArrowRight size={16} />}</button></div>
    </form></div><aside className="report-aside"><div className="aside-illustration"><div className="illustration-orbit orbit-one" /><div className="illustration-orbit orbit-two" /><div className="illustration-leaf"><Leaf size={48} /></div><span className="float-chip chip-one"><Check size={13} /> Verified pickup</span><span className="float-chip chip-two">+10 <Coins size={13} /></span></div><div className="aside-copy"><div className="section-kicker">SMALL ACTION. BIG CHANGE.</div><h3>A cleaner city starts with <em>one good report.</em></h3><p>Every verified pickup earns credits and gives your neighbourhood a cleaner tomorrow.</p></div><div className="aside-stat"><div><strong>1,240+</strong><span>citizens taking action</span></div><div><strong>86%</strong><span>reports cleared this week</span></div></div><div className="privacy-copy"><ShieldCheck size={15} /> Your location is used only to coordinate cleanup.</div></aside></section>;
}

function CollectorDesk({ reports, onUpdate, busy, onOptimize, route }) {
  const [filter, setFilter] = useState("all");
  const visible = reports.filter((report) => filter === "all" || report.status === filter);
  return <div className="collector-layout"><section className="collector-main"><div className="collector-toolbar"><div className="filter-tabs">{[["all", "All open"], ["reported", "Needs pickup"], ["verified", "Verified"]].map(([id, label]) => <button key={id} className={filter === id ? "selected" : ""} onClick={() => setFilter(id)}>{label}<span>{id === "all" ? reports.length : reports.filter((item) => item.status === id).length}</span></button>)}</div><button className="button button-primary" onClick={onOptimize} disabled={busy === "route"}>{busy === "route" ? <LoaderCircle size={15} className="spin" /> : <Route size={15} />} Plan pickup route</button></div>
    {route && <div className="route-mini"><Navigation size={17} /><div><strong>{route.report_ids.length} stops · {route.distance_km} km</strong><span>{route.method}</span></div><span className="route-saving">{route.savings_percent}% saved</span></div>}
    <div className="collector-list">{visible.map((report) => <article className="panel collector-card" key={report.id}><div className="collector-card-top"><div className={`queue-category ${categoryTone[report.category] || "green"}`}>{report.category.slice(0, 2).toUpperCase()}</div><div className="collector-copy"><div className="collector-title"><strong>{report.description || `${report.category} waste reported`}</strong><span className={`status-chip ${report.status}`}>{report.status === "reported" ? "Needs pickup" : "Verified"}</span></div><div className="queue-meta"><span>{report.id}</span><i>·</i><span>{formatTime(report.created_at)}</span><i>·</i><span>{report.citizen}</span></div><div className="collector-location"><MapPin size={13} /> {Number(report.lat).toFixed(4)}, {Number(report.lng).toFixed(4)} <span>·</span> ~{Math.max(3, Math.round(report.volume_l || 12))} L estimate</div></div><button className="icon-button" aria-label="Open report"><ArrowUpRight size={17} /></button></div>{report.image_url && <img className="collector-photo" src={`${api.base}${report.image_url}`} alt="Reported waste" loading="lazy" />}<div className="collector-card-bottom"><span><Fingerprint size={14} /> Ledger linked · {report.id}</span><div>{report.status === "reported" ? <button className="button button-outline" disabled={busy === report.id} onClick={() => onUpdate(report, "verified")}>{busy === report.id ? <LoaderCircle size={15} className="spin" /> : <BadgeCheck size={15} />} Verify pickup</button> : <button className="button button-primary" disabled={busy === report.id} onClick={() => onUpdate(report, "collected")}>{busy === report.id ? <LoaderCircle size={15} className="spin" /> : <Check size={15} />} Mark collected</button>}</div></div></article>)}</div>
    {!visible.length && <div className="empty-state panel"><CheckCircle2 size={28} /><strong>All caught up</strong><span>No reports in this queue right now.</span></div>}</section><aside className="collector-map panel"><div className="panel-head"><div><div className="section-kicker">YOUR ZONE</div><h2>Ward 12 route</h2></div><button className="more-button"><Filter size={16} /></button></div><MapView reports={reports} route={route} className="collector-map-canvas" /><div className="collector-map-foot"><span><span className="pulse-dot" /> {reports.length} active stops</span><span>Bareilly, UP</span></div></aside></div>;
}

function LedgerView({ ledger, tamper, onTamper, busy, onQr }) {
  const blocks = ledger?.blocks || [];
  const [qrReport, setQrReport] = useState("");
  const latestReports = useMemo(() => [], []);
  void latestReports;
  return <div className="ledger-layout"><section className="ledger-main panel"><div className="ledger-summary"><div className="ledger-status-icon"><ShieldCheck size={23} /></div><div><div className="section-kicker">CHAIN INTEGRITY</div><h2>{ledger?.valid ? "All records are verified" : "Integrity check failed"}</h2><p>Each handover links to the previous record using SHA-256.</p></div><div className={`integrity-pill ${ledger?.valid ? "" : "integrity-error"}`}><i /> {ledger?.valid ? "CHAIN INTACT" : "CHECK REQUIRED"}</div></div><div className="ledger-actions"><div><strong>{ledger?.total_blocks ?? "—"} <small>audit blocks</small></strong><span>Append-only · Locally verifiable</span></div><button className="button button-outline" onClick={onTamper} disabled={busy === "tamper"}>{busy === "tamper" ? <LoaderCircle size={15} className="spin" /> : <Zap size={15} />} Run tamper test</button></div>
    {tamper && <div className={`tamper-result ${tamper.tampering_detected ? "" : "tamper-fail"}`}><ShieldCheck size={18} /><div><strong>{tamper.tampering_detected ? "Tampering successfully detected" : "Tamper detection failed"}</strong><span>The modified copy failed verification. The real chain was not changed.</span></div><span className="tamper-label">DEMO CHECK</span></div>}
    <div className="section-kicker block-heading">RECENT HANDOVERS</div><div className="block-list">{[...blocks].reverse().slice(0, 12).map((block, index) => { let payload = {}; try { payload = JSON.parse(block.payload); } catch { /* malformed block remains visible */ } return <article className="block-row" key={`${block.id}-${index}`}><div className={`block-event-icon ${block.event_type === "report_submitted" ? "event-report" : block.event_type === "report_verified" ? "event-verify" : "event-collected"}`}>{block.event_type === "report_submitted" ? <FileImage size={16} /> : block.event_type === "report_verified" ? <BadgeCheck size={16} /> : <Truck size={16} />}</div><div className="block-main"><div><strong>{block.event_type.replaceAll("_", " ")}</strong><span className="block-id">{block.report_id}</span></div><small>{block.timestamp ? formatTime(block.timestamp) : "Demo record"} {payload.category ? `· ${payload.category} waste` : payload.collector ? `· ${payload.collector}` : ""}</small><div className="hash-preview"><span>HASH</span><code>{block.hash?.slice(0, 19)}…{block.hash?.slice(-7)}</code><span className="link-icon">↳ linked to prev</span></div></div><div className="block-proof"><CheckCircle2 size={15} /><span>Verified</span><button className="qr-mini" title="Show QR for this report" onClick={() => setQrReport(block.report_id)}><QrCode size={15} /></button></div></article>; })}</div></section><aside className="ledger-aside"><div className="panel trust-panel"><div className="trust-graphic"><div className="trust-ring ring-a" /><div className="trust-ring ring-b" /><div className="trust-core"><Fingerprint size={31} /></div><span className="trust-pip pip-a" /><span className="trust-pip pip-b" /><span className="trust-pip pip-c" /></div><div className="section-kicker">TRANSPARENCY BY DESIGN</div><h3>Trust you can <em>verify.</em></h3><p>Every report and pickup is sealed into a SHA-256 chain. Edit a record and the fingerprint breaks.</p><div className="trust-checks"><span><CheckCircle2 size={15} /> No blockchain fees</span><span><CheckCircle2 size={15} /> Every handover recorded</span><span><CheckCircle2 size={15} /> Tamper test built in</span></div></div><div className="panel qr-panel"><div className="qr-panel-icon"><QrCode size={20} /></div><div><strong>Scan to verify a report</strong><span>Generate a QR for any report above.</span></div><button onClick={() => { const first = blocks[0]?.report_id; if (first) setQrReport(first); }}><ArrowRight size={16} /></button></div></aside>
    {qrReport && <div className="modal-backdrop" onClick={() => setQrReport("")}><div className="qr-modal panel" onClick={(event) => event.stopPropagation()}><button className="modal-close" onClick={() => setQrReport("")}><X size={18} /></button><div className="section-kicker">REPORT PROOF</div><h3>{qrReport}</h3><p>Scan to open this report on a phone.</p><img src={`${api.base}/api/reports/${qrReport}/qr`} alt={`QR code for ${qrReport}`} /><a className="button button-outline" href={`${api.base}/api/reports/${qrReport}/qr`} download={`${qrReport}-qr.png`}><Download size={15} /> Download QR</a></div></div>}
  </div>;
}

export default App;
