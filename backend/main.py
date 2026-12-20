from __future__ import annotations

import asyncio
import hashlib
import json
import math
import os
import sqlite3
import threading
import time
import urllib.error
import urllib.request
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from io import BytesIO
from pathlib import Path

import qrcode
from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel

from classifier import classify_image, model_info
from fraud_engine import (
    compute_contractor_profiles,
    compute_dhash,
    evaluate_claim_risk,
    find_near_duplicate,
)
from intelligence import compute_segregation_scores, predict_monsoon_risk
from ledger import GENESIS_HASH, block_hash, verify_blocks
from taco_detector import taco_detector
from taco_data import taco_samples, taco_summary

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

CATEGORIES = {"Wet", "Dry", "Plastic", "Hazardous", "E-waste"}
VALID_STATUSES = {"reported", "verified", "collected"}
STATUS_NEXT = {"reported": "verified", "verified": "collected", "collected": None}
RECOVERY_DESTINATIONS = {
    "Wet": "Compost Plant",
    "Plastic": "MRF / Plastic Recycler",
    "Dry": "Dry Waste Recovery",
    "Hazardous": "Authorized Hazmat Facility",
    "E-waste": "Authorized E-waste Facility",
}
CO2_KG_PER_L = {"Wet": 0.34, "Dry": 0.28, "Plastic": 0.42, "Hazardous": 0.65, "E-waste": 0.85}
KG_PER_L = {"Wet": 0.48, "Dry": 0.26, "Plastic": 0.18, "Hazardous": 0.40, "E-waste": 0.55}
PRIORITY_RANK = {"high": 0, "medium": 1, "low": 2}
LEVELS = [
    (0, "Eco Scout", 50),
    (50, "Green Guardian", 150),
    (150, "Ward Champion", 300),
    (300, "Swachh Hero", 600),
]
DEMO_POINTS = [
    ("Plastic", 19.0188, 72.8432, "Overflowing packaging near Dadar Market"),
    ("Wet", 19.0215, 72.8411, "Food waste beside Dadar Station West"),
    ("Dry", 19.0278, 72.8554, "Mixed dry waste near Matunga School"),
    ("E-waste", 19.0442, 72.8398, "Discarded electronics near Bandra Reclamation"),
    ("Plastic", 19.0468, 72.8425, "Plastic bottles along Hill Road, Bandra"),
    ("Wet", 19.0345, 72.8612, "Organic waste pickup missed near King's Circle"),
    ("Hazardous", 19.0052, 72.8304, "Broken glass and scrap near Lower Parel"),
    ("Plastic", 19.0372, 72.8648, "Dumping reported near Sion-Matunga Road"),
]
DEMO_BIN_SPECS = [
    {"id": "BIN-GN-01", "ward": "Ward G/North · Dadar", "lat": 19.0184, "lng": 72.8556, "fill_pct": 92.0, "growth_per_min": 1.8, "stream": "Mixed"},
    {"id": "BIN-GN-02", "ward": "Ward G/North · Dadar", "lat": 19.0149, "lng": 72.8614, "fill_pct": 68.0, "growth_per_min": 1.1, "stream": "Dry"},
    {"id": "BIN-GS-01", "ward": "Ward G/South · Worli", "lat": 19.0016, "lng": 72.8315, "fill_pct": 84.0, "growth_per_min": 1.5, "stream": "Mixed"},
    {"id": "BIN-FN-01", "ward": "Ward F/North · Matunga", "lat": 19.0272, "lng": 72.8566, "fill_pct": 77.0, "growth_per_min": 0.9, "stream": "Wet"},
    {"id": "BIN-HW-01", "ward": "Ward H/West · Bandra", "lat": 19.0541, "lng": 72.8312, "fill_pct": 41.0, "growth_per_min": 1.3, "stream": "Dry"},
    {"id": "BIN-FN-02", "ward": "Ward F/North · Matunga", "lat": 19.0336, "lng": 72.8630, "fill_pct": 58.0, "growth_per_min": 1.0, "stream": "Plastic"},
]
_SENSOR_FILL = {sensor["id"]: sensor["fill_pct"] for sensor in DEMO_BIN_SPECS}
_SENSOR_LAST_TICK = time.monotonic()
_SENSOR_LOCK = threading.Lock()


def simulated_sensor_readings() -> list[dict]:
    """Small in-memory telemetry loop adapted from the PFA MQTT simulator."""
    global _SENSOR_LAST_TICK
    now = time.monotonic()
    with _SENSOR_LOCK:
        elapsed_seconds = min(30.0, max(0.0, now - _SENSOR_LAST_TICK))
        _SENSOR_LAST_TICK = now
        readings = []
        for spec in DEMO_BIN_SPECS:
            fill_pct = min(100.0, _SENSOR_FILL[spec["id"]] + spec["growth_per_min"] * elapsed_seconds / 60)
            _SENSOR_FILL[spec["id"]] = fill_pct
            readings.append({
                **spec,
                "fill_pct": round(fill_pct, 1),
                "status": "critical" if fill_pct >= 85 else "attention" if fill_pct >= 65 else "healthy",
                "pickup_required": fill_pct >= 75,
                "source": "simulated IoT telemetry",
            })
    return readings


def ward_for_coords(lat: float, lng: float) -> str:
    if lat >= 19.030 and lng < 72.850:
        return "Ward H/West · Bandra"
    if lat >= 19.030:
        return "Ward F/North · Matunga"
    if lng < 72.845:
        return "Ward G/South · Worli"
    return "Ward G/North · Dadar"


def compute_priority(category: str, volume_l: float) -> str:
    if category in ("Hazardous", "E-waste") or volume_l >= 40:
        return "high"
    if category == "Plastic" or volume_l >= 15:
        return "medium"
    return "low"


def citizen_level(points: int) -> dict:
    current = LEVELS[0]
    for floor, title, next_pts in LEVELS:
        if points >= floor:
            current = (floor, title, next_pts)
    return {"title": current[1], "points": points, "next_target": current[2]}


def connect() -> sqlite3.Connection:
    connection = sqlite3.connect(DB_PATH, timeout=30.0)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA journal_mode = WAL")
    connection.execute("PRAGMA busy_timeout = 5000")
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


