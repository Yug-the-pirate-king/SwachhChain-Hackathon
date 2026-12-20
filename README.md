# SwachhChain 2.0 (Mumbai — SecureLoop Hackathon)

**Bridging Trust, Efficiency & Sustainability for India's Growth.**  
SwachhChain 2.0 is a full-stack civic waste-intelligence platform built for Mumbai that connects citizen waste reporting, collector verification, fraud detection, cradle-to-grave waste passports, monsoon drainage risk forecasting, and a tamper-evident SHA-256 audit ledger.

## Quick start (Windows one-click)

Double-click [`run_all.bat`](run_all.bat) from the repo root. It automatically:

1. Creates `backend/.env` from `.env.example` if missing.
2. Sets up `backend/.venv` (Python 3.10+) and installs `backend/requirements.txt` + `backend/requirements-taco.txt` if needed.
3. Installs `frontend/node_modules` if needed.
4. Detects your laptop's Wi-Fi IPv4 address, sets `PUBLIC_APP_URL` so QR codes work on your phone, and starts both servers (`0.0.0.0:8000` FastAPI and `0.0.0.0:5173` Vite with `/api` + `/uploads` proxied).

- **Laptop:** `http://localhost:5173`
- **Phone (same Wi-Fi):** `http://<your-laptop-LAN-IP>:5173` (printed in the launcher window)
- **API Docs:** `http://localhost:8000/docs`

> **Note:** Mobile browsers restrict GPS geolocation on plain HTTP LAN URLs; citizens on mobile can use photo upload and editable coordinates.

## Manual local setup

Prerequisites: Node.js 18+ and Python 3.10+.

### Backend API

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install -r requirements-taco.txt
Copy-Item .env.example .env
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

On first launch the API initializes and seeds `backend/data/swachhchain.db` with Mumbai wards, collector stops, simulated IoT bins, waste passports, and initial ledger blocks.

### Frontend

```powershell
cd frontend
npm install
npm run dev -- --host 0.0.0.0
```

## Navigation & Workflow Tabs

Every screen follows a streamlined civic loop plus three verification labs, paired with food-themed acronym names:

| Tab | Role | Full Form |
| :--- | :--- | :--- |
| **THALI** | Dashboard | **T**racking, **H**otspots, **A**nalytics & **L**ive **I**mpact |
| **CHAI** | 1. Report waste | **C**itizen **H**azard & **A**I **I**ntake |
| **DOSA** | 2. Collect & prove | **D**ispatch, **O**ptimization & **S**ite **A**cknowledgement |
| **SAMOSA** | 3. Audit claims | **S**uspicious **A**ctivity, **M**onitoring & **O**utcome **S**afety **A**udit |
| **PANEER** | 4. Waste passports | **P**assport **A**ccounting, **N**et **E**nvironmental **E**xchange & **R**ecovery |
| **MOMOS** | AI classifier | **M**obileNetV2 **O**ffline **M**odel **O**utput **S**canner |
| **TACO** | Litter detector | **T**rash **A**nnotations in **Co**ntext |
| **IDLI** | Trust ledger | **I**mmutable **D**ata **L**edger & **I**ntegrity |

## Core Capabilities

- **Mumbai Operations & Monsoon Risk:** Leaflet hotspot + bin map across Mumbai wards (`Bandra West`, `Andheri East`, `Dadar`, `Dharavi`, `Colaba`, `Powai`, `Kurla`, `Juhu`), simulated smart-bin fill telemetry, route optimization (OSRM road geometry with local 2-opt fallback and optional OR-Tools TSP via `backend/requirements-routing.txt`), and a live rainfall/chokepoint flood-risk slider.
- **Offline MobileNetV2 Waste Classifier (`MOMOS`):** Bundled checkpoint at `backend/models/waste_classifier/best_model.pth` running locally on CPU PyTorch across 4 classes (`dry`, `ewaste`, `plastic`, `wet` — saved manifest: `98.0%` val accuracy, `96.83%` test accuracy), with confidence-gated human review (`0.6` threshold) and zero external API keys.
- **TACO Litter Instance Segmentation (`TACO`):** Bundled TACO COCO annotations (`backend/data/taco/annotations.json`) plus local Ultralytics YOLO segmentation weights (`backend/models/taco_litter_seg.pt`, 10 mapped litter classes) for photo testing and ground-truth inspection.
- **AI Waste Fraud Intelligence (`SAMOSA`):** Checks photo pHash duplicates, GPS spoofing/teleportation against depot distance, and night-shift/weight anomalies; includes one-click Ghost Pickup vs. Legitimate Pickup demos and citizen dispute escalation.
- **Waste Passports & Trust Ledger (`PANEER` & `IDLI`):** End-to-end MRF/recycler custody tracking with mass-balance mismatch checks, QR handover verification, and a SHA-256 hash-chained ledger with live tamper detection.

## Verification

Run the backend test suite and frontend production build:

```powershell
cd backend
.\.venv\Scripts\python.exe -m unittest discover -s tests -v

cd ..\frontend
npm run build
```

## Optional free-tier deployment

- **Frontend:** import `frontend/` into Vercel (`vercel.json` handles SPA routing) and set `VITE_API_URL` to your deployed backend URL.
- **API:** deploy with the root `render.yaml` blueprint, setting `ALLOWED_ORIGINS` and `PUBLIC_APP_URL` to the deployed frontend URL (without a trailing slash).
- Note that free instances sleep, local SQLite/uploads may be ephemeral, and CPU PyTorch + YOLO weights can exceed small memory limits; local execution via `run_all.bat` is the recommended hackathon demo mode.

See [PLAN.md](PLAN.md) for architecture notes and [MODEL_CARD.md](MODEL_CARD.md) for classifier assumptions and limits.
