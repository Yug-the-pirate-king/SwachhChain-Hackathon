from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import math
import os
import re
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from io import BytesIO
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import qrcode
from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image, UnidentifiedImageError

from ledger import GENESIS_HASH, block_hash, verify_blocks

load_dotenv()
ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
UPLOAD_DIR = ROOT / "uploads"
DB_PATH = Path(os.getenv("DATABASE_PATH") or DATA_DIR / "swachhchain.db")
DATA_DIR.mkdir(parents=True, exist_ok=True)
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="SwachhChain API", version="0.1.0")
origins = os.getenv("ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in origins if origin.strip()],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")

CATEGORIES = {"Wet", "Dry", "Plastic", "E-waste"}
VALID_STATUSES = {"reported", "verified", "collected"}
STATUS_NEXT = {"reported": "verified", "verified": "collected", "collected": None}
DEMO_POINTS = [
    ("Plastic", 28.3671, 79.4305, "Overflowing packaging near the market"),
    ("Wet", 28.3618, 79.4210, "Food waste beside the bus stop"),
    ("Dry", 28.3710, 79.4391, "Mixed dry waste near the school"),
    ("E-waste", 28.3548, 79.4352, "Discarded electronics by the park"),
    ("Plastic", 28.3772, 79.4246, "Plastic bottles along the main road"),
    ("Wet", 28.3593, 79.4421, "Organic waste pickup missed"),
    ("Dry", 28.3498, 79.4259, "Construction and dry waste"),
    ("Plastic", 28.3695, 79.4470, "Dumping reported near the canal"),
]


def connect() -> sqlite3.Connection:
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


@contextmanager
def db_session():
    connection = connect()
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def append_ledger(connection: sqlite3.Connection, event_type: str, report_id: str, payload: dict) -> dict:
    last = connection.execute("SELECT hash FROM ledger ORDER BY id DESC LIMIT 1").fetchone()
    previous = last["hash"] if last else GENESIS_HASH
    timestamp = utc_now()
    payload_json = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    digest = block_hash(event_type, report_id, timestamp, payload_json, previous)
    connection.execute(
        """INSERT INTO ledger(event_type, report_id, timestamp, payload, previous_hash, hash)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (event_type, report_id, timestamp, payload_json, previous, digest),
    )
    return {
        "event_type": event_type,
        "report_id": report_id,
        "timestamp": timestamp,
        "payload": payload_json,
        "previous_hash": previous,
        "hash": digest,
    }


def init_db() -> None:
    with db_session() as db:
        db.executescript(
            """
            CREATE TABLE IF NOT EXISTS reports (
                id TEXT PRIMARY KEY,
                citizen TEXT NOT NULL,
                category TEXT NOT NULL,
                confidence REAL,
                classification_source TEXT NOT NULL,
                volume_l REAL NOT NULL DEFAULT 0,
                lat REAL NOT NULL,
                lng REAL NOT NULL,
                status TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                image_url TEXT,
                created_at TEXT NOT NULL,
                collector TEXT
            );
            CREATE TABLE IF NOT EXISTS ledger (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_type TEXT NOT NULL,
                report_id TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                payload TEXT NOT NULL,
                previous_hash TEXT NOT NULL,
                hash TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS credits (
                citizen TEXT PRIMARY KEY,
                points INTEGER NOT NULL DEFAULT 0
            );
            """
        )
        count = db.execute("SELECT COUNT(*) AS n FROM reports").fetchone()["n"]
        if count == 0:
            for index, (category, lat, lng, description) in enumerate(DEMO_POINTS):
                report_id = f"SC-{1001 + index}"
                created_at = (datetime.now(timezone.utc) - timedelta(minutes=19 * (index + 1))).isoformat(timespec="seconds")
                status = "collected" if index in (2, 5) else "verified" if index in (1, 4) else "reported"
                source = "demo seed"
                db.execute(
                    """INSERT INTO reports
                       (id, citizen, category, confidence, classification_source, volume_l, lat, lng, status, description, created_at, collector)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        report_id,
                        "Meena Shah",
                        category,
                        0.91 if index % 2 else 0.87,
                        source,
                        8.0 + (index * 2.5),
                        lat,
                        lng,
                        status,
                        description,
                        created_at,
                        "Ravi Kumar" if status != "reported" else None,
                    ),
                )
                append_ledger(db, "report_submitted", report_id, {"category": category, "source": source})
                if status in ("verified", "collected"):
                    append_ledger(db, "report_verified", report_id, {"collector": "Ravi Kumar"})
                if status == "collected":
                    append_ledger(db, "waste_collected", report_id, {"collector": "Ravi Kumar"})
            db.execute("INSERT OR IGNORE INTO credits(citizen, points) VALUES (?, ?)", ("Meena Shah", 120))