@contextmanager
def db_session(immediate: bool = False):
    connection = connect()
    try:
        if immediate:
            connection.execute("BEGIN IMMEDIATE")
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
    with db_session(immediate=True) as db:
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
                image_sha256 TEXT,
                image_dhash TEXT,
                cleanup_image_url TEXT,
                cleanup_image_sha256 TEXT,
                cleanup_image_dhash TEXT,
                recovery_destination TEXT,
                claimed_kg REAL,
                collector_lat REAL,
                collector_lng REAL,
                gps_distance_m REAL,
                risk_score INTEGER NOT NULL DEFAULT 0,
                risk_flags_json TEXT NOT NULL DEFAULT '[]',
                audit_status TEXT NOT NULL DEFAULT 'clear',
                dispute_count INTEGER NOT NULL DEFAULT 0,
                dispute_reason TEXT NOT NULL DEFAULT '',
                is_simulated INTEGER NOT NULL DEFAULT 0,
                citizen_confirmed INTEGER NOT NULL DEFAULT 0,
                ward TEXT NOT NULL DEFAULT 'Ward G/North · Dadar',
                priority TEXT NOT NULL DEFAULT 'medium',
                created_at TEXT NOT NULL,
                collector TEXT
            );
            CREATE TABLE IF NOT EXISTS waste_passports (
                passport_id TEXT PRIMARY KEY,
                report_id TEXT NOT NULL,
                category TEXT NOT NULL,
                ward TEXT NOT NULL,
                facility_name TEXT NOT NULL,
                incoming_kg REAL NOT NULL,
                outgoing_kg REAL,
                processing_loss_pct REAL,
                status TEXT NOT NULL,
                verified_by TEXT,
                facility_notes TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                received_at TEXT,
                is_simulated INTEGER NOT NULL DEFAULT 0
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
        existing_cols = {row["name"] for row in db.execute("PRAGMA table_info(reports)").fetchall()}
        migrations = {
            "image_sha256": "ALTER TABLE reports ADD COLUMN image_sha256 TEXT",
            "cleanup_image_url": "ALTER TABLE reports ADD COLUMN cleanup_image_url TEXT",
            "cleanup_image_sha256": "ALTER TABLE reports ADD COLUMN cleanup_image_sha256 TEXT",
            "recovery_destination": "ALTER TABLE reports ADD COLUMN recovery_destination TEXT",
            "citizen_confirmed": "ALTER TABLE reports ADD COLUMN citizen_confirmed INTEGER NOT NULL DEFAULT 0",
            "ward": "ALTER TABLE reports ADD COLUMN ward TEXT NOT NULL DEFAULT 'Ward G/North · Dadar'",
            "priority": "ALTER TABLE reports ADD COLUMN priority TEXT NOT NULL DEFAULT 'medium'",
            "image_dhash": "ALTER TABLE reports ADD COLUMN image_dhash TEXT",
            "cleanup_image_dhash": "ALTER TABLE reports ADD COLUMN cleanup_image_dhash TEXT",
            "claimed_kg": "ALTER TABLE reports ADD COLUMN claimed_kg REAL",
            "collector_lat": "ALTER TABLE reports ADD COLUMN collector_lat REAL",
            "collector_lng": "ALTER TABLE reports ADD COLUMN collector_lng REAL",
            "gps_distance_m": "ALTER TABLE reports ADD COLUMN gps_distance_m REAL",
            "risk_score": "ALTER TABLE reports ADD COLUMN risk_score INTEGER NOT NULL DEFAULT 0",
            "risk_flags_json": "ALTER TABLE reports ADD COLUMN risk_flags_json TEXT NOT NULL DEFAULT '[]'",
            "audit_status": "ALTER TABLE reports ADD COLUMN audit_status TEXT NOT NULL DEFAULT 'clear'",
            "dispute_count": "ALTER TABLE reports ADD COLUMN dispute_count INTEGER NOT NULL DEFAULT 0",
            "dispute_reason": "ALTER TABLE reports ADD COLUMN dispute_reason TEXT NOT NULL DEFAULT ''",
            "is_simulated": "ALTER TABLE reports ADD COLUMN is_simulated INTEGER NOT NULL DEFAULT 0",
        }
        for col, ddl in migrations.items():
            if col not in existing_cols:
                db.execute(ddl)
        count = db.execute("SELECT COUNT(*) AS n FROM reports").fetchone()["n"]
        if count == 0:
            for index, (category, lat, lng, description) in enumerate(DEMO_POINTS):
                report_id = f"SC-{1001 + index}"
                created_at = (datetime.now(timezone.utc) - timedelta(minutes=19 * (index + 1))).isoformat(timespec="seconds")
                status = "collected" if index in (2, 5) else "verified" if index in (1, 4) else "reported"
                source = "demo seed"
                volume = 12.0 + (index * 3.0)
                ward = ward_for_coords(lat, lng)
                priority = compute_priority(category, volume)
                recovery_dest = RECOVERY_DESTINATIONS.get(category) if status == "collected" else None
                db.execute(
                    """INSERT INTO reports
                       (id, citizen, category, confidence, classification_source, volume_l, lat, lng, status, description,
                        recovery_destination, ward, priority, created_at, collector)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        report_id,
                        "Meena Shah",
                        category,
                        None,
                        source,
                        volume,
                        lat,
                        lng,
                        status,
                        description,
                        recovery_dest,
                        ward,
                        priority,
                        created_at,
                        "Ravi Kumar" if status != "reported" else None,
                    ),
                )
                append_ledger(db, "report_submitted", report_id, {"category": category, "source": source, "ward": ward})
                if status in ("verified", "collected"):
                    append_ledger(db, "report_verified", report_id, {"collector": "Ravi Kumar"})
                if status == "collected":
                    incoming_kg = round(volume * KG_PER_L.get(category, 0.3), 1)
                    db.execute("UPDATE reports SET claimed_kg = ?, gps_distance_m = 14.0 WHERE id = ?", (incoming_kg, report_id))
                    append_ledger(
                        db,
                        "waste_collected",
                        report_id,
                        {"collector": "Ravi Kumar", "recovery_destination": recovery_dest, "claimed_kg": incoming_kg},
                    )
                    passport_id = f"WP-2026-{1001 + index}"
                    outgoing_kg = round(incoming_kg * 0.92, 1)
                    loss_pct = round((incoming_kg - outgoing_kg) / max(0.1, incoming_kg) * 100, 1)
                    db.execute(
                        """INSERT OR IGNORE INTO waste_passports
                           (passport_id, report_id, category, ward, facility_name, incoming_kg, outgoing_kg, processing_loss_pct,
                            status, verified_by, facility_notes, created_at, received_at)
                           VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'received_verified', ?, ?, ?, ?)""",
                        (
                            passport_id,
                            report_id,
                            category,
                            ward,
                            recovery_dest,
                            incoming_kg,
                            outgoing_kg,
                            loss_pct,
                            "BMC MRF Supervisor",
                            "Moisture & sorting loss verified at facility gate.",
                            created_at,
                            utc_now(),
                        ),
                    )
                    append_ledger(
                        db,
                        "passport_issued",
                        report_id,
                        {"passport_id": passport_id, "facility": recovery_dest, "incoming_kg": incoming_kg},
                    )
                    append_ledger(
                        db,
                        "facility_confirmed",
                        report_id,
                        {"passport_id": passport_id, "outgoing_kg": outgoing_kg, "loss_pct": loss_pct},
                    )
            db.execute("INSERT OR IGNORE INTO credits(citizen, points) VALUES (?, ?)", ("Meena Shah", 120))
            db.execute("INSERT OR IGNORE INTO credits(citizen, points) VALUES (?, ?)", ("Aarav Verma", 75))
            db.execute("INSERT OR IGNORE INTO credits(citizen, points) VALUES (?, ?)", ("Priya Singh", 55))
        else:
            # Backfill ward/priority on migrated existing rows without touching ledger hashes
            for r in db.execute("SELECT id, category, volume_l, lat, lng, status, recovery_destination FROM reports").fetchall():
                ward = ward_for_coords(r["lat"], r["lng"])
                priority = compute_priority(r["category"], r["volume_l"])
                dest = r["recovery_destination"] or (RECOVERY_DESTINATIONS.get(r["category"]) if r["status"] == "collected" else None)
                db.execute(
                    "UPDATE reports SET ward = ?, priority = ?, recovery_destination = ? WHERE id = ?",
                    (ward, priority, dest, r["id"]),
                )


def row_to_report(row: sqlite3.Row) -> dict:
    item = dict(row)
    item["confidence"] = round(item["confidence"], 2) if item["confidence"] is not None else None
    item["citizen_confirmed"] = bool(item.get("citizen_confirmed", 0))
    item["is_simulated"] = bool(item.get("is_simulated", 0))
    try:
        item["risk_flags"] = json.loads(item.pop("risk_flags_json", "[]") or "[]")
    except json.JSONDecodeError:
        item["risk_flags"] = []
    return item


def fetch_blocks(connection: sqlite3.Connection) -> list[dict]:
    return [dict(row) for row in connection.execute("SELECT * FROM ledger ORDER BY id")]


def clean_category(value: object) -> str:
    text = str(value or "").strip().lower().replace("_", "-")
    aliases = {
        "organic": "Wet", "wet waste": "Wet", "paper": "Dry", "general": "Dry",
        "hazardous waste": "Hazardous", "e waste": "E-waste", "ewaste": "E-waste",
    }
    if text in aliases:
        return aliases[text]
    for category in CATEGORIES:
        if text == category.lower():
            return category
    return "Dry"


async def read_image_upload(image: UploadFile) -> tuple[bytes, str]:
    mime = (image.content_type or "").lower().strip()
    if mime == "image/jpg":
        mime = "image/jpeg"
    formats = {"image/jpeg": "JPEG", "image/png": "PNG", "image/webp": "WEBP"}
    if mime not in formats:
        raise HTTPException(status_code=415, detail="Upload a JPG, PNG or WEBP image.")
    contents = await image.read(8 * 1024 * 1024 + 1)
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
            if uploaded_image.format != formats[mime]:
                raise HTTPException(status_code=400, detail="The file contents do not match the selected image type.")
            uploaded_image.verify()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise HTTPException(status_code=400, detail="The uploaded image is invalid or unreadable.")
    return contents, mime


def detect_clusters(reports: list[dict], radius_m: float = 650.0, min_points: int = 2) -> list[dict]:
    """Group nearby reports into spatial hotspot clusters using Haversine reachability."""
    n = len(reports)
    visited = [False] * n
    clusters = []
    for i in range(n):
        if visited[i]:
            continue
        queue = [i]
        visited[i] = True
        group = []
        while queue:
            cur = queue.pop(0)
            group.append(reports[cur])
            for j in range(n):
                if not visited[j]:
                    d = haversine_m((reports[cur]["lat"], reports[cur]["lng"]), (reports[j]["lat"], reports[j]["lng"]))
                    if d <= radius_m:
                        visited[j] = True
                        queue.append(j)
        if len(group) >= min_points:
            clusters.append({
                "id": f"HZ-{len(clusters) + 1}",
                "ward": group[0].get("ward", "Ward G/North · Dadar"),
                "count": len(group),
                "open_count": sum(1 for item in group if item["status"] != "collected"),
                "lat": round(sum(item["lat"] for item in group) / len(group), 5),
                "lng": round(sum(item["lng"] for item in group) / len(group), 5),
            })
    return clusters


def two_opt_tour(depot: dict, stops: list[dict]) -> list[dict]:
    if len(stops) <= 2:
        return stops
    # Start from nearest-neighbour order
    remaining = list(stops)
    ordered = []
    current = depot
    while remaining:
        nearest = min(remaining, key=lambda r: haversine_m((current["lat"], current["lng"]), (r["lat"], r["lng"])))
        ordered.append(nearest)
        remaining.remove(nearest)
        current = nearest
    # Improve tour using 2-opt swaps
    def tour_len(seq: list[dict]) -> float:
        pts = [depot] + seq + [depot]
        return sum(haversine_m((a["lat"], a["lng"]), (b["lat"], b["lng"])) for a, b in zip(pts, pts[1:]))

    best = ordered
    best_dist = tour_len(best)
    improved = True
    while improved:
        improved = False
        for i in range(len(best) - 1):
            for j in range(i + 1, len(best)):
                candidate = best[:i] + best[i:j + 1][::-1] + best[j + 1:]
                d = tour_len(candidate)
                if d + 1e-6 < best_dist:
                    best, best_dist, improved = candidate, d, True
    return best


def ortools_tour(depot: dict, stops: list[dict]) -> list[dict] | None:
    """Use the PFA project's single-vehicle TSP approach when OR-Tools is installed."""
    if len(stops) < 3:
        return None
    try:
        from ortools.constraint_solver import pywrapcp, routing_enums_pb2
    except ImportError:
        return None
    locations = [depot] + stops
    manager = pywrapcp.RoutingIndexManager(len(locations), 1, 0)
    routing = pywrapcp.RoutingModel(manager)

    def distance_callback(from_index: int, to_index: int) -> int:
        origin = locations[manager.IndexToNode(from_index)]
        destination = locations[manager.IndexToNode(to_index)]
        return int(haversine_m((origin["lat"], origin["lng"]), (destination["lat"], destination["lng"])))

    callback_index = routing.RegisterTransitCallback(distance_callback)
    routing.SetArcCostEvaluatorOfAllVehicles(callback_index)
    params = pywrapcp.DefaultRoutingSearchParameters()
    params.first_solution_strategy = routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    params.local_search_metaheuristic = routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    params.time_limit.seconds = 2
    solution = routing.SolveWithParameters(params)
    if not solution:
        return None
    ordered = []
    index = routing.Start(0)
    while not routing.IsEnd(index):
        node = manager.IndexToNode(index)
        if node:
            ordered.append(stops[node - 1])
        index = solution.Value(routing.NextVar(index))
    return ordered


def fetch_osrm_route(route_points: list[dict]) -> dict | None:
    if len(route_points) < 2:
        return None
    coords = ";".join(f"{pt['lng']},{pt['lat']}" for pt in route_points[:25])
    url = f"https://router.project-osrm.org/route/v1/driving/{coords}?geometries=geojson&overview=full"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "SwachhChain/1.0"})
        with urllib.request.urlopen(req, timeout=2.5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        routes = data.get("routes") or []
        if not routes:
            return None
        top = routes[0]
        geometry = [[lat, lng] for lng, lat in top["geometry"]["coordinates"]]
        return {
            "geometry": geometry,
            "distance_m": float(top["distance"]),
            "duration_min": max(1, round(float(top["duration"]) / 60)),
        }
    except Exception:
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
    return {
        "status": "ok",
        "database": "sqlite",
        "local_model_checkpoint": classifier_checkpoint_exists(),
        "api_key_required": False,
    }


def classifier_checkpoint_exists() -> bool:
    return (ROOT / "models" / "waste_classifier" / "best_model.pth").is_file()


@app.get("/api/model/info")
def get_model_info() -> dict:
    return model_info()


@app.get("/api/sensors")
def get_sensor_feed() -> dict:
    bins = simulated_sensor_readings()
    return {
        "mode": "simulated IoT demo feed · adapted from PFA simulator",
        "hardware_connected": False,
        "updated_at": utc_now(),
        "bin_count": len(bins),
        "critical_count": sum(1 for item in bins if item["status"] == "critical"),
        "pickup_count": sum(1 for item in bins if item["pickup_required"]),
        "bins": bins,
    }


@app.get("/api/taco/summary")
def get_taco_summary() -> dict:
    try:
        return taco_summary()
    except (OSError, json.JSONDecodeError) as error:
        raise HTTPException(status_code=503, detail=f"TACO annotations unavailable: {error}") from error


@app.get("/api/taco/samples")
def get_taco_samples(limit: int = Query(default=10, ge=1, le=24)) -> dict:
    try:
        return {"samples": taco_samples(limit)}
    except (OSError, json.JSONDecodeError) as error:
        raise HTTPException(status_code=503, detail=f"TACO annotations unavailable: {error}") from error


@app.get("/api/taco/model-info")
def get_taco_model_info() -> dict:
    return taco_detector.info()


@app.get("/api/taco/guide")
def get_taco_training_guide() -> FileResponse:
    guide_path = ROOT.parent / "TACO_KAGGLE_GUIDE.md"
    if not guide_path.is_file():
        raise HTTPException(status_code=404, detail="TACO Kaggle guide is not bundled.")
    return FileResponse(guide_path, media_type="text/markdown", filename="TACO_KAGGLE_GUIDE.md")


@app.post("/api/taco/predict")
async def predict_taco_litter(image: UploadFile = File(...)) -> dict:
    contents, _ = await read_image_upload(image)
    try:
        return await asyncio.to_thread(taco_detector.predict, contents)
    except (RuntimeError, FileNotFoundError) as error:
        raise HTTPException(status_code=503, detail=str(error)) from error


@app.post("/api/model/predict")
async def demo_model_predict(image: UploadFile = File(...)) -> dict:
    contents, _ = await read_image_upload(image)
    try:
        result = await asyncio.to_thread(classify_image, contents)
        return {"prediction": result, "model": model_info()}
    except (RuntimeError, FileNotFoundError) as error:
        raise HTTPException(status_code=503, detail=str(error)) from error


@app.get("/api/reports")
def list_reports(status: str | None = None) -> list[dict]:
    if status is not None and status != "" and status not in VALID_STATUSES:
        raise HTTPException(status_code=422, detail="Status must be reported, verified or collected.")
    with db_session() as db:
        if status:
            rows = db.execute("SELECT * FROM reports WHERE status = ? ORDER BY created_at DESC", (status,)).fetchall()
        else:
            rows = db.execute("SELECT * FROM reports ORDER BY created_at DESC").fetchall()
        return [row_to_report(row) for row in rows]


@app.get("/api/reports/{report_id}")
def get_report(report_id: str) -> dict:
    with db_session() as db:
        row = db.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Report not found.")
        blocks = [
            dict(b)
            for b in db.execute(
                "SELECT * FROM ledger WHERE report_id = ? ORDER BY id", (report_id,)
            ).fetchall()
        ]
        passport_row = db.execute("SELECT * FROM waste_passports WHERE report_id = ?", (report_id,)).fetchone()
    passport = dict(passport_row) if passport_row else None
    if passport is not None:
        passport["is_simulated"] = bool(passport.get("is_simulated", 0))
    return {"report": row_to_report(row), "ledger_blocks": blocks, "passport": passport}


@app.post("/api/reports")
async def create_report(
    image: UploadFile = File(...),
    lat: float = Form(...),
    lng: float = Form(...),
    volume_l: float = Form(0.0),
    citizen: str = Form("Meena Shah"),
    description: str = Form(""),
    selected_category: str = Form(""),
) -> dict:
    if not (math.isfinite(lat) and math.isfinite(lng) and -90 <= lat <= 90 and -180 <= lng <= 180):
        raise HTTPException(status_code=422, detail="Latitude or longitude is out of range.")
    if not (math.isfinite(volume_l) and 0 <= volume_l <= 500):
        raise HTTPException(status_code=422, detail="Volume estimate must be between 0 and 500 litres.")
    contents, mime = await read_image_upload(image)
    try:
        prediction = await asyncio.to_thread(classify_image, contents)
    except (RuntimeError, FileNotFoundError) as error:
        raise HTTPException(status_code=503, detail=f"Local classifier unavailable: {error}") from error
    predicted_category = prediction["category"]
    category = clean_category(selected_category) if selected_category else predicted_category
    confidence = prediction["confidence"]
    source = prediction["source"]
    if selected_category and category != predicted_category:
        source += f" · citizen override from {predicted_category}"
    status = "reported"

    safe_ext = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}[mime]
    filename = f"{uuid.uuid4().hex}{safe_ext}"
    upload_path = UPLOAD_DIR / filename
    report_id = f"SC-{uuid.uuid4().hex[:8].upper()}"
    name = citizen.strip()[:80] or "Anonymous citizen"
    now = utc_now()
    img_hash = hashlib.sha256(contents).hexdigest()
    img_dhash = compute_dhash(contents)
    ward = ward_for_coords(lat, lng)
    priority = compute_priority(category, volume_l)
    upload_path.write_bytes(contents)
    try:
        with db_session(immediate=True) as db:
            dup = db.execute("SELECT id FROM reports WHERE image_sha256 = ?", (img_hash,)).fetchone()
            if dup:
                raise HTTPException(
                    status_code=409,
                    detail=f"Duplicate photo detected (already submitted in {dup['id']}). Capture a fresh photo.",
                )
            existing = [dict(r) for r in db.execute("SELECT id, image_dhash, cleanup_image_dhash FROM reports").fetchall()]
            near_id, near_dist = find_near_duplicate(img_dhash, existing)
            sub_flags = []
            sub_risk = 0
            sub_audit = "clear"
            earned_now = 2
            if near_id is not None:
                sub_risk = 45
                sub_audit = "audit_hold"
                earned_now = 0
                sub_flags.append({
                    "signal": "near_duplicate_submission",
                    "severity": "high",
                    "detail": f"Photo visually matches prior evidence in {near_id} (dHash distance {near_dist}/64). Held for review.",
                })
            db.execute(
                """INSERT INTO reports
                   (id, citizen, category, confidence, classification_source, volume_l, lat, lng, status, description,
                    image_url, image_sha256, image_dhash, risk_score, risk_flags_json, audit_status, ward, priority, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    report_id,
                    name,
                    category,
                    confidence,
                    source,
                    volume_l,
                    lat,
                    lng,
                    status,
                    description[:500],
                    f"/uploads/{filename}",
                    img_hash,
                    img_dhash,
                    sub_risk,
                    json.dumps(sub_flags),
                    sub_audit,
                    ward,
                    priority,
                    now,
                ),
            )
            db.execute(
                "INSERT INTO credits(citizen, points) VALUES (?, ?) ON CONFLICT(citizen) DO UPDATE SET points = points + ?",
                (name, earned_now, earned_now),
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
                    "ward": ward,
                    "priority": priority,
                    "volume_l": volume_l,
                    "description": description[:500],
                    "image_sha256": img_hash,
                    "image_dhash": img_dhash,
                    "audit_status": sub_audit,
                    "model_probabilities": prediction["probabilities"],
                },
            )
            row = db.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
            credits = db.execute("SELECT points FROM credits WHERE citizen = ?", (name,)).fetchone()["points"]
    except Exception:
        upload_path.unlink(missing_ok=True)
        raise
    return {
        "report": row_to_report(row),
        "prediction": prediction,
        "credits_earned": earned_now,
        "pending_credits": 8,
        "credit_balance": credits,
    }


def _issue_waste_passport(
    db: sqlite3.Connection,
    report_id: str,
    category: str,
    ward: str,
    facility_name: str,
    incoming_kg: float,
    is_simulated: bool = False,
) -> dict:
    existing = db.execute("SELECT * FROM waste_passports WHERE report_id = ?", (report_id,)).fetchone()
    if existing:
        out = dict(existing)
        out["is_simulated"] = bool(out.get("is_simulated", 0))
        return out
    passport_id = f"WP-2026-{uuid.uuid4().hex[:6].upper()}"
    now = utc_now()
    db.execute(
        """INSERT INTO waste_passports
           (passport_id, report_id, category, ward, facility_name, incoming_kg, status, created_at, is_simulated)
           VALUES (?, ?, ?, ?, ?, ?, 'in_transit', ?, ?)""",
        (passport_id, report_id, category, ward, facility_name, round(incoming_kg, 1), now, 1 if is_simulated else 0),
    )
    append_ledger(
        db,
        "passport_issued",
        report_id,
        {"passport_id": passport_id, "facility": facility_name, "incoming_kg": round(incoming_kg, 1)},
    )
    row = db.execute("SELECT * FROM waste_passports WHERE passport_id = ?", (passport_id,)).fetchone()
    out = dict(row)
    out["is_simulated"] = bool(out.get("is_simulated", 0))
    return out


def _complete_collection(
    db: sqlite3.Connection,
    row: sqlite3.Row,
    collector: str,
    recovery_destination: str | None = None,
    cleanup_url: str | None = None,
    cleanup_hash: str | None = None,
    cleanup_dhash: str | None = None,
    claimed_kg: float | None = None,
    collector_lat: float | None = None,
    collector_lng: float | None = None,
) -> tuple[dict, dict | None]:
    destination = (recovery_destination or "").strip()[:80] or RECOVERY_DESTINATIONS.get(row["category"], "Dry Waste Recovery")
    prior = [dict(r) for r in db.execute("SELECT id, image_dhash, cleanup_image_dhash, collector, dispute_count FROM reports").fetchall()]
    contractor_disputes = sum(int(r.get("dispute_count") or 0) for r in prior if r.get("collector") == collector)
    now = utc_now()
    risk = evaluate_claim_risk(
        report=dict(row),
        claimed_kg=claimed_kg,
        collector_lat=collector_lat,
        collector_lng=collector_lng,
        cleanup_dhash=cleanup_dhash,
        prior_reports=prior,
        contractor_disputes=contractor_disputes,
        collected_at_iso=now,
    )
    audit_status = risk["audit_status"]
    db.execute(
        """UPDATE reports
           SET status = 'collected', collector = ?, recovery_destination = ?,
               cleanup_image_url = COALESCE(?, cleanup_image_url),
               cleanup_image_sha256 = COALESCE(?, cleanup_image_sha256),
               cleanup_image_dhash = COALESCE(?, cleanup_image_dhash),
               claimed_kg = COALESCE(?, claimed_kg),
               collector_lat = COALESCE(?, collector_lat),
               collector_lng = COALESCE(?, collector_lng),
               gps_distance_m = COALESCE(?, gps_distance_m),
               risk_score = ?,
               risk_flags_json = ?,
               audit_status = ?
           WHERE id = ?""",
        (
            collector,
            destination,
            cleanup_url,
            cleanup_hash,
            cleanup_dhash,
            claimed_kg,
            collector_lat,
            collector_lng,
            risk["gps_distance_m"],
            risk["risk_score"],
            json.dumps(risk["flags"]),
            audit_status,
            row["id"],
        ),
    )
    payload = {
        "collector": collector,
        "recovery_destination": destination,
        "risk_score": risk["risk_score"],
        "audit_status": audit_status,
    }
    if claimed_kg is not None:
        payload["claimed_kg"] = round(claimed_kg, 1)
    if cleanup_hash:
        payload["cleanup_image_sha256"] = cleanup_hash

    passport = None
    if audit_status == "audit_hold":
        payload["flags"] = [f["signal"] for f in risk["flags"]]
        append_ledger(db, "claim_flagged_for_audit", row["id"], payload)
    else:
        db.execute(
            "INSERT INTO credits(citizen, points) VALUES (?, 8) ON CONFLICT(citizen) DO UPDATE SET points = points + 8",
            (row["citizen"],),
        )
        append_ledger(db, "waste_collected", row["id"], payload)
        incoming = claimed_kg if claimed_kg is not None else max(2.0, float(row["volume_l"] or 12.0) * KG_PER_L.get(row["category"], 0.3))
        passport = _issue_waste_passport(
            db,
            row["id"],
            row["category"],
            row["ward"],
            destination,
            incoming,
            is_simulated=bool(row["is_simulated"]),
        )
    return risk, passport


@app.patch("/api/reports/{report_id}/status")
def update_status(report_id: str, body: dict) -> dict:
    next_status = body.get("status")
    if next_status not in VALID_STATUSES:
        raise HTTPException(status_code=422, detail="Status must be reported, verified or collected.")
    with db_session(immediate=True) as db:
        row = db.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Report not found.")
        current = row["status"]
        if next_status != current and STATUS_NEXT.get(current) != next_status:
            raise HTTPException(status_code=409, detail=f"Invalid handover: {current} → {next_status}.")
        if next_status != current:
            collector = str(body.get("collector") or "Ravi Kumar")[:80]
            if next_status == "verified":
                db.execute("UPDATE reports SET status = ?, collector = ? WHERE id = ?", (next_status, collector, report_id))
                append_ledger(db, "report_verified", report_id, {"collector": collector})
            else:
                _complete_collection(db, row, collector, body.get("recovery_destination"))
        updated = db.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
        return row_to_report(updated)


@app.post("/api/reports/{report_id}/collect")
async def collect_with_proof(
    report_id: str,
    collector: str = Form("Ravi Kumar"),
    recovery_destination: str = Form(""),
    claimed_kg: float | None = Form(None),
    collector_lat: float | None = Form(None),
    collector_lng: float | None = Form(None),
    image: UploadFile | None = File(None),
) -> dict:
    if claimed_kg is not None and not (math.isfinite(claimed_kg) and 0 <= claimed_kg <= 2000):
        raise HTTPException(status_code=422, detail="Claimed kg must be between 0 and 2000.")
    if collector_lat is not None and not (math.isfinite(collector_lat) and -90 <= collector_lat <= 90):
        raise HTTPException(status_code=422, detail="Collector latitude is out of range.")
    if collector_lng is not None and not (math.isfinite(collector_lng) and -180 <= collector_lng <= 180):
        raise HTTPException(status_code=422, detail="Collector longitude is out of range.")
    cleanup_bytes = None
    cleanup_mime = None
    if image is not None and (image.filename or image.content_type):
        cleanup_bytes, cleanup_mime = await read_image_upload(image)
    cleanup_path = None
    cleanup_url = None
    cleanup_hash = None
    cleanup_dhash = None
    if cleanup_bytes is not None and cleanup_mime is not None:
        safe_ext = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}[cleanup_mime]
        filename = f"cleanup-{uuid.uuid4().hex}{safe_ext}"
        cleanup_path = UPLOAD_DIR / filename
        cleanup_url = f"/uploads/{filename}"
        cleanup_hash = hashlib.sha256(cleanup_bytes).hexdigest()
        cleanup_dhash = compute_dhash(cleanup_bytes)
        cleanup_path.write_bytes(cleanup_bytes)
    try:
        with db_session(immediate=True) as db:
            row = db.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Report not found.")
            if row["status"] != "verified":
                raise HTTPException(status_code=409, detail=f"Report must be verified before collection (current: {row['status']}).")
            risk, passport = _complete_collection(
                db,
                row,
                collector.strip()[:80] or "Ravi Kumar",
                recovery_destination,
                cleanup_url,
                cleanup_hash,
                cleanup_dhash,
                claimed_kg,
                collector_lat,
                collector_lng,
            )
            updated = db.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
            result = row_to_report(updated)
            result["risk"] = risk
            result["passport"] = passport
            return result
    except Exception:
        if cleanup_path is not None:
            cleanup_path.unlink(missing_ok=True)
        raise


@app.post("/api/reports/{report_id}/confirm")
def confirm_cleanup(report_id: str) -> dict:
    with db_session(immediate=True) as db:
        row = db.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Report not found.")
        if row["status"] != "collected":
            raise HTTPException(status_code=409, detail="Report must be collected before citizen confirmation.")
        if not row["citizen_confirmed"]:
            db.execute("UPDATE reports SET citizen_confirmed = 1 WHERE id = ?", (report_id,))
            db.execute(
                "INSERT INTO credits(citizen, points) VALUES (?, 2) ON CONFLICT(citizen) DO UPDATE SET points = points + 2",
                (row["citizen"],),
            )
            append_ledger(db, "citizen_confirmed", report_id, {"citizen": row["citizen"], "bonus_credits": 2})
        updated = db.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
        credits = db.execute("SELECT points FROM credits WHERE citizen = ?", (row["citizen"],)).fetchone()
        return {"report": row_to_report(updated), "credit_balance": credits["points"] if credits else 0}


@app.get("/api/dashboard")
def dashboard() -> dict:
    with db_session() as db:
        all_rows = [row_to_report(row) for row in db.execute("SELECT * FROM reports ORDER BY created_at DESC").fetchall()]
        credits_rows = [dict(row) for row in db.execute("SELECT citizen, points FROM credits ORDER BY points DESC LIMIT 5").fetchall()]
        meena_credits = db.execute("SELECT points FROM credits WHERE citizen = ?", ("Meena Shah",)).fetchone()
        passports = [dict(row) for row in db.execute("SELECT * FROM waste_passports").fetchall()]
    total = len(all_rows)
    collected_items = [r for r in all_rows if r["status"] == "collected"]
    collected = len(collected_items)
    collected_volume = sum(float(r.get("volume_l") or 0) for r in collected_items)
    diverted_kg = sum(float(r.get("volume_l") or 0) * KG_PER_L.get(r["category"], 0.3) for r in collected_items)
    co2_avoided_kg = sum(float(r.get("volume_l") or 0) * CO2_KG_PER_L.get(r["category"], 0.3) for r in collected_items)
    status_counts: dict[str, int] = {}
    categories: dict[str, int] = {}
    circular_streams: dict[str, int] = {}
    ward_stats: dict[str, dict] = {}
    for r in all_rows:
        status_counts[r["status"]] = status_counts.get(r["status"], 0) + 1
        categories[r["category"]] = categories.get(r["category"], 0) + 1
        if r["status"] == "collected":
            dest = r.get("recovery_destination") or RECOVERY_DESTINATIONS.get(r["category"], "Dry Waste Recovery")
            circular_streams[dest] = circular_streams.get(dest, 0) + 1
        ward = r.get("ward") or "Ward G/North · Dadar"
        w = ward_stats.setdefault(ward, {"ward": ward, "total": 0, "collected": 0, "open": 0})
        w["total"] += 1
        if r["status"] == "collected":
            w["collected"] += 1
        else:
            w["open"] += 1
    ward_scores = sorted(
        [
            {
                **w,
                "score": round((w["collected"] * 100 / w["total"]) if w["total"] else 100),
            }
            for w in ward_stats.values()
        ],
        key=lambda x: (-x["score"], x["open"]),
    )
    clusters = detect_clusters(all_rows)
    points = meena_credits["points"] if meena_credits else 0
    monsoon = predict_monsoon_risk(all_rows, 45.0)
    segregation = compute_segregation_scores(all_rows, credits_rows)
    verified_passports = [p for p in passports if p["status"] == "received_verified"]
    return {
        "total_reports": total,
        "awaiting_pickup": status_counts.get("reported", 0),
        "verified": status_counts.get("verified", 0),
        "collected": collected,
        "verified_cleanups": sum(1 for r in collected_items if r.get("citizen_confirmed")),
        "high_priority_open": sum(1 for r in all_rows if r["status"] != "collected" and r.get("priority") == "high"),
        "audit_hold_count": sum(1 for r in all_rows if r.get("audit_status") == "audit_hold"),
        "passports_total": len(passports),
        "passports_verified": len(verified_passports),
        "total_recovered_kg": round(sum(float(p.get("outgoing_kg") or 0) for p in verified_passports), 1),
        "collected_volume_l": round(collected_volume, 1),
        "diverted_kg": round(diverted_kg, 1),
        "co2_avoided_kg": round(co2_avoided_kg, 1),
        "status_counts": status_counts,
        "diversion_rate": round(collected * 100 / total) if total else 0,
        "citizen_credits": points,
        "citizen_level": citizen_level(points),
        "leaderboard": credits_rows,
        "segregation_leaderboard": segregation,
        "categories": categories,
        "circular_streams": circular_streams,
        "ward_scores": ward_scores,
        "clusters": clusters,
        "monsoon": monsoon,
        "recent_reports": all_rows[:6],
    }


@app.get("/api/fraud/overview")
def fraud_overview() -> dict:
    with db_session() as db:
        all_rows = [row_to_report(row) for row in db.execute("SELECT * FROM reports ORDER BY created_at DESC").fetchall()]
    audit_queue = [
        r for r in all_rows
        if r.get("audit_status") == "audit_hold" or int(r.get("dispute_count") or 0) > 0 or int(r.get("risk_score") or 0) >= 20
    ]
    contractors = compute_contractor_profiles(all_rows)
    return {
        "summary": {
            "total_evaluated": len([r for r in all_rows if r.get("collector")]),
            "audit_holds": sum(1 for r in all_rows if r.get("audit_status") == "audit_hold"),
            "disputed": sum(1 for r in all_rows if int(r.get("dispute_count") or 0) > 0),
            "approved": sum(1 for r in all_rows if r.get("audit_status") == "audit_approved"),
        },
        "contractors": contractors,
        "audit_queue": audit_queue,
    }


class AuditDecisionRequest(BaseModel):
    decision: str
    auditor: str = "Municipal Auditor"
    note: str = ""


@app.post("/api/reports/{report_id}/audit")
def resolve_audit(report_id: str, body: AuditDecisionRequest) -> dict:
    decision = body.decision.strip().lower()
    if decision not in ("approve", "reject"):
        raise HTTPException(status_code=422, detail="Decision must be 'approve' or 'reject'.")
    auditor = body.auditor.strip()[:80] or "Municipal Auditor"
    with db_session(immediate=True) as db:
        row = db.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Report not found.")
        passport = None
        if decision == "approve":
            db.execute("UPDATE reports SET audit_status = 'audit_approved' WHERE id = ?", (report_id,))
            if row["status"] == "collected":
                db.execute(
                    "INSERT INTO credits(citizen, points) VALUES (?, 8) ON CONFLICT(citizen) DO UPDATE SET points = points + 8",
                    (row["citizen"],),
                )
                incoming = row["claimed_kg"] if row["claimed_kg"] is not None else max(2.0, float(row["volume_l"] or 12.0) * KG_PER_L.get(row["category"], 0.3))
                dest = row["recovery_destination"] or RECOVERY_DESTINATIONS.get(row["category"], "Dry Waste Recovery")
                passport = _issue_waste_passport(db, report_id, row["category"], row["ward"], dest, incoming, is_simulated=bool(row["is_simulated"]))
            append_ledger(db, "audit_approved", report_id, {"auditor": auditor, "note": body.note[:200]})
        else:
            db.execute(
                "UPDATE reports SET audit_status = 'audit_rejected', status = 'reported', collector = NULL WHERE id = ?",
                (report_id,),
            )
            append_ledger(db, "audit_rejected", report_id, {"auditor": auditor, "note": body.note[:200]})
        updated = db.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
    return {"report": row_to_report(updated), "passport": passport}


class DisputeRequest(BaseModel):
    resident: str = "Nearby Resident"
    reason: str = "Waste still present at reported spot"


@app.post("/api/reports/{report_id}/dispute")
def dispute_cleanup(report_id: str, body: DisputeRequest) -> dict:
    with db_session(immediate=True) as db:
        row = db.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Report not found.")
        if row["status"] != "collected":
            raise HTTPException(status_code=409, detail="Only collected reports can be disputed.")
        new_disputes = int(row["dispute_count"] or 0) + 1
        flags = json.loads(row["risk_flags_json"] or "[]")
        flags.append({
            "signal": "community_dispute",
            "severity": "high",
            "detail": f"{body.resident.strip()[:60] or 'Resident'}: {body.reason.strip()[:160]}",
        })
        new_risk = min(100, int(row["risk_score"] or 0) + 25)
        db.execute(
            """UPDATE reports
               SET dispute_count = ?, dispute_reason = ?, risk_score = ?, risk_flags_json = ?, audit_status = 'audit_hold'
               WHERE id = ?""",
            (new_disputes, body.reason.strip()[:200], new_risk, json.dumps(flags), report_id),
        )
        append_ledger(db, "cleanup_disputed", report_id, {"resident": body.resident[:60], "reason": body.reason[:160], "dispute_count": new_disputes})
        updated = db.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
    return {"report": row_to_report(updated)}


@app.get("/api/passports")
def list_passports() -> dict:
    with db_session() as db:
        rows = [dict(r) for r in db.execute("SELECT * FROM waste_passports ORDER BY created_at DESC").fetchall()]
    for r in rows:
        r["is_simulated"] = bool(r.get("is_simulated", 0))
    verified = [r for r in rows if r["status"] == "received_verified"]
    total_in = sum(float(r["incoming_kg"]) for r in verified)
    total_out = sum(float(r["outgoing_kg"] or 0) for r in verified)
    avg_loss = round(max(0.0, (total_in - total_out) / total_in * 100), 1) if total_in > 0 else 0.0
    return {
        "summary": {
            "total_batches": len(rows),
            "in_transit": sum(1 for r in rows if r["status"] != "received_verified"),
            "verified_batches": len(verified),
            "total_incoming_kg": round(sum(float(r["incoming_kg"]) for r in rows), 1),
            "total_recovered_kg": round(total_out, 1),
            "avg_loss_pct": avg_loss,
        },
        "passports": rows,
    }


class FacilityReceiptRequest(BaseModel):
    outgoing_kg: float
    verifier: str = "Dadar MRF Supervisor"
    notes: str = "Sorted and weighed at receiving facility"


@app.post("/api/passports/{passport_id}/receive")
def confirm_facility_receipt(passport_id: str, body: FacilityReceiptRequest) -> dict:
    if not (math.isfinite(body.outgoing_kg) and 0 <= body.outgoing_kg <= 2000):
        raise HTTPException(status_code=422, detail="Outgoing weight must be between 0 and 2000 kg.")
    with db_session(immediate=True) as db:
        row = db.execute("SELECT * FROM waste_passports WHERE passport_id = ?", (passport_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Waste Passport not found.")
        incoming = max(0.1, float(row["incoming_kg"]))
        outgoing = min(incoming, float(body.outgoing_kg))
        loss_pct = round(max(0.0, (incoming - outgoing) / incoming * 100), 1)
        now = utc_now()
        db.execute(
            """UPDATE waste_passports
               SET outgoing_kg = ?, processing_loss_pct = ?, status = 'received_verified',
                   verified_by = ?, facility_notes = ?, received_at = ?
               WHERE passport_id = ?""",
            (round(outgoing, 1), loss_pct, body.verifier.strip()[:80], body.notes.strip()[:200], now, passport_id),
        )
        append_ledger(
            db,
            "facility_confirmed",
            row["report_id"],
            {
                "passport_id": passport_id,
                "facility": row["facility_name"],
                "incoming_kg": round(incoming, 1),
                "outgoing_kg": round(outgoing, 1),
                "loss_pct": loss_pct,
                "verifier": body.verifier.strip()[:80],
            },
        )
        updated = db.execute("SELECT * FROM waste_passports WHERE passport_id = ?", (passport_id,)).fetchone()
    out = dict(updated)
    out["is_simulated"] = bool(out.get("is_simulated", 0))
    return {"passport": out}


@app.get("/api/risk/monsoon")
def monsoon_risk(rainfall_mm: float = 45.0) -> dict:
    if not (math.isfinite(rainfall_mm) and 0 <= rainfall_mm <= 300):
        raise HTTPException(status_code=422, detail="Rainfall must be between 0 and 300 mm.")
    with db_session() as db:
        all_rows = [row_to_report(row) for row in db.execute("SELECT * FROM reports").fetchall()]
    return predict_monsoon_risk(all_rows, rainfall_mm)


@app.post("/api/demo/ghost-pickup")
def simulate_ghost_pickup() -> dict:
    """Controlled judge-facing simulated ghost-pickup scenario (explicitly marked simulated)."""
    report_id = f"SIM-GH-{uuid.uuid4().hex[:4].upper()}"
    now = utc_now()
    with db_session(immediate=True) as db:
        # Use an existing dHash from SC-1001 or deterministic sample hash to demonstrate near-duplicate detection
        sample = db.execute("SELECT image_dhash FROM reports WHERE image_dhash IS NOT NULL LIMIT 1").fetchone()
        dup_dhash = sample["image_dhash"] if sample else "f0e0c0c080800000"
        if not sample:
            db.execute("UPDATE reports SET image_dhash = ? WHERE id = 'SC-1001'", (dup_dhash,))
        db.execute(
            """INSERT INTO reports
               (id, citizen, category, confidence, classification_source, volume_l, lat, lng, status, description,
                image_dhash, ward, priority, created_at, collector, is_simulated)
               VALUES (?, 'Meena Shah', 'Plastic', 0.92, 'simulated demo', 18.0, 19.0188, 72.8432, 'verified',
                       '[SIMULATED] Ghost-pickup test · Dadar Market', ?, 'Ward G/North · Dadar', 'medium', ?, 'Contractor B (Demo)', 1)""",
            (report_id, dup_dhash, now),
        )
        append_ledger(db, "report_submitted", report_id, {"category": "Plastic", "simulated": True})
        row = db.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
        risk, passport = _complete_collection(
            db,
            row,
            "Contractor B (Demo)",
            "MRF / Plastic Recycler",
            cleanup_dhash=dup_dhash,
            claimed_kg=500.0,
            collector_lat=19.0315,
            collector_lng=72.8510,
        )
        updated = db.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
    return {"simulated": True, "scenario": "ghost_pickup", "report": row_to_report(updated), "risk": risk, "passport": passport}


@app.post("/api/demo/legitimate-pickup")
def simulate_legitimate_pickup() -> dict:
    """Contrast judge-facing simulated legitimate pickup -> Waste Passport -> facility confirmation."""
    report_id = f"SIM-OK-{uuid.uuid4().hex[:4].upper()}"
    now = utc_now()
    unique_dhash = uuid.uuid4().hex[:16]
    with db_session(immediate=True) as db:
        db.execute(
            """INSERT INTO reports
               (id, citizen, category, confidence, classification_source, volume_l, lat, lng, status, description,
                image_dhash, ward, priority, created_at, collector, is_simulated)
               VALUES (?, 'Aarav Verma', 'Plastic', 0.96, 'simulated demo', 28.0, 19.0442, 72.8398, 'verified',
                       '[SIMULATED] Verified cleanup · Bandra Reclamation', ?, 'Ward H/West · Bandra', 'medium', ?, 'Ravi Kumar', 1)""",
            (report_id, uuid.uuid4().hex[:16], now),
        )
        append_ledger(db, "report_submitted", report_id, {"category": "Plastic", "simulated": True})
        row = db.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
        risk, passport = _complete_collection(
            db,
            row,
            "Ravi Kumar",
            "MRF / Plastic Recycler",
            cleanup_dhash=unique_dhash,
            claimed_kg=14.5,
            collector_lat=19.0443,
            collector_lng=72.8399,
        )
        if passport:
            outgoing = 13.4
            loss_pct = round((14.5 - outgoing) / 14.5 * 100, 1)
            db.execute(
                """UPDATE waste_passports
                   SET outgoing_kg = ?, processing_loss_pct = ?, status = 'received_verified',
                       verified_by = 'Bandra MRF Gate', facility_notes = '[SIMULATED] Baled & weighed at MRF.', received_at = ?
                   WHERE passport_id = ?""",
                (outgoing, loss_pct, utc_now(), passport["passport_id"]),
            )
            append_ledger(
                db,
                "facility_confirmed",
                report_id,
                {"passport_id": passport["passport_id"], "outgoing_kg": outgoing, "loss_pct": loss_pct, "simulated": True},
            )
            passport_row = db.execute("SELECT * FROM waste_passports WHERE passport_id = ?", (passport["passport_id"],)).fetchone()
            passport = dict(passport_row)
            passport["is_simulated"] = bool(passport.get("is_simulated", 0))
        updated = db.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
    return {"simulated": True, "scenario": "legitimate_pickup", "report": row_to_report(updated), "risk": risk, "passport": passport}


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


class OptimizeRouteRequest(BaseModel):
    report_ids: list[str] | None = None


@app.post("/api/routes/optimize")
def optimize_route(body: OptimizeRouteRequest | None = None) -> dict:
    requested_ids = body.report_ids if body is not None else None
    with db_session() as db:
        if requested_ids is not None:
            if not requested_ids:
                rows = []
            else:
                placeholders = ",".join("?" for _ in requested_ids)
                rows = db.execute(
                    f"SELECT * FROM reports WHERE id IN ({placeholders}) AND status != 'collected'",
                    tuple(requested_ids),
                ).fetchall()
        else:
            rows = db.execute("SELECT * FROM reports WHERE status != 'collected' ORDER BY created_at").fetchall()
    report_stops = [{**row_to_report(row), "stop_type": "report"} for row in rows]
    sensor_stops = [
        {**sensor, "stop_type": "sensor", "category": sensor["stream"]}
        for sensor in simulated_sensor_readings()
        if sensor["pickup_required"] and (requested_ids is None or sensor["id"] in requested_ids)
    ]
    remaining = report_stops + sensor_stops
    depot = {"id": "depot", "lat": 19.0176, "lng": 72.8562, "name": "G/North Ward Depot · Dadar"}
    original = [depot] + remaining + ([depot] if remaining else [])
    baseline_m = sum(haversine_m((a["lat"], a["lng"]), (b["lat"], b["lng"])) for a, b in zip(original, original[1:]))
    ordered = ortools_tour(depot, remaining)
    planner = "OR-Tools single-vehicle TSP"
    if ordered is None:
        ordered = two_opt_tour(depot, remaining)
        planner = "2-opt TSP fallback"
    route_points = [depot] + ordered + ([depot] if ordered else [])
    straight_m = sum(haversine_m((a["lat"], a["lng"]), (b["lat"], b["lng"])) for a, b in zip(route_points, route_points[1:]))
    osrm = fetch_osrm_route(route_points) if ordered else None
    total_m = osrm["distance_m"] if osrm else straight_m
    saved_km = max(0.0, (baseline_m - straight_m) / 1000)
    return {
        "stops": route_points,
        "report_ids": [stop["id"] for stop in ordered if stop["stop_type"] == "report"],
        "sensor_ids": [stop["id"] for stop in ordered if stop["stop_type"] == "sensor"],
        "stop_ids": [stop["id"] for stop in ordered],
        "geometry": osrm["geometry"] if osrm else [[pt["lat"], pt["lng"]] for pt in route_points],
        "distance_km": round(total_m / 1000, 2),
        "baseline_km": round(baseline_m / 1000, 2),
        "duration_min": osrm["duration_min"] if osrm else max(1, round(total_m / 350)) if ordered else 0,
        "fuel_saved_l": round(saved_km * 0.22, 2),
        "co2_saved_kg": round(saved_km * 0.58, 2),
        "savings_percent": round(max(0, (baseline_m - straight_m) / baseline_m * 100)) if baseline_m else 0,
        "method": f"{planner} · OSRM road route" if osrm else f"{planner} · straight-line estimate",
    }


@app.get("/api/bins/{bin_id}/qr")
def bin_qr(bin_id: str, ward: str = "Ward G/North · Dadar") -> StreamingResponse:
    base_url = os.getenv("PUBLIC_APP_URL", "http://localhost:5173").rstrip("/")
    clean_id = "".join(ch for ch in bin_id if ch.isalnum() or ch in "-_")[:32] or "BIN-12"
    url = f"{base_url}/?bin={clean_id}&ward={urllib.request.quote(ward[:60])}"
    image = qrcode.make(url)
    output = BytesIO()
    image.save(output, format="PNG")
    output.seek(0)
    return StreamingResponse(output, media_type="image/png")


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
