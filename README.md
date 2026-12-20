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

Optional Gemini image verification: set `GEMINI_API_KEY` in `backend/.env`. If it is absent or unavailable, reports are marked **Needs review**; the app does not pretend a fallback is an AI prediction. Set `PUBLIC_APP_URL` to the deployed frontend URL to make QR codes phone-scannable.

## Optional free-tier deployment

- **Frontend:** import `frontend/` as the Vercel project root; `vercel.json` handles the SPA route. Set `VITE_API_URL` to the public Render API URL in Vercel before building.
- **API:** deploy with the root `render.yaml` blueprint. Set `ALLOWED_ORIGINS` to the deployed Vercel origin (no trailing slash), `PUBLIC_APP_URL` to the same frontend URL, and optionally `GEMINI_API_KEY`.
- Render free services can sleep, and local SQLite/uploads may not persist across restarts. Treat this as a judge demo unless you attach supported persistent storage or migrate the database and images to managed services.

See [PLAN.md](PLAN.md) for the full folder analysis, architecture rationale, day schedule, free-tier caveats and deferred scope.

## Current demo flow

1. Submit a waste photo with location.
2. Review the report and AI/manual-review status.
3. Switch to collector view and verify/collect the report.
4. Check the municipal hotspot map, suggested pickup order, QR and tamper-evident ledger.

The route shown is a straight-line nearest-neighbour estimate; it is not a road route.
