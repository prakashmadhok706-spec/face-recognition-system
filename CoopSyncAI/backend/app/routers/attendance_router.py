"""Biometric training, face/QR attendance, offline sync, and attendance logs routes."""

import csv
import gc
import logging
import os
import shutil
import subprocess
import sys
import threading
import time
from datetime import datetime
from typing import Optional

import cv2
import numpy as np
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.config import get_data_dir, get_workspace_root
from app.schemas import (
    FaceRecognizeRequest,
    ManualAttendanceRequest,
    OfflineSyncRequest,
    QRVerifyRequest,
    UpdateAttendanceRequest,
)
from app.services.geofence import validate_student_gps
from auth.dependencies import get_current_user as auth_get_current_user
from auth.dependencies import get_optional_current_user
from auth.permissions import require_role
from database import Attendance, User, get_db
from face_engine import face_engine
from qr_engine import generate_dynamic_attendance_qr, mark_qr_session_used, verify_attendance_qr

router = APIRouter(tags=["Attendance & Biometrics"])
logger = logging.getLogger("coopsync.api")
sec_logger = logging.getLogger("coopsync.security")


class ModelTrainingManager:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.state = {
            "status": "idle",
            "progress": 0,
            "message": "LBPH Model ready in memory.",
            "samples_processed": 0,
            "total_samples": 0,
            "classes_trained": 0,
            "started_at": None,
            "completed_at": None,
            "error": None,
        }

    def get_status(self) -> dict:
        with self.lock:
            return dict(self.state)

    def start_training(self, requester_role: str = "admin") -> dict:
        if (requester_role or "").lower() == "student":
            return {
                "success": False,
                "message": "Unauthorized: Only institution admins and trainers can trigger model retraining.",
            }

        with self.lock:
            if self.state["status"] in ("queued", "processing"):
                return {
                    "success": False,
                    "message": "Model retraining is already in progress. Please wait for completion.",
                }

            self.state["status"] = "queued"
            self.state["progress"] = 5
            self.state["message"] = "Retraining job queued. Initializing biometric pipeline..."
            self.state["started_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            self.state["completed_at"] = None
            self.state["error"] = None

        threading.Thread(target=self._run_training_worker, daemon=True).start()
        return {
            "success": True,
            "status": "queued",
            "message": "Model retraining triggered asynchronously. Polling enabled.",
        }

    def _run_training_worker(self) -> None:
        classifier_path = ""
        classifier_backup_path = ""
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

            students_map: dict[str, str] = {}
            if os.path.exists(students_csv_path):
                try:
                    with open(students_csv_path, "r", newline="", encoding="utf-8") as f:
                        for row in csv.reader(f):
                            if row and len(row) >= 2:
                                students_map[row[0].strip()] = row[1].strip().title()
                except Exception:
                    pass

            all_sample_files = []
            for s_folder in os.listdir(dataset_dir):
                folder_path = os.path.join(dataset_dir, s_folder)
                if not os.path.isdir(folder_path):
                    continue
                s_id = s_folder.strip()
                for fname in os.listdir(folder_path):
                    if fname.lower().endswith((".jpg", ".jpeg", ".png")):
                        all_sample_files.append((s_id, os.path.join(folder_path, fname)))

            total_samples = len(all_sample_files)
            if total_samples < 2:
                raise ValueError(
                    f"Insufficient face samples to train ({total_samples} found). Capture at least 10 face samples."
                )

            with self.lock:
                self.state["total_samples"] = total_samples
                self.state["samples_processed"] = 0
                self.state["progress"] = 15
                self.state["message"] = f"Found {total_samples} samples across dataset folders. Normalizing biometric ROIs..."

            face_cascade = cv2.CascadeClassifier(
                cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
            )
            faces_data = []
            labels_data = []
            label_map: dict[int, str] = {}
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
                            face_roi = cv2.resize(img[y : y + h, x : x + w], (200, 200))
                        else:
                            face_roi = cv2.resize(img, (200, 200))

                    face_roi = cv2.equalizeHist(face_roi)
                    faces_data.append(face_roi)
                    labels_data.append(numeric_label)

                processed += 1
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

            if os.path.exists(classifier_path):
                shutil.copy2(classifier_path, classifier_backup_path)

            recognizer.save(classifier_tmp_path)
            del recognizer
            gc.collect()

            if not os.path.exists(classifier_tmp_path) or os.path.getsize(classifier_tmp_path) < 5000:
                raise RuntimeError("Trained model XML file validation failed (corrupt or empty).")

            time.sleep(0.15)
            shutil.copy2(classifier_tmp_path, classifier_path)
            try:
                os.remove(classifier_tmp_path)
            except OSError:
                pass

            with open(labels_csv_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                for num_label, sid in label_map.items():
                    writer.writerow([num_label, students_map.get(sid, f"Student #{sid}")])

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

        except Exception as exc:
            logger.exception("LBPH model retraining failed")
            try:
                if (
                    classifier_backup_path
                    and os.path.exists(classifier_backup_path)
                    and (not os.path.exists(classifier_path) or os.path.getsize(classifier_path) < 5000)
                ):
                    shutil.copy2(classifier_backup_path, classifier_path)
                    face_engine.load_model()
            except Exception:
                pass
            with self.lock:
                self.state["status"] = "failed"
                self.state["progress"] = 0
                self.state["error"] = str(exc)
                self.state["completed_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                self.state["message"] = f"Training failed: {exc}"


training_manager = ModelTrainingManager()


@router.post("/api/train")
@router.post("/api/train-model")
def trigger_training(current_user: User = Depends(require_role("admin", "ncct_admin", "trainer"))):
    """Trigger asynchronous LBPH model retraining (Admin/Trainer only)."""
    return training_manager.start_training(requester_role=current_user.role)


@router.get("/api/train/status")
@router.get("/api/train-status")
def get_training_status(current_user: User = Depends(auth_get_current_user)):
    """Poll asynchronous model retraining status and actual progress."""
    return training_manager.get_status()


@router.post("/api/attendance/face-recognize")
def recognize_face(
    req: FaceRecognizeRequest,
    current_user: User = Depends(auth_get_current_user),
    db: Session = Depends(get_db),
):
    if req.additional_frames:
        res = face_engine.recognize_burst(req.image_base64, *req.additional_frames)
    else:
        res = face_engine.recognize_base64(req.image_base64)
    if not res.get("success"):
        return res

    student_id = res.get("student_id")
    student_name = res.get("student_name")

    user = db.query(User).filter_by(student_id=student_id, role="student").first()

    if not user:
        return {
            "success": False,
            "error": f"Face recognized as '{student_name}' (ID: {student_id}), but this student is not registered in the system database. Please register the student in Student ERP first.",
            "code": "STUDENT_NOT_REGISTERED",
            "student_id": student_id,
            "student_name": student_name,
        }

    if current_user.role == "student" and user.id != current_user.id:
        raise HTTPException(
            status_code=403,
            detail="Biometric identity does not match your authenticated student account.",
        )

    today = datetime.now().strftime("%Y-%m-%d")
    time_now = datetime.now().strftime("%H:%M:%S")

    existing = db.query(Attendance).filter(
        Attendance.user_id == user.id,
        Attendance.date == today,
    ).first()

    is_duplicate = existing is not None

    gps_result = validate_student_gps(
        lat=req.latitude,
        lon=req.longitude,
        accuracy=req.accuracy,
        db=db,
        require_gps=False,
    )

    if not gps_result["valid"]:
        return {
            "success": False,
            "error": gps_result["error"],
            "code": gps_result.get("code", "GPS_VERIFICATION_FAILED"),
            "distance": gps_result.get("distance"),
            "allowed_radius": gps_result.get("allowed_radius"),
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
            device_info=req.device_info,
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
            "geofence_status": att.geofence_status,
        }
    else:
        attendance_record = {
            "id": existing.id,
            "date": existing.date,
            "time": existing.time,
            "method": existing.method,
            "distance": existing.distance,
            "geofence_status": existing.geofence_status,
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
            "semester": user.semester,
        },
        "attendance": attendance_record,
        "metrics": {
            "confidence": res.get("confidence"),
            "liveness_verified": res.get("liveness_verified"),
            "texture_score": res.get("texture_score"),
            "bounding_box": res.get("bounding_box"),
        },
    }


@router.post("/api/attendance/launch-opencv-camera")
def launch_opencv_camera(
    current_user: User = Depends(require_role("trainer", "admin", "ncct_admin")),
):
    parent_dir = get_workspace_root()
    facedetector_py = os.path.join(parent_dir, "facedetector.py")

    if os.path.exists(facedetector_py):
        try:
            subprocess.Popen([sys.executable, facedetector_py], cwd=parent_dir)
            return {"success": True, "message": "Launched desktop OpenCV Face Recognition Window!"}
        except Exception as exc:
            return {"success": False, "error": str(exc)}
    return {"success": False, "error": "facedetector.py not found in parent directory"}


@router.post("/api/attendance/qr/generate")
def generate_qr(current_user: User = Depends(require_role("trainer", "admin", "ncct_admin"))):
    return generate_dynamic_attendance_qr()


@router.post("/api/attendance/qr/verify")
def verify_qr(
    req: QRVerifyRequest,
    current_user: User = Depends(auth_get_current_user),
    db: Session = Depends(get_db),
):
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
        sec_logger.warning("[Security Audit] Rejected QR attendance for unassigned student ID: %s", student_id)
        return {"success": False, "error": f"Student ID '{student_id}' is not registered in the system.", "code": "STUDENT_NOT_FOUND"}

    today = datetime.now().strftime("%Y-%m-%d")
    time_now = datetime.now().strftime("%H:%M:%S")

    existing = db.query(Attendance).filter(
        Attendance.user_id == user.id,
        Attendance.date == today,
    ).first()

    if existing:
        return {
            "success": True,
            "is_duplicate": True,
            "message": "Duplicate scan blocked. Attendance is already recorded today.",
            "student_name": user.name,
            "code": "DUPLICATE_ATTENDANCE",
        }

    gps_result = validate_student_gps(
        lat=req.latitude,
        lon=req.longitude,
        accuracy=req.accuracy,
        db=db,
        require_gps=True,
    )

    if not gps_result["valid"]:
        return {
            "success": False,
            "error": gps_result["error"],
            "code": gps_result.get("code", "GPS_VERIFICATION_FAILED"),
            "distance": gps_result.get("distance"),
            "allowed_radius": gps_result.get("allowed_radius"),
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
        device_info=req.device_info,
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
        "geofence_status": att.geofence_status,
    }


@router.post("/api/attendance/sync-offline")
def sync_offline_records(
    req: OfflineSyncRequest,
    current_user: Optional[User] = Depends(get_optional_current_user),
    db: Session = Depends(get_db),
):
    synced_count = 0
    flagged_count = 0
    results = []

    for item in req.records:
        user = db.query(User).filter(
            (User.student_id == item.student_id) | (User.name.ilike(item.student_name))
        ).first()
        if not user:
            sec_logger.warning(
                "[Security Audit] Rejected offline sync record for unverified student: %s / %s",
                item.student_id,
                item.student_name,
            )
            results.append(
                {
                    "student_id": item.student_id,
                    "status": "rejected_unknown_student",
                    "error": f"Student ID '{item.student_id}' is not registered in ERP",
                }
            )
            continue

        if current_user and current_user.role == "student":
            if (current_user.student_id and item.student_id != current_user.student_id) and (user.id != current_user.id):
                results.append(
                    {
                        "student_id": item.student_id,
                        "status": "rejected_unauthorized",
                        "error": "Students may only submit their own offline attendance records.",
                    }
                )
                continue

        existing = db.query(Attendance).filter(
            Attendance.user_id == user.id,
            Attendance.date == item.date,
        ).first()
        if existing:
            results.append({"student_id": item.student_id, "status": "duplicate_skipped"})
            continue

        gps_result = validate_student_gps(
            lat=item.latitude,
            lon=item.longitude,
            accuracy=item.accuracy,
            db=db,
            require_gps=False,
        )

        if not gps_result["valid"]:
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
            geofence_status=geofence_status_str,
        )
        db.add(att)
        results.append(
            {
                "student_id": item.student_id,
                "status": rec_status,
                "geofence_status": geofence_status_str,
            }
        )

    db.commit()
    return {
        "success": True,
        "synced_count": synced_count,
        "flagged_count": flagged_count,
        "total": len(req.records),
        "results": results,
        "message": f"Synchronized {synced_count} offline records ({flagged_count} flagged for manual GPS review).",
    }


@router.get("/api/attendance/logs")
def get_attendance_logs(
    student_id: Optional[str] = None,
    skip: int = 0,
    limit: int = 200,
    current_user: User = Depends(auth_get_current_user),
    db: Session = Depends(get_db),
):
    skip = max(0, skip)
    limit = max(1, min(1000, limit))
    query = db.query(Attendance).order_by(Attendance.id.desc())
    if current_user.role == "student":
        query = query.filter(Attendance.user_id == current_user.id)
    elif student_id:
        query = query.filter(Attendance.student_id == student_id)
    return query.offset(skip).limit(limit).all()


@router.put("/api/attendance/{att_id}")
def update_attendance(
    att_id: int,
    req: UpdateAttendanceRequest,
    current_user: User = Depends(require_role("trainer", "admin", "ncct_admin")),
    db: Session = Depends(get_db),
):
    """Admin/Trainer manual override / status correction for a student attendance record."""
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


@router.post("/api/attendance/manual")
def mark_manual_attendance(
    req: ManualAttendanceRequest,
    current_user: User = Depends(require_role("trainer", "admin", "ncct_admin")),
    db: Session = Depends(get_db),
):
    """Admin/Trainer manual mark attendance entry."""
    user = db.query(User).filter(User.student_id == req.student_id.strip()).first()
    if not user:
        user = db.query(User).filter(User.name.ilike(f"%{req.student_id.strip()}%")).first()
    if not user:
        raise HTTPException(status_code=404, detail=f"Student identifier '{req.student_id}' not found")

    att_date = req.date or datetime.now().strftime("%Y-%m-%d")
    att_time = req.time or datetime.now().strftime("%H:%M:%S")

    existing = db.query(Attendance).filter(
        Attendance.user_id == user.id,
        Attendance.date == att_date,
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
        status=req.status or "Present",
    )
    db.add(new_att)
    db.commit()
    db.refresh(new_att)
    return {"success": True, "message": f"Manual attendance recorded for {user.name}!", "record": new_att}


@router.delete("/api/attendance/{att_id}")
def delete_attendance(
    att_id: int,
    current_user: User = Depends(require_role("admin", "ncct_admin")),
    db: Session = Depends(get_db),
):
    """Admin delete incorrect or test attendance record."""
    att = db.query(Attendance).filter(Attendance.id == att_id).first()
    if not att:
        raise HTTPException(status_code=404, detail="Record not found")
    db.delete(att)
    db.commit()
    return {"success": True, "message": f"Attendance record #{att_id} deleted."}


@router.post("/api/attendance/clear")
def clear_attendance_logs(
    current_user: User = Depends(require_role("admin", "ncct_admin")),
    db: Session = Depends(get_db),
):
    """Clear attendance history from database and reset attendance.csv."""
    db.query(Attendance).delete()
    db.commit()

    att_csv = os.path.join(get_workspace_root(), "attendance.csv")
    try:
        with open(att_csv, "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(["ID", "Name", "Date", "Time", "Method", "Status"])
    except Exception as exc:
        logger.warning("Error resetting attendance.csv: %s", exc)

    return {"success": True, "message": "Attendance history cleared successfully."}
