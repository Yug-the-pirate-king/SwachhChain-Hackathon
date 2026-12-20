"""Multi-signal Waste Fraud Intelligence Engine for SwachhChain 2.0.

Computes perceptual image hashes (dHash) to catch near-duplicate photos and
evaluates GPS geofencing, claimed weight anomalies, collection timing, and
contractor history. High risk scores trigger human municipal audit rather than
automatically declaring fraud.
"""

from __future__ import annotations

import math
from datetime import datetime
from io import BytesIO

from PIL import Image, ImageOps

CATEGORY_DENSITY_KG_PER_L = {
    "Wet": 0.48,
    "Dry": 0.26,
    "Plastic": 0.18,
    "Hazardous": 0.40,
    "E-waste": 0.55,
}
NEAR_DUP_HAMMING_THRESHOLD = 8
GEOFENCE_WARN_M = 250.0
GEOFENCE_HIGH_M = 750.0


def haversine_m(a: tuple[float, float], b: tuple[float, float]) -> float:
    radius = 6_371_000
    lat1, lon1, lat2, lon2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    dlat, dlon = lat2 - lat1, lon2 - lon1
    value = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(value))


def compute_dhash(image_bytes: bytes, hash_size: int = 8) -> str:
    """Compute a 64-bit difference hash (dHash) as a 16-char hex string."""
    with Image.open(BytesIO(image_bytes)) as opened:
        img = ImageOps.exif_transpose(opened).convert("L").resize((hash_size + 1, hash_size), Image.Resampling.LANCZOS)
        pixels = list(img.getdata())
    bits = 0
    for row in range(hash_size):
        row_start = row * (hash_size + 1)
        for col in range(hash_size):
            bits = (bits << 1) | int(pixels[row_start + col] > pixels[row_start + col + 1])
    return f"{bits:016x}"


def hamming_distance(hex_a: str | None, hex_b: str | None) -> int | None:
    if not hex_a or not hex_b or len(hex_a) != len(hex_b):
        return None
    try:
        return (int(hex_a, 16) ^ int(hex_b, 16)).bit_count()
    except ValueError:
        return None


def find_near_duplicate(dhash: str, candidates: list[dict], exclude_id: str | None = None) -> tuple[str | None, int | None]:
    best_id = None
    best_dist = None
    for row in candidates:
        rid = row.get("id")
        if exclude_id and rid == exclude_id:
            continue
        for field in ("image_dhash", "cleanup_image_dhash"):
            dist = hamming_distance(dhash, row.get(field))
            if dist is not None and dist <= NEAR_DUP_HAMMING_THRESHOLD:
                if best_dist is None or dist < best_dist:
                    best_id = rid
                    best_dist = dist
    return best_id, best_dist


def expected_kg_range(category: str, volume_l: float) -> tuple[float, float]:
    density = CATEGORY_DENSITY_KG_PER_L.get(category, 0.30)
    base_vol = max(8.0, float(volume_l or 0.0))
    est = base_vol * density
    return round(max(1.0, est * 0.4), 1), round(max(18.0, est * 2.8), 1)


