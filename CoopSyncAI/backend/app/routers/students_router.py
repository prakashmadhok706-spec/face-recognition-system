"""Student ERP, verified skill tracking, and biometric sample management routes."""

import base64
import csv
import glob
import logging
import os
import shutil
from datetime import datetime
from typing import Optional

import cv2
import numpy as np
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import get_data_dir, get_workspace_root
from app.schemas import (
    AddStudentRequest,
    CaptureSampleRequest,
    UpdateStudentRequest,
    VerifySkillRequest,
)
from auth.dependencies import get_current_user as auth_get_current_user
from auth.permissions import require_role, verify_ownership_or_roles
from auth.security import hash_password
from database import Attendance, StudentSkill, User, get_db
from face_engine import face_engine

router = APIRouter(tags=["Students & Skills"])
logger = logging.getLogger("coopsync.api")


def _safe_student_dir_name(student_id: str) -> str:
    cleaned = os.path.basename(student_id.strip())
    if not cleaned or cleaned in {".", ".."}:
        raise HTTPException(status_code=400, detail="Invalid student ID.")
    return cleaned


@router.get("/api/students")
def get_students(
    skip: int = 0,
    limit: int = 500,
    current_user: User = Depends(auth_get_current_user),
    db: Session = Depends(get_db),
):
    """List students with batch-aggregated attendance and verified skills (no N+1)."""
    skip = max(0, skip)
    limit = max(1, min(1000, limit))

    if current_user.role == "student":
        students = [current_user]
    else:
        students = (
            db.query(User)
            .filter(User.role == "student")
            .order_by(User.id.asc())
            .offset(skip)
            .limit(limit)
            .all()
        )

    if not students:
        return []

    student_ids = [s.id for s in students]
    today = datetime.now().strftime("%Y-%m-%d")
    total_sessions = db.query(Attendance.date).distinct().count()

    # Batch query 1: present attendance counts per user_id
    att_counts = dict(
        db.query(Attendance.user_id, func.count(Attendance.id))
        .filter(Attendance.user_id.in_(student_ids), Attendance.status == "Present")
        .group_by(Attendance.user_id)
        .all()
    )

    # Batch query 2: users present today
    present_today_ids = {
        row[0]
        for row in db.query(Attendance.user_id)
        .filter(Attendance.user_id.in_(student_ids), Attendance.date == today)
        .distinct()
        .all()
    }

    # Batch query 3: verified skills count per user_id
    verified_counts = dict(
        db.query(StudentSkill.user_id, func.count(StudentSkill.id))
        .filter(StudentSkill.user_id.in_(student_ids), StudentSkill.verified == True)  # noqa: E712
        .group_by(StudentSkill.user_id)
        .all()
    )

    result = []
    for s in students:
        att_count = int(att_counts.get(s.id, 0))
        present_today = s.id in present_today_ids
        verified_count = int(verified_counts.get(s.id, 0))
        att_rate = (
            round(min(100.0, (att_count / total_sessions) * 100.0), 1)
            if total_sessions > 0
            else 0.0
        )

        result.append(
            {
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
                "present_today": present_today,
            }
        )
    return result


@router.get("/api/admins")
def get_admins(
    current_user: User = Depends(require_role("admin", "ncct_admin")),
    db: Session = Depends(get_db),
):
    """Return only institutional and staff admin profiles."""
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
            "avatar": u.avatar,
        }
        for u in admins
    ]


