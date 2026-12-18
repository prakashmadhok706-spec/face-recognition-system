"""Digital certificate generation, download, public verification, and revocation routes."""

import os
import random
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Body, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.schemas import RevokeCertificateRequest
from auth.dependencies import get_current_user as auth_get_current_user
from auth.permissions import require_role, verify_ownership_or_roles
from certificate_engine import CERTIFICATES_DIR, generate_pdf_certificate
from database import Certificate, Course, CourseEnrollment, User, get_db

router = APIRouter(tags=["Certificates"])


@router.get("/api/certificates")
def get_certificates(
    student_name: Optional[str] = None,
    skip: int = 0,
    limit: int = 200,
    current_user: User = Depends(auth_get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Certificate)
    if current_user.role == "student":
        query = query.filter(Certificate.user_id == current_user.id)
    elif student_name and student_name.strip():
        name = student_name.strip()
        tokens = name.split()
        conditions = [Certificate.student_name.ilike(f"%{name}%")]
        if tokens:
            conditions.append(Certificate.student_name.ilike(f"{tokens[0]}"))
        query = query.filter(or_(*conditions))
    return (
        query.order_by(Certificate.id.desc())
        .offset(max(0, skip))
        .limit(max(1, min(500, limit)))
        .all()
    )


@router.post("/api/certificates/generate")
def generate_cert(
    student_name: str = Body(..., embed=True),
    course_title: str = Body(..., embed=True),
    current_user: User = Depends(auth_get_current_user),
    db: Session = Depends(get_db),
):
    s_name = student_name.strip()
    c_title = course_title.strip()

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
        CourseEnrollment.course_id == course.id,
    ).first()
    if not enrollment:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot issue certificate: {target_user.name} must be enrolled in '{course.title}' first.",
        )
    if enrollment.progress_percentage < 100.0 or enrollment.enrollment_status != "Completed":
        raise HTTPException(
            status_code=400,
            detail=f"Cannot issue certificate: Only {enrollment.progress_percentage}% of '{course.title}' completed. Complete all modules first.",
        )

    existing = db.query(Certificate).filter(
        Certificate.user_id == target_user.id,
        Certificate.status.in_(["Valid", "Verified"]),
        (Certificate.course_id == course.id) | (Certificate.course_title.ilike(course.title)),
    ).first()

    if existing:
        return {
            "success": True,
            "certificate_id": existing.certificate_no,
            "student_name": existing.student_name,
            "course_title": existing.course_title,
            "download_url": f"/api/certificates/download/{existing.certificate_no}",
            "verify_url": f"/api/certificates/verify/{existing.certificate_no}",
            "message": f"Certificate already verified for {existing.student_name}!",
        }

    cert_id = f"CS-{int(datetime.now().timestamp())}-{random.randint(100, 999)}"
    issue_date = datetime.now().strftime("%B %d, %Y")

    try:
        generate_pdf_certificate(
            student_name=target_user.name,
            course_title=course.title,
            cert_id=cert_id,
            grade="A+",
            issue_date=issue_date,
        )

        cert = Certificate(
            certificate_no=cert_id,
            user_id=target_user.id,
            course_id=course.id,
            student_name=target_user.name,
            course_title=course.title,
            issue_date=issue_date,
            grade="A+",
            status="Valid",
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
        "verify_url": f"/api/certificates/verify/{cert_id}",
    }


@router.get("/api/certificates/download/{cert_id}")
def download_cert(
    cert_id: str,
    current_user: User = Depends(auth_get_current_user),
    db: Session = Depends(get_db),
):
    cert_row = db.query(Certificate).filter(Certificate.certificate_no == cert_id).first()
    if not cert_row:
        raise HTTPException(status_code=404, detail="Certificate not found")

    if cert_row.status == "Revoked":
        raise HTTPException(status_code=400, detail="Cannot download a revoked certificate")

    verify_ownership_or_roles(
        current_user,
        target_student_id=None,
        target_user_id=cert_row.user_id,
        elevated_roles=["trainer", "admin", "ncct_admin"],
    )

    safe_cert_id = os.path.basename(cert_row.certificate_no)
    pdf_path = os.path.join(CERTIFICATES_DIR, f"certificate_{safe_cert_id}.pdf")
    if not os.path.exists(pdf_path):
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
            issue_date=cert_row.issue_date,
        )
    return FileResponse(pdf_path, media_type="application/pdf", filename=f"CoopSync_Certificate_{safe_cert_id}.pdf")


@router.get("/api/certificates/verify/{cert_id}")
def verify_cert(cert_id: str, db: Session = Depends(get_db)):
    cert = db.query(Certificate).filter(Certificate.certificate_no == cert_id).first()
    if not cert:
        return {
            "valid": False,
            "status": "Invalid or Non-existent Certificate",
            "certificate_no": cert_id,
            "error": "No authentic certificate record found with this identifier",
        }

    if cert.status == "Revoked":
        return {
            "valid": False,
            "status": "Revoked Credential",
            "certificate_no": cert.certificate_no,
            "student_name": cert.student_name,
            "course": cert.course_title,
            "revoked_at": cert.revoked_at.isoformat() if cert.revoked_at else None,
            "revoked_reason": cert.revoked_reason or "Revoked by Institution Admin",
        }

    return {
        "valid": True,
        "status": "Official Authentic Certificate",
        "certificate_no": cert.certificate_no,
        "student_name": cert.student_name,
        "course": cert.course_title,
        "grade": cert.grade,
        "issue_date": cert.issue_date,
        "issuing_authority": "CoopSync Cooperative Skills ERP Board",
    }


@router.post("/api/certificates/{cert_id}/revoke")
def revoke_certificate(
    cert_id: str,
    req: RevokeCertificateRequest = Body(default=RevokeCertificateRequest()),
    current_user: User = Depends(require_role("admin", "ncct_admin")),
    db: Session = Depends(get_db),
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
        "revoked_at": cert.revoked_at.isoformat(),
    }
