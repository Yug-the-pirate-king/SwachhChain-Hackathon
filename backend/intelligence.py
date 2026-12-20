"""Waste Passport, Mumbai Monsoon Risk Predictor, and Segregation Intelligence."""

from __future__ import annotations

MUMBAI_WARDS_META = {
    "Ward G/North · Dadar": {
        "drain_zone": "Hindmata / Dadar TT Storm Drain",
        "drain_sensitivity": 0.90,
        "footfall_proxy": 0.88,
        "lat": 19.0188,
        "lng": 72.8485,
    },
    "Ward H/West · Bandra": {
        "drain_zone": "Mithi River / Bandra Reclamation Outfall",
        "drain_sensitivity": 0.84,
        "footfall_proxy": 0.82,
        "lat": 19.0455,
        "lng": 72.8412,
    },
    "Ward F/North · Matunga": {
        "drain_zone": "King's Circle / Gandhi Market Low-Lying Belt",
        "drain_sensitivity": 0.92,
        "footfall_proxy": 0.79,
        "lat": 19.0358,
        "lng": 72.8625,
    },
    "Ward G/South · Worli": {
        "drain_zone": "Worli Nalla & Lower Parel Pumping Basin",
        "drain_sensitivity": 0.80,
        "footfall_proxy": 0.85,
        "lat": 19.0125,
        "lng": 72.8355,
    },
}


def predict_monsoon_risk(reports: list[dict], rainfall_mm: float = 45.0) -> dict:
    """Estimate Mumbai ward overflow and monsoon drain-blockage risk."""
    rain_factor = min(1.0, max(0.0, float(rainfall_mm) / 100.0))
    wards_out = []
    for ward, meta in MUMBAI_WARDS_META.items():
        ward_reports = [r for r in reports if r.get("ward") == ward]
        open_reports = [r for r in ward_reports if r.get("status") != "collected"]
        drain_clog_weight = sum(
            1.6 if r["category"] == "Plastic" else 1.3 if r["category"] == "Wet" else 1.0
            for r in open_reports
        )
        open_volume = sum(float(r.get("volume_l") or 12.0) for r in open_reports)
        backlog_factor = min(1.0, (drain_clog_weight * 0.16) + (open_volume / 160.0))
        raw = (
            (backlog_factor * 42.0)
            + (rain_factor * meta["drain_sensitivity"] * 38.0)
            + (meta["footfall_proxy"] * 20.0)
        )
        risk_score = min(99, max(8, round(raw)))
        if risk_score >= 75:
            level = "Critical"
            action = f"Immediate pre-monsoon clearance & drain guard sweep near {meta['drain_zone']}"
            eta_hours = 4
        elif risk_score >= 55:
            level = "High"
            action = f"Prioritize Plastic/Wet pickup within 6h near {meta['drain_zone']}"
            eta_hours = 8
        elif risk_score >= 35:
            level = "Moderate"
            action = f"Schedule routine inspection along {meta['drain_zone']}"
            eta_hours = 18
        else:
            level = "Low"
            action = "Normal collection cadence"
            eta_hours = 36

        wards_out.append({
            "ward": ward,
            "drain_zone": meta["drain_zone"],
            "lat": meta["lat"],
            "lng": meta["lng"],
            "open_reports": len(open_reports),
            "open_volume_l": round(open_volume, 1),
            "risk_score": risk_score,
            "risk_level": level,
            "predicted_overflow_hours": eta_hours,
            "recommended_action": action,
        })

    wards_out.sort(key=lambda w: -w["risk_score"])
    return {
        "city": "Mumbai, MH",
        "rainfall_mm": round(float(rainfall_mm), 1),
        "monsoon_alert": any(w["risk_level"] in ("Critical", "High") for w in wards_out),
        "highest_risk_ward": wards_out[0]["ward"] if wards_out else None,
        "wards": wards_out,
        "model_note": "Simulated baseline combining open Plastic/Wet backlog, drain sensitivity & rainfall intensity.",
    }


def compute_segregation_scores(reports: list[dict], credits_rows: list[dict]) -> list[dict]:
    """Score citizen segregation consistency instead of blindly rewarding raw upload count."""
    points_map = {row["citizen"]: row["points"] for row in credits_rows}
    by_citizen: dict[str, dict] = {}
    for r in reports:
        citizen = r.get("citizen") or "Anonymous"
        rec = by_citizen.setdefault(citizen, {
            "citizen": citizen,
            "submissions": 0,
            "high_conf": 0,
            "clean_audit": 0,
            "confirmed": 0,
            "categories": set(),
        })
        rec["submissions"] += 1
        conf = r.get("confidence")
        if conf is None or conf >= 0.60:
            rec["high_conf"] += 1
        if r.get("audit_status", "clear") in ("clear", "audit_approved"):
            rec["clean_audit"] += 1
        if r.get("citizen_confirmed"):
            rec["confirmed"] += 1
        rec["categories"].add(r["category"])

    results = []
    for citizen, points in points_map.items():
        rec = by_citizen.get(citizen)
        if rec:
            subs = max(1, rec["submissions"])
            consistency = round(
                ((rec["high_conf"] / subs) * 50.0)
                + ((rec["clean_audit"] / subs) * 35.0)
                + (min(1.0, rec["confirmed"] / subs) * 15.0)
            )
            feedback = (
                "Strong single-stream sorting & verified outcomes."
                if consistency >= 80
                else "Keep photos clear and separate Wet/Plastic streams to raise score."
            )
            results.append({
                "citizen": citizen,
                "points": points,
                "submissions": rec["submissions"],
                "consistency_score": min(100, consistency),
                "streams_reported": sorted(rec["categories"]),
                "feedback": feedback,
            })
        else:
            results.append({
                "citizen": citizen,
                "points": points,
                "submissions": 0,
                "consistency_score": 82,
                "streams_reported": [],
                "feedback": "Verified ward contributor.",
            })
    return sorted(results, key=lambda x: (-x["points"], -x["consistency_score"]))