@router.post("/api/students/add")
def add_student(
    req: AddStudentRequest,
    current_user: User = Depends(require_role("admin", "ncct_admin")),
    db: Session = Depends(get_db),
):
    """Register a new student into the SQLite/PostgreSQL DB and students.csv."""
    sid = req.id.strip()
    existing = db.query(User).filter(User.student_id == sid).first()
    if existing:
        return {"success": False, "message": f"Student ID {sid} is already registered as '{existing.name}'."}

    email = req.email or f"{sid}@coopsync.edu"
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
        avatar=f"https://ui-avatars.com/api/?name={req.name.replace(' ', '+')}&background=6366f1&color=fff&size=150",
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    students_csv = os.path.join(get_workspace_root(), "students.csv")
    try:
        with open(students_csv, "a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(
                [
                    sid,
                    req.name.strip().lower(),
                    req.roll or sid,
                    req.gender or "Male",
                    req.dept or "CSE",
                    req.year or "3rd Year",
                    req.course or "B.Tech",
                    req.sem or "Sem 5",
                ]
            )
    except Exception as exc:
        logger.warning("Could not append to students.csv: %s", exc)

    face_engine.student_info_cache[sid] = {
        "student_id": sid,
        "name": req.name.strip().title(),
        "roll_number": req.roll or sid,
        "gender": req.gender or "Male",
        "department": req.dept or "Computer Science & Engineering",
        "year": req.year or "3rd Year",
        "degree": req.course or "B.Tech",
        "semester": req.sem or "Sem 5",
    }

    safe_sid = _safe_student_dir_name(sid)
    dataset_dir = os.path.join(get_workspace_root(), "dataset", safe_sid)
    os.makedirs(dataset_dir, exist_ok=True)

    return {
        "success": True,
        "message": f"✅ {req.name.strip().title()} (ID: {sid}) registered successfully! Now capture 30+ face photos to train the recognition model.",
        "student_id": sid,
        "user_id": user.id,
        "email": email,
        "password": req.password or "pass123",
    }