def row_to_report(row: sqlite3.Row) -> dict:
    item = dict(row)
    item["confidence"] = round(item["confidence"], 2) if item["confidence"] is not None else None
    return item


def fetch_blocks(connection: sqlite3.Connection) -> list[dict]:
    return [dict(row) for row in connection.execute("SELECT * FROM ledger ORDER BY id")]


def clean_category(value: object) -> str:
    text = str(value or "").strip().lower().replace("_", "-")
    aliases = {"organic": "Wet", "wet waste": "Wet", "paper": "Dry", "general": "Dry", "e waste": "E-waste", "ewaste": "E-waste"}
    if text in aliases:
        return aliases[text]
    for category in CATEGORIES:
        if text == category.lower():
            return category
    return "Dry"


def gemini_classify(image: bytes, mime: str) -> dict | None:
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        return None
    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    prompt = (
        "Inspect this uploaded street/city image for waste. Return only JSON with keys "
        "is_waste (boolean), category (Wet, Dry, Plastic, or E-waste), confidence (0 to 1), "
        "volume_l (non-negative number estimate). Reject clean/non-waste images with is_waste=false. "
        "Use a conservative confidence; volume is a rough visual estimate, not a measurement."
    )
    body = {
        "contents": [{
            "parts": [
                {"text": prompt},
                {"inline_data": {"mime_type": mime, "data": base64.b64encode(image).decode("ascii")}},
            ]
        }],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.1},
    }
    request = Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=20) as response:
            result = json.loads(response.read().decode("utf-8"))
        text = result["candidates"][0]["content"]["parts"][0]["text"]
        parsed = json.loads(re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.MULTILINE).strip())
        return {
            "is_waste": bool(parsed.get("is_waste", False)),
            "category": clean_category(parsed.get("category")),
            "confidence": max(0.0, min(1.0, float(parsed.get("confidence", 0.0)))),
            "volume_l": max(0.0, min(500.0, float(parsed.get("volume_l", 0.0)))),
            "source": f"Gemini {model}",
        }
    except (HTTPError, URLError, TimeoutError, KeyError, ValueError, TypeError, IndexError, json.JSONDecodeError):
        # The report is retained for human review if the optional service is unavailable.
        return None


def haversine_m(a: tuple[float, float], b: tuple[float, float]) -> float:
    radius = 6_371_000
    lat1, lon1, lat2, lon2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    dlat, dlon = lat2 - lat1, lon2 - lon1
    value = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(value))


@app.on_event("startup")
def startup() -> None:
    init_db()


@app.get("/")
def root() -> dict:
    return {"name": "SwachhChain API", "docs": "/docs"}


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "database": "sqlite", "gemini_enabled": bool(os.getenv("GEMINI_API_KEY"))}


@app.get("/api/reports")
def list_reports(status: str | None = None) -> list[dict]:
    with db_session() as db:
        if status and status in VALID_STATUSES:
            rows = db.execute("SELECT * FROM reports WHERE status = ? ORDER BY created_at DESC", (status,)).fetchall()
        else:
            rows = db.execute("SELECT * FROM reports ORDER BY created_at DESC").fetchall()
        return [row_to_report(row) for row in rows]


