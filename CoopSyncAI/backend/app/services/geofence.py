"""Geolocation distance calculation and authoritative geofence validation."""

import math
from typing import Optional

from sqlalchemy.orm import Session

from database import InstitutionConfig


def calculate_haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate great-circle distance in meters using the Haversine formula."""
    earth_radius_m = 6371000.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(delta_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return round(earth_radius_m * c, 2)


def validate_student_gps(
    lat: Optional[float],
    lon: Optional[float],
    accuracy: Optional[float],
    db: Session,
    require_gps: bool = True,
) -> dict:
    """Validate device GPS coordinates against the institution's configured geofence."""
    cfg = db.query(InstitutionConfig).first()
    if not cfg:
        cfg = InstitutionConfig(
            name="Cooperative Skill Center (NCCT / VAMNICOM)",
            latitude=28.6139,
            longitude=77.2090,
            allowed_radius_meters=50.0,
            max_accuracy_threshold=100.0,
            enforce_geofence=True,
        )
        db.add(cfg)
        db.commit()
        db.refresh(cfg)

    if not cfg.enforce_geofence:
        return {
            "valid": True,
            "distance": 0.0,
            "status": "Geofence Enforcement Disabled",
            "config": cfg,
        }

    if lat is None or lon is None:
        if require_gps:
            return {
                "valid": False,
                "error": "Real device GPS coordinates are required for attendance verification. Please grant location access.",
                "code": "MISSING_COORDINATES",
            }
        return {"valid": True, "distance": 0.0, "status": "No GPS Provided", "config": cfg}

    try:
        lat_f = float(lat)
        lon_f = float(lon)
    except (ValueError, TypeError):
        return {
            "valid": False,
            "error": "Invalid GPS coordinate numerical format.",
            "code": "INVALID_COORDINATES",
        }

    if math.isnan(lat_f) or math.isnan(lon_f) or math.isinf(lat_f) or math.isinf(lon_f):
        return {
            "valid": False,
            "error": "GPS coordinates cannot be NaN or Infinite.",
            "code": "INVALID_COORDINATES",
        }

    if not (-90.0 <= lat_f <= 90.0) or not (-180.0 <= lon_f <= 180.0):
        return {
            "valid": False,
            "error": f"GPS coordinates ({lat_f}, {lon_f}) are outside valid geographic latitude/longitude bounds (-90..90, -180..180).",
            "code": "OUT_OF_BOUNDS_COORDINATES",
        }

    max_acc = cfg.max_accuracy_threshold or 100.0
    try:
        acc_val = float(accuracy)
    except (ValueError, TypeError):
        acc_val = 0.0
    if not math.isfinite(acc_val) or acc_val <= 0:
        return {"valid": False, "code": "INVALID_ACCURACY",
                "error": "Location accuracy is unavailable. Request a fresh location."}
    if acc_val > max_acc:
        return {
            "valid": False,
            "error": f"Location accuracy is ±{acc_val:.1f} m. Required: ±{max_acc:.1f} m or better. Retry outdoors or use a GPS-enabled phone.",
            "code": "POOR_ACCURACY",
            "accuracy": acc_val,
            "max_accuracy": max_acc,
        }

    dist = calculate_haversine_distance(lat_f, lon_f, cfg.latitude, cfg.longitude)
    allowed_r = cfg.allowed_radius_meters or 50.0

    if dist > allowed_r:
        return {
            "valid": False,
            "error": f"Outside allowed attendance geofence! You are {dist:.1f}m away from {cfg.name} (maximum allowed radius: {allowed_r:.0f}m).",
            "code": "OUTSIDE_RADIUS",
            "distance": dist,
            "allowed_radius": allowed_r,
        }

    return {
        "valid": True,
        "distance": dist,
        "status": f"Verified ({dist:.1f}m <= {allowed_r:.0f}m)",
        "config": cfg,
    }
