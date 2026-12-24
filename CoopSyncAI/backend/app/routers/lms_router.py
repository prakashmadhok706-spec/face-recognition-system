"""Course management, LMS enrollments, module progress, and verified skill awarding."""

import re
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from app.services.course_syllabus import playlist_id, syllabus
from app.schemas import CreateCourseRequest, ModuleProgressUpdateRequest
from auth.dependencies import get_current_user as auth_get_current_user
from auth.permissions import require_role
from database import (
    Certificate,
    Course,
    CourseEnrollment,
    CourseModuleProgress,
    StudentSkill,
    User,
    get_db,
)

router = APIRouter(tags=["LMS & Courses"])


def _derive_skills_for_course(course: Course) -> list[str]:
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


def _award_verified_course_skills(user: User, course: Optional[Course], db: Session) -> list[str]:
    if not user or not course:
        return []
    new_skills = _derive_skills_for_course(course)
    awarded: list[str] = []
    current_tokens = [s.strip() for s in (user.skills or "").split(",") if s.strip()]
    current_lower = {s.lower() for s in current_tokens}

    existing_skills = {
        s.skill_name.lower()
        for s in db.query(StudentSkill).filter(StudentSkill.user_id == user.id).all()
    }

    for skill_name in new_skills:
        if skill_name.lower() not in existing_skills:
            db.add(
                StudentSkill(
                    user_id=user.id,
                    skill_name=skill_name,
                    level="Verified Proficient",
                    source="Course Completion",
                    evidence_ref=f"Course #{course.id}: {course.title}",
                    verified=True,
                    verified_by="LMS Completion Engine",
                )
            )
            existing_skills.add(skill_name.lower())
            awarded.append(skill_name)
        if skill_name.lower() not in current_lower:
            current_tokens.append(skill_name)
            current_lower.add(skill_name.lower())

    user.skills = ", ".join(current_tokens)
    return awarded


@router.get("/api/courses")
def get_courses(
    skip: int = 0,
    limit: int = 100,
    current_user: User = Depends(auth_get_current_user),
    db: Session = Depends(get_db),
):
    courses = (
        db.query(Course)
        .order_by(Course.id.asc())
        .offset(max(0, skip))
        .limit(max(1, min(500, limit)))
        .all()
    )


    progress = dict(db.query(CourseEnrollment.course_id, CourseEnrollment.progress_percentage)
                    .filter_by(student_id=current_user.id).all())
    return [{**{col.name: getattr(course, col.name) for col in Course.__table__.columns},
             "progress_percentage": progress.get(course.id, 0)} for course in courses]


@router.get("/api/courses/{course_id}/syllabus")
def get_syllabus(course_id: int, current_user: User = Depends(auth_get_current_user),
                 db: Session = Depends(get_db)):
    course = db.get(Course, course_id)
    if not course:
        raise HTTPException(404, "Course not found")
    modules = syllabus(db, course)
    enrollment = db.query(CourseEnrollment).filter_by(student_id=current_user.id, course_id=course_id).first()
    done = set()
    if enrollment:
        done = {row.module_id for row in db.query(CourseModuleProgress).filter_by(
            enrollment_id=enrollment.id, is_completed=True)}
    db.commit()
    return [{"is_completed": item["module_id"] in done, **item} for item in modules]


@router.post("/api/courses")
def create_course(
    req: CreateCourseRequest,
    current_user: User = Depends(require_role("admin", "ncct_admin", "trainer")),
    db: Session = Depends(get_db),
):
    yt_link = (req.youtube_url or "").strip()
    if yt_link and not re.match(r"^https?://", yt_link, re.I):
        raise HTTPException(422, "Enter an HTTP or HTTPS link.")
    key = playlist_id(yt_link)
    if key:
        yt_link = f"https://www.youtube.com/playlist?list={key}"

    thumb = (req.thumbnail or "").strip()
    if not thumb:
        yt_match = re.search(r"(?:v=|\/|embed\/|youtu\.be\/)([0-9A-Za-z_-]{11})", yt_link)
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
        modules_count=1 if yt_link else 0,
        enrolled_count=0,
    )
    db.add(new_course)
    db.flush()
    if key:
        videos = syllabus(db, new_course)
        if not req.thumbnail:
            new_course.thumbnail = videos[0]["thumbnail"]
    db.commit()
    db.refresh(new_course)
    return new_course


@router.post("/api/courses/{course_id}/enroll")
def enroll_course(
    course_id: int,
    current_user: User = Depends(auth_get_current_user),
    db: Session = Depends(get_db),
):
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")

    existing = db.query(CourseEnrollment).filter(
        CourseEnrollment.student_id == current_user.id,
        CourseEnrollment.course_id == course_id,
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
                "total_modules": existing.total_modules,
            },
        }

    modules = syllabus(db, course)
    enrollment = CourseEnrollment(
        student_id=current_user.id,
        course_id=course.id,
        enrollment_date=datetime.utcnow(),
        enrollment_status="Enrolled",
        progress_percentage=0.0,
        completed_modules=0,
        total_modules=len(modules),
        started_at=datetime.utcnow(),
        last_accessed_at=datetime.utcnow(),
    )
    db.add(enrollment)
    db.flush()

    for item in modules:
        db.add(
            CourseModuleProgress(
                enrollment_id=enrollment.id,
                module_id=item["module_id"],
                module_title=item["title"],
                is_completed=False,
                time_spent_minutes=0,
            )
        )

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
            "total_modules": enrollment.total_modules,
        },
    }