@app.post("/api/reports")
async def create_report(
    image: UploadFile = File(...),
    lat: float = Form(...),
    lng: float = Form(...),
    citizen: str = Form("Meena Shah"),
    description: str = Form(""),
    selected_category: str = Form(""),
) -> dict:
    if not (-90 <= lat <= 90 and -180 <= lng <= 180):
        raise HTTPException(status_code=422, detail="Latitude or longitude is out of range.")
    mime = (image.content_type or "").lower()
    if mime not in {"image/jpeg", "image/png", "image/webp"}:
        raise HTTPException(status_code=415, detail="Upload a JPG, PNG or WEBP image.")
    contents = await image.read()
    if not contents or len(contents) > 8 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Image must be between 1 byte and 8 MB.")
    signatures = {
        "image/jpeg": contents.startswith(b"\xff\xd8\xff"),
        "image/png": contents.startswith(b"\x89PNG\r\n\x1a\n"),
        "image/webp": len(contents) > 12 and contents[:4] == b"RIFF" and contents[8:12] == b"WEBP",
    }
    if not signatures[mime]:
        raise HTTPException(status_code=400, detail="The file contents do not match the selected image type.")
    try:
        with Image.open(BytesIO(contents)) as uploaded_image:
            expected_format = {"image/jpeg": "JPEG", "image/png": "PNG", "image/webp": "WEBP"}[mime]
            if uploaded_image.format != expected_format:
                raise HTTPException(status_code=400, detail="The file contents do not match the selected image type.")
            uploaded_image.verify()
    except (UnidentifiedImageError, OSError):
        raise HTTPException(status_code=400, detail="The uploaded image is invalid or unreadable.")

    prediction = await asyncio.to_thread(gemini_classify, contents, mime)
    if prediction and not prediction["is_waste"]:
        raise HTTPException(status_code=422, detail="This image does not appear to show waste. Please submit a waste photo.")
    if prediction:
        category = prediction["category"]
        confidence = prediction["confidence"]
        volume_l = prediction["volume_l"]
        source = prediction["source"]
        status = "reported"
    else:
        category = clean_category(selected_category) if selected_category else "Dry"
        confidence = None
        volume_l = 0.0
        source = "manual review (AI not configured or unavailable)"
        status = "reported"

    safe_ext = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}[mime]
    filename = f"{uuid.uuid4().hex}{safe_ext}"
    (UPLOAD_DIR / filename).write_bytes(contents)
    report_id = f"SC-{uuid.uuid4().hex[:8].upper()}"
    name = citizen.strip()[:80] or "Anonymous citizen"
    now = utc_now()
    with db_session() as db:
        db.execute(
            """INSERT INTO reports
               (id, citizen, category, confidence, classification_source, volume_l, lat, lng, status, description, image_url, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (report_id, name, category, confidence, source, volume_l, lat, lng, status, description[:500], f"/uploads/{filename}", now),
        )
        db.execute(
            "INSERT INTO credits(citizen, points) VALUES (?, 10) ON CONFLICT(citizen) DO UPDATE SET points = points + 10",
            (name,),
        )
        append_ledger(
            db,
            "report_submitted",
            report_id,
            {
                "category": category,
                "source": source,
                "lat": lat,
                "lng": lng,
                "description": description[:500],
                "image_sha256": hashlib.sha256(contents).hexdigest(),
            },
        )
        row = db.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
        credits = db.execute("SELECT points FROM credits WHERE citizen = ?", (name,)).fetchone()["points"]
    return {"report": row_to_report(row), "credits_earned": 10, "credit_balance": credits}


@app.patch("/api/reports/{report_id}/status")
def update_status(report_id: str, body: dict) -> dict:
    next_status = body.get("status")
    if next_status not in VALID_STATUSES:
        raise HTTPException(status_code=422, detail="Status must be reported, verified or collected.")
    with db_session() as db:
        row = db.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Report not found.")
        current = row["status"]
        if next_status != current and STATUS_NEXT.get(current) != next_status:
            raise HTTPException(status_code=409, detail=f"Invalid handover: {current} → {next_status}.")
        if next_status != current:
            collector = str(body.get("collector") or "Ravi Kumar")[:80]
            db.execute(
                "UPDATE reports SET status = ?, collector = ? WHERE id = ?",
                (next_status, collector, report_id),
            )
            event = "report_verified" if next_status == "verified" else "waste_collected"
            append_ledger(db, event, report_id, {"collector": collector})
        updated = db.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
        return row_to_report(updated)


@app.get("/api/dashboard")
def dashboard() -> dict:
    with db_session() as db:
        rows = db.execute("SELECT status, COUNT(*) AS n FROM reports GROUP BY status").fetchall()
        categories = db.execute("SELECT category, COUNT(*) AS n FROM reports GROUP BY category").fetchall()
        credits = db.execute("SELECT points FROM credits WHERE citizen = ?", ("Meena Shah",)).fetchone()
        reports = [row_to_report(row) for row in db.execute("SELECT * FROM reports ORDER BY created_at DESC LIMIT 6")]
        total = db.execute("SELECT COUNT(*) AS n FROM reports").fetchone()["n"]
        collected = db.execute("SELECT COUNT(*) AS n FROM reports WHERE status = 'collected'").fetchone()["n"]
        collected_volume = db.execute("SELECT COALESCE(SUM(volume_l), 0) AS n FROM reports WHERE status = 'collected'").fetchone()["n"]
        status_counts = {row["status"]: row["n"] for row in rows}
    return {
        "total_reports": total,
        "awaiting_pickup": sum(row["n"] for row in rows if row["status"] == "reported"),
        "verified": sum(row["n"] for row in rows if row["status"] == "verified"),
        "collected": collected,
        "collected_volume_l": round(collected_volume, 1),
        "status_counts": status_counts,
        "diversion_rate": round(collected * 100 / total) if total else 0,
        "citizen_credits": credits["points"] if credits else 0,
        "categories": {row["category"]: row["n"] for row in categories},
        "recent_reports": reports,
    }


@app.get("/api/ledger")
def ledger() -> dict:
    with db_session() as db:
        blocks = fetch_blocks(db)
    return {"valid": verify_blocks(blocks), "blocks": blocks[-20:], "total_blocks": len(blocks)}


@app.post("/api/ledger/tamper-demo")
def tamper_demo() -> dict:
    with db_session() as db:
        blocks = fetch_blocks(db)
    valid_before = verify_blocks(blocks)
    tampered = [dict(block) for block in blocks]
    if tampered:
        payload = json.loads(tampered[-1]["payload"])
        payload["demo_tampered"] = True
        tampered[-1]["payload"] = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    detected = not verify_blocks(tampered)
    return {"chain_valid": valid_before, "tampering_detected": detected, "real_chain_changed": False}


@app.post("/api/routes/optimize")
def optimize_route(body: dict | None = None) -> dict:
    body = body or {}
    requested_ids = body.get("report_ids")
    with db_session() as db:
        if requested_ids:
            placeholders = ",".join("?" for _ in requested_ids)
            rows = db.execute(
                f"SELECT * FROM reports WHERE id IN ({placeholders}) AND status != 'collected'",
                tuple(requested_ids),
            ).fetchall()
        else:
            rows = db.execute("SELECT * FROM reports WHERE status != 'collected' ORDER BY created_at").fetchall()
    remaining = [row_to_report(row) for row in rows]
    depot = {"id": "depot", "lat": 28.3642, "lng": 79.4301, "name": "Ward 12 Depot"}
    original = [depot] + remaining + ([depot] if remaining else [])
    baseline_m = sum(haversine_m((a["lat"], a["lng"]), (b["lat"], b["lng"])) for a, b in zip(original, original[1:]))
    ordered = []
    current = depot
    while remaining:
        nearest = min(remaining, key=lambda report: haversine_m((current["lat"], current["lng"]), (report["lat"], report["lng"])))
        ordered.append(nearest)
        remaining.remove(nearest)
        current = nearest
    route_points = [depot] + ordered + ([depot] if ordered else [])
    total_m = sum(haversine_m((a["lat"], a["lng"]), (b["lat"], b["lng"])) for a, b in zip(route_points, route_points[1:]))
    return {
        "stops": route_points,
        "report_ids": [report["id"] for report in ordered],
        "distance_km": round(total_m / 1000, 2),
        "baseline_km": round(baseline_m / 1000, 2),
        "savings_percent": round(max(0, (baseline_m - total_m) / baseline_m * 100)) if baseline_m else 0,
        "method": "nearest-neighbour, straight-line estimate",
    }


@app.get("/api/reports/{report_id}/qr")
def report_qr(report_id: str) -> StreamingResponse:
    with db_session() as db:
        exists = db.execute("SELECT id FROM reports WHERE id = ?", (report_id,)).fetchone()
    if not exists:
        raise HTTPException(status_code=404, detail="Report not found.")
    base_url = os.getenv("PUBLIC_APP_URL", "http://localhost:5173").rstrip("/")
    image = qrcode.make(f"{base_url}/?report={report_id}")
    output = BytesIO()
    image.save(output, format="PNG")
    output.seek(0)
    return StreamingResponse(output, media_type="image/png")
