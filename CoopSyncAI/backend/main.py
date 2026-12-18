import os
import sys
import subprocess
import base64
import csv
import json
import random
import cv2
import numpy as np
import threading
import shutil
import time
from contextlib import asynccontextmanager
import logging
from datetime import datetime, date
from typing import Optional, List
from fastapi import FastAPI, Depends, HTTPException, Request, status, UploadFile, File, Form, Body
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session
import math

from database import (
    init_db, get_db, User, Attendance, Course, Certificate, Job, JobApplication, InstitutionConfig,
    StudentAssessment, StudentRiskPrediction, MLModelMetadata, StudentIntervention, PredictionFeedback,
    CourseEnrollment, CourseModuleProgress, StudentSkill
)
from risk_engine import risk_engine
from face_engine import face_engine
from qr_engine import generate_dynamic_attendance_qr, verify_attendance_qr, mark_qr_session_used
from certificate_engine import generate_pdf_certificate, CERTIFICATES_DIR
from ai_engine import calculate_skill_match, get_ai_chat_response, get_ai_config, update_ai_config
from auth.security import hash_password, verify_and_migrate_password
from auth.jwt_handler import create_access_token, create_refresh_token, decode_token, revoke_token
from auth.dependencies import get_current_user as auth_get_current_user, get_optional_current_user
from auth.permissions import require_role, require_any_role, verify_ownership_or_roles

def get_workspace_root() -> str:
    env_root = os.getenv("STORAGE_ROOT")
    if env_root:
        os.makedirs(env_root, exist_ok=True)
        return os.path.abspath(env_root)
    return os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))

def get_data_dir() -> str:
    env_data = os.getenv("DATA_DIR")
    if env_data:
        os.makedirs(env_data, exist_ok=True)
        return os.path.abspath(env_data)
    d = os.path.join(get_workspace_root(), "data")
    os.makedirs(d, exist_ok=True)
    return d


