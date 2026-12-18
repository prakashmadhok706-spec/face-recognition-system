"""Institution configuration and system health routes."""

import logging
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import APP_ENV
from app.schemas import InstitutionConfigUpdate
from auth.permissions import require_role
from database import InstitutionConfig, get_db
from face_engine import face_engine

router = APIRouter(tags=["Institution & Health"])
logger = logging.getLogger("coopsync.api")


@router.get("/api/institution/config")
def get_institution_config(db: Session = Depends(get_db)):
    """Fetch current institution geolocation and geofence parameters."""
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
    return {
        "success": True,
        "config": {
            "id": cfg.id,
            "name": cfg.name,
            "latitude": cfg.latitude,
            "longitude": cfg.longitude,
            "allowed_radius_meters": cfg.allowed_radius_meters,
            "max_accuracy_threshold": cfg.max_accuracy_threshold,
            "enforce_geofence": cfg.enforce_geofence,
            "updated_at": cfg.updated_at.isoformat() if cfg.updated_at else None,
        },
    }


@router.put("/api/institution/config")
def update_institution_config(
    req: InstitutionConfigUpdate,
    current_user=Depends(require_role("admin", "ncct_admin")),
    db: Session = Depends(get_db),
):
    """Admin endpoint to configure campus coordinates and allowed attendance radius."""
    cfg = db.query(InstitutionConfig).first()
    if not cfg:
        cfg = InstitutionConfig()
        db.add(cfg)

    if req.name is not None and req.name.strip():
        cfg.name = req.name.strip()
    if req.latitude is not None:
        if not (-90.0 <= req.latitude <= 90.0):
            raise HTTPException(status_code=400, detail="Latitude must be between -90 and 90 degrees.")
        cfg.latitude = float(req.latitude)
    if req.longitude is not None:
        if not (-180.0 <= req.longitude <= 180.0):
            raise HTTPException(status_code=400, detail="Longitude must be between -180 and 180 degrees.")
        cfg.longitude = float(req.longitude)
    if req.allowed_radius_meters is not None:
        if req.allowed_radius_meters <= 0:
            raise HTTPException(status_code=400, detail="Allowed radius must be greater than 0 meters.")
        cfg.allowed_radius_meters = float(req.allowed_radius_meters)
    if req.max_accuracy_threshold is not None:
        if req.max_accuracy_threshold <= 0:
            raise HTTPException(status_code=400, detail="Max accuracy threshold must be greater than 0 meters.")
        cfg.max_accuracy_threshold = float(req.max_accuracy_threshold)
    if req.enforce_geofence is not None:
        cfg.enforce_geofence = bool(req.enforce_geofence)

    cfg.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(cfg)
    return {
        "success": True,
        "message": "Institution geofence parameters updated successfully.",
        "config": {
            "id": cfg.id,
            "name": cfg.name,
            "latitude": cfg.latitude,
            "longitude": cfg.longitude,
            "allowed_radius_meters": cfg.allowed_radius_meters,
            "max_accuracy_threshold": cfg.max_accuracy_threshold,
            "enforce_geofence": cfg.enforce_geofence,
            "updated_at": cfg.updated_at.isoformat() if cfg.updated_at else None,
        },
    }


@router.get("/api/health")
def health_check(db: Session = Depends(get_db)):
    db_status = "connected"
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        logger.error("Health check database connectivity probe failed.")
        return JSONResponse(
            status_code=503,
            content={
                "status": "unhealthy",
                "service": "CoopSync AI ERP Ecosystem",
                "database": "disconnected",
                "timestamp": datetime.now().isoformat(),
            },
        )
    return {
        "status": "healthy",
        "service": "CoopSync AI ERP Ecosystem",
        "sih_ps_id": "SIH26087",
        "environment": APP_ENV,
        "database": db_status,
        "classifier_loaded": face_engine.recognizer is not None,
        "students_count": len(face_engine.student_info_cache),
        "timestamp": datetime.now().isoformat(),
    }
