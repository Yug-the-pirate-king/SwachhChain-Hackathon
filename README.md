# SwachhChain 2.0 — Mumbai Proof-of-Outcome Civic Waste Platform

**Bridging Trust, Efficiency & Sustainability for India's Growth.**  
SwachhChain 2.0 (built for the **SecureLoop Hackathon**) is a full-stack civic waste-intelligence platform for Mumbai that connects citizen waste reporting, offline AI classification, collector route optimization, multi-signal fraud detection, cradle-to-grave Waste Passports, monsoon drain-overflow forecasting, and a tamper-evident SHA-256 audit ledger.

This README is structured as a **complete study guide** so anyone can understand how the system works end-to-end, explore the codebase, run it locally, and propose targeted improvements.

---

## Table of Contents

1. [System Architecture](#system-architecture)
2. [End-to-End "SecureLoop" Workflow](#end-to-end-secureloop-workflow)
3. [Project Structure](#project-structure)
4. [Core Modules & How They Work](#core-modules--how-they-work)
5. [UI Tabs & Navigation](#ui-tabs--navigation)
6. [Database Schema & Seeding](#database-schema--seeding)
7. [API Reference](#api-reference)
8. [Quick Start & Local Setup](#quick-start--local-setup)
9. [Verification & Testing](#verification--testing)
10. [Optional Cloud Deployment](#optional-cloud-deployment)
11. [Known Limitations & Suggested Improvements](#known-limitations--suggested-improvements)

---

## System Architecture

SwachhChain intentionally consolidates everything into **one FastAPI backend + one SQLite database + one React/Vite frontend** with **zero external AI API keys** required.

```text
┌────────────────────────────────────────────────────────────────────┐
│  React 18 + Vite + Tailwind CSS + Leaflet / leaflet.heat           │
│  (frontend/src/App.jsx, MapView.jsx, api.js)                       │
└───────────────────────────────┬────────────────────────────────────┘
                                │ JSON / Multipart HTTP (/api, /uploads)
┌───────────────────────────────▼────────────────────────────────────┐
│  FastAPI Backend (backend/main.py)                                 │
│  ├── SQLite (WAL mode) ── reports, waste_passports, ledger, credits│
│  ├── Local AI (CPU)    ── MobileNetV2 classifier + YOLO-seg (TACO) │
│  ├── Fraud Engine      ── dHash, Haversine GPS, weight & timing    │
│  ├── Intelligence      ── Mumbai monsoon risk & segregation scores │
│  ├── Route Planner     ── OR-Tools TSP / 2-opt fallback + OSRM     │
│  ├── Trust Ledger      ── Append-only SHA-256 hash chain           │
│  └── QR Generator      ── Local PNG QR codes for bins & reports    │
└────────────────────────────────────────────────────────────────────┘
```

---

## End-to-End "SecureLoop" Workflow

Every waste incident follows a 4-stage closed loop backed by cryptographic audit blocks:

1. **Report (`CHAI`)** — A citizen uploads a waste photo (JPG/PNG/WEBP, max 8 MB) and pins Mumbai coordinates.
   - Exact SHA-256 image duplicates are blocked (`HTTP 409`); near-duplicates (64-bit perceptual `dHash`) are placed on `audit_hold`.
   - Local MobileNetV2 classifies the image offline (`Dry`, `E-waste`, `Plastic`, `Wet`), with a `< 0.60` confidence gate flagging human review.
   - Citizen earns `+2` credits immediately (`+8` pending until verified collection).
2. **Collect & Prove (`DOSA`)** — A collector verifies the report (`reported → verified`), runs route optimization (combining open reports + simulated IoT bins `>= 75%` fill), and submits **Multi-Layer Proof of Pickup** (`verified → collected`):
   - Collector name, claimed weight (`kg`), collector GPS coordinates, circular recovery destination, and optional after-cleanup photo.
3. **Audit Claims (`SAMOSA`)** — The fraud engine scores the collection claim (`0–100`).
   - Low-risk claims clear automatically, release `+8` citizen credits, and mint a **Waste Passport**.
   - High-risk claims (`score >= 45` or `>= 2` high-severity flags) are placed on `audit_hold` for human municipal review (`approve` or `reject`, which reopens the spot).
   - Citizens can also confirm cleanups (`+2` bonus credits) or file a **Community Dispute**, which escalates the claim back to `audit_hold`.
4. **Recover & Verify (`PANEER` & `IDLI`)** — Receiving facilities (Compost Plant, MRF, Hazmat/E-waste) log outgoing recovered weight (`kg`) and processing loss (`%`) on the Waste Passport. Every state transition is sealed into the SHA-256 hash-chained `ledger` table and verifiable via QR code.

---

## Project Structure

```text
SwachhChain-Hackathon/
├── run_all.bat                        # Windows one-click setup & dual-server launcher
├── render.yaml                        # Render deployment blueprint for FastAPI
├── PLAN.md                            # Original 1-day hackathon integration plan
├── MODEL_CARD.md                      # MobileNetV2 classifier assumptions & boundaries
├── backend/
│   ├── main.py                        # FastAPI app, SQLite schema/seed, routes, endpoints
│   ├── classifier.py                  # Offline MobileNetV2 inference & manifest loader
│   ├── fraud_engine.py                # dHash, GPS geofence, weight/timing risk scoring
│   ├── intelligence.py                # Mumbai monsoon drain risk & segregation scoring
│   ├── ledger.py                      # Canonical JSON SHA-256 hash chain & verification
│   ├── taco_data.py                   # TACO COCO annotation loader & sample selector
│   ├── taco_detector.py               # Optional local Ultralytics YOLO-seg inference
│   ├── requirements.txt               # Core backend + CPU PyTorch/TorchVision deps
│   ├── requirements-taco.txt          # Optional Ultralytics runtime for TACO YOLO-seg
│   ├── requirements-routing.txt       # Optional Google OR-Tools TSP solver
│   ├── .env.example                   # Environment template (PUBLIC_APP_URL, CORS, DB)
│   ├── data/taco/                     # Bundled TACO annotations.json, map_10.csv, license
│   ├── models/
│   │   ├── waste_classifier/          # best_model.pth (~9 MB) & model_manifest.json
│   │   ├── taco_litter_seg.pt         # Local YOLO-seg weights for 10 TACO classes
│   │   └── taco_litter_manifest.json  # TACO YOLO-seg classes & saved test metrics
│   └── tests/test_api.py              # End-to-end FastAPI TestClient unit tests
├── frontend/
│   ├── src/
│   │   ├── App.jsx                    # Main SPA, navigation, all 8 views & modals
│   │   ├── MapView.jsx                # Leaflet + leaflet.heat + OSM map component
│   │   ├── api.js                     # Typed fetch wrapper for backend endpoints
│   │   ├── main.jsx                   # React entrypoint
│   │   └── *.css                      # Styling (style.css, secureloop.css, taco.css)
│   ├── package.json                   # React 18, Vite 6, Tailwind, Leaflet, Lucide
│   ├── vite.config.js                 # Dev server & /api + /uploads proxy to :8000
│   └── vercel.json                    # SPA rewrite rules for Vercel
└── docs/
    ├── screenshots/                   # 14 UI screenshots across all views
    ├── generate_project_report.py     # PDF report generator script
    └── SECURELOOP_SWACHHCHAIN_PROJECT_REPORT.pdf
```

---

## Core Modules & How They Work

### 1. Offline Waste Classifier ([`backend/classifier.py`](backend/classifier.py))
- **Model:** MobileNetV2 (`best_model.pth`) running on CPU PyTorch (CUDA if available).
- **Classes (`model_manifest.json`):** `dry`, `ewaste`, `plastic`, `wet` (saved manifest metrics: `98.0%` validation accuracy, `96.83%` test accuracy).
- **Confidence Gate:** Predictions below `0.60` set `review_required: true` for human verification.
- **Safety Note:** There is no `non-waste` rejection class; citizens can override the predicted label during submission.

### 2. TACO Litter Lab ([`backend/taco_data.py`](backend/taco_data.py), [`backend/taco_detector.py`](backend/taco_detector.py))
- **Dataset Explorer:** Parses bundled TACO COCO annotations (`1,500` images, `4,784` instances, `60` source categories mapped to `10` recovery groups). Preview thumbnails load directly from `img.tacodataset.org`.
- **Instance Segmentation:** Runs `taco_litter_seg.pt` locally via Ultralytics YOLO-seg on CPU (`640px`, `conf=0.25`) across 10 classes (`Bottle`, `Bottle cap`, `Can`, `Cigarette`, `Cup`, `Lid`, `Other`, `Plastic bag + wrapper`, `Pop tab`, `Straw`), returning bounding boxes and polygon masks.

### 3. Multi-Signal Fraud Engine ([`backend/fraud_engine.py`](backend/fraud_engine.py))
Evaluates collection claims on a `0–100` risk scale using 5 explainable signals:
- **GPS Geofence:** Haversine distance between reported pin and collector GPS (`> 250 m` = `+20`, `> 750 m` = `+38`).
- **Perceptual Photo Deduplication:** 64-bit difference hash (`dHash`) compared against all prior `image_dhash` and `cleanup_image_dhash` values (Hamming distance `<= 8` flags near-duplicate; `<= 3` adds `+35`, otherwise `+25`).
- **Weight Anomaly:** Compares `claimed_kg` against category-density norms (`volume_l * density`, e.g., `Plastic: 0.18 kg/L`, `Wet: 0.48 kg/L`, `E-waste: 0.55 kg/L`). Extreme outliers (`> 2.5x max` or `> 150 kg`) add `+34`.
- **Timing Anomaly:** Closing a pickup in `< 20s` after report creation adds `+18`.
- **Contractor History:** `>= 2` prior community disputes adds `+15`.
- **Triage Rule:** `risk_score >= 45` or `>= 2` high-severity flags triggers `audit_hold`. Also computes contractor reliability scores (`Trusted`, `Watchlist`, `Audit Priority`).

### 4. Mumbai Monsoon Risk & Segregation Intelligence ([`backend/intelligence.py`](backend/intelligence.py))
- **Monsoon Drain-Overflow Predictor:** Scores 4 Mumbai wards (`Dadar`, `Bandra`, `Matunga`, `Worli`) by combining open `Plastic`/`Wet` backlog weight, ward drain sensitivity (`0.80–0.92`), footfall proxy, and a live rainfall slider (`0–150 mm`).
- **Segregation Consistency Score:** Ranks citizens (`0–100`) using high-confidence submission ratio (`50%`), clean audit ratio (`35%`), and citizen-confirmed cleanups (`15%`).

### 5. Route Optimization & Spatial Clustering ([`backend/main.py`](backend/main.py))
- **Hotspot Clustering:** BFS over Haversine distance (`radius <= 650 m`, `min_points = 2`) groups nearby reports into `HZ-*` zones.
- **TSP Route Planner:** Combines uncollected reports with simulated IoT bins (`fill_pct >= 75%`) from `G/North Ward Depot · Dadar`. Uses **Google OR-Tools** if installed (`requirements-routing.txt`), otherwise falls back to **Nearest-Neighbour + 2-opt**, then queries **OSRM** (`router.project-osrm.org`) for driving geometry with straight-line fallback.

### 6. Tamper-Evident Trust Ledger ([`backend/ledger.py`](backend/ledger.py))
- Computes canonical JSON (`sort_keys=True`, compact separators) SHA-256 digests chaining each block to `previous_hash` starting from `0 * 64`.
- Includes a non-destructive **Tamper Demo** (`POST /api/ledger/tamper-demo`) that mutates an in-memory copy of the last block to prove verification catches tampering without altering the real database.

---

## UI Tabs & Navigation

| Tab | Role | Full Form |
| :--- | :--- | :--- |
| **THALI** | Dashboard | **T**racking, **H**otspots, **A**nalytics & **L**ive **I**mpact |
| **CHAI** | 1. Report waste | **C**itizen **H**azard & **A**I **I**ntake (English + Hindi toggle) |
| **DOSA** | 2. Collect & prove | **D**ispatch, **O**ptimization & **S**ite **A**cknowledgement |
| **SAMOSA** | 3. Audit claims | **S**uspicious **A**ctivity, **M**onitoring & **O**utcome **S**afety **A**udit |
| **PANEER** | 4. Waste passports | **P**assport **A**ccounting, **N**et **E**nvironmental **E**xchange & **R**ecovery |
| **MOMOS** | AI classifier | **M**obileNetV2 **O**ffline **M**odel **O**utput **S**canner |
| **TACO** | Litter detector | **T**rash **A**nnotations in **Co**ntext |
| **IDLI** | Trust ledger | **I**mmutable **D**ata **L**edger & **I**ntegrity |

---

## Database Schema & Seeding

SQLite (`backend/data/swachhchain.db`, WAL mode) auto-initializes on startup with 4 tables:
- `reports` — Citizen reports, AI predictions, image SHA-256 & perceptual dHash, GPS distances, fraud risk scores/flags, audit status, ward, priority.
- `waste_passports` — Cradle-to-grave custody records (`in_transit` → `received_verified`), incoming/outgoing kg, and processing loss %.
- `ledger` — Append-only SHA-256 hash-chained audit events (`report_submitted`, `report_verified`, `waste_collected`, `claim_flagged_for_audit`, `audit_approved`, `audit_rejected`, `cleanup_disputed`, `citizen_confirmed`, `passport_issued`, `facility_confirmed`).
- `credits` — Citizen green credit balances.

If `reports` is empty on startup, `init_db()` deterministically seeds 8 Mumbai reports (`SC-1001`–`SC-1008`), initial Waste Passports, ledger blocks, and citizen credits.

---

## API Reference

Interactive Swagger docs are available at `http://localhost:8000/docs` when running locally.

| Group | Method & Path | Purpose |
| :--- | :--- | :--- |
| **Health & Telemetry** | `GET /api/health` | API, SQLite, and local checkpoint readiness |
| | `GET /api/dashboard` | KPIs, ward scores, clusters, monsoon risk, segregation leaderboard |
| | `GET /api/sensors` | Simulated 6-bin Mumbai IoT fill-level feed |
| **Reports & Collection** | `GET /api/reports` | List reports (optional `?status=reported\|verified\|collected`) |
| | `GET /api/reports/{id}` | Report detail + ledger trail + Waste Passport |
| | `POST /api/reports` | Submit photo + GPS; runs local AI, SHA-256/dHash checks, credits |
| | `PATCH /api/reports/{id}/status` | Transition `reported → verified` (or `collected`) |
| | `POST /api/reports/{id}/collect` | Log cleanup photo, weight, GPS, facility & run fraud scoring |
| | `POST /api/reports/{id}/confirm` | Citizen confirms cleanup (`+2` credits) |
| **Fraud & Passports** | `GET /api/fraud/overview` | Audit queue & contractor reliability profiles |
| | `POST /api/reports/{id}/audit` | Municipal auditor `approve` or `reject` decision |
| | `POST /api/reports/{id}/dispute` | Community dispute escalation to `audit_hold` |
| | `GET /api/passports` | List all Waste Passports & recovery summary |
| | `POST /api/passports/{id}/receive` | Facility confirms outgoing recovered kg & loss % |
| **AI & TACO** | `GET /api/model/info` / `POST /api/model/predict` | MobileNetV2 metadata & standalone inference |
| | `GET /api/taco/summary` / `GET /api/taco/samples` | TACO dataset stats & ground-truth mask samples |
| | `GET /api/taco/model-info` / `POST /api/taco/predict` | Local YOLO-seg info & litter segmentation |
| **Routing, Risk & Ledger** | `POST /api/routes/optimize` | OR-Tools / 2-opt TSP + OSRM road route |
| | `GET /api/risk/monsoon?rainfall_mm=45` | Ward-level monsoon drain-overflow risk |
| | `GET /api/ledger` / `POST /api/ledger/tamper-demo` | Verify SHA-256 chain & run tamper simulation |
| | `GET /api/reports/{id}/qr` / `GET /api/bins/{id}/qr` | Generate scannable PNG QR codes |
| **Judge Demos** | `POST /api/demo/ghost-pickup` | Simulate high-risk ghost pickup (`audit_hold`) |
| | `POST /api/demo/legitimate-pickup` | Simulate clean pickup → Waste Passport → MRF receipt |

---

## Quick Start & Local Setup

### Windows One-Click Launcher
Double-click [`run_all.bat`](run_all.bat) from the repository root. It creates `backend/.env`, sets up `backend/.venv`, installs backend + TACO + frontend dependencies, detects your Wi-Fi LAN IPv4 address for phone QR scanning (`PUBLIC_APP_URL`), and starts FastAPI (`:8000`) and Vite (`:5173`).

### Manual Setup (Prerequisites: Python 3.10+, Node.js 18+)

**Backend:**
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install -r requirements-taco.txt      # Optional: TACO YOLO-seg inference
pip install -r requirements-routing.txt   # Optional: OR-Tools TSP solver
Copy-Item .env.example .env
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

**Frontend:**
```powershell
cd frontend
npm install
npm run dev -- --host 0.0.0.0
```

- **App:** `http://localhost:5173`
- **API Docs:** `http://localhost:8000/docs`
- **Mobile note:** Browsers block `navigator.geolocation` on plain HTTP LAN URLs; use editable coordinates or photo upload when testing on a phone over Wi-Fi.

---

## Verification & Testing

Run the backend unit/integration test suite and frontend production build:

```powershell
cd backend
.\.venv\Scripts\python.exe -m unittest discover -s tests -v

cd ..\frontend
npm run build
```

---

## Optional Cloud Deployment

- **Frontend (Vercel):** Import `frontend/` (uses [`frontend/vercel.json`](frontend/vercel.json) for SPA rewrites) and set `VITE_API_URL` to your backend URL.
- **Backend (Render):** Use [`render.yaml`](render.yaml) and set `ALLOWED_ORIGINS` and `PUBLIC_APP_URL` to your deployed frontend URL (without a trailing slash).
- **Caveat:** Free-tier hosts sleep and use ephemeral filesystems (SQLite + `backend/uploads/` reset on redeploy), and PyTorch + YOLO weights can exceed free-tier RAM limits. Local execution is recommended for demos.

---

## Known Limitations & Suggested Improvements

If you are studying this project to contribute or propose next-phase improvements, here are the highest-impact areas identified directly from the codebase:

### 1. Security, Authentication & RBAC
- **Current state:** The top-bar Role switcher (`Coordinator`, `Citizen`, `Collector`, `Auditor`, `Facility`) only switches frontend tabs; backend endpoints (`/audit`, `/collect`, `/receive`, `/status`) have no authentication or role checks.
- **Improvement:** Add JWT/session authentication (or OTP/OAuth) with server-side RBAC so only authorized collectors can submit pickups, only municipal auditors can resolve `audit_hold`, and only verified MRFs can sign off Waste Passports.

### 2. Persistent Storage & Production Database
- **Current state:** Uses local SQLite (`swachhchain.db`) and local disk (`backend/uploads/`).
- **Improvement:** Migrate persistence to PostgreSQL (with PostGIS for real ward polygon containment) and store uploaded before/after photos in S3/R2/Vercel Blob.

### 3. AI & Computer Vision Upgrades
- **Non-waste rejection:** MobileNetV2 (`classifier.py`) always outputs one of 4 classes (`dry`, `ewaste`, `plastic`, `wet`) and cannot reject unrelated photos (e.g., selfies or blank walls). Adding an explicit `non_waste` / OOD detector or entropy threshold would reduce spam.
- **Model card sync:** [`MODEL_CARD.md`](MODEL_CARD.md) still documents the legacy `hazardous` label, whereas [`backend/models/waste_classifier/model_manifest.json`](backend/models/waste_classifier/model_manifest.json) uses `ewaste`. Updating `MODEL_CARD.md` will keep documentation consistent.
- **TACO integration:** `taco_litter_seg.pt` currently has modest test metrics (`mAP50(B) ~ 19.2%`, `mAP50(M) ~ 18.7%`) and only runs in the `TACO` lab tab. Fine-tuning on Indian street-litter imagery and wiring object counts into volume estimation (`volume_l`) would make citizen reporting much smarter.

### 4. Real-Time IoT, Weather & Routing
- **IoT bins:** `DEMO_BIN_SPECS` in `main.py` is an in-memory fill-rate simulator that resets on server restart. Connecting an MQTT broker / webhook ingestion endpoint would support real ultrasonic bin sensors.
- **Monsoon data:** `MUMBAI_WARDS_META` (`intelligence.py`) covers 4 hardcoded wards with static drain sensitivity. Integrating live rainfall APIs (IMD / OpenWeather) and full BMC ward GeoJSON boundaries would replace static approximations.
- **Multi-vehicle VRP:** `ortools_tour` / `two_opt_tour` solves a single-truck TSP from one Dadar depot without truck capacity (`kg`/`L`) or time-window constraints. Extending to multi-vehicle CVRP would match municipal fleet operations.

### 5. Fraud Engine Hardening & UX
- **Collector GPS enforcement:** `CollectProofModal` pre-fills `collector_lat`/`collector_lng` with the report's coordinates, making geofence spoofing trivial in manual form mode. Capturing signed device geolocation or EXIF GPS (with fallback) would strengthen proof.
- **Code modularization:** `backend/main.py` (`~1,467` lines) and `frontend/src/App.jsx` (`~1,167` lines) can be split into FastAPI `APIRouter` modules and separate React feature components, and the duplicate `haversine_m` function in `main.py` can be imported from `fraud_engine.py`.
- **Localization:** Adding Marathi (`mr`) alongside English and Hindi—and translating all tabs beyond `ReportForm`—would improve adoption across Mumbai.
