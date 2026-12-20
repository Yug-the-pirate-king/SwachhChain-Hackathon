# SwachhChain

A focused, one-day hackathon build for citizen waste reporting, collector verification and a municipal hotspot dashboard.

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

## Optional free-tier deployment

- **Frontend:** import `frontend/` as the Vercel project root; `vercel.json` handles the SPA route. Set `VITE_API_URL` to the public Render API URL in Vercel before building.
- **API:** deploy with the root `render.yaml` blueprint. Set `ALLOWED_ORIGINS` to the deployed Vercel origin (no trailing slash) and `PUBLIC_APP_URL` to the same frontend URL. The local model checkpoint is included.
- Render free services can sleep, local SQLite/uploads may not persist, and CPU PyTorch may exceed a small instance's memory/build limits. Treat hosted inference as best-effort; the dependable demo is local unless the chosen host supports the model workload and persistent storage.

See [PLAN.md](PLAN.md) for the full folder analysis, architecture rationale, day schedule, free-tier caveats and deferred scope.

See [MODEL_CARD.md](MODEL_CARD.md) for the bundled checkpoint's origin, labels, offline inference and known limits.

## Current demo flow

1. Open **AI model lab**, upload a real photo and compare the local model's class scores and review decision.
2. Submit a waste photo with location; the same bundled MobileNetV2 predicts the report class.
3. Switch to collector view and verify/collect the report.
4. Check the municipal hotspot map, suggested pickup order, QR and tamper-evident ledger.

The route shown is a straight-line nearest-neighbour estimate; it is not a road route.