@router.get("/api/students/me/enrollments")
def get_my_enrollments(
    current_user: User = Depends(auth_get_current_user),
    db: Session = Depends(get_db),
):
    enrollments = (
        db.query(CourseEnrollment)
        .options(joinedload(CourseEnrollment.course))
        .filter(CourseEnrollment.student_id == current_user.id)
        .order_by(CourseEnrollment.last_accessed_at.desc())
        .all()
    )

    result = []
    for enr in enrollments:
        c = enr.course
        result.append(
            {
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
                "last_accessed_at": enr.last_accessed_at.isoformat() if enr.last_accessed_at else None,
            }
        )
    return result


@router.get("/api/courses/{course_id}/progress")
def get_course_progress(
    course_id: int,
    current_user: User = Depends(auth_get_current_user),
    db: Session = Depends(get_db),
):
    enrollment = (
        db.query(CourseEnrollment)
        .options(joinedload(CourseEnrollment.course))
        .filter(
            CourseEnrollment.student_id == current_user.id,
            CourseEnrollment.course_id == course_id,
        )
        .first()
    )

    if not enrollment:
        raise HTTPException(status_code=404, detail="Student is not enrolled in this course")

    modules = (
        db.query(CourseModuleProgress)
        .filter(CourseModuleProgress.enrollment_id == enrollment.id)
        .order_by(CourseModuleProgress.module_id.asc())
        .all()
    )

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
                "time_spent_minutes": m.time_spent_minutes,
            }
            for m in modules
        ],
    }


@router.put("/api/courses/{course_id}/modules/{module_id}/progress")
def update_module_progress(
    course_id: int,
    module_id: int,
    req: ModuleProgressUpdateRequest,
    current_user: User = Depends(auth_get_current_user),
    db: Session = Depends(get_db),
):
    enrollment = db.query(CourseEnrollment).filter(
        CourseEnrollment.student_id == current_user.id,
        CourseEnrollment.course_id == course_id,
    ).first()

    if not enrollment:
        raise HTTPException(status_code=404, detail="Student is not enrolled in this course")

    mod = db.query(CourseModuleProgress).filter(
        CourseModuleProgress.enrollment_id == enrollment.id,
        CourseModuleProgress.module_id == module_id,
    ).first()

    if not mod:
        raise HTTPException(404, "Module not found in this enrollment")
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
    total_count = len(all_mods)

    enrollment.completed_modules = completed_count
    enrollment.total_modules = total_count
    enrollment.progress_percentage = round((completed_count / total_count) * 100.0, 1)
    enrollment.last_accessed_at = datetime.utcnow()

    awarded_skills = []
    enrollment.completed_at = None
    if completed_count == total_count:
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
            "completed_at": mod.completed_at.isoformat() if mod.completed_at else None,
        },
    }


@router.get("/api/students/me/learning-progress")
def get_my_learning_progress(
    current_user: User = Depends(auth_get_current_user),
    db: Session = Depends(get_db),
):
    enrollments = db.query(CourseEnrollment).filter(
        CourseEnrollment.student_id == current_user.id
    ).all()

    total_enrolled = len(enrollments)
    completed_count = sum(1 for e in enrollments if e.enrollment_status == "Completed")
    in_progress_count = sum(1 for e in enrollments if e.enrollment_status == "In Progress")
    avg_progress = (
        round(sum(e.progress_percentage for e in enrollments) / total_enrolled, 1)
        if total_enrolled > 0
        else 0.0
    )

    certs_count = db.query(Certificate).filter(
        Certificate.user_id == current_user.id,
        Certificate.status.in_(["Valid", "Verified"]),
    ).count()

    return {
        "student_id": current_user.student_id or str(current_user.id),
        "student_name": current_user.name,
        "total_courses_enrolled": total_enrolled,
        "completed_courses": completed_count,
        "in_progress_courses": in_progress_count,
        "average_progress_percentage": avg_progress,
        "certificates_earned": certs_count,
    }


@router.post("/api/courses/{course_id}/complete")
def complete_course(
    course_id: int,
    current_user: User = Depends(auth_get_current_user),
    db: Session = Depends(get_db),
):
    enrollment = db.query(CourseEnrollment).filter(
        CourseEnrollment.student_id == current_user.id,
        CourseEnrollment.course_id == course_id,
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
            detail=f"Cannot complete course: {len(incomplete)} of {len(modules)} modules remain incomplete",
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
        "completed_at": enrollment.completed_at.isoformat(),
    }
