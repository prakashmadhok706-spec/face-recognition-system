"""Analytics dashboard (SQL aggregations) and role-scoped AI chatbot routes."""

from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from ai_engine import calculate_skill_match, get_ai_chat_response, get_ai_config, update_ai_config
from app.schemas import AIConfigRequest, ChatRequest
from auth.dependencies import get_current_user as auth_get_current_user
from auth.permissions import require_role
from database import (
    Attendance,
    Certificate,
    Course,
    CourseEnrollment,
    Job,
    JobApplication,
    StudentAssessment,
    StudentRiskPrediction,
    StudentSkill,
    User,
    get_db,
)

router = APIRouter(tags=["Analytics & AI Assistant"])


@router.get("/api/analytics")
def get_analytics(
    days: int = 5,
    current_user: User = Depends(require_role("trainer", "admin", "ncct_admin")),
    db: Session = Depends(get_db),
):
    days = max(1, min(30, days))
    total_students = db.query(User).filter(User.role == "student").count()
    total_faculty = db.query(User).filter(User.role == "trainer").count()
    total_courses = db.query(Course).count()
    total_jobs = db.query(Job).count()

    att_student_ids = {r[0] for r in db.query(Attendance.user_id).distinct().all()}
    enr_student_ids = {r[0] for r in db.query(CourseEnrollment.student_id).distinct().all()}
    ass_student_ids = {r[0] for r in db.query(StudentAssessment.user_id).distinct().all()}
    student_id_set = {r[0] for r in db.query(User.id).filter(User.role == "student").all()}
    active_students = len(student_id_set & (att_student_ids | enr_student_ids | ass_student_ids))

    today = datetime.now().strftime("%Y-%m-%d")
    present_today = (
        db.query(Attendance.user_id)
        .filter(
            Attendance.date == today,
            Attendance.status == "Present",
            Attendance.user_id.in_(student_id_set) if student_id_set else False,
        )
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

    course_enrollments = db.query(CourseEnrollment).count()
    completed_enrollments = db.query(CourseEnrollment).filter(CourseEnrollment.enrollment_status == "Completed").count()
    course_completion_rate = round((completed_enrollments / course_enrollments) * 100.0, 1) if course_enrollments > 0 else 0.0

    avg_ass_raw = db.query(func.avg((StudentAssessment.score / func.nullif(StudentAssessment.max_score, 0)) * 100.0)).scalar()
    avg_assessment_score = round(float(avg_ass_raw), 1) if avg_ass_raw is not None else 0.0

    at_risk_students = db.query(StudentRiskPrediction).filter(StudentRiskPrediction.risk_level == "High Risk").count()

    placement_applications = db.query(JobApplication).filter(JobApplication.status != "Withdrawn").count()
    successful_placements = db.query(JobApplication).filter(JobApplication.status == "Hired").count()
    shortlisted_or_hired = db.query(JobApplication).filter(
        JobApplication.status.in_(["Shortlisted", "Interviewed", "Hired"])
    ).count()
    placement_rate = round((shortlisted_or_hired / placement_applications) * 100.0, 1) if placement_applications > 0 else 0.0

    certificates_issued = db.query(Certificate).filter(Certificate.status.in_(["Valid", "Verified"])).count()
    liveness_verified_count = db.query(Attendance).filter(Attendance.liveness_verified == True).count()  # noqa: E712

    perf_parts = [p for p in [attendance_percentage, avg_assessment_score, course_completion_rate] if p > 0]
    institutional_performance = round(sum(perf_parts) / len(perf_parts), 1) if perf_parts else 0.0

    # Batch daily attendance trend with a single GROUP BY query instead of `days` separate queries
    now = datetime.now()
    date_keys = [(now - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(days - 1, -1, -1)]
    day_counts = dict(
        db.query(Attendance.date, func.count(func.distinct(Attendance.user_id)))
        .filter(Attendance.date.in_(date_keys), Attendance.status == "Present")
        .group_by(Attendance.date)
        .all()
    )
    daily_trend = []
    for i in range(days - 1, -1, -1):
        day_date = now - timedelta(days=i)
        day_str = day_date.strftime("%Y-%m-%d")
        day_name = day_date.strftime("%a")
        day_present = int(day_counts.get(day_str, 0))
        daily_trend.append(
            {
                "day": f"{day_name} ({day_date.strftime('%d/%m')})",
                "date": day_str,
                "present": day_present,
                "absent": max(0, total_students - day_present),
            }
        )

    dept_rows = (
        db.query(User.department, func.count(User.id))
        .filter(User.role == "student")
        .group_by(User.department)
        .all()
    )
    palette = ["#6366f1", "#10b981", "#f59e0b", "#ec4899", "#06b6d4", "#8b5cf6"]
    department_distribution = [
        {
            "department": dept_name or "General",
            "students": cnt,
            "color": palette[idx % len(palette)],
        }
        for idx, (dept_name, cnt) in enumerate(dept_rows)
    ]

    skill_counts: dict[str, int] = {}
    for (req_skills,) in db.query(Job.required_skills).all():
        for sk in [s.strip() for s in (req_skills or "").split(",") if s.strip()]:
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


@router.get("/api/analytics/me")
def get_my_student_analytics(
    current_user: User = Depends(auth_get_current_user),
    db: Session = Depends(get_db),
):
    """Real database-driven personal analytics for the logged-in student."""
    total_sessions = db.query(Attendance.date).distinct().count()
    my_att_logs = db.query(Attendance).filter(Attendance.user_id == current_user.id).order_by(Attendance.date.asc()).all()
    present_sessions = sum(1 for a in my_att_logs if (a.status or "").lower() == "present")
    attendance_percentage = round(min(100.0, (present_sessions / total_sessions) * 100.0), 1) if total_sessions > 0 else 0.0

    recent_dates = [r[0] for r in db.query(Attendance.date).distinct().order_by(Attendance.date.desc()).limit(7).all()]
    recent_dates.reverse()
    my_present_dates = {a.date for a in my_att_logs if (a.status or "").lower() == "present"}
    weekly_attendance = [
        {"label": d, "present": 1 if d in my_present_dates else 0, "absent": 0 if d in my_present_dates else 1}
        for d in recent_dates
    ]

    enrollments = (
        db.query(CourseEnrollment)
        .options(joinedload(CourseEnrollment.course))
        .filter(CourseEnrollment.student_id == current_user.id)
        .all()
    )
    course_progress_list = [
        {
            "course_id": e.course_id,
            "course_title": e.course.title if e.course else f"Course #{e.course_id}",
            "progress_percentage": float(e.progress_percentage or 0.0),
            "completed_modules": int(e.completed_modules or 0),
            "total_modules": int(e.total_modules or 5),
            "status": e.enrollment_status,
        }
        for e in enrollments
    ]
    completed_courses = sum(1 for e in enrollments if e.enrollment_status == "Completed")
    avg_course_progress = (
        round(sum(c["progress_percentage"] for c in course_progress_list) / len(course_progress_list), 1)
        if course_progress_list
        else 0.0
    )

    avg_ass = db.query(func.avg((StudentAssessment.score / func.nullif(StudentAssessment.max_score, 0)) * 100.0)).filter(
        StudentAssessment.user_id == current_user.id
    ).scalar()
    avg_assessment_score = round(float(avg_ass), 1) if avg_ass is not None else 0.0

    my_certs = db.query(Certificate).filter(
        Certificate.user_id == current_user.id,
        Certificate.status.in_(["Valid", "Verified"]),
    ).all()

    verified_skill_rows = db.query(StudentSkill).filter(StudentSkill.user_id == current_user.id).all()
    verified_skills = [
        {
            "skill_name": s.skill_name,
            "level": s.level,
            "source": s.source,
            "verified": s.verified,
            "evidence_ref": s.evidence_ref,
        }
        for s in verified_skill_rows
    ]

    jobs = db.query(Job).filter(Job.status == "Open").all()
    job_matches = sorted(
        [
            {
                "job_id": j.id,
                "title": j.title,
                "company": j.company,
                "match_score": calculate_skill_match(current_user.skills or "", j.required_skills),
                "is_demo": bool(j.is_demo),
            }
            for j in jobs
        ],
        key=lambda x: x["match_score"],
        reverse=True,
    )

    my_apps_count = db.query(JobApplication).filter(
        JobApplication.user_id == current_user.id,
        JobApplication.status != "Withdrawn",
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
        "certificates": [
            {"certificate_no": c.certificate_no, "course_title": c.course_title, "grade": c.grade}
            for c in my_certs
        ],
        "verified_skills": verified_skills,
        "profile_skills": [s.strip() for s in (current_user.skills or "").split(",") if s.strip()],
        "job_matches": job_matches[:5],
        "applications_count": my_apps_count,
    }


@router.post("/api/ai/chat")
def ai_chat(
    req: ChatRequest,
    current_user: User = Depends(auth_get_current_user),
    db: Session = Depends(get_db),
):
    if req.user_id is not None and req.user_id != current_user.id:
        if current_user.role == "student":
            raise HTTPException(
                status_code=403,
                detail="Access denied: Students may not query another user's private chatbot context.",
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
        Attendance.status == "Present",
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
            "is_demo": bool(j.is_demo),
        }
        for j in jobs_query.all()
    ]
    courses_data = [
        {"title": c.title, "duration": c.duration, "category": getattr(c, "category", "General")}
        for c in db.query(Course).all()
    ]

    my_enrollments = (
        db.query(CourseEnrollment)
        .options(joinedload(CourseEnrollment.course))
        .filter(CourseEnrollment.student_id == target_user.id)
        .all()
    )
    enrollments_data = [
        {
            "course_title": e.course.title if e.course else f"Course #{e.course_id}",
            "progress_percentage": e.progress_percentage,
            "status": e.enrollment_status,
        }
        for e in my_enrollments
    ]
    certs_count = db.query(Certificate).filter(
        Certificate.user_id == target_user.id,
        Certificate.status.in_(["Valid", "Verified"]),
    ).count()
    apps_count = db.query(JobApplication).filter(
        JobApplication.user_id == target_user.id,
        JobApplication.status != "Withdrawn",
    ).count()

    cohort_summary = None
    if current_user.role in ("trainer", "admin", "ncct_admin"):
        total_stu = db.query(User).filter(User.role == "student").count()
        today_str = datetime.now().strftime("%Y-%m-%d")
        pres_today = db.query(Attendance.user_id).filter(
            Attendance.date == today_str, Attendance.status == "Present"
        ).distinct().count()
        cohort_summary = {
            "total_students": total_stu,
            "present_today": pres_today,
            "attendance_rate": round((pres_today / total_stu) * 100.0, 1) if total_stu > 0 else 0.0,
            "total_courses": len(courses_data),
            "at_risk_students": db.query(StudentRiskPrediction).filter(
                StudentRiskPrediction.risk_level == "High Risk"
            ).count(),
        }

    user_dict = {
        "name": target_user.name,
        "role": target_user.role,
        "department": target_user.department,
        "skills": target_user.skills,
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
        cohort_summary=cohort_summary,
    )


@router.get("/api/ai/config")
def get_ai_config_endpoint(current_user: User = Depends(auth_get_current_user)):
    """Return current AI provider configuration (never exposes the key itself)."""
    return get_ai_config()


@router.post("/api/ai/config")
def update_ai_config_endpoint(
    req: AIConfigRequest,
    current_user: User = Depends(require_role("admin", "ncct_admin")),
):
    """Persist provider, API key, and optional model to in-memory config and .env file (Admin only)."""
    return update_ai_config(
        provider=req.provider,
        api_key=req.api_key,
        model=req.model,
    )
