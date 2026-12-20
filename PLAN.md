# SwachhChain — one-day integration plan

## Folder audit

| Existing folder | What is already here | Reuse in the hackathon build |
|---|---|---|
| `EcoIntellect-SwachhaNet/` | Next.js/React + Tailwind citizen and municipal screens; Express/Mongoose/MongoDB backend; separate FastAPI/PyTorch AI service; complaint uploads, workers, rewards, maps, dashboards and seed data. Strongest product-flow reference, but several services and MongoDB/Redis make a fresh demo slower to deploy. | Reuse the report → AI classification → authority review → reward flow and UI ideas. Do not bring across its large model or service setup. |
| `PFA-Project-IoT/` | React/Vite + Tailwind, NestJS + TypeORM/PostgreSQL, MQTT simulation, driver/admin views, and a FastAPI OR-Tools vehicle-routing service. | Reuse the collector/driver workflow and route-optimization approach. Keep MQTT and PostgreSQL out of the day-one critical path. |
| `Leaflet.heat/` | Standalone Leaflet heatmap plugin source, demo, tests and license. | Install the published `leaflet.heat` package; do not copy its source into the app. Pair with OpenStreetMap tiles. |
| `TACO/` | COCO-formatted litter dataset, annotations, download scripts and Mask R-CNN research code. | Optional future training/evaluation data. Not required to run the demo; retain dataset attribution and license checks if used. |
| `trash-detection-yolo-unet/` | YOLOv8 and U-Net notebooks, a small TACO experiment and reported moderate detection metrics. | Research reference only. It is not a production-ready wet/dry/plastic/e-waste classifier or a complete deployed inference service. |

## Decision: one small, independently runnable app

```text
React + Vite + Tailwind ── JSON/multipart HTTP ── FastAPI
          │                                  ├── SQLite
          │                                  ├── optional Gemini vision API
          └── Leaflet + OSM                  ├── SHA-256 append-only hash chain
                                             ├── local QR generation
                                             └── nearest-neighbour pickup ordering
```

The new `SwachhChain-Hackathon/` folder is intentionally additive. The five source folders above remain untouched. Keep one API and one database for the judge-ready flow; avoid MongoDB + Postgres + Redis + MQTT + separate AI and routing services in the first iteration.

## Day-one scope (time-boxed)

1. **Hour 0–1 — foundation:** install/run the Vite client and FastAPI API; SQLite schema and deterministic demo reports.
2. **Hour 1–2.5 — citizen path:** camera/file upload, location capture/manual coordinates, report creation, status and green credits.
3. **Hour 2.5–4 — trust path:** optional Gemini classification and non-waste rejection; manual-review fallback; hash every report and status handover; add QR verification.
4. **Hour 4–5.5 — operations:** municipal KPI/incident view, OSM hotspot map, collector verification and collection transitions.
5. **Hour 5.5–6.5 — route/demo:** order open reports with a fast nearest-neighbour heuristic; show estimated route and distance. The estimate is straight-line distance, not road directions.
6. **Hour 6.5–8 — hardening:** test upload/transition/ledger flows, responsive layout, seed/QR scan rehearsal and deploy if time permits.

## Free-tier and iteration rules

- Local development needs Node.js and Python only; SQLite, the hash chain and QR generation run locally with no account or card.
- Gemini is opt-in via `GEMINI_API_KEY`; free quotas/model availability can change. Without it, the report stays visibly **Needs review** and is not claimed as AI-verified.
- OSM tiles are free for moderate demo use, subject to the public tile usage policy. Avoid bulk/offline tile downloads.
- Render/Vercel free offerings and sleep/storage limits can change. Starter `render.yaml` and `frontend/vercel.json` are provided, but SQLite on an ephemeral host is demo-only unless a persistent disk is configured; use managed Postgres later if durability matters.
- No secrets go in the frontend. Keep Gemini credentials on the API and set a public app URL before generating phone-scannable deployment QR codes.

## Deliberately deferred

Real login/RBAC, persistent cloud image storage, production moderation, a trained four-class model, IoT/MQTT, multi-truck capacity constraints, road-network routing (OSRM), OR-Tools exact optimization, push notifications and long-term analytics. These are follow-ups, not blockers for the citizen → collector → municipal demo.

## Acceptance checks

- Submit a real image and coordinates; create a report, credit entry, and linked ledger block.
- With Gemini configured, classify the image and reject a clearly non-waste image; without it, show manual review.
- Collector can verify and mark a report collected; each transition adds a hash-linked ledger block.
- Municipal view shows current report counts/locations and an optimized visit order.
- Ledger verifies cleanly; the “tamper demo” detects a modified copy without corrupting the real chain.
- A QR code opens a report verification URL, including on a judge’s phone after `PUBLIC_APP_URL` is configured.
