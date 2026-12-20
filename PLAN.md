# SwachhChain — one-day integration plan

## Folder audit

| Existing folder | What is already here | Reuse in the hackathon build |
|---|---|---|
| `EcoIntellect-SwachhaNet/` | Next.js/React + Tailwind citizen and municipal screens; Express/Mongoose/MongoDB backend; separate FastAPI/PyTorch AI service; complaint uploads, workers, rewards, maps, dashboards, seed data and a 9 MB MobileNetV2 checkpoint. | Reuse the reporting/review/reward flow and bundle the trained checkpoint for local inference. Preserve its real four labels; do not map hazardous to e-waste. |
| `PFA-Project-IoT/` | React/Vite + Tailwind, NestJS + TypeORM/PostgreSQL, MQTT fill-level simulator, driver/admin views, and a FastAPI OR-Tools vehicle-routing service. | Adapt its sensor-fill loop into a transparently labelled local demo feed, combine full bins with citizen pickup stops, and offer its OR-Tools TSP as an optional solver. Keep MQTT and PostgreSQL out of the day-one critical path. |
| `Leaflet.heat/` | Standalone Leaflet heatmap plugin source, demo, tests and license. | Install the published `leaflet.heat` package; do not copy its source into the app. Pair with OpenStreetMap tiles. |
| `TACO/` | COCO-formatted annotations (1,500 images / 4,784 instances / 60 labels), image URLs, class maps, downloader and legacy Mask R-CNN code. No image bytes or ready detector weights were present. | Bundle the attributed annotations and class map; show ground-truth masks in a TACO explorer, provide a Kaggle YOLO-seg converter, and load optional locally trained detector weights. Preview image bytes remain at the TACO host. |
| `trash-detection-yolo-unet/` | YOLOv8 and U-Net notebooks, a small TACO experiment and reported moderate detection metrics; no deployable trained weights found. | Research reference only. It is not a production-ready four-class classifier or complete inference service. |

## Decision: one small, independently runnable app

```text
React + Vite + Tailwind ── JSON/multipart HTTP ── FastAPI
          │                                  ├── SQLite
          │                                  ├── bundled local MobileNetV2 model
          └── Leaflet + OSM                  ├── SHA-256 append-only hash chain
                                             ├── local QR generation
                                              └── citizen + IoT-bin route planning
```

The new `SwachhChain-Hackathon/` folder is intentionally additive. The five source folders above remain untouched. Keep one API and one database for the judge-ready flow; avoid MongoDB + Postgres + Redis + MQTT + separate AI and routing services in the first iteration.

## Day-one scope (time-boxed)

1. **Hour 0–1 — foundation:** install/run the Vite client and FastAPI API; SQLite schema and deterministic demo reports.
2. **Hour 1–2.5 — citizen path:** camera/file upload, location capture/manual coordinates, report creation, status and green credits.
3. **Hour 2.5–4 — model + trust path:** run bundled MobileNetV2 locally; confidence-review gate; hash every report and status handover; add QR verification.
4. **Hour 4–5.5 — operations:** municipal KPI/incident view, OSM hotspot map, collector verification and collection transitions.
5. **Hour 5.5–6.5 — route/demo:** combine open reports and simulated high-fill IoT bins; use optional OR-Tools, local 2-opt fallback and OSRM road geometry where available.
6. **Hour 6.5–8 — hardening:** test upload/transition/ledger flows, responsive layout, seed/QR scan rehearsal and deploy if time permits.

## Free-tier and iteration rules

- Local development needs Node.js, Python and the first-time CPU PyTorch/TorchVision install; SQLite, the hash chain and QR generation run locally with no account or card.
- The included MobileNetV2 checkpoint runs offline on CPU; no AI key or remote inference request is used. CPU wheels come from the official PyTorch index.
- OSM tiles are free for moderate demo use, subject to the public tile usage policy. Avoid bulk/offline tile downloads.
- Render/Vercel free offerings and sleep/storage limits can change. Starter `render.yaml` and `frontend/vercel.json` are provided, but SQLite on an ephemeral host is demo-only unless a persistent disk is configured; use managed Postgres later if durability matters.
- No AI secrets or API keys are required. Set a public app URL before generating phone-scannable deployment QR codes.

## Deliberately deferred

Real login/RBAC, persistent cloud image storage, production moderation, retraining on a curated city dataset (especially non-waste examples), physical IoT/MQTT hardware, multi-truck capacity constraints, city-specific road-network routing, push notifications and long-term analytics. These are follow-ups, not blockers for the citizen → collector → municipal demo.

## Acceptance checks

- Submit a real image and coordinates; create a report, credit entry, and linked ledger block.
- Classify an image with the local checkpoint, show per-class scores and route low-confidence predictions to human review. The current model cannot reliably reject non-waste or classify e-waste; those require additional labeled training data and evaluation.
- Collector can verify and mark a report collected; each transition adds a hash-linked ledger block.
- Municipal view shows current report counts/locations and an optimized visit order.
- Ledger verifies cleanly; the “tamper demo” detects a modified copy without corrupting the real chain.
- A QR code opens a report verification URL, including on a judge’s phone after `PUBLIC_APP_URL` is configured.
