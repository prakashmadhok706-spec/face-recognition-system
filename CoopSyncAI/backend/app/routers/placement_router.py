"""Employment, placement job listings, and application status lifecycle routes."""

import json
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from ai_engine import calculate_skill_match
from app.schemas import (
    ApplicationStatusUpdateRequest,
    JobApplyRequest,
    JobCreateUpdateRequest,
)
from auth.dependencies import get_current_user as auth_get_current_user
from auth.permissions import require_role
from database import Attendance, Job, JobApplication, User, get_db

router = APIRouter(tags=["Employment & Placement"])


def _is_deadline_expired(deadline_str: Optional[str]) -> bool:
    if not deadline_str:
        return False
    try:
        dl = datetime.strptime(deadline_str.strip()[:10], "%Y-%m-%d").date()
        return dl < datetime.utcnow().date()
    except ValueError:
        return False


@router.get("/api/jobs")
def get_jobs(
    skip: int = 0,
    limit: int = 200,
    current_user: User = Depends(auth_get_current_user),
    db: Session = Depends(get_db),
):
    skills = current_user.skills or ""
    jobs = (
        db.query(Job)
        .order_by(Job.id.desc())
        .offset(max(0, skip))
        .limit(max(1, min(500, limit)))
        .all()
    )

    result = []
    for j in jobs:
        score = calculate_skill_match(skills, j.required_skills)
        result.append(
            {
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
                "skill_match_score": score,
            }
        )
    result.sort(key=lambda x: x["skill_match_score"], reverse=True)
    return result


@router.post("/api/jobs")
def create_job(
    req: JobCreateUpdateRequest,
    current_user: User = Depends(require_role("employer", "admin", "ncct_admin")),
    db: Session = Depends(get_db),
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
        logo=req.logo or "https://images.unsplash.com/photo-1549923746-c502d488b3ea?w=100",
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return {
        "success": True,
        "message": f"Job '{job.title}' created.",
        "job": {
            "id": job.id,
            "title": job.title,
            "status": job.status,
            "is_demo": bool(job.is_demo),
        },
    }


@router.put("/api/jobs/{job_id}")
def update_job(
    job_id: int,
    req: JobCreateUpdateRequest,
    current_user: User = Depends(require_role("employer", "admin", "ncct_admin")),
    db: Session = Depends(get_db),
):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if current_user.role == "employer" and job.employer_id != current_user.id:
        raise HTTPException(status_code=403, detail="Employers can only modify their own job listings")

    job.title = req.title.strip()
    job.company = req.company.strip()
    if req.location:
        job.location = req.location.strip()
    if req.type:
        job.type = req.type.strip()
    if req.salary:
        job.salary = req.salary.strip()
    job.required_skills = req.required_skills.strip()
    if req.description is not None:
        job.description = req.description.strip()
    if req.openings is not None and req.openings >= 1:
        job.openings = int(req.openings)
    if req.deadline:
        job.deadline = req.deadline.strip()
    if req.status in ("Open", "Closed"):
        job.status = req.status
    if req.min_attendance_pct is not None:
        job.min_attendance_pct = float(req.min_attendance_pct)
    db.commit()
    db.refresh(job)
    return {"success": True, "message": f"Job #{job.id} updated.", "job_id": job.id, "status": job.status}


@router.delete("/api/jobs/{job_id}")
def delete_job(
    job_id: int,
    current_user: User = Depends(require_role("employer", "admin", "ncct_admin")),
    db: Session = Depends(get_db),
):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if current_user.role == "employer" and job.employer_id != current_user.id:
        raise HTTPException(status_code=403, detail="Employers can only delete their own job listings")
    db.delete(job)
    db.commit()
    return {"success": True, "message": f"Job #{job_id} removed."}


@router.post("/api/jobs/apply")
def apply_job(
    req: JobApplyRequest,
    current_user: User = Depends(auth_get_current_user),
    db: Session = Depends(get_db),
):
    job = db.query(Job).filter(Job.id == req.job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    if (job.status or "Open") != "Open":
        raise HTTPException(status_code=400, detail="This job listing is closed and no longer accepting applications.")

    if _is_deadline_expired(job.deadline):
        raise HTTPException(status_code=400, detail=f"Application deadline ({job.deadline}) has passed.")

    min_att = float(job.min_attendance_pct or 0.0)
    if min_att > 0.0 and current_user.role == "student":
        total_sessions = db.query(Attendance.date).distinct().count()
        att_count = db.query(Attendance).filter(
            Attendance.user_id == current_user.id,
            Attendance.status == "Present",
        ).count()
        att_pct = (att_count / total_sessions * 100.0) if total_sessions > 0 else 0.0
        if att_pct < min_att:
            raise HTTPException(
                status_code=400,
                detail=f"Eligibility not met: Requires >= {min_att}% attendance (current: {round(att_pct, 1)}%).",
            )

    existing = db.query(JobApplication).filter(
        JobApplication.job_id == job.id,
        JobApplication.user_id == current_user.id,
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
            applied_at=datetime.utcnow(),
        )
        db.add(app_record)

    db.commit()
    db.refresh(app_record)
    return {
        "success": True,
        "application_id": app_record.id,
        "message": f"Successfully applied to {job.title} at {job.company}! Skill match: {score}%.",
        "status": app_record.status,
        "match_score": score,
    }


@router.get("/api/jobs/applications")
def get_job_applications(
    job_id: Optional[int] = None,
    skip: int = 0,
    limit: int = 200,
    current_user: User = Depends(auth_get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(JobApplication).options(joinedload(JobApplication.job))
    if current_user.role == "student":
        query = query.filter(JobApplication.user_id == current_user.id)
    elif current_user.role == "employer":
        employer_job_ids = [j.id for j in db.query(Job.id).filter(Job.employer_id == current_user.id).all()]
        if not employer_job_ids:
            return []
        query = query.filter(JobApplication.job_id.in_(employer_job_ids))

    if job_id is not None:
        query = query.filter(JobApplication.job_id == job_id)

    apps = (
        query.order_by(JobApplication.applied_at.desc())
        .offset(max(0, skip))
        .limit(max(1, min(500, limit)))
        .all()
    )
    results = []
    for a in apps:
        j = a.job
        results.append(
            {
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
                "updated_at": a.updated_at.isoformat() if a.updated_at else None,
            }
        )
    return results


@router.put("/api/jobs/applications/{app_id}/status")
def update_application_status(
    app_id: int,
    req: ApplicationStatusUpdateRequest,
    current_user: User = Depends(auth_get_current_user),
    db: Session = Depends(get_db),
):
    app_rec = (
        db.query(JobApplication)
        .options(joinedload(JobApplication.job))
        .filter(JobApplication.id == app_id)
        .first()
    )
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
    history.append(
        {
            "status": new_status,
            "timestamp": datetime.utcnow().isoformat(),
            "updated_by": current_user.name,
            "note": req.note or "",
        }
    )
    app_rec.status = new_status
    app_rec.status_history_json = json.dumps(history)
    app_rec.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(app_rec)

    return {
        "success": True,
        "application_id": app_rec.id,
        "status": app_rec.status,
        "status_history": history,
    }