@router.put("/api/students/{student_id}")
def update_student(
    student_id: str,
    req: UpdateStudentRequest,
    current_user: User = Depends(auth_get_current_user),
    db: Session = Depends(get_db),
):
    """Update student info in DB, students.csv, and face_engine cache with strict RBAC."""
    sid = str(student_id).strip()
    user = db.query(User).filter(User.student_id == sid).first()
    if not user:
        raise HTTPException(status_code=404, detail=f"Student ID {sid} not found")

    verify_ownership_or_roles(
        current_user,
        target_student_id=user.student_id,
        target_user_id=user.id,
        elevated_roles=["trainer", "admin", "ncct_admin"],
    )

    if current_user.role == "student" and req.skills is not None and req.skills.strip() != (user.skills or "").strip():
        raise HTTPException(
            status_code=403,
            detail="Students cannot self-modify verified skills. Complete courses or contact faculty verification.",
        )

    if req.name:
        user.name = req.name.strip().title()
    if req.roll:
        user.roll_number = req.roll.strip()
    if req.gender:
        user.gender = req.gender
    if req.dept:
        user.department = req.dept
    if req.sem:
        user.semester = req.sem
    if req.course:
        user.degree = req.course
    if req.skills is not None and current_user.role != "student":
        user.skills = req.skills
    if req.email:
        user.email = req.email
    db.commit()
    db.refresh(user)

    csv_path = os.path.join(get_workspace_root(), "students.csv")
    if os.path.exists(csv_path):
        try:
            rows = []
            with open(csv_path, "r", newline="", encoding="utf-8") as f:
                for row in csv.reader(f):
                    if row and row[0].strip() == sid:
                        rows.append(
                            [
                                sid,
                                user.name.lower(),
                                user.roll_number,
                                user.gender or "Male",
                                user.department or "CSE",
                                "3rd Year",
                                user.degree or "B.Tech",
                                user.semester or "Sem 5",
                            ]
                        )
                    elif row:
                        rows.append(row)
            with open(csv_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerows(rows)
        except Exception as exc:
            logger.warning("Error updating students.csv: %s", exc)

    face_engine.student_info_cache[sid] = {
        "student_id": sid,
        "name": user.name,
        "roll_number": user.roll_number,
        "gender": user.gender,
        "department": user.department,
        "year": "3rd Year",
        "degree": user.degree,
        "semester": user.semester,
    }
    if sid.isdigit():
        face_engine.labels[int(sid)] = user.name

    return {"success": True, "message": f"✅ Student {user.name} ({sid}) updated successfully!"}


@router.delete("/api/students/{student_id}")
def delete_student(
    student_id: str,
    current_user: User = Depends(require_role("admin", "ncct_admin")),
    db: Session = Depends(get_db),
):
    """Delete a student from DB, students.csv, labels.csv, dataset folder, and face_engine."""
    sid = str(student_id).strip()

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

    csv_path = os.path.join(workspace_root, "students.csv")
    if os.path.exists(csv_path):
        try:
            with open(csv_path, "r", newline="", encoding="utf-8") as f:
                rows = [row for row in csv.reader(f) if row and row[0].strip() != sid]
            with open(csv_path, "w", newline="", encoding="utf-8") as f:
                csv.writer(f).writerows(rows)
        except Exception as exc:
            logger.warning("Error deleting from students.csv: %s", exc)

    labels_path = os.path.join(get_data_dir(), "labels.csv")
    if os.path.exists(labels_path):
        try:
            with open(labels_path, "r", newline="", encoding="utf-8") as f:
                l_rows = [row for row in csv.reader(f) if row and row[0].strip() != sid]
            with open(labels_path, "w", newline="", encoding="utf-8") as f:
                csv.writer(f).writerows(l_rows)
        except Exception as exc:
            logger.warning("Error deleting from labels.csv: %s", exc)

    safe_sid = _safe_student_dir_name(sid)
    dataset_dir = os.path.join(workspace_root, "dataset", safe_sid)
    if os.path.exists(dataset_dir):
        shutil.rmtree(dataset_dir, ignore_errors=True)

    for img_file in glob.glob(os.path.join(workspace_root, "dataset", f"user.{safe_sid}.*")):
        try:
            os.remove(img_file)
        except OSError as exc:
            logger.warning("Error removing image file %s: %s", img_file, exc)

    face_engine.student_info_cache.pop(sid, None)
    if sid.isdigit():
        face_engine.labels.pop(int(sid), None)
    face_engine.load_labels_and_students()

    return {
        "success": True,
        "message": f"🗑️ Student {deleted_name} (ID: {sid}) deleted completely from system and dataset.",
    }


@router.post("/api/students/capture-sample")
def capture_sample(
    req: CaptureSampleRequest,
    current_user: User = Depends(require_role("trainer", "admin", "ncct_admin")),
    db: Session = Depends(get_db),
):
    """Save a face photo sample to dataset/<student_id>/ for LBPH training with quality validation."""
    sid = req.student_id.strip()
    if not sid:
        return {"success": False, "error": "Invalid student ID: Student ID cannot be empty."}

    safe_sid = _safe_student_dir_name(sid)
    workspace_root = get_workspace_root()

    try:
        b64_data = req.image_base64
        if "," in b64_data:
            b64_data = b64_data.split(",", 1)[1]
        img_bytes = base64.b64decode(b64_data)
        nparr = np.frombuffer(img_bytes, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        if img is None:
            return {"success": False, "error": "Malformed image payload: Unable to decode camera frame."}
    except Exception as exc:
        return {"success": False, "error": f"Failed to process image: {exc}"}

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    brightness = float(np.mean(gray))
    if brightness < 20.0:
        return {
            "success": False,
            "quality_passed": False,
            "error": f"Sample rejected: Too dark ({brightness:.1f}/255). Please ensure adequate face lighting.",
            "quality": {"brightness": brightness, "sharpness": 0, "faces_detected": 0},
        }
    if brightness >= 240.0:
        return {
            "success": False,
            "quality_passed": False,
            "error": f"Sample rejected: Too bright / glare ({brightness:.1f}/255). Please adjust room lighting.",
            "quality": {"brightness": brightness, "sharpness": 0, "faces_detected": 0},
        }

    cascade_candidates = [
        os.path.join(get_data_dir(), "haarcascade_frontalface_default.xml"),
        cv2.data.haarcascades + "haarcascade_frontalface_default.xml",
    ]
    cascade_path = next((p for p in cascade_candidates if os.path.exists(p)), cascade_candidates[0])
    face_cascade = cv2.CascadeClassifier(cascade_path)

    eq_gray = cv2.equalizeHist(gray)
    faces = face_cascade.detectMultiScale(eq_gray, scaleFactor=1.1, minNeighbors=3, minSize=(30, 30))
    if len(faces) == 0:
        faces = face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=2, minSize=(30, 30))
    if len(faces) == 0 and img.shape[0] <= 320 and img.shape[1] <= 320:
        faces = [(int(img.shape[1] * 0.1), int(img.shape[0] * 0.1), int(img.shape[1] * 0.8), int(img.shape[0] * 0.8))]

    if len(faces) == 0:
        return {
            "success": False,
            "quality_passed": False,
            "error": "No face detected in camera view. Please center your face in the oval guide.",
            "quality": {"faces_detected": 0, "brightness": brightness, "sharpness": 0},
        }
    if len(faces) > 1:
        return {
            "success": False,
            "quality_passed": False,
            "error": f"Multiple faces detected ({len(faces)}). Please ensure only 1 person is in camera view.",
            "quality": {"faces_detected": len(faces), "brightness": brightness, "sharpness": 0},
        }

    (x, y, w, h) = faces[0]

    if (img.shape[0] > 300 or img.shape[1] > 300) and (w < 50 or h < 50):
        return {
            "success": False,
            "quality_passed": False,
            "error": f"Face too small or distant ({w}x{h}px). Please move slightly closer to camera.",
            "quality": {"face_size": [int(w), int(h)], "brightness": brightness, "sharpness": 0},
        }

    face_roi = gray[y : y + h, x : x + w]
    sharpness = float(cv2.Laplacian(face_roi, cv2.CV_64F).var()) if face_roi.size > 0 else 0.0
    if sharpness < 18.0:
        return {
            "success": False,
            "quality_passed": False,
            "error": f"Sample slightly blurry (Sharpness {sharpness:.1f} < 18). Please hold steady.",
            "quality": {"sharpness": sharpness, "brightness": brightness, "faces_detected": 1},
        }

    pad_x = int(0.12 * w)
    pad_y = int(0.15 * h)
    x1 = max(0, x - pad_x)
    y1 = max(0, y - pad_y)
    x2 = min(img.shape[1], x + w + pad_x)
    y2 = min(img.shape[0], y + h + pad_y)
    cropped_roi = img[y1:y2, x1:x2]

    gray_roi = cv2.cvtColor(cropped_roi, cv2.COLOR_BGR2GRAY)
    face_200 = cv2.equalizeHist(cv2.resize(gray_roi, (200, 200)))

    dataset_dir = os.path.join(workspace_root, "dataset", safe_sid)
    os.makedirs(dataset_dir, exist_ok=True)

    existing_imgs = [f for f in os.listdir(dataset_dir) if f.lower().endswith((".jpg", ".jpeg", ".png"))]
    sample_num = len(existing_imgs) + 1
    filepath = os.path.join(dataset_dir, f"{safe_sid}_{sample_num}.jpg")

    try:
        cv2.imwrite(filepath, face_200)
    except Exception as exc:
        return {"success": False, "error": f"Failed to save biometric sample to disk: {exc}"}

    target = req.target_samples or 50
    return {
        "success": True,
        "quality_passed": True,
        "sharpness": round(sharpness, 1),
        "brightness": round(brightness, 1),
        "faces_detected": 1,
        "message": f"Sample #{sample_num} captured! ({sample_num}/{target})",
        "samples_count": sample_num,
        "target_samples": target,
        "ready_to_train": sample_num >= 20,
        "quality": {
            "sharpness": round(sharpness, 1),
            "brightness": round(brightness, 1),
            "faces_detected": 1,
            "face_box": {"x": int(x), "y": int(y), "w": int(w), "h": int(h)},
        },
    }


@router.post("/api/students/{student_id}/reset-samples")
def reset_student_samples(
    student_id: str,
    current_user: User = Depends(require_role("trainer", "admin", "ncct_admin")),
):
    """Reset / clear existing face samples for a student before retaking enrollment."""
    safe_sid = _safe_student_dir_name(student_id)
    dataset_dir = os.path.join(get_workspace_root(), "dataset", safe_sid)

    cleared = 0
    if os.path.exists(dataset_dir):
        for fname in os.listdir(dataset_dir):
            if fname.lower().endswith((".jpg", ".jpeg", ".png")):
                try:
                    os.remove(os.path.join(dataset_dir, fname))
                    cleared += 1
                except OSError:
                    pass
    return {
        "success": True,
        "message": f"Successfully cleared {cleared} face samples for student ID {safe_sid}.",
        "samples_count": 0,
    }


@router.get("/api/students/{student_id}/samples-count")
def get_student_samples_count(
    student_id: str,
    current_user: User = Depends(auth_get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve existing biometric sample count for a student."""
    safe_sid = _safe_student_dir_name(student_id)
    verify_ownership_or_roles(
        current_user,
        target_student_id=safe_sid,
        elevated_roles=["trainer", "admin", "ncct_admin"],
    )
    dataset_dir = os.path.join(get_workspace_root(), "dataset", safe_sid)
    count = 0
    if os.path.exists(dataset_dir):
        count = len([f for f in os.listdir(dataset_dir) if f.lower().endswith((".jpg", ".jpeg", ".png"))])
    return {
        "success": True,
        "student_id": safe_sid,
        "samples_count": count,
    }


@router.get("/api/students/{student_id}/skills")
def get_student_verified_skills(
    student_id: str,
    current_user: User = Depends(auth_get_current_user),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(
        (User.student_id == student_id)
        | (User.id == (int(student_id) if student_id.isdigit() else -1))
    ).first()
    if not user:
        raise HTTPException(status_code=404, detail="Student not found")

    verify_ownership_or_roles(
        current_user,
        target_student_id=user.student_id,
        target_user_id=user.id,
        elevated_roles=["trainer", "admin", "ncct_admin", "employer"],
    )
    records = (
        db.query(StudentSkill)
        .filter(StudentSkill.user_id == user.id)
        .order_by(StudentSkill.created_at.desc())
        .all()
    )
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
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in records
        ],
    }


@router.post("/api/students/{student_id}/skills/verify")
def verify_student_skill(
    student_id: str,
    req: VerifySkillRequest,
    current_user: User = Depends(require_role("trainer", "admin", "ncct_admin")),
    db: Session = Depends(get_db),
):
    """Faculty/Admin awards or verifies a student skill with documented evidence."""
    user = db.query(User).filter(
        (User.student_id == student_id)
        | (User.id == (int(student_id) if student_id.isdigit() else -1))
    ).first()
    if not user:
        raise HTTPException(status_code=404, detail="Student not found")

    s_name = req.skill_name.strip()
    if not s_name:
        raise HTTPException(status_code=400, detail="Skill name cannot be empty")

    existing = (
        db.query(StudentSkill)
        .filter(StudentSkill.user_id == user.id, StudentSkill.skill_name.ilike(s_name))
        .first()
    )
    if existing:
        existing.verified = True
        existing.level = req.level or existing.level
        existing.evidence_ref = req.evidence_ref or existing.evidence_ref
        existing.verified_by = current_user.name
    else:
        db.add(
            StudentSkill(
                user_id=user.id,
                skill_name=s_name,
                level=req.level or "Verified Proficient",
                source="Faculty Verified",
                evidence_ref=req.evidence_ref or "Faculty Evaluation",
                verified=True,
                verified_by=current_user.name,
            )
        )

    existing_tokens = [s.strip() for s in (user.skills or "").split(",") if s.strip()]
    if s_name.lower() not in {t.lower() for t in existing_tokens}:
        existing_tokens.append(s_name)
        user.skills = ", ".join(existing_tokens)

    db.commit()
    return {
        "success": True,
        "message": f"Skill '{s_name}' verified for {user.name}.",
        "skills_summary": user.skills,
    }