def evaluate_claim_risk(
    *,
    report: dict,
    claimed_kg: float | None,
    collector_lat: float | None,
    collector_lng: float | None,
    cleanup_dhash: str | None,
    prior_reports: list[dict],
    contractor_disputes: int = 0,
    collected_at_iso: str | None = None,
) -> dict:
    """Return explainable fraud/risk triage signals for a collection claim."""
    flags: list[dict] = []
    score = 0
    gps_distance_m = None

    # 1. GPS geofence check
    if collector_lat is not None and collector_lng is not None:
        gps_distance_m = round(
            haversine_m((float(report["lat"]), float(report["lng"])), (float(collector_lat), float(collector_lng))),
            1,
        )
        if gps_distance_m > GEOFENCE_HIGH_M:
            score += 38
            flags.append({
                "signal": "gps_mismatch",
                "severity": "high",
                "detail": f"Collector GPS is {gps_distance_m:.0f} m from assigned point (limit {int(GEOFENCE_HIGH_M)} m).",
            })
        elif gps_distance_m > GEOFENCE_WARN_M:
            score += 20
            flags.append({
                "signal": "gps_drift",
                "severity": "medium",
                "detail": f"Collector GPS is {gps_distance_m:.0f} m away from reported pin.",
            })

    # 2. Near-duplicate / reused photo evidence via perceptual dHash
    if cleanup_dhash:
        dup_id, dist = find_near_duplicate(cleanup_dhash, prior_reports, exclude_id=None)
        if dup_id is not None:
            score += 35 if dist <= 3 else 25
            flags.append({
                "signal": "duplicate_evidence",
                "severity": "high" if dist <= 3 else "medium",
                "detail": f"After-cleanup photo closely matches prior evidence in {dup_id} (dHash distance {dist}/64).",
            })

    # 3. Quantity / weight anomaly check against category + visual volume norm
    min_kg, max_kg = expected_kg_range(report["category"], float(report.get("volume_l") or 0.0))
    if claimed_kg is not None:
        if claimed_kg > max_kg * 2.5 or claimed_kg > 150.0:
            score += 34
            flags.append({
                "signal": "quantity_anomaly",
                "severity": "high",
                "detail": f"Claimed {claimed_kg:.1f} kg far exceeds expected range ({min_kg}–{max_kg} kg) for {report['category']}.",
            })
        elif claimed_kg > max_kg or claimed_kg < min_kg * 0.25:
            score += 18
            flags.append({
                "signal": "quantity_variance",
                "severity": "medium",
                "detail": f"Claimed {claimed_kg:.1f} kg falls outside normal range ({min_kg}–{max_kg} kg).",
            })

    # 4. Collection timing anomaly
    if collected_at_iso and report.get("created_at"):
        try:
            t_start = datetime.fromisoformat(report["created_at"])
            t_end = datetime.fromisoformat(collected_at_iso)
            elapsed_s = (t_end - t_start).total_seconds()
            if 0 <= elapsed_s < 20:
                score += 18
                flags.append({
                    "signal": "timing_anomaly",
                    "severity": "medium",
                    "detail": f"Pickup closed in {int(elapsed_s)}s after report creation — unusually fast turnaround.",
                })
        except ValueError:
            pass

    # 5. Prior contractor disputes / history
    if contractor_disputes >= 2:
        score += 15
        flags.append({
            "signal": "contractor_history",
            "severity": "medium",
            "detail": f"Contractor has {contractor_disputes} prior community disputes/audit flags.",
        })

    score = min(100, score)
    audit_hold = score >= 45 or sum(1 for f in flags if f["severity"] == "high") >= 2
    risk_level = "high" if score >= 45 else "medium" if score >= 20 else "low"
    return {
        "risk_score": score,
        "risk_level": risk_level,
        "audit_status": "audit_hold" if audit_hold else "clear",
        "decision": "Hold for municipal audit (human review required)" if audit_hold else "Multi-layer proof verified",
        "gps_distance_m": gps_distance_m,
        "expected_kg_range": [min_kg, max_kg],
        "flags": flags,
    }


def compute_contractor_profiles(reports: list[dict]) -> list[dict]:
    by_contractor: dict[str, dict] = {}
    for r in reports:
        name = r.get("collector")
        if not name:
            continue
        entry = by_contractor.setdefault(name, {
            "contractor": name,
            "total_jobs": 0,
            "verified_clean": 0,
            "audit_holds": 0,
            "disputes": 0,
            "avg_risk_score": 0.0,
            "_risk_sum": 0.0,
        })
        entry["total_jobs"] += 1
        entry["_risk_sum"] += float(r.get("risk_score") or 0)
        if r.get("audit_status") == "audit_hold" or r.get("audit_status") == "audit_rejected":
            entry["audit_holds"] += 1
        elif r.get("status") == "collected":
            entry["verified_clean"] += 1
        entry["disputes"] += int(r.get("dispute_count") or 0)

    profiles = []
    for entry in by_contractor.values():
        jobs = max(1, entry["total_jobs"])
        avg_risk = round(entry["_risk_sum"] / jobs, 1)
        penalty = (entry["audit_holds"] * 18) + (entry["disputes"] * 12) + (avg_risk * 0.35)
        reliability = max(15, min(100, round(100 - penalty)))
        profiles.append({
            "contractor": entry["contractor"],
            "total_jobs": entry["total_jobs"],
            "verified_clean": entry["verified_clean"],
            "audit_holds": entry["audit_holds"],
            "disputes": entry["disputes"],
            "avg_risk_score": avg_risk,
            "reliability_score": reliability,
            "tier": "Trusted" if reliability >= 80 else "Watchlist" if reliability >= 55 else "Audit Priority",
        })
    return sorted(profiles, key=lambda x: (x["reliability_score"], -x["audit_holds"]))