APP_ENV = os.getenv("APP_ENV", "development").strip().lower()
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").strip().upper()
logging.basicConfig(
    level=getattr(logging, LOG_LEVEL, logging.INFO),
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger("coopsync.api")

_WEAK_JWT_SECRETS = {
    "",
    "coopsync_enterprise_jwt_sih2026_super_secure_key_1029384756",
    "change_this_jwt_secret_in_production",
    "replace_with_a_64_char_random_hex_secret",
}

def validate_runtime_config() -> None:
    """Validate critical security & environment configuration at startup."""
    jwt_secret = os.getenv("JWT_SECRET_KEY", "")
    if APP_ENV == "production":
        if jwt_secret in _WEAK_JWT_SECRETS or len(jwt_secret) < 32:
            raise RuntimeError(
                "FATAL: JWT_SECRET_KEY must be set to a strong secret (>= 32 chars) in production."
            )
        if "*" in ALLOWED_ORIGINS:
            raise RuntimeError(
                "FATAL: Wildcard '*' is forbidden in ALLOWED_ORIGINS when credentials are enabled."
            )
    elif jwt_secret in _WEAK_JWT_SECRETS:
        logger.warning("Using development fallback JWT_SECRET_KEY (APP_ENV=%s).", APP_ENV)

@asynccontextmanager
async def lifespan(app_instance: FastAPI):
    validate_runtime_config()
    logger.info("CoopSync AI backend starting (env=%s)", APP_ENV)
    yield
    logger.info("CoopSync AI backend shutting down cleanly.")

app = FastAPI(
    title="CoopSync AI - Cooperative ERP & Employment Ecosystem",
    description="SIH 2026 Problem Statement SIH26087 Backend API",
    version="1.0.0",
    lifespan=lifespan,
)

@app.middleware("http")
async def structured_request_logger(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    duration_ms = round((time.perf_counter() - start) * 1000, 2)
    if request.url.path != "/api/health":
        logger.info("%s %s -> %s (%.2fms)", request.method, request.url.path, response.status_code, duration_ms)
    return response

# Secure CORS: read explicit allowed origins from environment (no wildcard with credentials)
_ALLOWED_ORIGINS_RAW = os.getenv(
    "ALLOWED_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000,http://localhost:8000,http://127.0.0.1:8000"
)
ALLOWED_ORIGINS = [o.strip() for o in _ALLOWED_ORIGINS_RAW.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept", "Origin", "X-Requested-With"],
)

# Seed database on startup
def seed_initial_data():
    init_db()
    from database import SessionLocal
    db = SessionLocal()
    try:
        risk_engine.seed_initial_assessments_if_empty(db)
        # Pre-generate initial predictions if table is empty
        if db.query(StudentRiskPrediction).count() == 0:
            risk_engine.predict_and_save_all(db)
    except Exception as e:
        print(f"[Seed Warning] Risk engine initial seed: {e}")
    try:
        # ── Demo seed data disabled for fresh start ──
        # Change to `if True:` to re-enable demo courses, jobs, and attendance
        if False:
            # Student & Admin demo accounts (commented out)
            # students = [
            #     User(student_id="5025088", name="Puneet", email="puneet@coopsync.edu",
            #          password_hash="pass123", role="student", ...),
            #     User(student_id="ADMIN001", name="Dr. Anita Verma", email="admin@coopsync.edu",
            #          password_hash="admin123", role="admin", ...),
            #     User(student_id="TRN001", name="Prof. Rajesh Sharma", email="trainer@coopsync.edu",
            #          password_hash="trainer123", role="trainer", ...),
            # ]
            # db.add_all(students)
            # db.commit()

            # Seed Courses
            courses = [
                Course(
                    title="Data Structures & Algorithms (DSA) in C++ / Java",
                    category="Computer Engineering (Core)",
                    trainer_name="Dr. Arvind Subramanian",
                    duration="12 Weeks",
                    modules_count=24,
                    enrolled_count=185,
                    description="Foundations and advanced problem-solving: Dynamic Programming, Graph Algorithms, Trees, Tries, Heaps, and LeetCode interview preparation.",
                    thumbnail="https://images.unsplash.com/photo-1515879218367-8466d910aaa4?w=500",
                    progress_percentage=82
                ),
                Course(
                    title="Operating Systems & System Architecture",
                    category="Computer Engineering (Core)",
                    trainer_name="Prof. Rajesh Sharma",
                    duration="10 Weeks",
                    modules_count=18,
                    enrolled_count=142,
                    description="Deep dive into Process Scheduling, Virtual Memory, Deadlocks, File Systems, POSIX Multithreading, and Linux Kernel Internals.",
                    thumbnail="https://images.unsplash.com/photo-1629654297299-c8506221ca97?w=500",
                    progress_percentage=75
                ),
                Course(
                    title="Database Management Systems (DBMS) & Distributed SQL",
                    category="Computer Engineering (Core)",
                    trainer_name="Dr. Anita Verma",
                    duration="8 Weeks",
                    modules_count=16,
                    enrolled_count=160,
                    description="Relational schema design, ACID transactions, B-Tree indexing, query execution planning in PostgreSQL, and distributed NoSQL databases.",
                    thumbnail="https://images.unsplash.com/photo-1544383835-bda2bc66a55d?w=500",
                    progress_percentage=70
                ),
                Course(
                    title="Computer Networks & Distributed Systems",
                    category="Computer Engineering (Systems)",
                    trainer_name="Er. Vikram Sen",
                    duration="8 Weeks",
                    modules_count=14,
                    enrolled_count=128,
                    description="TCP/IP stack, socket programming, HTTP/3, CDN distribution, routing protocols, and distributed consensus mechanisms.",
                    thumbnail="https://images.unsplash.com/photo-1558494949-ef010cbdcc31?w=500",
                    progress_percentage=65
                ),
                Course(
                    title="Artificial Intelligence & Deep Learning with PyTorch",
                    category="Computer Engineering (AI/ML)",
                    trainer_name="Prof. Rajesh Sharma",
                    duration="10 Weeks",
                    modules_count=20,
                    enrolled_count=210,
                    description="Neural networks, Backpropagation, CNNs for computer vision, Transformers, Natural Language Processing, and production model serving.",
                    thumbnail="https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?w=500",
                    progress_percentage=90
                ),
                Course(
                    title="Full-Stack Software Engineering (React 19, FastAPI & Docker)",
                    category="Computer Engineering (Software Dev)",
                    trainer_name="Er. Priyansh Topal",
                    duration="10 Weeks",
                    modules_count=22,
                    enrolled_count=195,
                    description="Modern enterprise web systems: React 19, TypeScript, async FastAPI microservices, JWT authentication, and Docker container orchestration.",
                    thumbnail="https://images.unsplash.com/photo-1555066931-4365d14bab8c?w=500",
                    progress_percentage=88
                ),
                Course(
                    title="Cybersecurity, Cryptography & Network Defense",
                    category="Computer Engineering (Security)",
                    trainer_name="Col. Sanjeev Kapoor",
                    duration="8 Weeks",
                    modules_count=15,
                    enrolled_count=134,
                    description="Network penetration testing, cryptographic hashing (SHA-256), public-key infrastructure, salt rotation, and zero-trust security postures.",
                    thumbnail="https://images.unsplash.com/photo-1563986768609-322da13575f3?w=500",
                    progress_percentage=58
                ),
                Course(
                    title="Cloud Computing & DevOps (AWS, Kubernetes, CI/CD)",
                    category="Computer Engineering (Cloud/DevOps)",
                    trainer_name="Er. Amit Chawla",
                    duration="6 Weeks",
                    modules_count=12,
                    enrolled_count=172,
                    description="Cloud architecture on AWS, Infrastructure-as-Code with Terraform, Docker swarm/Kubernetes clusters, and automated CI/CD pipelines.",
                    thumbnail="https://images.unsplash.com/photo-1451187580459-43490279c0fa?w=500",
                    progress_percentage=72
                ),
                Course(
                    title="Object-Oriented Design & System Architecture",
                    category="Computer Engineering (Core)",
                    trainer_name="Dr. Meenakshi Sundaram",
                    duration="6 Weeks",
                    modules_count=12,
                    enrolled_count=115,
                    description="SOLID principles, GoF design patterns, high-level and low-level system design, UML modeling, and scalable microservices patterns.",
                    thumbnail="https://images.unsplash.com/photo-1587620962725-abab7fe55159?w=500",
                    progress_percentage=62
                ),
                Course(
                    title="AI-Enabled Computer Vision & Face Biometrics",
                    category="AI & Machine Learning",
                    trainer_name="Prof. Rajesh Sharma",
                    duration="8 Weeks",
                    modules_count=16,
                    enrolled_count=64,
                    description="Hands-on mastery of OpenCV, LBPH recognizers, Anti-spoofing techniques, and production FastAPI microservices.",
                    thumbnail="https://images.unsplash.com/photo-1526374965328-7f61d4dc18c5?w=500",
                    progress_percentage=85
                ),
                Course(
                    title="Digital Cooperative ERP & Financial Accounting",
                    category="Cooperative Governance",
                    trainer_name="Dr. Anita Verma",
                    duration="6 Weeks",
                    modules_count=12,
                    enrolled_count=48,
                    description="Comprehensive accounting, member share management, and capacity building for rural & urban cooperative societies.",
                    thumbnail="https://images.unsplash.com/photo-1554224155-8d04cb21cd6c?w=500",
                    progress_percentage=60
                ),
                Course(
                    title="Agri-Supply Chain IoT & Smart Warehousing",
                    category="Agri-Tech & Logistics",
                    trainer_name="Er. Suresh Patil",
                    duration="4 Weeks",
                    modules_count=8,
                    enrolled_count=32,
                    description="Modern inventory tracking, cold-storage monitoring, and automated attendance for cooperative warehouses.",
                    thumbnail="https://images.unsplash.com/photo-1586528116311-ad8dd3c8310d?w=500",
                    progress_percentage=40
                )
            ]
            db.add_all(courses)
            db.commit()

            # Seed Jobs
            jobs = [
                Job(
                    title="Junior AI Vision Engineer",
                    company="AgriCoop Tech Solutions",
                    location="New Delhi (Hybrid)",
                    type="Full-time",
                    salary="₹6.5 - 9.0 LPA",
                    required_skills="Python, OpenCV, Computer Vision, FastAPI, Docker",
                    description="Develop face recognition attendance, sorting camera vision, and cooperative automation models.",
                    openings=3,
                    deadline="2026-10-31",
                    logo="https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?w=100"
                ),
                Job(
                    title="Cooperative ERP Associate",
                    company="National Cooperative Development Corp",
                    location="Bhopal / Remote",
                    type="Apprentice",
                    salary="₹4.2 - 5.5 LPA",
                    required_skills="Python, SQL, React, ERP Management",
                    description="Maintain student rosters, assist with QR verification and digital certificate distribution across regional branches.",
                    openings=5,
                    deadline="2026-11-15",
                    logo="https://images.unsplash.com/photo-1516321318423-f06f85e504b3?w=100"
                ),
                Job(
                    title="Full-Stack Web & AI Intern",
                    company="Sahakar FinTech Labs",
                    location="Pune (On-site)",
                    type="Internship",
                    salary="₹25,000 / month",
                    required_skills="React, TypeScript, FastAPI, Machine Learning",
                    description="Build dynamic dashboards, student ERP portals, and mobile-friendly attendance scanner interfaces.",
                    openings=4,
                    deadline="2026-10-25",
                    logo="https://images.unsplash.com/photo-1551288049-bebda4e38f71?w=100"
                )
            ]
            db.add_all(jobs)
            db.commit()

            # Seed Attendance records
            today_str = datetime.now().strftime("%Y-%m-%d")
            puneet = db.query(User).filter_by(name="Puneet").first()
            if puneet:
                db.add(Attendance(
                    user_id=puneet.id,
                    student_id=puneet.student_id,
                    student_name=puneet.name,
                    date=today_str,
                    time="09:12:44",
                    method="Face Recognition",
                    confidence=96.4,
                    liveness_verified=True,
                    status="Present"
                ))
                # Seed a sample certificate
                db.add(Certificate(
                    certificate_no="CERT-2026-CS001",
                    user_id=puneet.id,
                    student_name=puneet.name,
                    course_title="AI-Enabled Computer Vision & Face Biometrics",
                    issue_date=datetime.now().strftime("%B %d, %Y"),
                    grade="A+",
                    status="Verified"
                ))
                db.commit()
    finally:
        db.close()

# Auto-seeding disabled for fresh start — only create tables, no demo data
init_db()
# seed_initial_data()  # Uncomment this line to restore demo data

# ----------------- SCHEMAS -----------------
class RefreshTokenRequest(BaseModel):
    refresh_token: str

class LoginRequest(BaseModel):
    email_or_id: str
    password: str

class FaceRecognizeRequest(BaseModel):
    image_base64: str
    liveness_token: Optional[str] = None
    student_id: Optional[str] = None   # Hint from frontend for demo/sample mode
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    accuracy: Optional[float] = None
    session_id: Optional[str] = None
    device_info: Optional[str] = None

class QRVerifyRequest(BaseModel):
    qr_text: str
    student_id: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    accuracy: Optional[float] = None
    timestamp: Optional[int] = None
    session_id: Optional[str] = None
    device_info: Optional[str] = None

class InstitutionConfigUpdate(BaseModel):
    name: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    allowed_radius_meters: Optional[float] = None
    max_accuracy_threshold: Optional[float] = None
    enforce_geofence: Optional[bool] = None
    requester_role: Optional[str] = "admin"

class ChatRequest(BaseModel):
    query: str
    user_id: Optional[int] = None

class CreateCourseRequest(BaseModel):
    title: str
    category: str
    trainer_name: str
    duration: str
    description: str
    youtube_url: Optional[str] = None
    thumbnail: Optional[str] = None

class ModuleProgressUpdateRequest(BaseModel):
    is_completed: bool = True
    time_spent_minutes: Optional[int] = 10
    score: Optional[float] = None

class RevokeCertificateRequest(BaseModel):
    reason: Optional[str] = "Administrative revocation" 

class JobApplyRequest(BaseModel):
    job_id: int
    user_id: int
    note: Optional[str] = "I am excited to apply for this role with my skill set in AI & ERP."

class OfflineSyncItem(BaseModel):
    student_id: str
    student_name: str
    date: str
    time: str
    method: str
    confidence: float
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    accuracy: Optional[float] = None

class OfflineSyncRequest(BaseModel):
    records: List[OfflineSyncItem]

class AddStudentRequest(BaseModel):
    id: str                      # student_id e.g. "4454146"
    name: str
    roll: Optional[str] = ""
    gender: Optional[str] = "Male"
    dept: Optional[str] = "Computer Science & Engineering"
    year: Optional[str] = "3rd Year"
    course: Optional[str] = "B.Tech"
    sem: Optional[str] = "Sem 5"
    skills: Optional[str] = "Python, OpenCV, Machine Learning"
    email: Optional[str] = None
    password: Optional[str] = "pass123"

class CaptureSampleRequest(BaseModel):
    student_id: str
    student_name: str
    image_base64: str
    requester_role: Optional[str] = "admin"
    requester_id: Optional[str] = None
    target_samples: Optional[int] = 50

class UpdateStudentRequest(BaseModel):
    name: Optional[str] = None
    roll: Optional[str] = None
    gender: Optional[str] = None
    dept: Optional[str] = None
    year: Optional[str] = None
    course: Optional[str] = None
    sem: Optional[str] = None
    skills: Optional[str] = None
    email: Optional[str] = None

class UpdateAttendanceRequest(BaseModel):
    status: Optional[str] = None
    method: Optional[str] = None
    time: Optional[str] = None
    date: Optional[str] = None

class ManualAttendanceRequest(BaseModel):
    student_id: str
    date: Optional[str] = None
    time: Optional[str] = None
    status: Optional[str] = "Present"
    method: Optional[str] = "Manual Override (Admin)"


# ----------------- GPS & GEOFENCING CORE LOGIC (SIH26087) -----------------

def calculate_haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    Calculate the great circle distance between two points on Earth in meters
    using the Haversine formula:
    a = sin²(Δφ/2) + cos(φ1)⋅cos(φ2)⋅sin²(Δλ/2)
    c = 2⋅atan2(√a, √(1−a))
    d = R⋅c
    """
    R = 6371000.0  # Earth's mean radius in meters
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    a = math.sin(delta_phi / 2.0) ** 2 + \
        math.cos(phi1) * math.cos(phi2) * \
        math.sin(delta_lambda / 2.0) ** 2
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))

    return round(R * c, 2)

def validate_student_gps(
    lat: Optional[float],
    lon: Optional[float],
    accuracy: Optional[float],
    db: Session,
    require_gps: bool = True
) -> dict:
    """
    Authoritative backend validation for student device GPS coordinates against
    the institution's configured latitude, longitude, and geofence perimeter.
    Never trusts client-side distance checks alone.
    """
    cfg = db.query(InstitutionConfig).first()
    if not cfg:
        cfg = InstitutionConfig(
            name="Cooperative Skill Center (NCCT / VAMNICOM)",
            latitude=28.6139,
            longitude=77.2090,
            allowed_radius_meters=50.0,
            max_accuracy_threshold=100.0,
            enforce_geofence=True
        )
        db.add(cfg)
        db.commit()
        db.refresh(cfg)

    if not cfg.enforce_geofence:
        return {
            "valid": True,
            "distance": 0.0,
            "status": "Geofence Enforcement Disabled",
            "config": cfg
        }

    # 1. Reject if GPS coordinates missing
    if lat is None or lon is None:
        if require_gps:
            return {
                "valid": False,
                "error": "Real device GPS coordinates are required for attendance verification. Please grant location access.",
                "code": "MISSING_COORDINATES"
            }
        return {"valid": True, "distance": 0.0, "status": "No GPS Provided", "config": cfg}

    # 2. Reject if coordinates are invalid numeric or out of geographic bounds
    try:
        lat_f = float(lat)
        lon_f = float(lon)
    except (ValueError, TypeError):
        return {
            "valid": False,
            "error": "Invalid GPS coordinate numerical format.",
            "code": "INVALID_COORDINATES"
        }

    if math.isnan(lat_f) or math.isnan(lon_f) or math.isinf(lat_f) or math.isinf(lon_f):
        return {
            "valid": False,
            "error": "GPS coordinates cannot be NaN or Infinite.",
            "code": "INVALID_COORDINATES"
        }

    if not (-90.0 <= lat_f <= 90.0) or not (-180.0 <= lon_f <= 180.0):
        return {
            "valid": False,
            "error": f"GPS coordinates ({lat_f}, {lon_f}) are outside valid geographic latitude/longitude bounds (-90..90, -180..180).",
            "code": "OUT_OF_BOUNDS_COORDINATES"
        }

    # 3. Reject if GPS accuracy is too poor
    max_acc = cfg.max_accuracy_threshold or 100.0
    if accuracy is not None:
        try:
            acc_val = float(accuracy)
            if acc_val > max_acc:
                return {
                    "valid": False,
                    "error": f"GPS signal accuracy is too poor (±{acc_val:.1f}m > allowed ±{max_acc:.1f}m). Please enable High Accuracy GPS and move near an open window or outdoors.",
                    "code": "POOR_ACCURACY",
                    "accuracy": acc_val,
                    "max_accuracy": max_acc
                }
        except (ValueError, TypeError):
            pass

    # 4. Authoritative backend Haversine distance computation
    dist = calculate_haversine_distance(lat_f, lon_f, cfg.latitude, cfg.longitude)
    allowed_r = cfg.allowed_radius_meters or 50.0

    # 5. Reject if outside allowed institution radius
    if dist > allowed_r:
        return {
            "valid": False,
            "error": f"Outside allowed attendance geofence! You are {dist:.1f}m away from {cfg.name} (maximum allowed radius: {allowed_r:.0f}m).",
            "code": "OUTSIDE_RADIUS",
            "distance": dist,
            "allowed_radius": allowed_r
        }

    return {
        "valid": True,
        "distance": dist,
        "status": f"Verified ({dist:.1f}m <= {allowed_r:.0f}m)",
        "config": cfg
    }


# ----------------- ROUTES -----------------

@app.get("/api/institution/config")
def get_institution_config(db: Session = Depends(get_db)):
    """Fetch current institution geolocation and geofence parameters"""
    cfg = db.query(InstitutionConfig).first()
    if not cfg:
        cfg = InstitutionConfig(
            name="Cooperative Skill Center (NCCT / VAMNICOM)",
            latitude=28.6139,
            longitude=77.2090,
            allowed_radius_meters=50.0,
            max_accuracy_threshold=100.0,
            enforce_geofence=True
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
            "updated_at": cfg.updated_at.isoformat() if cfg.updated_at else None
        }
    }

@app.put("/api/institution/config")
def update_institution_config(req: InstitutionConfigUpdate, current_user: User = Depends(require_role("admin", "ncct_admin")), db: Session = Depends(get_db)):
    """Admin endpoint to configure campus coordinates and allowed attendance radius"""
    allowed_roles = {"admin", "ncct_admin", "institution_admin", "trainer"}
    if req.requester_role and req.requester_role not in allowed_roles:
        raise HTTPException(
            status_code=403,
            detail="Unauthorized: Only institution administrators and trainers can update geofence parameters."
        )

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
            "updated_at": cfg.updated_at.isoformat() if cfg.updated_at else None
        }
    }

@app.get("/api/health")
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
        "timestamp": datetime.now().isoformat()
    }

# 1. Authentication
@app.post("/api/auth/login")
def login(req: LoginRequest, db: Session = Depends(get_db)):
    identifier = req.email_or_id.strip()
    user = db.query(User).filter(
        (User.email.ilike(identifier)) | 
        (User.student_id == identifier) | 
        (User.name.ilike(identifier))
    ).first()

    if not user:
        raise HTTPException(
            status_code=401, 
            detail="Account not found. For students, please ensure your administrator has registered your Student ID."
        )

    # Secure Password validation via bcrypt with transparent migration (Task 1)
    # Hardcoded bypass pass123 is strictly removed
    req_pass = req.password.strip() if req.password else ""
    is_valid, new_hash = verify_and_migrate_password(req_pass, user.password_hash)
    if not is_valid:
        raise HTTPException(status_code=401, detail="Incorrect password. Please verify your credentials.")

    if new_hash:
        user.password_hash = new_hash
        db.commit()

    # Generate cryptographically signed JWT access and refresh tokens (Task 2)
    access_token = create_access_token(
        user_id=user.id,
        role=user.role,
        email=user.email,
        student_id=user.student_id
    )
    refresh_token = create_refresh_token(
        user_id=user.id,
        role=user.role,
        email=user.email
    )

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "student_id": user.student_id,
            "roll_number": user.roll_number,
            "name": user.name,
            "email": user.email,
            "role": user.role,
            "department": user.department,
            "semester": user.semester,
            "degree": user.degree,
            "skills": user.skills,
            "avatar": user.avatar
        }
    }

@app.post("/api/auth/refresh")
def refresh_token_endpoint(req: RefreshTokenRequest, db: Session = Depends(get_db)):
    try:
        payload = decode_token(req.refresh_token.strip(), expected_type="refresh")
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"Invalid or expired refresh token: {e}")
    
    user_id = payload.get("user_id")
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=401, detail="User account no longer exists.")

    new_access_token = create_access_token(
        user_id=user.id,
        role=user.role,
        email=user.email,
        student_id=user.student_id
    )
    return {
        "access_token": new_access_token,
        "token_type": "bearer"
    }

@app.post("/api/auth/logout")
def logout(current_user: User = Depends(auth_get_current_user)):
    return {"success": True, "message": "Successfully logged out."}

# 1b. Registration (Admin & Trainer only)
class RegisterRequest(BaseModel):
    name: str
    email: str
    password: str
    role: str = "admin"            # admin | trainer only
    student_id: Optional[str] = None
    roll_number: Optional[str] = None
    department: Optional[str] = "Cooperative Administration"
    semester: Optional[str] = "Staff"
    degree: Optional[str] = "M.Tech"
    gender: Optional[str] = "Male"
    skills: Optional[str] = ""

@app.post("/api/auth/register")
def register(req: RegisterRequest, db: Session = Depends(get_db)):
    """Register a new admin or trainer account. Student accounts can only be created by an Admin."""
    if req.role == "student":
        raise HTTPException(
            status_code=403, 
            detail="Student self-registration is disabled. Students must be registered by an Administrator in the Admin Portal."
        )

    allowed_roles = {"admin", "trainer"}
    if req.role not in allowed_roles:
        raise HTTPException(status_code=400, detail=f"Invalid role '{req.role}'. Allowed roles: {allowed_roles}")

    # Check duplicate email
    if db.query(User).filter(User.email.ilike(req.email.strip())).first():
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    # Check duplicate student_id (if provided)
    if req.student_id and db.query(User).filter(User.student_id == req.student_id.strip()).first():
        raise HTTPException(status_code=409, detail="A user with this Student ID already exists.")

    # Auto-generate student_id for students if not provided
    sid = req.student_id.strip() if req.student_id else None
    if not sid:
        if req.role == "student":
            import random as _rnd
            sid = str(_rnd.randint(1000000, 9999999))
            while db.query(User).filter(User.student_id == sid).first():
                sid = str(_rnd.randint(1000000, 9999999))
        elif req.role == "admin":
            count = db.query(User).filter(User.role == "admin").count()
            sid = f"ADMIN{count + 1:03d}"
        elif req.role == "trainer":
            count = db.query(User).filter(User.role == "trainer").count()
            sid = f"TRN{count + 1:03d}"

    new_user = User(
        student_id=sid,
        roll_number=req.roll_number.strip() if req.roll_number else "",
        name=req.name.strip(),
        email=req.email.strip().lower(),
        password_hash=hash_password(req.password),   # securely hashed with bcrypt
        role=req.role,
        department=req.department or "Computer Science & Engineering",
        semester=req.semester or "Sem 1",
        degree=req.degree or "B.Tech",
        gender=req.gender or "Male",
        skills=req.skills or "",
        avatar="https://images.unsplash.com/photo-1535713875002-d1d0cf377fde?w=150"
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    return {
        "success": True,
        "message": f"Account created successfully for {new_user.name}.",
        "user": {
            "id": new_user.id,
            "student_id": new_user.student_id,
            "name": new_user.name,
            "email": new_user.email,
            "role": new_user.role,
            "department": new_user.department,
            "semester": new_user.semester,
            "degree": new_user.degree,
            "skills": new_user.skills,
            "avatar": new_user.avatar
        }
    }

@app.get("/api/users/me")
def get_my_profile(current_user: User = Depends(auth_get_current_user)):
    return {
        "id": current_user.id,
        "student_id": current_user.student_id,
        "roll_number": current_user.roll_number,
        "name": current_user.name,
        "email": current_user.email,
        "role": current_user.role,
        "department": current_user.department,
        "semester": current_user.semester,
        "degree": current_user.degree,
        "skills": current_user.skills,
        "avatar": current_user.avatar
    }

@app.get("/api/students")
def get_students(current_user: User = Depends(auth_get_current_user), db: Session = Depends(get_db)):
    if current_user.role == "student":
        students = [current_user]
    else:
        students = db.query(User).filter(User.role == "student").all()
    today = datetime.now().strftime("%Y-%m-%d")
    total_sessions = db.query(Attendance.date).distinct().count()
    result = []
    for s in students:
        att_count = db.query(Attendance).filter(
            Attendance.user_id == s.id,
            Attendance.status == "Present"
        ).count()
        present_today = db.query(Attendance).filter(
            Attendance.user_id == s.id, Attendance.date == today
        ).first() is not None
        verified_count = db.query(StudentSkill).filter(
            StudentSkill.user_id == s.id,
            StudentSkill.verified == True
        ).count()
        att_rate = round(min(100.0, (att_count / total_sessions) * 100.0), 1) if total_sessions > 0 else 0.0
        
        result.append({
            "id": s.id,
            "student_id": s.student_id,
            "roll_number": s.roll_number,
            "name": s.name,
            "email": s.email,
            "department": s.department,
            "semester": s.semester,
            "skills": s.skills,
            "verified_skills_count": verified_count,
            "avatar": s.avatar,
            "attendance_count": att_count,
            "attendance_rate": att_rate,
            "present_today": present_today
        })
    return result

@app.get("/api/admins")
def get_admins(current_user: User = Depends(require_role("admin", "ncct_admin")), db: Session = Depends(get_db)):
    """Return only institutional and staff admin profiles (Admin Portal DB)"""
    admins = db.query(User).filter(User.role != "student").all()
    return [
        {
            "id": u.id,
            "student_id": u.student_id,
            "roll_number": u.roll_number,
            "name": u.name,
            "email": u.email,
            "role": u.role,
            "department": u.department,
            "semester": u.semester,
            "degree": u.degree,
            "skills": u.skills,
            "avatar": u.avatar
        }
        for u in admins
    ]

@app.post("/api/students/add")
def add_student(
    req: AddStudentRequest, 
    current_user: User = Depends(require_role("admin", "ncct_admin")), 
    db: Session = Depends(get_db)
):
    """Register a new student into the SQLite DB and students.csv"""
    sid = req.id.strip()
    # Check for duplicate
    existing = db.query(User).filter(User.student_id == sid).first()
    if existing:
        return {"success": False, "message": f"Student ID {sid} is already registered as '{existing.name}'."}

    email = req.email or f"{sid}@coopsync.edu"
    # Ensure email uniqueness
    if db.query(User).filter(User.email == email).first():
        email = f"{sid}_{req.name.replace(' ', '').lower()}@coopsync.edu"

    user = User(
        student_id=sid,
        roll_number=req.roll or sid,
        name=req.name.strip().title(),
        email=email,
        password_hash=hash_password(req.password or "pass123"),
        role="student",
        department=req.dept or "Computer Science & Engineering",
        semester=req.sem or "Sem 5",
        degree=req.course or "B.Tech",
        gender=req.gender or "Male",
        skills=req.skills or "Python, OpenCV, Machine Learning",
        avatar=f"https://ui-avatars.com/api/?name={req.name.replace(' ', '+')}&background=6366f1&color=fff&size=150"
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    # Also append to students.csv so face_engine picks up on next train
    students_csv = os.path.join(get_workspace_root(), "students.csv")
    try:
        with open(students_csv, "a", newline="", encoding="utf-8") as f:
            import csv as csv_mod
            writer = csv_mod.writer(f)
            writer.writerow([sid, req.name.strip().lower(), req.roll or sid, req.gender or "Male",
                              req.dept or "CSE", req.year or "3rd Year", req.course or "B.Tech",
                              req.sem or "Sem 5"])
    except Exception as e:
        print(f"[API] Warning: could not append to students.csv: {e}")

    # Update face_engine cache so recognition is aware immediately
    face_engine.student_info_cache[sid] = {
        "student_id": sid,
        "name": req.name.strip().title(),
        "roll_number": req.roll or sid,
        "gender": req.gender or "Male",
        "department": req.dept or "Computer Science & Engineering",
        "year": req.year or "3rd Year",
        "degree": req.course or "B.Tech",
        "semester": req.sem or "Sem 5"
    }

    # Create dataset directory for photos
    dataset_dir = os.path.join(get_workspace_root(), "dataset", sid)
    os.makedirs(dataset_dir, exist_ok=True)

    return {
        "success": True,
        "message": f"✅ {req.name.strip().title()} (ID: {sid}) registered successfully! Now capture 30+ face photos to train the recognition model.",
        "student_id": sid,
        "user_id": user.id,
        "email": email,
        "password": req.password or "pass123"
    }

@app.put("/api/students/{student_id}")
def update_student(
    student_id: str,
    req: UpdateStudentRequest,
    current_user: User = Depends(auth_get_current_user),
    db: Session = Depends(get_db)
):
    """Update student info in DB, students.csv, and face_engine cache with strict RBAC"""
    sid = str(student_id).strip()
    user = db.query(User).filter(User.student_id == sid).first()
    if not user:
        raise HTTPException(status_code=404, detail=f"Student ID {sid} not found")

    verify_ownership_or_roles(
        current_user,
        target_student_id=user.student_id,
        target_user_id=user.id,
        elevated_roles=["trainer", "admin", "ncct_admin"]
    )

    if current_user.role == "student" and req.skills is not None and req.skills.strip() != (user.skills or "").strip():
        raise HTTPException(
            status_code=403,
            detail="Students cannot self-modify verified skills. Complete courses or contact faculty verification."
        )

    if req.name: user.name = req.name.strip().title()
    if req.roll: user.roll_number = req.roll.strip()
    if req.gender: user.gender = req.gender
    if req.dept: user.department = req.dept
    if req.sem: user.semester = req.sem
    if req.course: user.degree = req.course
    if req.skills is not None and current_user.role != "student":
        user.skills = req.skills
    if req.email: user.email = req.email
    db.commit()
    db.refresh(user)

    # Update in students.csv
    workspace_root = get_workspace_root()
    csv_path = os.path.join(workspace_root, "students.csv")
    if os.path.exists(csv_path):
        try:
            rows = []
            with open(csv_path, "r", newline="", encoding="utf-8") as f:
                for row in csv.reader(f):
                    if row and row[0].strip() == sid:
                        rows.append([
                            sid,
                            user.name.lower(),
                            user.roll_number,
                            user.gender or "Male",
                            user.department or "CSE",
                            "3rd Year",
                            user.degree or "B.Tech",
                            user.semester or "Sem 5"
                        ])
                    elif row:
                        rows.append(row)
            with open(csv_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerows(rows)
        except Exception as e:
            print(f"[API] Error updating students.csv: {e}")

    # Update face_engine cache
    face_engine.student_info_cache[sid] = {
        "student_id": sid,
        "name": user.name,
        "roll_number": user.roll_number,
        "gender": user.gender,
        "department": user.department,
        "year": "3rd Year",
        "degree": user.degree,
        "semester": user.semester
    }
    if sid.isdigit():
        face_engine.labels[int(sid)] = user.name

    return {"success": True, "message": f"✅ Student {user.name} ({sid}) updated successfully!"}

@app.delete("/api/students/{student_id}")
def delete_student(student_id: str, current_user: User = Depends(require_role("admin", "ncct_admin")), db: Session = Depends(get_db)):
    """Delete a student from DB, students.csv, labels.csv, dataset folder, and face_engine"""
    import shutil
    import glob
    sid = str(student_id).strip()

    # 1. Delete from DB (and their attendance records)
    user = db.query(User).filter(User.student_id == sid).first()
    if not user and sid.isdigit():
        user = db.query(User).filter(User.id == int(sid)).first()
    if not user:
        user = db.query(User).filter(User.roll_number == sid).first()

    deleted_name = sid
    if user:
        deleted_name = user.name
        sid = user.student_id or str(user.id)
        db.query(Attendance).filter(Attendance.user_id == user.id).delete()
        db.delete(user)
        db.commit()

    workspace_root = get_workspace_root()

    # 2. Delete from students.csv
    csv_path = os.path.join(workspace_root, "students.csv")
    if os.path.exists(csv_path):
        try:
            rows = []
            with open(csv_path, "r", newline="", encoding="utf-8") as f:
                for row in csv.reader(f):
                    if row and row[0].strip() != sid:
                        rows.append(row)
            with open(csv_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerows(rows)
        except Exception as e:
            print(f"[API] Error deleting from students.csv: {e}")

    # 3. Delete from data/labels.csv
    labels_path = os.path.join(get_data_dir(), "labels.csv")
    if os.path.exists(labels_path):
        try:
            l_rows = []
            with open(labels_path, "r", newline="", encoding="utf-8") as f:
                for row in csv.reader(f):
                    if row and row[0].strip() != sid:
                        l_rows.append(row)
            with open(labels_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerows(l_rows)
        except Exception as e:
            print(f"[API] Error deleting from labels.csv: {e}")

    # 4. Delete dataset folder and any root dataset images
    dataset_dir = os.path.join(workspace_root, "dataset", sid)
    if os.path.exists(dataset_dir):
        try:
            shutil.rmtree(dataset_dir, ignore_errors=True)
        except Exception as e:
            print(f"[API] Error deleting dataset folder: {e}")

    # Remove user.<sid>.* images directly in dataset/
    for img_file in glob.glob(os.path.join(workspace_root, "dataset", f"user.{sid}.*")):
        try:
            os.remove(img_file)
        except Exception as e:
            print(f"[API] Error removing image file {img_file}: {e}")

    # 5. Remove from face_engine cache & reload labels
    if sid in face_engine.student_info_cache:
        del face_engine.student_info_cache[sid]
    if sid.isdigit() and int(sid) in face_engine.labels:
        del face_engine.labels[int(sid)]
    face_engine.load_labels_and_students()

    return {
        "success": True,
        "message": f"🗑️ Student {deleted_name} (ID: {sid}) deleted completely from system and dataset."
    }

@app.post("/api/students/capture-sample")
def capture_sample(
    req: CaptureSampleRequest, 
    current_user: User = Depends(require_role("trainer", "admin", "ncct_admin")), 
    db: Session = Depends(get_db)
):
    """Save a face photo sample to dataset/<student_id>/ for LBPH training with strict biometric quality validation"""
    # Server-side RBAC: Only trainer or admin can enroll or capture samples (Task 4)

    sid = req.student_id.strip()
    if not sid:
        return {"success": False, "error": "Invalid student ID: Student ID cannot be empty."}

    workspace_root = get_workspace_root()

    # 3. Decode base64 image
    try:
        b64_data = req.image_base64
        if "," in b64_data:
            b64_data = b64_data.split(",", 1)[1]
        img_bytes = base64.b64decode(b64_data)
        nparr = np.frombuffer(img_bytes, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        if img is None:
            return {"success": False, "error": "Malformed image payload: Unable to decode camera frame."}
    except Exception as e:
        return {"success": False, "error": f"Failed to process image: {str(e)}"}

    # 4. Biometric Quality Validation
    # Brightness Check (Grayscale mean intensity)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    brightness = float(np.mean(gray))
    if brightness < 20.0:
        return {
            "success": False,
            "quality_passed": False,
            "error": f"Sample rejected: Too dark ({brightness:.1f}/255). Please ensure adequate face lighting.",
            "quality": {"brightness": brightness, "sharpness": 0, "faces_detected": 0}
        }
    if brightness >= 240.0:
        return {
            "success": False,
            "quality_passed": False,
            "error": f"Sample rejected: Too bright / glare ({brightness:.1f}/255). Please adjust room lighting.",
            "quality": {"brightness": brightness, "sharpness": 0, "faces_detected": 0}
        }

    # Face Detection Check (Cascade Classifier)
    cascade_candidates = [
        os.path.join(get_data_dir(), "haarcascade_frontalface_default.xml"),
        cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    ]
    cascade_path = next((p for p in cascade_candidates if os.path.exists(p)), cascade_candidates[0])
    face_cascade = cv2.CascadeClassifier(cascade_path)

    eq_gray = cv2.equalizeHist(gray)
    faces = face_cascade.detectMultiScale(eq_gray, scaleFactor=1.1, minNeighbors=3, minSize=(30, 30))
    if len(faces) == 0:
        faces = face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=2, minSize=(30, 30))
    if len(faces) == 0 and img.shape[0] <= 320 and img.shape[1] <= 320:
        # Pre-cropped face view
        faces = [(int(img.shape[1]*0.1), int(img.shape[0]*0.1), int(img.shape[1]*0.8), int(img.shape[0]*0.8))]

    if len(faces) == 0:
        return {
            "success": False,
            "quality_passed": False,
            "error": "No face detected in camera view. Please center your face in the oval guide.",
            "quality": {"faces_detected": 0, "brightness": brightness, "sharpness": 0}
        }
    if len(faces) > 1:
        return {
            "success": False,
            "quality_passed": False,
            "error": f"Multiple faces detected ({len(faces)}). Please ensure only 1 person is in camera view.",
            "quality": {"faces_detected": len(faces), "brightness": brightness, "sharpness": 0}
        }

    (x, y, w, h) = faces[0]

    # Face Size Check
    if (img.shape[0] > 300 or img.shape[1] > 300) and (w < 50 or h < 50):
        return {
            "success": False,
            "quality_passed": False,
            "error": f"Face too small or distant ({w}x{h}px). Please move slightly closer to camera.",
            "quality": {"face_size": [int(w), int(h)], "brightness": brightness, "sharpness": 0}
        }

    # Sharpness Check using Laplacian variance
    face_roi = gray[y:y+h, x:x+w]
    sharpness = float(cv2.Laplacian(face_roi, cv2.CV_64F).var()) if face_roi.size > 0 else 0.0
    if sharpness < 18.0:
        return {
            "success": False,
            "quality_passed": False,
            "error": f"Sample slightly blurry (Sharpness {sharpness:.1f} < 18). Please hold steady.",
            "quality": {"sharpness": sharpness, "brightness": brightness, "faces_detected": 1}
        }

    # 5. Crop face ROI with balanced padding (12% w, 15% h) and normalize to 200x200 grayscale
    pad_x = int(0.12 * w)
    pad_y = int(0.15 * h)
    x1 = max(0, x - pad_x)
    y1 = max(0, y - pad_y)
    x2 = min(img.shape[1], x + w + pad_x)
    y2 = min(img.shape[0], y + h + pad_y)
    cropped_roi = img[y1:y2, x1:x2]

    gray_roi = cv2.cvtColor(cropped_roi, cv2.COLOR_BGR2GRAY)
    face_200 = cv2.resize(gray_roi, (200, 200))
    face_200 = cv2.equalizeHist(face_200)

    # 6. Save sample to dataset/<student_id>/
    dataset_dir = os.path.join(workspace_root, "dataset", sid)
    os.makedirs(dataset_dir, exist_ok=True)

    existing = [f for f in os.listdir(dataset_dir) if f.lower().endswith(('.jpg', '.jpeg', '.png'))]
    sample_num = len(existing) + 1
    filename = f"{sid}_{sample_num}.jpg"
    filepath = os.path.join(dataset_dir, filename)

    try:
        cv2.imwrite(filepath, face_200)
    except Exception as e:
        return {"success": False, "error": f"Failed to save biometric sample to disk: {str(e)}"}

    total = sample_num
    target = req.target_samples or 50
    ready_to_train = total >= 20

    return {
        "success": True,
        "quality_passed": True,
        "sharpness": round(sharpness, 1),
        "brightness": round(brightness, 1),
        "faces_detected": 1,
        "message": f"Sample #{total} captured! ({total}/{target})",
        "samples_count": total,
        "target_samples": target,
        "ready_to_train": ready_to_train,
        "quality": {
            "sharpness": round(sharpness, 1),
            "brightness": round(brightness, 1),
            "faces_detected": 1,
            "face_box": {"x": int(x), "y": int(y), "w": int(w), "h": int(h)}
        }
    }

@app.post("/api/students/{student_id}/reset-samples")
def reset_student_samples(student_id: str, payload: dict = Body(default={}), db: Session = Depends(get_db)):
    """Reset / clear existing face samples for a student before retaking enrollment"""
    requester_role = payload.get("requester_role", "admin").lower()
    if requester_role == "student":
        return {"success": False, "error": "Unauthorized: Students cannot clear face enrollment samples."}
    
    sid = student_id.strip()
    workspace_root = get_workspace_root()
    dataset_dir = os.path.join(workspace_root, "dataset", sid)
    
    cleared = 0
    if os.path.exists(dataset_dir):
        for f in os.listdir(dataset_dir):
            if f.lower().endswith(('.jpg', '.jpeg', '.png')):
                try:
                    os.remove(os.path.join(dataset_dir, f))
                    cleared += 1
                except Exception:
                    pass
    return {
        "success": True,
        "message": f"Successfully cleared {cleared} face samples for student ID {sid}.",
        "samples_count": 0
    }

@app.get("/api/students/{student_id}/samples-count")
def get_student_samples_count(student_id: str):
    """Retrieve existing biometric sample count for a student"""
    sid = student_id.strip()
    workspace_root = get_workspace_root()
    dataset_dir = os.path.join(workspace_root, "dataset", sid)
    count = 0
    if os.path.exists(dataset_dir):
        count = len([f for f in os.listdir(dataset_dir) if f.lower().endswith(('.jpg', '.jpeg', '.png'))])
    return {
        "success": True,
        "student_id": sid,
        "samples_count": count
    }

# ----------------- ASYNCHRONOUS MODEL RETRAINING MANAGER -----------------

class ModelTrainingManager:
    def __init__(self):
        self.lock = threading.Lock()
        self.state = {
            "status": "idle",  # "idle" | "queued" | "processing" | "completed" | "failed"
            "progress": 0,
            "message": "LBPH Model ready in memory.",
            "samples_processed": 0,
            "total_samples": 0,
            "classes_trained": 0,
            "started_at": None,
            "completed_at": None,
            "error": None
        }

    def get_status(self):
        with self.lock:
            return dict(self.state)

    def start_training(self, requester_role: str = "admin"):
        if (requester_role or "").lower() == "student":
            return {"success": False, "message": "Unauthorized: Only institution admins and trainers can trigger model retraining."}
        
        with self.lock:
            if self.state["status"] in ("queued", "processing"):
                return {"success": False, "message": "Model retraining is already in progress. Please wait for completion."}
            
            self.state["status"] = "queued"
            self.state["progress"] = 5
            self.state["message"] = "Retraining job queued. Initializing biometric pipeline..."
            self.state["started_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            self.state["completed_at"] = None
            self.state["error"] = None
            
        t = threading.Thread(target=self._run_training_worker, daemon=True)
        t.start()
        
        return {
            "success": True,
            "status": "queued",
            "message": "Model retraining triggered asynchronously. Polling enabled."
        }

    def _run_training_worker(self):
        try:
            with self.lock:
                self.state["status"] = "processing"
                self.state["progress"] = 10
                self.state["message"] = "Scanning dataset directories and loading student records..."

            workspace_root = get_workspace_root()
            dataset_dir = os.path.join(workspace_root, "dataset")
            data_dir = get_data_dir()
            os.makedirs(data_dir, exist_ok=True)

            classifier_path = os.path.join(data_dir, "classifier.xml")
            classifier_backup_path = os.path.join(data_dir, "classifier.xml.bak")
            classifier_tmp_path = os.path.join(data_dir, "classifier_tmp.xml")
            labels_csv_path = os.path.join(data_dir, "labels.csv")
            students_csv_path = os.path.join(workspace_root, "students.csv")

            if not os.path.exists(dataset_dir):
                raise ValueError("No dataset/ directory found. Capture face photos first.")

            # Load students.csv to map student_id to name
            students_map = {}
            if os.path.exists(students_csv_path):
                try:
                    with open(students_csv_path, "r", newline="", encoding="utf-8") as f:
                        for row in csv.reader(f):
                            if row and len(row) >= 2:
                                students_map[row[0].strip()] = row[1].strip().title()
                except Exception:
                    pass

            # Gather all sample files across students
            all_sample_files = []
            for s_folder in os.listdir(dataset_dir):
                folder_path = os.path.join(dataset_dir, s_folder)
                if not os.path.isdir(folder_path):
                    continue
                s_id = s_folder.strip()
                for f in os.listdir(folder_path):
                    if f.lower().endswith(('.jpg', '.jpeg', '.png')):
                        all_sample_files.append((s_id, os.path.join(folder_path, f)))

            total_samples = len(all_sample_files)
            if total_samples < 2:
                raise ValueError(f"Insufficient face samples to train ({total_samples} found). Capture at least 10 face samples.")

            with self.lock:
                self.state["total_samples"] = total_samples
                self.state["samples_processed"] = 0
                self.state["progress"] = 15
                self.state["message"] = f"Found {total_samples} samples across dataset folders. Normalizing biometric ROIs..."

            face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
            faces_data = []
            labels_data = []
            label_map = {}
            label_counter = 0

            processed = 0
            for s_id, img_path in all_sample_files:
                if s_id.isdigit():
                    numeric_label = int(s_id)
                else:
                    if s_id not in label_map.values():
                        label_counter += 1
                        numeric_label = label_counter
                    else:
                        numeric_label = [k for k, v in label_map.items() if v == s_id][0]

                label_map[numeric_label] = s_id

                img = cv2.imread(img_path, cv2.IMREAD_GRAYSCALE)
                if img is not None:
                    if img.shape[0] <= 250 and img.shape[1] <= 250:
                        face_roi = cv2.resize(img, (200, 200))
                    else:
                        detected = face_cascade.detectMultiScale(img, 1.05, 2, minSize=(30, 30))
                        if len(detected) > 0:
                            (x, y, w, h) = detected[0]
                            face_roi = cv2.resize(img[y:y+h, x:x+w], (200, 200))
                        else:
                            face_roi = cv2.resize(img, (200, 200))

                    face_roi = cv2.equalizeHist(face_roi)
                    faces_data.append(face_roi)
                    labels_data.append(numeric_label)

                processed += 1
                # Real progress calculation from 15% to 75%
                pct = int(15 + (processed / total_samples) * 60)
                with self.lock:
                    self.state["samples_processed"] = processed
                    self.state["progress"] = pct
                    self.state["message"] = f"Processed {processed}/{total_samples} samples ({pct}%)..."

            if len(faces_data) < 2:
                raise ValueError("Could not extract at least 2 valid face samples.")

            with self.lock:
                self.state["progress"] = 80
                self.state["message"] = "Fitting LBPH model to biometric face histograms..."

            if not (hasattr(cv2, "face") and hasattr(cv2.face, "LBPHFaceRecognizer_create")):
                raise RuntimeError("OpenCV LBPH module not found. Run: pip install opencv-contrib-python")

            recognizer = cv2.face.LBPHFaceRecognizer_create()
            recognizer.train(faces_data, np.array(labels_data))

            with self.lock:
                self.state["progress"] = 90
                self.state["message"] = "Backing up existing classifier and atomically saving updated model..."

            # 1. Backup existing active model
            if os.path.exists(classifier_path):
                shutil.copy2(classifier_path, classifier_backup_path)

            # 2. Save new model to temporary file
            recognizer.save(classifier_tmp_path)
            del recognizer
            import gc
            gc.collect()

            # 3. Validate new model
            if not os.path.exists(classifier_tmp_path) or os.path.getsize(classifier_tmp_path) < 5000:
                raise RuntimeError("Trained model XML file validation failed (corrupt or empty).")

            # 4. Atomic replacement (safe for Windows file-locks)
            time.sleep(0.15)
            shutil.copy2(classifier_tmp_path, classifier_path)
            try:
                os.remove(classifier_tmp_path)
            except Exception:
                pass

            # 5. Update labels.csv
            with open(labels_csv_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                for num_label, sid in label_map.items():
                    name = students_map.get(sid, f"Student #{sid}")
                    writer.writerow([num_label, name])

            # 6. Safely reload in-memory face recognition engine
            face_engine.model_path = classifier_path
            face_engine.load_model()
            face_engine.load_labels_and_students()

            distinct_classes = len(set(labels_data))
            with self.lock:
                self.state["status"] = "completed"
                self.state["progress"] = 100
                self.state["classes_trained"] = distinct_classes
                self.state["completed_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                self.state["message"] = f"✅ Retraining complete! {processed} samples trained across {distinct_classes} students. Model active."

        except Exception as e:
            # Preserve or restore previous model on failure
            try:
                if os.path.exists(classifier_backup_path) and (not os.path.exists(classifier_path) or os.path.getsize(classifier_path) < 5000):
                    shutil.copy2(classifier_backup_path, classifier_path)
                    face_engine.load_model()
            except Exception:
                pass
            with self.lock:
                self.state["status"] = "failed"
                self.state["progress"] = 0
                self.state["error"] = str(e)
                self.state["completed_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                self.state["message"] = f"Training failed: {str(e)}"

training_manager = ModelTrainingManager()

@app.post("/api/train")
@app.post("/api/train-model")
def trigger_training(current_user: User = Depends(require_role("admin", "ncct_admin", "trainer"))):
    """Trigger asynchronous LBPH model retraining (Admin/Trainer only)"""
    return training_manager.start_training(requester_role=current_user.role)

@app.get("/api/train/status")
@app.get("/api/train-status")
def get_training_status(current_user: User = Depends(auth_get_current_user)):
    """Poll asynchronous model retraining status and actual progress"""
    return training_manager.get_status()

# 2. Face Recognition Attendance (Core Module)
@app.post("/api/attendance/face-recognize")
def recognize_face(req: FaceRecognizeRequest, current_user: User = Depends(auth_get_current_user), db: Session = Depends(get_db)):
    res = face_engine.recognize_base64(req.image_base64, student_id_hint=req.student_id)
    if not res.get("success"):
        return res

    student_id = res.get("student_id")
    student_name = res.get("student_name")
    
    # Find student user in DB
    user = db.query(User).filter(
        (User.student_id == student_id) | (User.name.ilike(student_name))
    ).first()
    
    if not user:
        return {
            "success": False,
            "error": f"Face recognized as '{student_name}' (ID: {student_id}), but this student is not registered in the system database. Please register the student in Student ERP first.",
            "code": "STUDENT_NOT_REGISTERED",
            "student_id": student_id,
            "student_name": student_name
        }

    # Prevent a logged-in student from marking biometric attendance on another student's behalf
    if current_user.role == "student" and user.id != current_user.id:
        raise HTTPException(
            status_code=403,
            detail="Biometric identity does not match your authenticated student account."
        )

    today = datetime.now().strftime("%Y-%m-%d")
    time_now = datetime.now().strftime("%H:%M:%S")

    # Anti-duplicate check for same day
    existing = db.query(Attendance).filter(
        Attendance.user_id == user.id,
        Attendance.date == today
    ).first()

    is_duplicate = existing is not None
    attendance_record = None

    # Validate GPS telemetry if provided with face attendance
    gps_result = validate_student_gps(
        lat=req.latitude,
        lon=req.longitude,
        accuracy=req.accuracy,
        db=db,
        require_gps=False
    )

    if not gps_result["valid"]:
        return {
            "success": False,
            "error": gps_result["error"],
            "code": gps_result.get("code", "GPS_VERIFICATION_FAILED"),
            "distance": gps_result.get("distance"),
            "allowed_radius": gps_result.get("allowed_radius")
        }

    if not is_duplicate:
        att = Attendance(
            user_id=user.id,
            student_id=user.student_id,
            student_name=user.name,
            date=today,
            time=time_now,
            method="Face Recognition" if req.latitude is None else "Face AI + GPS Verified",
            confidence=res.get("confidence", 95.0),
            liveness_verified=res.get("liveness_verified", True),
            status="Present",
            latitude=req.latitude,
            longitude=req.longitude,
            accuracy=req.accuracy,
            distance=gps_result.get("distance"),
            geofence_status=gps_result.get("status", "Verified (Within Radius)"),
            session_id=req.session_id,
            device_info=req.device_info
        )
        db.add(att)
        db.commit()
        db.refresh(att)
        attendance_record = {
            "id": att.id,
            "date": att.date,
            "time": att.time,
            "method": att.method,
            "distance": att.distance,
            "geofence_status": att.geofence_status
        }
    else:
        attendance_record = {
            "id": existing.id,
            "date": existing.date,
            "time": existing.time,
            "method": existing.method,
            "distance": existing.distance,
            "geofence_status": existing.geofence_status
        }

    return {
        "success": True,
        "is_duplicate": is_duplicate,
        "message": "Attendance already marked for today!" if is_duplicate else "Attendance recorded successfully via AI Face Recognition!",
        "student": {
            "id": user.id,
            "student_id": user.student_id,
            "name": user.name,
            "roll_number": user.roll_number,
            "department": user.department,
            "semester": user.semester
        },
        "attendance": attendance_record,
        "metrics": {
            "confidence": res.get("confidence"),
            "liveness_verified": res.get("liveness_verified"),
            "texture_score": res.get("texture_score"),
            "bounding_box": res.get("bounding_box")
        }
    }

# Standalone OpenCV Camera Launcher (proactively bridges existing Python app)
@app.post("/api/attendance/launch-opencv-camera")
def launch_opencv_camera():
    parent_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    facedetector_py = os.path.join(parent_dir, "facedetector.py")
    
    if os.path.exists(facedetector_py):
        try:
            # Spawn independent process
            subprocess.Popen([sys.executable, facedetector_py], cwd=parent_dir)
            return {"success": True, "message": "Launched desktop OpenCV Face Recognition Window!"}
        except Exception as e:
            return {"success": False, "error": str(e)}
    return {"success": False, "error": "facedetector.py not found in parent directory"}

# 3. Dynamic QR Attendance
@app.post("/api/attendance/qr/generate")
def generate_qr(current_user: User = Depends(require_role("trainer", "admin", "ncct_admin"))):
    return generate_dynamic_attendance_qr()

@app.post("/api/attendance/qr/verify")
def verify_qr(req: QRVerifyRequest, current_user: User = Depends(auth_get_current_user), db: Session = Depends(get_db)):
    # Students can only mark attendance for their own authenticated identity
    if current_user.role == "student":
        student_id = current_user.student_id or str(current_user.id)
    else:
        student_id = (req.student_id or "").strip()
        if not student_id:
            return {"success": False, "error": "Student ID is required.", "code": "MISSING_STUDENT_ID"}

    verify_res = verify_attendance_qr(req.qr_text, student_id)
    
    if not verify_res.get("valid"):
        return {"success": False, "error": verify_res.get("error"), "code": "INVALID_OR_EXPIRED_QR"}

    user = db.query(User).filter(
        (User.student_id == student_id) | (User.id == (int(student_id) if student_id.isdigit() else -1))
    ).first()

    if not user:
        import logging
        logging.getLogger("coopsync.security").warning(f"[Security Audit] Rejected QR attendance for unassigned student ID: {student_id}")
        return {"success": False, "error": f"Student ID '{student_id}' is not registered in the system.", "code": "STUDENT_NOT_FOUND"}

    today = datetime.now().strftime("%Y-%m-%d")
    time_now = datetime.now().strftime("%H:%M:%S")

    existing = db.query(Attendance).filter(
        Attendance.user_id == user.id,
        Attendance.date == today
    ).first()

    if existing:
        return {
            "success": True,
            "is_duplicate": True,
            "message": "Duplicate scan blocked. Attendance is already recorded today.",
            "student_name": user.name,
            "code": "DUPLICATE_ATTENDANCE"
        }

    # Authoritative Backend GPS Geofence Validation
    gps_result = validate_student_gps(
        lat=req.latitude,
        lon=req.longitude,
        accuracy=req.accuracy,
        db=db,
        require_gps=True
    )

    if not gps_result["valid"]:
        return {
            "success": False,
            "error": gps_result["error"],
            "code": gps_result.get("code", "GPS_VERIFICATION_FAILED"),
            "distance": gps_result.get("distance"),
            "allowed_radius": gps_result.get("allowed_radius")
        }

    att = Attendance(
        user_id=user.id,
        student_id=user.student_id,
        student_name=user.name,
        date=today,
        time=time_now,
        method="QR + Real GPS Verification",
        confidence=100.0,
        liveness_verified=True,
        status="Present",
        latitude=req.latitude,
        longitude=req.longitude,
        accuracy=req.accuracy,
        distance=gps_result.get("distance"),
        geofence_status=gps_result.get("status", "Verified (Within Radius)"),
        session_id=req.session_id or verify_res.get("session_id"),
        device_info=req.device_info
    )
    db.add(att)
    db.commit()
    db.refresh(att)
    if verify_res.get("session_id"):
        mark_qr_session_used(verify_res.get("session_id"), student_id)

    return {
        "success": True,
        "is_duplicate": False,
        "message": f"QR Attendance verified & marked successfully within campus geofence! ({gps_result.get('distance')}m from campus)",
        "student_name": user.name,
        "session_name": verify_res.get("session_name", "Hall 4B"),
        "time": time_now,
        "distance": gps_result.get("distance"),
        "accuracy": req.accuracy,
        "geofence_status": att.geofence_status
    }

# 4. Offline Attendance Sync
@app.post("/api/attendance/sync-offline")
def sync_offline_records(req: OfflineSyncRequest, current_user: Optional[User] = Depends(get_optional_current_user), db: Session = Depends(get_db)):
    synced_count = 0
    flagged_count = 0
    results = []

    for item in req.records:
        user = db.query(User).filter(
            (User.student_id == item.student_id) | (User.name.ilike(item.student_name))
        ).first()
        if not user:
            import logging
            logging.getLogger("coopsync.security").warning(f"[Security Audit] Rejected offline sync record for unverified student: {item.student_id} / {item.student_name}")
            results.append({"student_id": item.student_id, "status": "rejected_unknown_student", "error": f"Student ID '{item.student_id}' is not registered in ERP"})
            continue

        # Prevent a student from synchronizing attendance for another student
        if current_user and current_user.role == "student":
            if (current_user.student_id and item.student_id != current_user.student_id) and (user.id != current_user.id):
                results.append({
                    "student_id": item.student_id,
                    "status": "rejected_unauthorized",
                    "error": "Students may only submit their own offline attendance records."
                })
                continue

        existing = db.query(Attendance).filter(
            Attendance.user_id == user.id,
            Attendance.date == item.date
        ).first()

        if existing:
            results.append({"student_id": item.student_id, "status": "duplicate_skipped"})
            continue

        # Revalidate GPS for offline records on backend (Requirement 14)
        gps_result = validate_student_gps(
            lat=item.latitude,
            lon=item.longitude,
            accuracy=item.accuracy,
            db=db,
            require_gps=False
        )

        if not gps_result["valid"]:
            # If GPS failed or outside radius, do NOT silently accept as present!
            rec_status = "Pending Verification (GPS Flagged)"
            geofence_status_str = f"Flagged: {gps_result['error']}"
            flagged_count += 1
        else:
            rec_status = "Present"
            geofence_status_str = gps_result.get("status", "Offline Sync Verified")
            synced_count += 1

        att = Attendance(
            user_id=user.id,
            student_id=item.student_id,
            student_name=item.student_name,
            date=item.date,
            time=item.time,
            method="Offline Sync (GPS Revalidated)",
            confidence=item.confidence,
            liveness_verified=True,
            status=rec_status,
            latitude=item.latitude,
            longitude=item.longitude,
            accuracy=item.accuracy,
            distance=gps_result.get("distance"),
            geofence_status=geofence_status_str
        )
        db.add(att)
        results.append({
            "student_id": item.student_id,
            "status": rec_status,
            "geofence_status": geofence_status_str
        })
            
    db.commit()
    return {
        "success": True,
        "synced_count": synced_count,
        "flagged_count": flagged_count,
        "total": len(req.records),
        "results": results,
        "message": f"Synchronized {synced_count} offline records ({flagged_count} flagged for manual GPS review)."
    }

# Attendance Logs
@app.get("/api/attendance/logs")
def get_attendance_logs(
    student_id: Optional[str] = None,
    current_user: User = Depends(auth_get_current_user),
    db: Session = Depends(get_db)
):
    query = db.query(Attendance).order_by(Attendance.id.desc())
    if current_user.role == "student":
        query = query.filter(Attendance.user_id == current_user.id)
    elif student_id:
        query = query.filter(Attendance.student_id == student_id)
    logs = query.limit(200).all()
    return logs

@app.put("/api/attendance/{att_id}")
def update_attendance(
    att_id: int,
    req: UpdateAttendanceRequest,
    current_user: User = Depends(require_role("trainer", "admin", "ncct_admin")),
    db: Session = Depends(get_db)
):
    """Admin/Trainer manual override / status correction for a student attendance record"""
    att = db.query(Attendance).filter(Attendance.id == att_id).first()
    if not att:
        raise HTTPException(status_code=404, detail="Attendance record not found")
    if req.status:
        att.status = req.status
    if req.method:
        att.method = req.method
    if req.time:
        att.time = req.time
    if req.date:
        att.date = req.date
    db.commit()
    db.refresh(att)
    return {"success": True, "message": f"Attendance record #{att_id} updated successfully", "record": att}

@app.post("/api/attendance/manual")
def mark_manual_attendance(
    req: ManualAttendanceRequest,
    current_user: User = Depends(require_role("trainer", "admin", "ncct_admin")),
    db: Session = Depends(get_db)
):
    """Admin/Trainer manual mark attendance entry for students encountering camera/proxy issues"""
    user = db.query(User).filter(User.student_id == req.student_id.strip()).first()
    if not user:
        user = db.query(User).filter(User.name.ilike(f"%{req.student_id.strip()}%")).first()
    if not user:
        raise HTTPException(status_code=404, detail=f"Student identifier '{req.student_id}' not found")

    att_date = req.date or datetime.now().strftime("%Y-%m-%d")
    att_time = req.time or datetime.now().strftime("%H:%M:%S")

    existing = db.query(Attendance).filter(
        Attendance.user_id == user.id,
        Attendance.date == att_date
    ).first()

    if existing:
        existing.status = req.status or "Present"
        existing.method = req.method or "Manual Override (Admin)"
        existing.time = att_time
        db.commit()
        db.refresh(existing)
        return {"success": True, "message": f"Updated attendance for {user.name} on {att_date}", "record": existing}

    new_att = Attendance(
        user_id=user.id,
        student_id=user.student_id,
        student_name=user.name,
        date=att_date,
        time=att_time,
        method=req.method or "Manual Override (Admin)",
        confidence=100.0,
        liveness_verified=True,
        status=req.status or "Present"
    )
    db.add(new_att)
    db.commit()
    db.refresh(new_att)
    return {"success": True, "message": f"Manual attendance recorded for {user.name}!", "record": new_att}

@app.delete("/api/attendance/{att_id}")
def delete_attendance(
    att_id: int,
    current_user: User = Depends(require_role("admin", "ncct_admin")),
    db: Session = Depends(get_db)
):
    """Admin delete incorrect or test attendance record"""
    att = db.query(Attendance).filter(Attendance.id == att_id).first()
    if not att:
        raise HTTPException(status_code=404, detail="Record not found")
    db.delete(att)
    db.commit()
    return {"success": True, "message": f"Attendance record #{att_id} deleted."}

@app.post("/api/attendance/clear")
def clear_attendance_logs(
    current_user: User = Depends(require_role("admin", "ncct_admin")),
    db: Session = Depends(get_db)
):
    """Clear attendance history from database and reset attendance.csv"""
    db.query(Attendance).delete()
    db.commit()

    workspace_root = get_workspace_root()
    att_csv = os.path.join(workspace_root, "attendance.csv")
    try:
        with open(att_csv, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["ID", "Name", "Date", "Time", "Method", "Status"])
    except Exception as e:
        print(f"[API] Error resetting attendance.csv: {e}")

    return {"success": True, "message": "Attendance history cleared successfully."}

# 5. Course Management & LMS Engine

def _get_default_course_modules(course_title: str):
    """Returns 5 comprehensive syllabus modules matching the course topic."""
    tl = (course_title or "").lower()
    if "dsa" in tl or "data structure" in tl:
        return [
            (1, "Asymptotic Complexity Analysis & C++/Java STL Containers"),
            (2, "Linear Structures: Linked Lists, Stacks, Queues & Monotonic Stacks"),
            (3, "Trees, Binary Search Trees, Heaps & Priority Queues"),
            (4, "Advanced Graph Algorithms: BFS, DFS, Dijkstra & Kruskal"),
            (5, "Dynamic Programming, Memoization & LeetCode Hard Patterns")
        ]
    elif "operating system" in tl or "os" in tl:
        return [
            (1, "Operating System Architecture, Kernel Modes & POSIX System Calls"),
            (2, "CPU Scheduling Algorithms, Context Switching & Process Lifecycle"),
            (3, "Concurrency, Semaphores, Mutex Locks & Deadlock Avoidance"),
            (4, "Virtual Memory, Multi-level Paging & Page Replacement Algorithms"),
            (5, "File System Implementation, Disk Scheduling & Linux VFS")
        ]
    elif "database" in tl or "dbms" in tl or "sql" in tl:
        return [
            (1, "Relational Model, ER Diagrams & Normalization (1NF to BCNF)"),
            (2, "PostgreSQL Advanced Queries: Joins, Window Functions & CTEs"),
            (3, "ACID Properties, Transaction Concurrency & Isolation Levels"),
            (4, "B-Tree & Hash Indexing, EXPLAIN Query Plans & Sharding"),
            (5, "NoSQL Distributed Systems: MongoDB, Redis Caching & CAP Theorem")
        ]
    elif "vision" in tl or "biometric" in tl or "opencv" in tl:
        return [
            (1, "Computer Vision Core: OpenCV Image Filters, Haar Cascades & LBPH"),
            (2, "Biometric Anti-Spoofing: Laplacian Texture Frequency & Liveness Analysis"),
            (3, "Neural Networks: Forward Propagation, Cross-Entropy Loss & Backprop"),
            (4, "Convolutional Neural Networks (CNNs) & FaceNet Feature Embeddings"),
            (5, "Production Edge Inference & FastAPI Biometrics Microservices")
        ]
    elif "cooperative" in tl or "governance" in tl or "management" in tl:
        return [
            (1, "Principles of Cooperation & Evolution of Indian Cooperative Societies"),
            (2, "Multi-State Co-operative Societies (MSCS) Act 2002 & NCCT Norms"),
            (3, "Democratic Governance, Board Leadership & Member Financial Equity"),
            (4, "Statutory Audit, Accounting Standards & Cooperative Compliance"),
            (5, "Digital Transformation & Technology Modernization in Cooperatives")
        ]
    elif "supply chain" in tl or "iot" in tl or "agri" in tl:
        return [
            (1, "Agri-Cooperative Logistics Architecture & Cold Chain Operations"),
            (2, "IoT Sensor Gateways, Telemetry & Real-Time Warehouse Telematics"),
            (3, "Automated Milk & Grain Collection Systems with Edge Computing"),
            (4, "Inventory Optimization, Batch Traceability & Quality Standards"),
            (5, "Decentralized Cooperative Distribution Networks & Analytics")
        ]
    else:
        return [
            (1, f"{course_title} - Module 1: Foundational Principles & Core Concepts"),
            (2, f"{course_title} - Module 2: Applied Methodologies & Practical Tooling"),
            (3, f"{course_title} - Module 3: Intermediate Architecture & Hands-on Lab"),
            (4, f"{course_title} - Module 4: Advanced Workflows & Industry Best Practices"),
            (5, f"{course_title} - Module 5: Capstone Implementation & Performance Assessment")
        ]

@app.get("/api/courses")
def get_courses(current_user: User = Depends(auth_get_current_user), db: Session = Depends(get_db)):
    return db.query(Course).order_by(Course.id.asc()).all()

@app.post("/api/courses")
def create_course(req: CreateCourseRequest, current_user: User = Depends(require_role("admin", "ncct_admin", "trainer")), db: Session = Depends(get_db)):
    yt_link = req.youtube_url or ("https://www.youtube.com/results?search_query=" + "+".join(req.title.split()))
    
    thumb = (req.thumbnail or "").strip()
    if not thumb:
        import re
        yt_match = re.search(r'(?:v=|\/|embed\/|youtu\.be\/)([0-9A-Za-z_-]{11})', yt_link)
        if yt_match:
            thumb = f"https://img.youtube.com/vi/{yt_match.group(1)}/hqdefault.jpg"
        else:
            thumb = "https://images.unsplash.com/photo-1516321318423-f06f85e504b3?w=600"

    new_course = Course(
        title=req.title,
        category=req.category,
        trainer_name=req.trainer_name or current_user.name,
        duration=req.duration,
        description=req.description,
        youtube_url=yt_link,
        thumbnail=thumb,
        modules_count=5,
        enrolled_count=0
    )
    db.add(new_course)
    db.commit()
    db.refresh(new_course)
    return new_course

# LMS Course Enrollment & Progress Endpoints
@app.post("/api/courses/{course_id}/enroll")
def enroll_course(
    course_id: int,
    current_user: User = Depends(auth_get_current_user),
    db: Session = Depends(get_db)
):
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")

    existing = db.query(CourseEnrollment).filter(
        CourseEnrollment.student_id == current_user.id,
        CourseEnrollment.course_id == course_id
    ).first()

    if existing:
        return {
            "success": True,
            "message": "Student is already enrolled in this course",
            "enrollment": {
                "id": existing.id,
                "course_id": existing.course_id,
                "student_id": existing.student_id,
                "status": existing.enrollment_status,
                "progress_percentage": existing.progress_percentage,
                "completed_modules": existing.completed_modules,
                "total_modules": existing.total_modules
            }
        }

    enrollment = CourseEnrollment(
        student_id=current_user.id,
        course_id=course.id,
        enrollment_date=datetime.utcnow(),
        enrollment_status="Enrolled",
        progress_percentage=0.0,
        completed_modules=0,
        total_modules=5,
        started_at=datetime.utcnow(),
        last_accessed_at=datetime.utcnow()
    )
    db.add(enrollment)
    db.flush()

    modules = _get_default_course_modules(course.title)
    for mod_id, mod_title in modules:
        prog = CourseModuleProgress(
            enrollment_id=enrollment.id,
            module_id=mod_id,
            module_title=mod_title,
            is_completed=False,
            time_spent_minutes=0
        )
        db.add(prog)

    course.enrolled_count = (course.enrolled_count or 0) + 1
    db.commit()
    db.refresh(enrollment)

    return {
        "success": True,
        "message": f"Successfully enrolled in {course.title}",
        "enrollment": {
            "id": enrollment.id,
            "course_id": enrollment.course_id,
            "student_id": enrollment.student_id,
            "status": enrollment.enrollment_status,
            "progress_percentage": enrollment.progress_percentage,
            "completed_modules": enrollment.completed_modules,
            "total_modules": enrollment.total_modules
        }
    }

@app.get("/api/students/me/enrollments")
def get_my_enrollments(
    current_user: User = Depends(auth_get_current_user),
    db: Session = Depends(get_db)
):
    enrollments = db.query(CourseEnrollment).filter(
        CourseEnrollment.student_id == current_user.id
    ).order_by(CourseEnrollment.last_accessed_at.desc()).all()

    result = []
    for enr in enrollments:
        c = enr.course
        result.append({
            "enrollment_id": enr.id,
            "course_id": enr.course_id,
            "course_title": c.title if c else "Unknown Course",
            "category": c.category if c else "General",
            "trainer_name": c.trainer_name if c else "NCCT Faculty",
            "thumbnail": c.thumbnail if c else "",
            "duration": c.duration if c else "6 Weeks",
            "enrollment_date": enr.enrollment_date.isoformat() if enr.enrollment_date else None,
            "status": enr.enrollment_status,
            "progress_percentage": enr.progress_percentage,
            "completed_modules": enr.completed_modules,
            "total_modules": enr.total_modules,
            "started_at": enr.started_at.isoformat() if enr.started_at else None,
            "completed_at": enr.completed_at.isoformat() if enr.completed_at else None,
            "last_accessed_at": enr.last_accessed_at.isoformat() if enr.last_accessed_at else None
        })
    return result

@app.get("/api/courses/{course_id}/progress")
def get_course_progress(
    course_id: int,
    current_user: User = Depends(auth_get_current_user),
    db: Session = Depends(get_db)
):
    enrollment = db.query(CourseEnrollment).filter(
        CourseEnrollment.student_id == current_user.id,
        CourseEnrollment.course_id == course_id
    ).first()

    if not enrollment:
        raise HTTPException(status_code=404, detail="Student is not enrolled in this course")

    modules = db.query(CourseModuleProgress).filter(
        CourseModuleProgress.enrollment_id == enrollment.id
    ).order_by(CourseModuleProgress.module_id.asc()).all()

    return {
        "enrollment_id": enrollment.id,
        "course_id": enrollment.course_id,
        "course_title": enrollment.course.title if enrollment.course else "",
        "status": enrollment.enrollment_status,
        "progress_percentage": enrollment.progress_percentage,
        "completed_modules": enrollment.completed_modules,
        "total_modules": enrollment.total_modules,
        "modules": [
            {
                "id": m.id,
                "module_id": m.module_id,
                "title": m.module_title,
                "is_completed": m.is_completed,
                "score": m.score,
                "completed_at": m.completed_at.isoformat() if m.completed_at else None,
                "time_spent_minutes": m.time_spent_minutes
            }
            for m in modules
        ]
    }

def _derive_skills_for_course(course: Course) -> List[str]:
    """Derive canonical skills associated with a completed course."""
    title_l = (course.title or "").lower()
    cat_l = (course.category or "").lower()
    if "vision" in title_l or "biometric" in title_l or "opencv" in title_l:
        return ["OpenCV", "Computer Vision", "LBPH Biometrics"]
    if "cooperative" in title_l or "governance" in cat_l:
        return ["Cooperative Governance", "MSCS Compliance"]
    if "supply chain" in title_l or "iot" in title_l or "agri" in title_l:
        return ["Agri-IoT", "Supply Chain Telemetry", "MQTT"]
    if "cyber" in title_l or "security" in title_l:
        return ["Cybersecurity", "Cryptography", "OWASP"]
    if "database" in title_l or "dbms" in title_l or "sql" in title_l:
        return ["PostgreSQL", "SQLAlchemy", "ACID Transactions"]
    if "backend" in title_l or "fastapi" in title_l:
        return ["FastAPI", "REST APIs", "Python"]
    return [course.category or "Cooperative Skills"]

def _award_verified_course_skills(user: User, course: Optional[Course], db: Session) -> List[str]:
    """Persist verified skills with course completion evidence; prevents duplicates and student tampering."""
    if not user or not course:
        return []
    new_skills = _derive_skills_for_course(course)
    awarded = []
    current_tokens = [s.strip() for s in (user.skills or "").split(",") if s.strip()]
    current_lower = {s.lower() for s in current_tokens}

    for skill_name in new_skills:
        existing_skill = db.query(StudentSkill).filter(
            StudentSkill.user_id == user.id,
            StudentSkill.skill_name.ilike(skill_name)
        ).first()
        if not existing_skill:
            db.add(StudentSkill(
                user_id=user.id,
                skill_name=skill_name,
                level="Verified Proficient",
                source="Course Completion",
                evidence_ref=f"Course #{course.id}: {course.title}",
                verified=True,
                verified_by="LMS Completion Engine"
            ))
            awarded.append(skill_name)
        if skill_name.lower() not in current_lower:
            current_tokens.append(skill_name)
            current_lower.add(skill_name.lower())

    user.skills = ", ".join(current_tokens)
    return awarded

class VerifySkillRequest(BaseModel):
    skill_name: str
    level: Optional[str] = "Verified Proficient"
    evidence_ref: Optional[str] = "Faculty Evaluation"

@app.get("/api/students/{student_id}/skills")
def get_student_verified_skills(
    student_id: str,
    current_user: User = Depends(auth_get_current_user),
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(
        (User.student_id == student_id) | (User.id == (int(student_id) if student_id.isdigit() else -1))
    ).first()
    if not user:
        raise HTTPException(status_code=404, detail="Student not found")

    verify_ownership_or_roles(
        current_user,
        target_student_id=user.student_id,
        target_user_id=user.id,
        elevated_roles=["trainer", "admin", "ncct_admin", "employer"]
    )
    records = db.query(StudentSkill).filter(StudentSkill.user_id == user.id).order_by(StudentSkill.created_at.desc()).all()
    return {
        "student_id": user.student_id or str(user.id),
        "student_name": user.name,
        "skills_summary": user.skills or "",
        "verified_skills": [
            {
                "id": r.id,
                "skill_name": r.skill_name,
                "level": r.level,
                "source": r.source,
                "evidence_ref": r.evidence_ref,
                "verified": r.verified,
                "verified_by": r.verified_by,
                "created_at": r.created_at.isoformat() if r.created_at else None
            }
            for r in records
        ]
    }

@app.post("/api/students/{student_id}/skills/verify")
def verify_student_skill(
    student_id: str,
    req: VerifySkillRequest,
    current_user: User = Depends(require_role("trainer", "admin", "ncct_admin")),
    db: Session = Depends(get_db)
):
    """Faculty/Admin awards or verifies a student skill with documented evidence."""
    user = db.query(User).filter(
        (User.student_id == student_id) | (User.id == (int(student_id) if student_id.isdigit() else -1))
    ).first()
    if not user:
        raise HTTPException(status_code=404, detail="Student not found")

    s_name = req.skill_name.strip()
    if not s_name:
        raise HTTPException(status_code=400, detail="Skill name cannot be empty")

    existing = db.query(StudentSkill).filter(
        StudentSkill.user_id == user.id,
        StudentSkill.skill_name.ilike(s_name)
    ).first()
    if existing:
        existing.level = req.level or existing.level
        existing.evidence_ref = req.evidence_ref or existing.evidence_ref
        existing.verified = True
        existing.verified_by = current_user.name
    else:
        db.add(StudentSkill(
            user_id=user.id,
            skill_name=s_name,
            level=req.level or "Verified Proficient",
            source="Faculty Verified",
            evidence_ref=req.evidence_ref or "Faculty Evaluation",
            verified=True,
            verified_by=current_user.name
        ))

    tokens = [s.strip() for s in (user.skills or "").split(",") if s.strip()]
    if not any(s.lower() == s_name.lower() for s in tokens):
        tokens.append(s_name)
        user.skills = ", ".join(tokens)

    db.commit()
    return {"success": True, "message": f"Verified skill '{s_name}' recorded for {user.name}."}

@app.put("/api/courses/{course_id}/modules/{module_id}/progress")
def update_module_progress(
    course_id: int,
    module_id: int,
    req: ModuleProgressUpdateRequest,
    current_user: User = Depends(auth_get_current_user),
    db: Session = Depends(get_db)
):
    enrollment = db.query(CourseEnrollment).filter(
        CourseEnrollment.student_id == current_user.id,
        CourseEnrollment.course_id == course_id
    ).first()

    if not enrollment:
        raise HTTPException(status_code=404, detail="Student is not enrolled in this course")

    mod = db.query(CourseModuleProgress).filter(
        CourseModuleProgress.enrollment_id == enrollment.id,
        CourseModuleProgress.module_id == module_id
    ).first()

    if not mod:
        mod = CourseModuleProgress(
            enrollment_id=enrollment.id,
            module_id=module_id,
            module_title=f"Module {module_id}",
            is_completed=req.is_completed,
            score=req.score,
            time_spent_minutes=req.time_spent_minutes or 0,
            completed_at=datetime.utcnow() if req.is_completed else None
        )
        db.add(mod)
    else:
        mod.is_completed = req.is_completed
        mod.completed_at = datetime.utcnow() if req.is_completed else None
        if req.time_spent_minutes:
            mod.time_spent_minutes = (mod.time_spent_minutes or 0) + req.time_spent_minutes
        if req.score is not None:
            mod.score = req.score

    db.flush()

    all_mods = db.query(CourseModuleProgress).filter(
        CourseModuleProgress.enrollment_id == enrollment.id
    ).all()
    completed_count = sum(1 for m in all_mods if m.is_completed)
    total_count = max(len(all_mods), enrollment.total_modules or 5)

    enrollment.completed_modules = completed_count
    enrollment.total_modules = total_count
    enrollment.progress_percentage = round((completed_count / total_count) * 100.0, 1)
    enrollment.last_accessed_at = datetime.utcnow()

    awarded_skills = []
    if enrollment.progress_percentage >= 100.0:
        enrollment.enrollment_status = "Completed"
        enrollment.completed_at = datetime.utcnow()
        awarded_skills = _award_verified_course_skills(current_user, enrollment.course, db)
    elif enrollment.progress_percentage > 0:
        enrollment.enrollment_status = "In Progress"
    else:
        enrollment.enrollment_status = "Enrolled"

    db.commit()
    db.refresh(enrollment)
    db.refresh(mod)

    return {
        "success": True,
        "enrollment_status": enrollment.enrollment_status,
        "progress_percentage": enrollment.progress_percentage,
        "completed_modules": enrollment.completed_modules,
        "total_modules": enrollment.total_modules,
        "awarded_skills": awarded_skills,
        "module": {
            "module_id": mod.module_id,
            "title": mod.module_title,
            "is_completed": mod.is_completed,
            "completed_at": mod.completed_at.isoformat() if mod.completed_at else None
        }
    }

@app.get("/api/students/me/learning-progress")
def get_my_learning_progress(
    current_user: User = Depends(auth_get_current_user),
    db: Session = Depends(get_db)
):
    enrollments = db.query(CourseEnrollment).filter(
        CourseEnrollment.student_id == current_user.id
    ).all()

    total_enrolled = len(enrollments)
    completed_count = sum(1 for e in enrollments if e.enrollment_status == "Completed")
    in_progress_count = sum(1 for e in enrollments if e.enrollment_status == "In Progress")
    avg_progress = (
        round(sum(e.progress_percentage for e in enrollments) / total_enrolled, 1)
        if total_enrolled > 0 else 0.0
    )

    certs_count = db.query(Certificate).filter(
        Certificate.user_id == current_user.id,
        Certificate.status.in_(["Valid", "Verified"])
    ).count()

    return {
        "student_id": current_user.student_id or str(current_user.id),
        "student_name": current_user.name,
        "total_courses_enrolled": total_enrolled,
        "completed_courses": completed_count,
        "in_progress_courses": in_progress_count,
        "average_progress_percentage": avg_progress,
        "certificates_earned": certs_count
    }

@app.post("/api/courses/{course_id}/complete")
def complete_course(
    course_id: int,
    current_user: User = Depends(auth_get_current_user),
    db: Session = Depends(get_db)
):
    enrollment = db.query(CourseEnrollment).filter(
        CourseEnrollment.student_id == current_user.id,
        CourseEnrollment.course_id == course_id
    ).first()

    if not enrollment:
        raise HTTPException(status_code=404, detail="Student is not enrolled in this course")

    modules = db.query(CourseModuleProgress).filter(
        CourseModuleProgress.enrollment_id == enrollment.id
    ).all()

    incomplete = [m for m in modules if not m.is_completed]
    if incomplete or len(modules) == 0:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot complete course: {len(incomplete)} of {len(modules)} modules remain incomplete"
        )

    enrollment.enrollment_status = "Completed"
    enrollment.completed_modules = len(modules)
    enrollment.progress_percentage = 100.0
    enrollment.completed_at = datetime.utcnow()
    enrollment.last_accessed_at = datetime.utcnow()
    awarded_skills = _award_verified_course_skills(current_user, enrollment.course, db)

    db.commit()
    db.refresh(enrollment)

    return {
        "success": True,
        "message": f"Congratulations! You have completed {enrollment.course.title if enrollment.course else 'the course'}",
        "enrollment_id": enrollment.id,
        "status": enrollment.enrollment_status,
        "progress_percentage": 100.0,
        "awarded_skills": awarded_skills,
        "completed_at": enrollment.completed_at.isoformat()
    }

# 6. Gated Digital Certificate Verification & Revocation
@app.get("/api/certificates")
def get_certificates(student_name: Optional[str] = None, current_user: User = Depends(auth_get_current_user), db: Session = Depends(get_db)):
    query = db.query(Certificate)
    if current_user.role == "student":
        query = query.filter(Certificate.user_id == current_user.id)
    elif student_name and student_name.strip():
        from sqlalchemy import or_
        name = student_name.strip()
        tokens = name.split()
        conditions = [Certificate.student_name.ilike(f"%{name}%")]
        if tokens:
            conditions.append(Certificate.student_name.ilike(f"{tokens[0]}"))
        query = query.filter(or_(*conditions))
    return query.order_by(Certificate.id.desc()).all()

@app.post("/api/certificates/generate")
def generate_cert(student_name: str = Body(..., embed=True), course_title: str = Body(..., embed=True), current_user: User = Depends(auth_get_current_user), db: Session = Depends(get_db)):
    s_name = student_name.strip()
    c_title = course_title.strip()

    # Resolve target user securely: students only generate for themselves; staff must specify a registered student
    if current_user.role == "student":
        target_user = current_user
    else:
        target_user = db.query(User).filter(
            (User.name.ilike(s_name)) | (User.student_id == s_name)
        ).first()
        if not target_user:
            raise HTTPException(status_code=404, detail=f"Student '{s_name}' not found in ERP")

    course = db.query(Course).filter(Course.title.ilike(c_title)).first()
    if not course:
        raise HTTPException(status_code=404, detail=f"Course '{c_title}' does not exist in curriculum")

    enrollment = db.query(CourseEnrollment).filter(
        CourseEnrollment.student_id == target_user.id,
        CourseEnrollment.course_id == course.id
    ).first()
    if not enrollment:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot issue certificate: {target_user.name} must be enrolled in '{course.title}' first."
        )
    if enrollment.progress_percentage < 100.0 or enrollment.enrollment_status != "Completed":
        raise HTTPException(
            status_code=400,
            detail=f"Cannot issue certificate: Only {enrollment.progress_percentage}% of '{course.title}' completed. Complete all modules first."
        )

    # Prevent duplicate valid/verified certificates for same user and course
    existing = db.query(Certificate).filter(
        Certificate.user_id == target_user.id,
        Certificate.status.in_(["Valid", "Verified"]),
        (Certificate.course_id == course.id) | (Certificate.course_title.ilike(course.title))
    ).first()

    if existing:
        return {
            "success": True,
            "certificate_id": existing.certificate_no,
            "student_name": existing.student_name,
            "course_title": existing.course_title,
            "download_url": f"/api/certificates/download/{existing.certificate_no}",
            "verify_url": f"/api/certificates/verify/{existing.certificate_no}",
            "message": f"Certificate already verified for {existing.student_name}!"
        }

    cert_id = f"CS-{int(datetime.now().timestamp())}-{random.randint(100, 999)}"
    issue_date = datetime.now().strftime("%B %d, %Y")

    try:
        generate_pdf_certificate(
            student_name=target_user.name,
            course_title=course.title,
            cert_id=cert_id,
            grade="A+",
            issue_date=issue_date
        )

        cert = Certificate(
            certificate_no=cert_id,
            user_id=target_user.id,
            course_id=course.id,
            student_name=target_user.name,
            course_title=course.title,
            issue_date=issue_date,
            grade="A+",
            status="Valid"
        )
        db.add(cert)
        db.commit()
        db.refresh(cert)
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Certificate generation failed: {exc}")

    return {
        "success": True,
        "certificate_id": cert_id,
        "student_name": cert.student_name,
        "course_title": cert.course_title,
        "download_url": f"/api/certificates/download/{cert_id}",
        "verify_url": f"/api/certificates/verify/{cert_id}"
    }

@app.get("/api/certificates/download/{cert_id}")
def download_cert(cert_id: str, current_user: User = Depends(auth_get_current_user), db: Session = Depends(get_db)):
    cert_row = db.query(Certificate).filter(Certificate.certificate_no == cert_id).first()
    if not cert_row:
        raise HTTPException(status_code=404, detail="Certificate not found")

    if cert_row.status == "Revoked":
        raise HTTPException(status_code=400, detail="Cannot download a revoked certificate")

    verify_ownership_or_roles(
        current_user,
        target_student_id=None,
        target_user_id=cert_row.user_id,
        elevated_roles=["trainer", "admin", "ncct_admin"]
    )

    safe_cert_id = os.path.basename(cert_row.certificate_no)
    pdf_path = os.path.join(CERTIFICATES_DIR, f"certificate_{safe_cert_id}.pdf")
    if not os.path.exists(pdf_path):
        # Regenerate missing PDF strictly from original DB record (never hardcoded)
        owner = db.query(User).filter(User.id == cert_row.user_id).first()
        course_rec = db.query(Course).filter(Course.id == cert_row.course_id).first() if cert_row.course_id else None
        resolved_student = cert_row.student_name or (owner.name if owner else None)
        resolved_course = cert_row.course_title or (course_rec.title if course_rec else None)
        if not resolved_student or not resolved_course:
            raise HTTPException(status_code=500, detail="Incomplete certificate metadata in database")
        pdf_path = generate_pdf_certificate(
            student_name=resolved_student,
            course_title=resolved_course,
            cert_id=safe_cert_id,
            grade=cert_row.grade or "A+",
            issue_date=cert_row.issue_date
        )
    return FileResponse(pdf_path, media_type="application/pdf", filename=f"CoopSync_Certificate_{safe_cert_id}.pdf")

@app.get("/api/certificates/verify/{cert_id}")
def verify_cert(cert_id: str, db: Session = Depends(get_db)):
    cert = db.query(Certificate).filter(Certificate.certificate_no == cert_id).first()
    if not cert:
        return {
            "valid": False,
            "status": "Invalid or Non-existent Certificate",
            "certificate_no": cert_id,
            "error": "No authentic certificate record found with this identifier"
        }

    if cert.status == "Revoked":
        return {
            "valid": False,
            "status": "Revoked Credential",
            "certificate_no": cert.certificate_no,
            "student_name": cert.student_name,
            "course": cert.course_title,
            "revoked_at": cert.revoked_at.isoformat() if cert.revoked_at else None,
            "revoked_reason": cert.revoked_reason or "Revoked by Institution Admin"
        }

    return {
        "valid": True,
        "status": "Official Authentic Certificate",
        "certificate_no": cert.certificate_no,
        "student_name": cert.student_name,
        "course": cert.course_title,
        "grade": cert.grade,
        "issue_date": cert.issue_date,
        "issuing_authority": "CoopSync Cooperative Skills ERP Board"
    }

@app.post("/api/certificates/{cert_id}/revoke")
def revoke_certificate(
    cert_id: str,
    req: RevokeCertificateRequest = Body(default=RevokeCertificateRequest()),
    current_user: User = Depends(require_role("admin", "ncct_admin")),
    db: Session = Depends(get_db)
):
    cert = db.query(Certificate).filter(Certificate.certificate_no == cert_id).first()
    if not cert:
        raise HTTPException(status_code=404, detail="Certificate not found")

    cert.status = "Revoked"
    cert.revoked_at = datetime.utcnow()
    cert.revoked_reason = req.reason or "Administrative revocation"
    db.commit()

    return {
        "success": True,
        "message": f"Certificate {cert_id} has been revoked",
        "certificate_no": cert.certificate_no,
        "status": cert.status,
        "revoked_reason": cert.revoked_reason,
        "revoked_at": cert.revoked_at.isoformat()
    }

# 7. Employment & Placement Portal
class JobCreateUpdateRequest(BaseModel):
    title: str
    company: str
    location: Optional[str] = "New Delhi (Hybrid)"
    type: Optional[str] = "Full-time"
    salary: Optional[str] = "Negotiable"
    required_skills: str
    description: Optional[str] = ""
    openings: Optional[int] = 1
    deadline: Optional[str] = "2027-12-31"
    status: Optional[str] = "Open"
    min_attendance_pct: Optional[float] = 0.0
    logo: Optional[str] = "https://images.unsplash.com/photo-1549923746-c502d488b3ea?w=100"

class ApplicationStatusUpdateRequest(BaseModel):
    status: str
    note: Optional[str] = None

def _is_deadline_expired(deadline_str: Optional[str]) -> bool:
    if not deadline_str:
        return False
    try:
        dl = datetime.strptime(deadline_str.strip()[:10], "%Y-%m-%d").date()
        return dl < datetime.utcnow().date()
    except ValueError:
        return False

@app.get("/api/jobs")
def get_jobs(current_user: User = Depends(auth_get_current_user), db: Session = Depends(get_db)):
    skills = current_user.skills or ""
    jobs = db.query(Job).order_by(Job.id.desc()).all()
    
    result = []
    for j in jobs:
        score = calculate_skill_match(skills, j.required_skills)
        result.append({
            "id": j.id,
            "employer_id": j.employer_id,
            "title": j.title,
            "company": j.company,
            "location": j.location,
            "type": j.type,
            "salary": j.salary,
            "required_skills": j.required_skills,
            "description": j.description,
            "openings": j.openings,
            "deadline": j.deadline,
            "status": j.status or "Open",
            "is_demo": bool(j.is_demo),
            "min_attendance_pct": float(j.min_attendance_pct or 0.0),
            "logo": j.logo,
            "skill_match_score": score
        })
    result.sort(key=lambda x: x["skill_match_score"], reverse=True)
    return result

@app.post("/api/jobs")
def create_job(
    req: JobCreateUpdateRequest,
    current_user: User = Depends(require_role("employer", "admin", "ncct_admin")),
    db: Session = Depends(get_db)
):
    if not req.title.strip() or not req.company.strip():
        raise HTTPException(status_code=400, detail="Job title and company are required")
    if (req.openings or 0) < 1:
        raise HTTPException(status_code=400, detail="Openings must be at least 1")

    job = Job(
        employer_id=current_user.id,
        title=req.title.strip(),
        company=req.company.strip(),
        location=(req.location or "Remote").strip(),
        type=(req.type or "Full-time").strip(),
        salary=(req.salary or "Negotiable").strip(),
        required_skills=req.required_skills.strip(),
        description=(req.description or "").strip(),
        openings=int(req.openings or 1),
        deadline=(req.deadline or "2027-12-31").strip(),
        status=(req.status or "Open").strip(),
        is_demo=False,
        min_attendance_pct=float(req.min_attendance_pct or 0.0),
        logo=req.logo or "https://images.unsplash.com/photo-1549923746-c502d488b3ea?w=100"
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return {"success": True, "message": f"Job '{job.title}' created.", "job": {"id": job.id, "title": job.title, "status": job.status, "is_demo": bool(job.is_demo)}}

@app.put("/api/jobs/{job_id}")
def update_job(
    job_id: int,
    req: JobCreateUpdateRequest,
    current_user: User = Depends(require_role("employer", "admin", "ncct_admin")),
    db: Session = Depends(get_db)
):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if current_user.role == "employer" and job.employer_id != current_user.id:
        raise HTTPException(status_code=403, detail="Employers can only modify their own job listings")

    job.title = req.title.strip()
    job.company = req.company.strip()
    if req.location: job.location = req.location.strip()
    if req.type: job.type = req.type.strip()
    if req.salary: job.salary = req.salary.strip()
    job.required_skills = req.required_skills.strip()
    if req.description is not None: job.description = req.description.strip()
    if req.openings is not None and req.openings >= 1: job.openings = int(req.openings)
    if req.deadline: job.deadline = req.deadline.strip()
    if req.status in ("Open", "Closed"): job.status = req.status
    if req.min_attendance_pct is not None: job.min_attendance_pct = float(req.min_attendance_pct)
    db.commit()
    db.refresh(job)
    return {"success": True, "message": f"Job #{job.id} updated.", "job_id": job.id, "status": job.status}

@app.delete("/api/jobs/{job_id}")
def delete_job(
    job_id: int,
    current_user: User = Depends(require_role("employer", "admin", "ncct_admin")),
    db: Session = Depends(get_db)
):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if current_user.role == "employer" and job.employer_id != current_user.id:
        raise HTTPException(status_code=403, detail="Employers can only delete their own job listings")
    db.delete(job)
    db.commit()
    return {"success": True, "message": f"Job #{job_id} removed."}

@app.post("/api/jobs/apply")
def apply_job(req: JobApplyRequest, current_user: User = Depends(auth_get_current_user), db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == req.job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    if (job.status or "Open") != "Open":
        raise HTTPException(status_code=400, detail="This job listing is closed and no longer accepting applications.")

    if _is_deadline_expired(job.deadline):
        raise HTTPException(status_code=400, detail=f"Application deadline ({job.deadline}) has passed.")

    # Check attendance eligibility requirement if configured on job
    min_att = float(job.min_attendance_pct or 0.0)
    if min_att > 0.0 and current_user.role == "student":
        total_sessions = db.query(Attendance.date).distinct().count()
        att_count = db.query(Attendance).filter(
            Attendance.user_id == current_user.id,
            Attendance.status == "Present"
        ).count()
        att_pct = (att_count / total_sessions * 100.0) if total_sessions > 0 else 0.0
        if att_pct < min_att:
            raise HTTPException(
                status_code=400,
                detail=f"Eligibility not met: Requires >= {min_att}% attendance (current: {round(att_pct, 1)}%)."
            )

    existing = db.query(JobApplication).filter(
        JobApplication.job_id == job.id,
        JobApplication.user_id == current_user.id
    ).first()
    if existing and existing.status != "Withdrawn":
        raise HTTPException(status_code=409, detail=f"You have already applied to this job (status: {existing.status}).")

    score = calculate_skill_match(current_user.skills, job.required_skills)
    now_iso = datetime.utcnow().isoformat()
    history_entry = {"status": "Applied", "timestamp": now_iso, "updated_by": current_user.name}

    if existing and existing.status == "Withdrawn":
        history = json.loads(existing.status_history_json or "[]")
        history.append({"status": "Applied", "timestamp": now_iso, "updated_by": current_user.name, "note": "Re-applied"})
        existing.status = "Applied"
        existing.match_score = score
        existing.resume_note = req.note or existing.resume_note
        existing.status_history_json = json.dumps(history)
        existing.applied_at = datetime.utcnow()
        app_record = existing
    else:
        app_record = JobApplication(
            job_id=job.id,
            user_id=current_user.id,
            applicant_name=current_user.name,
            match_score=score,
            resume_note=req.note or "Application submitted via CoopSync ERP Portal",
            status="Applied",
            status_history_json=json.dumps([history_entry]),
            applied_at=datetime.utcnow()
        )
        db.add(app_record)

    db.commit()
    db.refresh(app_record)
    return {
        "success": True,
        "application_id": app_record.id,
        "message": f"Successfully applied to {job.title} at {job.company}! Skill match: {score}%.",
        "status": app_record.status,
        "match_score": score
    }

@app.get("/api/jobs/applications")
def get_job_applications(
    job_id: Optional[int] = None,
    current_user: User = Depends(auth_get_current_user),
    db: Session = Depends(get_db)
):
    query = db.query(JobApplication)
    if current_user.role == "student":
        query = query.filter(JobApplication.user_id == current_user.id)
    elif current_user.role == "employer":
        employer_job_ids = [j.id for j in db.query(Job.id).filter(Job.employer_id == current_user.id).all()]
        if not employer_job_ids:
            return []
        query = query.filter(JobApplication.job_id.in_(employer_job_ids))

    if job_id is not None:
        query = query.filter(JobApplication.job_id == job_id)

    apps = query.order_by(JobApplication.applied_at.desc()).all()
    results = []
    for a in apps:
        j = a.job
        results.append({
            "id": a.id,
            "job_id": a.job_id,
            "job_title": j.title if j else "Removed Listing",
            "company": j.company if j else "",
            "user_id": a.user_id,
            "applicant_name": a.applicant_name,
            "match_score": a.match_score,
            "resume_note": a.resume_note,
            "status": a.status,
            "status_history": json.loads(a.status_history_json or "[]"),
            "applied_at": a.applied_at.isoformat() if a.applied_at else None,
            "updated_at": a.updated_at.isoformat() if a.updated_at else None
        })
    return results

@app.put("/api/jobs/applications/{app_id}/status")
def update_application_status(
    app_id: int,
    req: ApplicationStatusUpdateRequest,
    current_user: User = Depends(auth_get_current_user),
    db: Session = Depends(get_db)
):
    app_rec = db.query(JobApplication).filter(JobApplication.id == app_id).first()
    if not app_rec:
        raise HTTPException(status_code=404, detail="Job application not found")

    new_status = req.status.strip()
    valid_statuses = {"Applied", "Shortlisted", "Interviewed", "Hired", "Rejected", "Withdrawn"}
    if new_status not in valid_statuses:
        raise HTTPException(status_code=400, detail=f"Invalid status. Allowed: {sorted(list(valid_statuses))}")

    if current_user.role == "student":
        if app_rec.user_id != current_user.id:
            raise HTTPException(status_code=403, detail="Cannot modify another student's application")
        if new_status != "Withdrawn":
            raise HTTPException(status_code=403, detail="Students may only withdraw their own application")
    elif current_user.role == "employer":
        if not app_rec.job or app_rec.job.employer_id != current_user.id:
            raise HTTPException(status_code=403, detail="Employers may only review applications for their own job listings")
    elif current_user.role not in ("admin", "ncct_admin"):
        raise HTTPException(status_code=403, detail="Insufficient permissions to update application status")

    history = json.loads(app_rec.status_history_json or "[]")
    history.append({
        "status": new_status,
        "timestamp": datetime.utcnow().isoformat(),
        "updated_by": current_user.name,
        "note": req.note or ""
    })
    app_rec.status = new_status
    app_rec.status_history_json = json.dumps(history)
    app_rec.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(app_rec)

    return {
        "success": True,
        "application_id": app_rec.id,
        "status": app_rec.status,
        "status_history": history
    }

# 8. Analytics Dashboard (100% Real Database Aggregation)
@app.get("/api/analytics")
def get_analytics(
    days: int = 5,
    current_user: User = Depends(require_role("trainer", "admin", "ncct_admin")),
    db: Session = Depends(get_db)
):
    from datetime import timedelta
    from sqlalchemy import func

    days = max(1, min(30, days))
    total_students = db.query(User).filter(User.role == "student").count()
    total_faculty = db.query(User).filter(User.role == "trainer").count()
    total_courses = db.query(Course).count()
    total_jobs = db.query(Job).count()

    # Active students = distinct students with at least one attendance, enrollment, or assessment
    att_student_ids = {r[0] for r in db.query(Attendance.user_id).distinct().all()}
    enr_student_ids = {r[0] for r in db.query(CourseEnrollment.student_id).distinct().all()}
    ass_student_ids = {r[0] for r in db.query(StudentAssessment.user_id).distinct().all()}
    student_id_set = {r[0] for r in db.query(User.id).filter(User.role == "student").all()}
    active_students = len(student_id_set & (att_student_ids | enr_student_ids | ass_student_ids))

    today = datetime.now().strftime("%Y-%m-%d")
    present_today = (
        db.query(Attendance.user_id)
        .filter(Attendance.date == today, Attendance.status == "Present", Attendance.user_id.in_(student_id_set) if student_id_set else False)
        .distinct()
        .count()
    ) if student_id_set else 0

    total_sessions = db.query(Attendance.date).distinct().count()
    if total_students > 0 and total_sessions > 0:
        total_present_logs = (
            db.query(Attendance.id)
            .filter(Attendance.status == "Present", Attendance.user_id.in_(student_id_set))
            .count()
        )
        attendance_percentage = round(min(100.0, (total_present_logs / (total_students * total_sessions)) * 100.0), 1)
    else:
        attendance_percentage = 0.0
    today_att_rate = round((present_today / total_students) * 100.0, 1) if total_students > 0 else 0.0

    # Course enrollments & completion rate
    course_enrollments = db.query(CourseEnrollment).count()
    completed_enrollments = db.query(CourseEnrollment).filter(CourseEnrollment.enrollment_status == "Completed").count()
    course_completion_rate = round((completed_enrollments / course_enrollments) * 100.0, 1) if course_enrollments > 0 else 0.0

    # Average assessment score (normalized to %)
    avg_ass_raw = db.query(func.avg((StudentAssessment.score / func.nullif(StudentAssessment.max_score, 0)) * 100.0)).scalar()
    avg_assessment_score = round(float(avg_ass_raw), 1) if avg_ass_raw is not None else 0.0

    # At-risk students
    at_risk_students = db.query(StudentRiskPrediction).filter(
        StudentRiskPrediction.risk_level == "High Risk"
    ).count()

    # Placement metrics
    placement_applications = db.query(JobApplication).filter(JobApplication.status != "Withdrawn").count()
    successful_placements = db.query(JobApplication).filter(JobApplication.status == "Hired").count()
    shortlisted_or_hired = db.query(JobApplication).filter(JobApplication.status.in_(["Shortlisted", "Interviewed", "Hired"])).count()
    placement_rate = round((shortlisted_or_hired / placement_applications) * 100.0, 1) if placement_applications > 0 else 0.0

    # Certificates issued (Valid / Verified)
    certificates_issued = db.query(Certificate).filter(Certificate.status.in_(["Valid", "Verified"])).count()

    # Anti-spoof verified count (exact DB count, no fake floor)
    liveness_verified_count = db.query(Attendance).filter(Attendance.liveness_verified == True).count()

    # Institutional performance index (average of available KPI components)
    perf_parts = [p for p in [attendance_percentage, avg_assessment_score, course_completion_rate] if p > 0]
    institutional_performance = round(sum(perf_parts) / len(perf_parts), 1) if perf_parts else 0.0

    # Daily attendance consistency trend
    now = datetime.now()
    daily_trend = []
    for i in range(days - 1, -1, -1):
        day_date = now - timedelta(days=i)
        day_str = day_date.strftime("%Y-%m-%d")
        day_name = day_date.strftime("%a")
        day_present = db.query(Attendance.user_id).filter(Attendance.date == day_str, Attendance.status == "Present").distinct().count()
        absent_count = max(0, total_students - day_present)
        daily_trend.append({
            "day": f"{day_name} ({day_date.strftime('%d/%m')})",
            "date": day_str,
            "present": day_present,
            "absent": absent_count
        })

    # Real department distribution from registered students (empty list when 0 students)
    dept_rows = db.query(User.department, func.count(User.id)).filter(User.role == "student").group_by(User.department).all()
    palette = ["#6366f1", "#10b981", "#f59e0b", "#ec4899", "#06b6d4", "#8b5cf6"]
    department_distribution = [
        {
            "department": dept_name or "General",
            "students": cnt,
            "color": palette[idx % len(palette)]
        }
        for idx, (dept_name, cnt) in enumerate(dept_rows)
    ]

    # In-demand skills computed dynamically from Job.required_skills
    skill_counts: dict = {}
    all_jobs = db.query(Job).all()
    for j in all_jobs:
        for sk in [s.strip() for s in (j.required_skills or "").split(",") if s.strip()]:
            skill_counts[sk] = skill_counts.get(sk, 0) + 1
    max_sk = max(skill_counts.values()) if skill_counts else 1
    in_demand_skills = [
        {"skill": sk, "demand": round((cnt / max_sk) * 100), "job_count": cnt}
        for sk, cnt in sorted(skill_counts.items(), key=lambda item: item[1], reverse=True)[:6]
    ]

    return {
        "metrics": {
            "total_students": total_students,
            "active_students": active_students,
            "total_faculty": total_faculty,
            "total_courses": total_courses,
            "total_jobs": total_jobs,
            "course_enrollments": course_enrollments,
            "completed_enrollments": completed_enrollments,
            "present_today": present_today,
            "today_attendance_rate": today_att_rate,
            "attendance_rate": attendance_percentage,
            "attendance_percentage": attendance_percentage,
            "course_completion_rate": course_completion_rate,
            "avg_assessment_score": avg_assessment_score,
            "at_risk_students": at_risk_students,
            "placement_applications": placement_applications,
            "successful_placements": successful_placements,
            "placement_rate": placement_rate,
            "certificates_issued": certificates_issued,
            "anti_spoof_preventions": liveness_verified_count,
            "institutional_performance": institutional_performance,
        },
        "daily_attendance_trend": daily_trend,
        "department_distribution": department_distribution,
        "in_demand_skills": in_demand_skills,
    }

@app.get("/api/analytics/me")
def get_my_student_analytics(current_user: User = Depends(auth_get_current_user), db: Session = Depends(get_db)):
    """Real database-driven personal analytics for the logged-in student."""
    from sqlalchemy import func

    total_sessions = db.query(Attendance.date).distinct().count()
    my_att_logs = db.query(Attendance).filter(Attendance.user_id == current_user.id).order_by(Attendance.date.asc()).all()
    present_sessions = sum(1 for a in my_att_logs if (a.status or "").lower() == "present")
    attendance_percentage = round(min(100.0, (present_sessions / total_sessions) * 100.0), 1) if total_sessions > 0 else 0.0

    # Group my attendance by date (last 7 distinct dates recorded in system)
    recent_dates = [r[0] for r in db.query(Attendance.date).distinct().order_by(Attendance.date.desc()).limit(7).all()]
    recent_dates.reverse()
    my_present_dates = {a.date for a in my_att_logs if (a.status or "").lower() == "present"}
    weekly_attendance = [
        {"label": d, "present": 1 if d in my_present_dates else 0, "absent": 0 if d in my_present_dates else 1}
        for d in recent_dates
    ]

    # Course enrollments & progress
    enrollments = db.query(CourseEnrollment).filter(CourseEnrollment.student_id == current_user.id).all()
    course_progress_list = [
        {
            "course_id": e.course_id,
            "course_title": e.course.title if e.course else f"Course #{e.course_id}",
            "progress_percentage": float(e.progress_percentage or 0.0),
            "completed_modules": int(e.completed_modules or 0),
            "total_modules": int(e.total_modules or 5),
            "status": e.enrollment_status
        }
        for e in enrollments
    ]
    completed_courses = sum(1 for e in enrollments if e.enrollment_status == "Completed")
    avg_course_progress = round(sum(c["progress_percentage"] for c in course_progress_list) / len(course_progress_list), 1) if course_progress_list else 0.0

    # Assessments
    avg_ass = db.query(func.avg((StudentAssessment.score / func.nullif(StudentAssessment.max_score, 0)) * 100.0)).filter(
        StudentAssessment.user_id == current_user.id
    ).scalar()
    avg_assessment_score = round(float(avg_ass), 1) if avg_ass is not None else 0.0

    # Certificates
    my_certs = db.query(Certificate).filter(
        Certificate.user_id == current_user.id,
        Certificate.status.in_(["Valid", "Verified"])
    ).all()

    # Verified skills + profile skills
    verified_skill_rows = db.query(StudentSkill).filter(StudentSkill.user_id == current_user.id).all()
    verified_skills = [
        {"skill_name": s.skill_name, "level": s.level, "source": s.source, "verified": s.verified, "evidence_ref": s.evidence_ref}
        for s in verified_skill_rows
    ]

    # Job matches from real Job rows
    jobs = db.query(Job).filter(Job.status == "Open").all()
    job_matches = sorted(
        [
            {
                "job_id": j.id,
                "title": j.title,
                "company": j.company,
                "match_score": calculate_skill_match(current_user.skills or "", j.required_skills),
                "is_demo": bool(j.is_demo)
            }
            for j in jobs
        ],
        key=lambda x: x["match_score"],
        reverse=True
    )

    my_apps_count = db.query(JobApplication).filter(
        JobApplication.user_id == current_user.id,
        JobApplication.status != "Withdrawn"
    ).count()

    return {
        "student_id": current_user.student_id or str(current_user.id),
        "student_name": current_user.name,
        "attendance_count": present_sessions,
        "total_sessions": total_sessions,
        "attendance_percentage": attendance_percentage,
        "weekly_attendance": weekly_attendance,
        "enrolled_courses_count": len(enrollments),
        "completed_courses_count": completed_courses,
        "avg_course_progress": avg_course_progress,
        "course_progress_list": course_progress_list,
        "avg_assessment_score": avg_assessment_score,
        "certificates_count": len(my_certs),
        "certificates": [{"certificate_no": c.certificate_no, "course_title": c.course_title, "grade": c.grade} for c in my_certs],
        "verified_skills": verified_skills,
        "profile_skills": [s.strip() for s in (current_user.skills or "").split(",") if s.strip()],
        "job_matches": job_matches[:5],
        "applications_count": my_apps_count
    }

# 9. AI Chatbot (Authenticated & Role-Scoped)
@app.post("/api/ai/chat")
def ai_chat(
    req: ChatRequest,
    current_user: User = Depends(auth_get_current_user),
    db: Session = Depends(get_db)
):
    # Prevent IDOR: students can only access their own records; reject probing another user_id
    if req.user_id is not None and req.user_id != current_user.id:
        if current_user.role == "student":
            raise HTTPException(
                status_code=403,
                detail="Access denied: Students may not query another user's private chatbot context."
            )

    target_user = current_user
    if current_user.role in ("trainer", "admin", "ncct_admin") and req.user_id is not None and req.user_id != current_user.id:
        queried = db.query(User).filter(User.id == req.user_id).first()
        if not queried:
            raise HTTPException(status_code=404, detail="Target user not found")
        target_user = queried

    total_sessions = db.query(Attendance.date).distinct().count()
    att_count = db.query(Attendance).filter(
        Attendance.user_id == target_user.id,
        Attendance.status == "Present"
    ).count()

    jobs_query = db.query(Job)
    if target_user.role == "employer":
        jobs_query = jobs_query.filter(Job.employer_id == target_user.id)
    jobs_data = [
        {
            "title": j.title,
            "company": j.company,
            "salary": j.salary,
            "required_skills": j.required_skills,
            "is_demo": bool(j.is_demo)
        }
        for j in jobs_query.all()
    ]
    courses_data = [
        {"title": c.title, "duration": c.duration, "category": getattr(c, "category", "General")}
        for c in db.query(Course).all()
    ]

    my_enrollments = db.query(CourseEnrollment).filter(CourseEnrollment.student_id == target_user.id).all()
    enrollments_data = [
        {
            "course_title": e.course.title if e.course else f"Course #{e.course_id}",
            "progress_percentage": e.progress_percentage,
            "status": e.enrollment_status
        }
        for e in my_enrollments
    ]
    certs_count = db.query(Certificate).filter(
        Certificate.user_id == target_user.id,
        Certificate.status.in_(["Valid", "Verified"])
    ).count()
    apps_count = db.query(JobApplication).filter(
        JobApplication.user_id == target_user.id,
        JobApplication.status != "Withdrawn"
    ).count()

    cohort_summary = None
    if current_user.role in ("trainer", "admin", "ncct_admin"):
        total_stu = db.query(User).filter(User.role == "student").count()
        today_str = datetime.now().strftime("%Y-%m-%d")
        pres_today = db.query(Attendance.user_id).filter(Attendance.date == today_str, Attendance.status == "Present").distinct().count()
        cohort_summary = {
            "total_students": total_stu,
            "present_today": pres_today,
            "attendance_rate": round((pres_today / total_stu) * 100.0, 1) if total_stu > 0 else 0.0,
            "total_courses": len(courses_data),
            "at_risk_students": db.query(StudentRiskPrediction).filter(StudentRiskPrediction.risk_level == "High Risk").count()
        }

    user_dict = {
        "name": target_user.name,
        "role": target_user.role,
        "department": target_user.department,
        "skills": target_user.skills
    }

    return get_ai_chat_response(
        query=req.query,
        user_profile=user_dict,
        attendance_count=att_count,
        jobs=jobs_data,
        courses=courses_data,
        total_sessions=total_sessions,
        enrollments=enrollments_data,
        certificates_count=certs_count,
        applications_count=apps_count,
        cohort_summary=cohort_summary
    )

# ── AI Configuration (Settings Panel) ──────────────────────────────────────────
class AIConfigRequest(BaseModel):
    provider: Optional[str] = None          # "gemini" | "groq" | "openrouter"
    api_key: Optional[str] = None           # raw API key entered in settings UI
    model: Optional[str] = None             # optional model override

@app.get("/api/ai/config")
def get_ai_config_endpoint(current_user: User = Depends(auth_get_current_user)):
    """Return current AI provider configuration (never exposes the key itself)"""
    return get_ai_config()

@app.post("/api/ai/config")
def update_ai_config_endpoint(
    req: AIConfigRequest,
    current_user: User = Depends(require_role("admin", "ncct_admin"))
):
    """Persist provider, API key, and optional model to in-memory config and .env file (Admin only)"""
    return update_ai_config(
        provider=req.provider,
        api_key=req.api_key,
        model=req.model
    )



# ==============================================================================
# 10. AI-POWERED STUDENT PERFORMANCE PREDICTION & EARLY WARNING SYSTEM
# ==============================================================================

class RecordInterventionRequest(BaseModel):
    student_id: str
    risk_level: Optional[str] = "Medium Risk"
    intervention_type: str = "Academic Counseling"
    title: str
    notes: Optional[str] = ""
    action_taken: Optional[str] = ""
    assigned_trainer_name: Optional[str] = "Faculty Mentor"
    follow_up_date: Optional[str] = None
    prediction_id: Optional[int] = None
    requester_role: Optional[str] = "trainer"

class UpdateInterventionRequest(BaseModel):
    status: Optional[str] = None
    action_taken: Optional[str] = None
    outcome_notes: Optional[str] = None
    follow_up_date: Optional[str] = None
    requester_role: Optional[str] = "trainer"

class PredictionFeedbackRequest(BaseModel):
    prediction_id: int
    user_id: int
    reviewer_name: str
    reviewer_role: Optional[str] = "trainer"
    actual_risk_status: str
    comments: Optional[str] = None

class AddAssessmentRequest(BaseModel):
    student_id: str
    subject: str
    assessment_type: str = "Quiz"
    score: float
    max_score: Optional[float] = 100.0
    weight: Optional[float] = 1.0
    date: Optional[str] = None

class RetrainModelRequest(BaseModel):
    model_type: Optional[str] = "RandomForestClassifier"
    requester_role: Optional[str] = "admin"

@app.get("/api/risk/overview")
def get_risk_overview(current_user: User = Depends(require_role("trainer", "admin", "ncct_admin")), db: Session = Depends(get_db)):
    """Aggregated KPI cards, risk distribution, trends and active model metrics"""
    return risk_engine.get_overview_analytics(db)

@app.get("/api/risk/students")
def get_risk_students(
    risk_level: Optional[str] = None,
    department: Optional[str] = None,
    semester: Optional[str] = None,
    search: Optional[str] = None,
    current_user: User = Depends(require_role("trainer", "admin", "ncct_admin")),
    db: Session = Depends(get_db)
):
    """List of all student early warning risk profiles with filtering"""
    # Ensure predictions exist
    if db.query(StudentRiskPrediction).count() == 0:
        risk_engine.predict_and_save_all(db)

    query = db.query(StudentRiskPrediction)

    if risk_level and risk_level.lower() != "all":
        query = query.filter(StudentRiskPrediction.risk_level.ilike(f"%{risk_level}%"))
    if department and department.lower() != "all":
        query = query.filter(StudentRiskPrediction.department.ilike(f"%{department}%"))
    if semester and semester.lower() != "all":
        query = query.filter(StudentRiskPrediction.semester.ilike(f"%{semester}%"))
    if search:
        s_term = f"%{search.strip()}%"
        query = query.filter(
            (StudentRiskPrediction.student_name.ilike(s_term)) |
            (StudentRiskPrediction.student_id.ilike(s_term))
        )

    records = query.order_by(StudentRiskPrediction.risk_score.desc()).all()
    results = []
    for r in records:
        # Check active intervention for student
        latest_inv = db.query(StudentIntervention).filter(
            StudentIntervention.student_id == r.student_id
        ).order_by(StudentIntervention.id.desc()).first()

        results.append({
            "id": r.id,
            "user_id": r.user_id,
            "student_id": r.student_id,
            "student_name": r.student_name,
            "department": r.department,
            "semester": r.semester,
            "risk_score": r.risk_score,
            "risk_level": r.risk_level,
            "component_risks": {
                "attendance": r.attendance_risk,
                "academic": r.academic_risk,
                "completion": r.completion_risk,
                "skill": r.skill_risk,
                "placement": r.placement_risk
            },
            "features": {
                "attendance_pct": r.attendance_pct,
                "assessment_avg": r.assessment_avg,
                "course_completion_pct": r.course_completion_pct,
                "learning_activity_score": r.learning_activity_score,
                "placement_readiness": r.placement_readiness_score,
                "skills_count": r.skills_count
            },
            "primary_factors": json.loads(r.primary_factors_json or "[]"),
            "explainability": json.loads(r.explainability_json or "{}"),
            "recommendations": json.loads(r.recommendations_json or "[]"),
            "model_version": r.model_version,
            "is_preliminary": r.is_preliminary,
            "predicted_at": r.predicted_at.strftime("%Y-%m-%d %H:%M:%S") if r.predicted_at else None,
            "latest_intervention": {
                "id": latest_inv.id,
                "type": latest_inv.intervention_type,
                "status": latest_inv.status,
                "assigned_trainer": latest_inv.assigned_trainer_name
            } if latest_inv else None
        })

    return results

@app.get("/api/risk/student/{student_id}")
def get_student_risk_profile(
    student_id: str, 
    current_user: User = Depends(auth_get_current_user), 
    db: Session = Depends(get_db)
):
    """Deep-dive explainable risk report for an individual student"""
    user = db.query(User).filter(
        (User.student_id == student_id) | (User.id == (int(student_id) if student_id.isdigit() else -1))
    ).first()
    if not user:
        raise HTTPException(status_code=404, detail="Student not found")

    # Task 4 & Task 8: Cross-user data isolation (Student can only view their own risk profile)
    verify_ownership_or_roles(
        current_user, 
        target_student_id=user.student_id, 
        target_user_id=user.id, 
        elevated_roles=["trainer", "admin", "ncct_admin"]
    )

    pred_record = db.query(StudentRiskPrediction).filter(
        StudentRiskPrediction.user_id == user.id
    ).first()

    if not pred_record:
        # Generate on the fly
        risk_engine.seed_initial_assessments_if_empty(db)
        live_pred = risk_engine.compute_student_risk(user, db)
        pred_record = StudentRiskPrediction(
            user_id=user.id,
            student_id=user.student_id or str(user.id),
            student_name=user.name,
            department=user.department or "General",
            semester=user.semester or "Sem 1",
            risk_score=live_pred["risk_score"],
            risk_level=live_pred["risk_level"],
            academic_risk=live_pred["component_risks"]["academic"],
            attendance_risk=live_pred["component_risks"]["attendance"],
            completion_risk=live_pred["component_risks"]["completion"],
            skill_risk=live_pred["component_risks"]["skill"],
            placement_risk=live_pred["component_risks"]["placement"],
            attendance_pct=live_pred["features"]["attendance_pct"],
            assessment_avg=live_pred["features"]["assessment_avg"],
            course_completion_pct=live_pred["features"]["course_completion_pct"],
            learning_activity_score=live_pred["features"]["learning_activity_score"],
            placement_readiness_score=live_pred["features"]["placement_readiness"],
            skills_count=live_pred["features"]["skills_count"],
            primary_factors_json=json.dumps(live_pred["primary_factors"]),
            explainability_json=json.dumps(live_pred["explainability"]),
            recommendations_json=json.dumps(live_pred["recommendations"]),
            model_version=live_pred["model_version"],
            is_preliminary=live_pred["is_preliminary"],
            predicted_at=datetime.utcnow()
        )
        db.add(pred_record)
        db.commit()
        db.refresh(pred_record)

    # Assessments list
    assessments = db.query(StudentAssessment).filter(
        StudentAssessment.user_id == user.id
    ).order_by(StudentAssessment.date.desc()).all()
    ass_data = [
        {
            "id": a.id,
            "subject": a.subject,
            "type": a.assessment_type,
            "score": a.score,
            "max_score": a.max_score,
            "weight": a.weight,
            "date": a.date
        }
        for a in assessments
    ]

    # Interventions list
    interventions = db.query(StudentIntervention).filter(
        StudentIntervention.user_id == user.id
    ).order_by(StudentIntervention.created_at.desc()).all()
    inv_data = [
        {
            "id": i.id,
            "type": i.intervention_type,
            "title": i.title,
            "notes": i.notes,
            "action_taken": i.action_taken,
            "assigned_trainer": i.assigned_trainer_name,
            "status": i.status,
            "follow_up_date": i.follow_up_date,
            "outcome_notes": i.outcome_notes,
            "created_at": i.created_at.strftime("%Y-%m-%d %H:%M") if i.created_at else None
        }
        for i in interventions
    ]

    return {
        "success": True,
        "student": {
            "id": user.id,
            "student_id": user.student_id,
            "name": user.name,
            "email": user.email,
            "department": user.department,
            "semester": user.semester,
            "skills": user.skills,
            "avatar": user.avatar
        },
        "risk_profile": {
            "risk_score": pred_record.risk_score,
            "risk_level": pred_record.risk_level,
            "component_risks": {
                "attendance": pred_record.attendance_risk,
                "academic": pred_record.academic_risk,
                "completion": pred_record.completion_risk,
                "skill": pred_record.skill_risk,
                "placement": pred_record.placement_risk
            },
            "features": {
                "attendance_pct": pred_record.attendance_pct,
                "assessment_avg": pred_record.assessment_avg,
                "course_completion_pct": pred_record.course_completion_pct,
                "learning_activity_score": pred_record.learning_activity_score,
                "placement_readiness": pred_record.placement_readiness_score,
                "skills_count": pred_record.skills_count
            },
            "primary_factors": json.loads(pred_record.primary_factors_json or "[]"),
            "explainability": json.loads(pred_record.explainability_json or "{}"),
            "recommendations": json.loads(pred_record.recommendations_json or "[]"),
            "model_version": pred_record.model_version,
            "is_preliminary": pred_record.is_preliminary,
            "predicted_at": pred_record.predicted_at.strftime("%Y-%m-%d %H:%M:%S") if pred_record.predicted_at else None
        },
        "assessments": ass_data,
        "interventions": inv_data
    }

@app.post("/api/risk/predict/all")
def trigger_all_risk_predictions(
    current_user: User = Depends(require_role("trainer", "admin", "ncct_admin")),
    db: Session = Depends(get_db)
):
    """Run batch prediction engine across all registered students"""
    results = risk_engine.predict_and_save_all(db)
    return {
        "success": True,
        "message": f"Successfully updated risk predictions for {len(results)} students.",
        "count": len(results)
    }

@app.post("/api/risk/predict/student/{student_id}")
def trigger_single_risk_prediction(
    student_id: str,
    current_user: User = Depends(require_role("trainer", "admin", "ncct_admin")),
    db: Session = Depends(get_db)
):
    """Trigger single-student risk recalculation on demand"""
    user = db.query(User).filter(
        (User.student_id == student_id) | (User.id == (int(student_id) if student_id.isdigit() else -1))
    ).first()
    if not user:
        raise HTTPException(status_code=404, detail="Student not found")

    pred = risk_engine.compute_student_risk(user, db)
    rec = db.query(StudentRiskPrediction).filter(StudentRiskPrediction.user_id == user.id).first()
    if not rec:
        rec = StudentRiskPrediction(user_id=user.id)
        db.add(rec)

    rec.student_id = user.student_id or str(user.id)
    rec.student_name = user.name
    rec.department = user.department or "General"
    rec.semester = user.semester or "Sem 1"
    rec.risk_score = pred["risk_score"]
    rec.risk_level = pred["risk_level"]
    rec.academic_risk = pred["component_risks"]["academic"]
    rec.attendance_risk = pred["component_risks"]["attendance"]
    rec.completion_risk = pred["component_risks"]["completion"]
    rec.skill_risk = pred["component_risks"]["skill"]
    rec.placement_risk = pred["component_risks"]["placement"]
    rec.attendance_pct = pred["features"]["attendance_pct"]
    rec.assessment_avg = pred["features"]["assessment_avg"]
    rec.course_completion_pct = pred["features"]["course_completion_pct"]
    rec.learning_activity_score = pred["features"]["learning_activity_score"]
    rec.placement_readiness_score = pred["features"]["placement_readiness"]
    rec.skills_count = pred["features"]["skills_count"]
    rec.primary_factors_json = json.dumps(pred["primary_factors"])
    rec.explainability_json = json.dumps(pred["explainability"])
    rec.recommendations_json = json.dumps(pred["recommendations"])
    rec.model_version = pred["model_version"]
    rec.is_preliminary = pred["is_preliminary"]
    rec.predicted_at = datetime.utcnow()

    db.commit()
    db.refresh(rec)
    return {"success": True, "prediction": pred}

@app.get("/api/risk/interventions")
def get_interventions(
    student_id: Optional[str] = None,
    status: Optional[str] = None,
    current_user: User = Depends(auth_get_current_user),
    db: Session = Depends(get_db)
):
    """List recorded interventions with role scoping and status filter"""
    q = db.query(StudentIntervention)
    if current_user.role == "student":
        q = q.filter(StudentIntervention.user_id == current_user.id)
    elif student_id:
        q = q.filter(StudentIntervention.student_id == student_id)
    if status and status.lower() != "all":
        q = q.filter(StudentIntervention.status == status)

    records = q.order_by(StudentIntervention.created_at.desc()).all()
    return [
        {
            "id": r.id,
            "user_id": r.user_id,
            "student_id": r.student_id,
            "student_name": r.student_name,
            "risk_level": r.risk_level,
            "type": r.intervention_type,
            "title": r.title,
            "notes": r.notes,
            "action_taken": r.action_taken,
            "assigned_trainer": r.assigned_trainer_name,
            "status": r.status,
            "follow_up_date": r.follow_up_date,
            "outcome_notes": r.outcome_notes,
            "created_at": r.created_at.strftime("%Y-%m-%d %H:%M") if r.created_at else None,
            "updated_at": r.updated_at.strftime("%Y-%m-%d %H:%M") if r.updated_at else None
        }
        for r in records
    ]

@app.post("/api/risk/interventions")
def create_intervention(
    req: RecordInterventionRequest,
    current_user: User = Depends(require_role("trainer", "admin", "ncct_admin")),
    db: Session = Depends(get_db)
):
    """Record a targeted faculty/trainer intervention action"""
    user = db.query(User).filter(
        (User.student_id == req.student_id) | (User.id == (int(req.student_id) if req.student_id.isdigit() else -1))
    ).first()
    if not user:
        raise HTTPException(status_code=404, detail="Student not found")

    intervention = StudentIntervention(
        user_id=user.id,
        student_id=user.student_id or str(user.id),
        student_name=user.name,
        prediction_id=req.prediction_id,
        risk_level=req.risk_level or "Medium Risk",
        intervention_type=req.intervention_type,
        title=req.title,
        notes=req.notes,
        action_taken=req.action_taken,
        assigned_trainer_name=req.assigned_trainer_name or "Faculty Mentor",
        status="Pending",
        follow_up_date=req.follow_up_date
    )
    db.add(intervention)
    db.commit()
    db.refresh(intervention)

    return {
        "success": True,
        "message": f"Intervention '{req.title}' successfully recorded for {user.name}.",
        "intervention_id": intervention.id
    }

@app.put("/api/risk/interventions/{intervention_id}")
def update_intervention(intervention_id: int, req: UpdateInterventionRequest, current_user: User = Depends(require_role("trainer", "admin", "ncct_admin")), db: Session = Depends(get_db)):
    """Update status, action or follow-up outcome for an intervention"""
    inv = db.query(StudentIntervention).filter(StudentIntervention.id == intervention_id).first()
    if not inv:
        raise HTTPException(status_code=404, detail="Intervention not found")

    if req.status:
        inv.status = req.status
    if req.action_taken is not None:
        inv.action_taken = req.action_taken
    if req.outcome_notes is not None:
        inv.outcome_notes = req.outcome_notes
    if req.follow_up_date is not None:
        inv.follow_up_date = req.follow_up_date

    inv.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(inv)

    return {
        "success": True,
        "message": f"Intervention #{inv.id} updated successfully.",
        "status": inv.status
    }

@app.post("/api/risk/feedback")
def submit_prediction_feedback(
    req: PredictionFeedbackRequest,
    current_user: User = Depends(require_role("trainer", "admin", "ncct_admin")),
    db: Session = Depends(get_db)
):
    """Record educator feedback on prediction quality (True Positive / False Alarm)"""
    pred = db.query(StudentRiskPrediction).filter(StudentRiskPrediction.id == req.prediction_id).first()
    if not pred:
        raise HTTPException(status_code=404, detail="Risk prediction record not found")

    fb = PredictionFeedback(
        prediction_id=pred.id,
        user_id=req.user_id,
        reviewer_name=req.reviewer_name,
        reviewer_role=req.reviewer_role or "trainer",
        actual_risk_status=req.actual_risk_status,
        comments=req.comments
    )
    db.add(fb)
    db.commit()

    return {
        "success": True,
        "message": "Thank you! Prediction feedback logged for model continuous improvement."
    }

@app.get("/api/risk/model/metrics")
def get_model_metrics(
    current_user: User = Depends(auth_get_current_user),
    db: Session = Depends(get_db)
):
    """Return transparent ML evaluation metrics, cross-validation scores and confusion matrix"""
    active = db.query(MLModelMetadata).filter(MLModelMetadata.is_active == True).order_by(MLModelMetadata.id.desc()).first()
    if not active:
        # Trigger training to populate real metrics
        risk_engine.train_model(db)
        active = db.query(MLModelMetadata).filter(MLModelMetadata.is_active == True).order_by(MLModelMetadata.id.desc()).first()

    if not active:
        return {
            "success": False,
            "message": "No ML model trained yet. Using calibrated baseline rule engine.",
            "is_preliminary": True
        }

    return {
        "success": True,
        "model_metadata": {
            "version_name": active.version_name,
            "model_type": active.model_type,
            "accuracy": active.accuracy,
            "precision_score": active.precision_score,
            "recall_score": active.recall_score,
            "f1_score": active.f1_score,
            "roc_auc": active.roc_auc,
            "cv_mean_f1": active.cv_mean_f1,
            "cv_std_f1": active.cv_std_f1,
            "confusion_matrix": json.loads(active.confusion_matrix_json or "[]"),
            "classification_report": json.loads(active.classification_report_json or "{}"),
            "feature_importances": json.loads(active.feature_importances_json or "{}"),
            "training_samples_count": active.training_samples_count,
            "class_distribution": json.loads(active.class_distribution_json or "{}"),
            "trained_at": active.trained_at.strftime("%Y-%m-%d %H:%M:%S") if active.trained_at else None
        }
    }

@app.post("/api/risk/model/retrain")
def retrain_model_endpoint(
    req: RetrainModelRequest,
    current_user: User = Depends(require_role("trainer", "admin", "ncct_admin")),
    db: Session = Depends(get_db)
):
    """Admin/Trainer endpoint to retrain and re-evaluate the risk prediction classifier"""
    res = risk_engine.train_model(db, model_type=req.model_type or "RandomForestClassifier")
    if res.get("success"):
        # Recompute predictions with updated model
        risk_engine.predict_and_save_all(db)
    return res

@app.post("/api/risk/assessments")
def add_student_assessment(req: AddAssessmentRequest, current_user: User = Depends(require_role("trainer", "admin", "ncct_admin")), db: Session = Depends(get_db)):
    """Record assessment score for a student and update risk profile"""
    user = db.query(User).filter(
        (User.student_id == req.student_id) | (User.id == (int(req.student_id) if req.student_id.isdigit() else -1))
    ).first()
    if not user:
        raise HTTPException(status_code=404, detail="Student not found")

    date_str = req.date or datetime.now().strftime("%Y-%m-%d")
    assessment = StudentAssessment(
        user_id=user.id,
        student_id=user.student_id or str(user.id),
        subject=req.subject,
        assessment_type=req.assessment_type,
        score=req.score,
        max_score=req.max_score or 100.0,
        weight=req.weight or 1.0,
        date=date_str
    )
    db.add(assessment)
    db.commit()

    # Refresh student risk prediction
    risk_engine.compute_student_risk(user, db)

    return {
        "success": True,
        "message": f"Assessment for {user.name} ({req.subject}) recorded successfully."
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
