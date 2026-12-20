# SwachhChain

A SecureLoop hackathon build for citizen waste reporting, trusted collector verification, efficient pickups and circular-impact tracking.

## Run locally

Prerequisites: Node.js 18+ and Python 3.10+.

### API

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn main:app --reload --port 8000
```

### Frontend (new terminal)

```powershell
cd frontend
npm install
npm run dev
```

Open the Vite URL printed in the terminal (normally `http://localhost:5173`). API docs are at `http://localhost:8000/docs`. On first launch the API creates and seeds `backend/data/swachhchain.db`.

The bundled MobileNetV2 checkpoint runs locally with CPU PyTorch; no cloud AI service or API key is used. First setup downloads the CPU inference packages. Set `PUBLIC_APP_URL` to the deployed frontend URL to make QR codes phone-scannable.

The dashboard also includes a clearly marked in-memory IoT-bin demo feed adapted from the PFA simulator. Pickup routes combine open reports with high-fill bins. OSRM road geometry is attempted without a key; the local 2-opt planner remains the fallback. To enable the PFA project's exact OR-Tools TSP solver, install optional `backend/requirements-routing.txt`.

## Optional free-tier deployment

- **Frontend:** import `frontend/` as the Vercel project root; `vercel.json` handles the SPA route. Set `VITE_API_URL` to the public Render API URL in Vercel before building.
- **API:** deploy with the root `render.yaml` blueprint. Set `ALLOWED_ORIGINS` to the deployed Vercel origin (no trailing slash) and `PUBLIC_APP_URL` to the same frontend URL. The local model checkpoint is included.
- Render free services can sleep, local SQLite/uploads may not persist, and CPU PyTorch may exceed a small instance's memory/build limits. Treat hosted inference as best-effort; the dependable demo is local unless the chosen host supports the model workload and persistent storage.

See [PLAN.md](PLAN.md) for the full folder analysis, architecture rationale, day schedule, free-tier caveats and deferred scope.

See [MODEL_CARD.md](MODEL_CARD.md) for the bundled checkpoint's origin, labels, offline inference and known limits.

To retrain for Wet/Dry/Plastic/E-waste on Kaggle and install the resulting checkpoint, follow [KAGGLE_TRAINING_GUIDE.md](KAGGLE_TRAINING_GUIDE.md).

TACO has a separate annotated-litter explorer and an optional Kaggle YOLO-seg training/inference path. Follow [TACO_KAGGLE_GUIDE.md](TACO_KAGGLE_GUIDE.md) to turn on local instance segmentation; no detector weights are bundled yet.

## Current demo flow

1. Open **AI model lab**, upload a real photo and compare the local model's class scores and review decision.
2. Submit a waste photo with location; the same bundled MobileNetV2 predicts the report class.
3. Switch to collector view and verify/collect the report.
4. Check the municipal hotspot map, simulated IoT bin feed, suggested pickup order, QR and tamper-evident ledger.

OSRM road routing is attempted without an API key; if unavailable, the local 2-opt planner shows a straight-line distance estimate. The IoT bins are simulated demo telemetry, not connected hardware.
