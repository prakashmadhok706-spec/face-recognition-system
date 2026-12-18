"""
Phase 4: Business Logic, Data Correctness & End-to-End Functional Test Suite
CoopSync AI - Smart India Hackathon 2026 (Problem Statement SIH26087)

Runs against an isolated temporary SQLite database so real user data in
coopsync.db is never modified.
"""

import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta

# Isolate database BEFORE importing database/main
_temp_db_fd, _temp_db_path = tempfile.mkstemp(prefix="coopsync_phase4_test_", suffix=".db")
os.close(_temp_db_fd)
os.environ["DATABASE_URL"] = f"sqlite:///{_temp_db_path}"
os.environ["APP_ENV"] = "testing"
os.environ.setdefault("JWT_SECRET_KEY", "phase4-isolated-test-secret-key-min-32-chars")

backend_dir = os.path.dirname(os.path.abspath(__file__))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from fastapi.testclient import TestClient  # noqa: E402
from auth.jwt_handler import create_access_token  # noqa: E402
from auth.security import hash_password  # noqa: E402
from database import (  # noqa: E402
    Attendance,
    Certificate,
    Course,
    CourseEnrollment,
    Job,
    JobApplication,
    SessionLocal,
    StudentSkill,
    User,
    init_db,
)
from main import app  # noqa: E402
import qr_engine  # noqa: E402
from risk_engine import StudentRiskEngine  # noqa: E402


class TestPhase4BusinessLogic(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_db()
        cls.client = TestClient(app)

        db = SessionLocal()
        try:
            # 1. Admin
            cls.admin = User(
                student_id="P4_ADMIN_01",
                name="Phase4 Admin",
                email="p4_admin@coopsync.edu",
                password_hash=hash_password("AdminPass123!"),
                role="admin",
                department="Administration",
            )
            # 2. Trainer
            cls.trainer = User(
                student_id="P4_TRN_01",
                name="Phase4 Trainer",
                email="p4_trainer@coopsync.edu",
                password_hash=hash_password("TrainerPass123!"),
                role="trainer",
                department="Cooperative Banking",
            )
            # 3. Student A
            cls.student_a = User(
                student_id="P4_STU_01",
                name="Ananya Verma",
                email="p4_student_a@coopsync.edu",
                password_hash=hash_password("StudentPass123!"),
                role="student",
                department="Cooperative Banking",
            )
            # 4. Student B
            cls.student_b = User(
                student_id="P4_STU_02",
                name="Rohan Mehta",
                email="p4_student_b@coopsync.edu",
                password_hash=hash_password("StudentPass123!"),
                role="student",
                department="Agri-Business",
            )
            # 5. Employer A
            cls.employer_a = User(
                student_id="P4_EMP_01",
                name="Cooperative Bank HR",
                email="p4_emp_a@coopsync.edu",
                password_hash=hash_password("EmpPass123!"),
                role="employer",
                department="Placement",
            )
            # 6. Employer B
            cls.employer_b = User(
                student_id="P4_EMP_02",
                name="Dairy Union HR",
                email="p4_emp_b@coopsync.edu",
                password_hash=hash_password("EmpPass123!"),
                role="employer",
                department="Placement",
            )
            db.add_all([cls.admin, cls.trainer, cls.student_a, cls.student_b, cls.employer_a, cls.employer_b])
            db.commit()
            for u in [cls.admin, cls.trainer, cls.student_a, cls.student_b, cls.employer_a, cls.employer_b]:
                db.refresh(u)

            cls.admin_headers = {"Authorization": f"Bearer {create_access_token(cls.admin.id, 'admin', cls.admin.email)}"}
            cls.trainer_headers = {"Authorization": f"Bearer {create_access_token(cls.trainer.id, 'trainer', cls.trainer.email)}"}
            cls.student_a_headers = {"Authorization": f"Bearer {create_access_token(cls.student_a.id, 'student', cls.student_a.email)}"}
            cls.student_b_headers = {"Authorization": f"Bearer {create_access_token(cls.student_b.id, 'student', cls.student_b.email)}"}
            cls.employer_a_headers = {"Authorization": f"Bearer {create_access_token(cls.employer_a.id, 'employer', cls.employer_a.email)}"}
            cls.employer_b_headers = {"Authorization": f"Bearer {create_access_token(cls.employer_b.id, 'employer', cls.employer_b.email)}"}

            # Create a course with 2 modules
            cls.course = Course(
                title="Cooperative Financial Accounting",
                category="Finance",
                duration="4 Weeks",
                trainer_name="Dr. Sen",
                description="Accounting and audit principles for cooperatives.",
                modules_count=2,
            )
            db.add(cls.course)
            db.commit()
            db.refresh(cls.course)
            cls.course_id = cls.course.id
            cls.student_a_pk = cls.student_a.id
            cls.student_a_sid = cls.student_a.student_id
            cls.student_b_pk = cls.student_b.id
            cls.student_b_sid = cls.student_b.student_id
        finally:
            db.close()

    @classmethod
    def tearDownClass(cls):
        try:
            from database import engine
            engine.dispose()
        except Exception:
            pass
        if os.path.exists(_temp_db_path):
            try:
                os.remove(_temp_db_path)
            except OSError:
                pass

    # ------------------------------------------------------------------
    # 1. ANALYTICS & EMPTY / REAL SQL AGGREGATIONS
    # ------------------------------------------------------------------
    def test_01_analytics_real_sql_and_rbac(self):
        # Student cannot access global analytics
        r_forbid = self.client.get("/api/analytics", headers=self.student_a_headers)
        self.assertEqual(r_forbid.status_code, 403)

        # Admin gets real SQL analytics (zero division-by-zero on empty attendance/certs)
        r_admin = self.client.get("/api/analytics", headers=self.admin_headers)
        self.assertEqual(r_admin.status_code, 200)
        data = r_admin.json()
        metrics = data["metrics"]
        self.assertEqual(metrics["total_students"], 2)
        self.assertEqual(metrics["total_faculty"], 1)
        self.assertGreaterEqual(metrics["total_courses"], 1)
        self.assertIsInstance(metrics["attendance_rate"], (int, float))
        self.assertNotIn("78.5", str(metrics.get("course_completion_rate")))

        # Student A gets personal analytics
        r_me = self.client.get("/api/analytics/me", headers=self.student_a_headers)
        self.assertEqual(r_me.status_code, 200)
        me_data = r_me.json()
        self.assertEqual(me_data["student_id"], self.student_a_sid)
        self.assertIn("weekly_attendance", me_data)
        self.assertEqual(len(me_data["certificates"]), 0)

    # ------------------------------------------------------------------
    # 2. LMS PROGRESS, VERIFIED SKILLS & CERTIFICATE LIFECYCLE
    # ------------------------------------------------------------------
    def test_02_lms_skills_and_certificate_lifecycle(self):
        # Enroll Student A -> must NOT grant verified skills yet
        r_enroll = self.client.post(f"/api/courses/{self.course_id}/enroll", headers=self.student_a_headers)
        self.assertEqual(r_enroll.status_code, 200)

        r_skills_before = self.client.get(
            f"/api/students/{self.student_a_sid}/skills",
            headers=self.student_a_headers,
        )
        self.assertEqual(r_skills_before.status_code, 200)
        self.assertEqual(len(r_skills_before.json()["verified_skills"]), 0)

        # Student cannot self-modify skills via PUT /api/students/{id}
        r_tamper = self.client.put(
            f"/api/students/{self.student_a_sid}",
            headers=self.student_a_headers,
            json={"skills": "Hacked Skill"},
        )
        self.assertEqual(r_tamper.status_code, 403)

        # Complete module 1 only (1/5 = 20%) -> certificate generation must fail
        r_m1 = self.client.put(
            f"/api/courses/{self.course_id}/modules/1/progress",
            headers=self.student_a_headers,
            json={"is_completed": True},
        )
        self.assertEqual(r_m1.status_code, 200)
        self.assertEqual(r_m1.json()["progress_percentage"], 20.0)

        r_cert_early = self.client.post(
            "/api/certificates/generate",
            headers=self.student_a_headers,
            json={"student_name": "Ananya Verma", "course_title": "Cooperative Financial Accounting", "course_id": self.course_id},
        )
        self.assertEqual(r_cert_early.status_code, 400)

        # Complete modules 2..5 (100%) -> awards verified skills automatically
        for mod_num in range(2, 6):
            r_mod = self.client.put(
                f"/api/courses/{self.course_id}/modules/{mod_num}/progress",
                headers=self.student_a_headers,
                json={"is_completed": True},
            )
            self.assertEqual(r_mod.status_code, 200)
        self.assertEqual(r_mod.json()["progress_percentage"], 100.0)

        r_skills_after = self.client.get(
            f"/api/students/{self.student_a_sid}/skills",
            headers=self.student_a_headers,
        )
        self.assertEqual(r_skills_after.status_code, 200)
        self.assertGreaterEqual(len(r_skills_after.json()["verified_skills"]), 1)

        # Trainer can verify an additional skill; student cannot
        r_stu_verify = self.client.post(
            f"/api/students/{self.student_a_sid}/skills/verify",
            headers=self.student_a_headers,
            json={"skill_name": "Tally ERP", "proficiency_level": "Advanced"},
        )
        self.assertEqual(r_stu_verify.status_code, 403)

        r_trn_verify = self.client.post(
            f"/api/students/{self.student_a_sid}/skills/verify",
            headers=self.trainer_headers,
            json={"skill_name": "Tally ERP", "proficiency_level": "Advanced"},
        )
        self.assertEqual(r_trn_verify.status_code, 200)

        # Generate eligible certificate
        r_cert = self.client.post(
            "/api/certificates/generate",
            headers=self.student_a_headers,
            json={"student_name": "Ananya Verma", "course_title": "Cooperative Financial Accounting", "course_id": self.course_id},
        )
        self.assertEqual(r_cert.status_code, 200)
        cert_id = r_cert.json()["certificate_id"]
        from certificate_engine import CERTIFICATES_DIR
        pdf_path = os.path.join(CERTIFICATES_DIR, f"certificate_{cert_id}.pdf")
        self.assertTrue(os.path.exists(pdf_path))

        # Duplicate generation returns same cert_id without creating a second record
        r_cert_dup = self.client.post(
            "/api/certificates/generate",
            headers=self.student_a_headers,
            json={"student_name": "Ananya Verma", "course_title": "Cooperative Financial Accounting", "course_id": self.course_id},
        )
        self.assertEqual(r_cert_dup.status_code, 200)
        self.assertEqual(r_cert_dup.json()["certificate_id"], cert_id)

        # Missing PDF regeneration from DB metadata
        os.remove(pdf_path)
        self.assertFalse(os.path.exists(pdf_path))
        r_dl = self.client.get(f"/api/certificates/download/{cert_id}", headers=self.student_a_headers)
        self.assertEqual(r_dl.status_code, 200)
        self.assertEqual(r_dl.headers.get("content-type"), "application/pdf")
        self.assertTrue(os.path.exists(pdf_path))

        # Unauthorized download checks
        self.assertEqual(self.client.get(f"/api/certificates/download/{cert_id}").status_code, 401)
        self.assertEqual(
            self.client.get(f"/api/certificates/download/{cert_id}", headers=self.student_b_headers).status_code,
            403,
        )

        # Public verification works for valid cert and rejects fake cert
        r_ver = self.client.get(f"/api/certificates/verify/{cert_id}")
        self.assertEqual(r_ver.status_code, 200)
        self.assertTrue(r_ver.json()["valid"])
        self.assertEqual(r_ver.json()["student_name"], "Ananya Verma")

        r_fake = self.client.get("/api/certificates/verify/CS-NONEXISTENT-9999")
        self.assertFalse(r_fake.json()["valid"])

        # Revoked certificate rejects download and fails public verification
        db = SessionLocal()
        try:
            cert_row = db.query(Certificate).filter(Certificate.certificate_no == cert_id).first()
            cert_row.status = "Revoked"
            db.commit()
        finally:
            db.close()

        self.assertEqual(
            self.client.get(f"/api/certificates/download/{cert_id}", headers=self.student_a_headers).status_code,
            400,
        )
        r_ver_rev = self.client.get(f"/api/certificates/verify/{cert_id}")
        self.assertFalse(r_ver_rev.json()["valid"])

        if os.path.exists(pdf_path):
            os.remove(pdf_path)

    # ------------------------------------------------------------------
    # 3. EMPLOYMENT & PLACEMENT PORTAL
    # ------------------------------------------------------------------
    def test_03_employment_portal_lifecycle(self):
        # Student cannot create a job
        r_stu_job = self.client.post(
            "/api/jobs",
            headers=self.student_a_headers,
            json={"title": "Unauthorized Job", "company": "Fake", "location": "Delhi"},
        )
        self.assertEqual(r_stu_job.status_code, 403)

        # Employer A creates a job requiring 50% attendance
        future_deadline = (datetime.utcnow() + timedelta(days=14)).strftime("%Y-%m-%d")
        r_job = self.client.post(
            "/api/jobs",
            headers=self.employer_a_headers,
            json={
                "title": "Junior Cooperative Auditor",
                "company": "Cooperative Bank Ltd",
                "location": "Pune",
                "required_skills": "Cooperative Financial Accounting, Tally ERP",
                "salary_range": "4.5 - 6.0 LPA",
                "min_attendance_pct": 50.0,
                "deadline": future_deadline,
            },
        )
        self.assertEqual(r_job.status_code, 200)
        job_id = r_job.json()["job"]["id"]
        self.assertFalse(r_job.json()["job"]["is_demo"])

        # Student A currently has 0% attendance -> rejected by eligibility rule
        r_inelig = self.client.post(
            "/api/jobs/apply",
            headers=self.student_a_headers,
            json={"job_id": job_id, "user_id": self.student_a_pk},
        )
        self.assertEqual(r_inelig.status_code, 400)

        # Record 1 attendance session for Student A (100% attendance)
        db = SessionLocal()
        try:
            db.add(
                Attendance(
                    user_id=self.student_a_pk,
                    date=datetime.utcnow().strftime("%Y-%m-%d"),
                    time="09:30:00",
                    status="Present",
                    method="QR Verification",
                )
            )
            db.commit()
        finally:
            db.close()

        # Student A applies successfully
        r_apply = self.client.post(
            "/api/jobs/apply",
            headers=self.student_a_headers,
            json={"job_id": job_id, "user_id": self.student_a_pk},
        )
        self.assertEqual(r_apply.status_code, 200)
        app_id = r_apply.json()["application_id"]
        self.assertEqual(r_apply.json()["status"], "Applied")

        # Duplicate application blocked (409)
        r_dup = self.client.post(
            "/api/jobs/apply",
            headers=self.student_a_headers,
            json={"job_id": job_id, "user_id": self.student_a_pk},
        )
        self.assertEqual(r_dup.status_code, 409)

        # Employer B cannot modify Employer A's job or application
        self.assertEqual(
            self.client.put(
                f"/api/jobs/applications/{app_id}/status",
                headers=self.employer_b_headers,
                json={"status": "Shortlisted"},
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.delete(f"/api/jobs/{job_id}", headers=self.employer_b_headers).status_code,
            403,
        )

        # Employer A transitions Applied -> Shortlisted -> Interviewed -> Hired
        for next_status in ["Shortlisted", "Interviewed", "Hired"]:
            r_st = self.client.put(
                f"/api/jobs/applications/{app_id}/status",
                headers=self.employer_a_headers,
                json={"status": next_status, "note": f"Moved to {next_status}"},
            )
            self.assertEqual(r_st.status_code, 200)
            self.assertEqual(r_st.json()["status"], next_status)

        # Student A views updated status & history
        r_apps = self.client.get("/api/jobs/applications", headers=self.student_a_headers)
        self.assertEqual(r_apps.status_code, 200)
        my_app = next(a for a in r_apps.json() if a["id"] == app_id)
        self.assertEqual(my_app["status"], "Hired")
        self.assertGreaterEqual(len(my_app["status_history"]), 4)

        # Student B cannot withdraw Student A's application
        self.assertEqual(
            self.client.put(
                f"/api/jobs/applications/{app_id}/status",
                headers=self.student_b_headers,
                json={"status": "Withdrawn"},
            ).status_code,
            403,
        )

        # Student A withdraws own application
        r_withdraw = self.client.put(
            f"/api/jobs/applications/{app_id}/status",
            headers=self.student_a_headers,
            json={"status": "Withdrawn"},
        )
        self.assertEqual(r_withdraw.status_code, 200)
        self.assertEqual(r_withdraw.json()["status"], "Withdrawn")

    # ------------------------------------------------------------------
    # 4. CHATBOT RBAC & REAL DB CONTEXT
    # ------------------------------------------------------------------
    def test_04_chatbot_rbac_and_accuracy(self):
        # Unauthenticated blocked
        self.assertEqual(
            self.client.post("/api/ai/chat", json={"query": "Show my attendance"}).status_code,
            401,
        )

        # Student A cannot query Student B's user_id
        self.assertEqual(
            self.client.post(
                "/api/ai/chat",
                headers=self.student_a_headers,
                json={"query": "attendance", "user_id": self.student_b_pk},
            ).status_code,
            403,
        )

        # Student A gets real DB attendance (no hardcoded "/ 26")
        r_chat = self.client.post(
            "/api/ai/chat",
            headers=self.student_a_headers,
            json={"query": "What is my attendance rate?"},
        )
        self.assertEqual(r_chat.status_code, 200)
        reply = r_chat.json()["reply"]
        self.assertNotIn("/ 26", reply)
        self.assertIn("Ananya Verma", reply)

        # Student cannot modify AI config; Admin can
        self.assertEqual(
            self.client.post(
                "/api/ai/config",
                headers=self.student_a_headers,
                json={"provider": "local"},
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                "/api/ai/config",
                headers=self.admin_headers,
                json={"provider": "local"},
            ).status_code,
            200,
        )

    # ------------------------------------------------------------------
    # 5. QR & ATTENDANCE SECURITY
    # ------------------------------------------------------------------
    def test_05_qr_and_attendance_security(self):
        # Mock bypass removed in qr_engine
        self.assertFalse(qr_engine.verify_attendance_qr("FAKE-QR-BYPASS-TEXT", self.student_a_sid)["valid"])

        # Student cannot generate QR
        self.assertEqual(
            self.client.post("/api/attendance/qr/generate", headers=self.student_a_headers).status_code,
            403,
        )

        # Student cannot manual mark, delete, or clear attendance
        self.assertEqual(
            self.client.post(
                "/api/attendance/manual",
                headers=self.student_a_headers,
                json={"student_id": self.student_a_sid, "status": "Present"},
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post("/api/attendance/clear", headers=self.student_a_headers).status_code,
            403,
        )

        # Student attendance logs are strictly self-scoped
        r_logs_b = self.client.get("/api/attendance/logs", headers=self.student_b_headers)
        self.assertEqual(r_logs_b.status_code, 200)
        self.assertEqual(len(r_logs_b.json()), 0)

    # ------------------------------------------------------------------
    # 6. RISK ENGINE REAL ENROLLMENT & MISSING DATA HANDLING
    # ------------------------------------------------------------------
    def test_06_risk_engine_real_enrollment_and_overview(self):
        engine = StudentRiskEngine()
        db = SessionLocal()
        try:
            stu_b = db.query(User).filter(User.id == self.student_b_pk).first()
            feats_b = engine.extract_student_features(stu_b, db)
            self.assertEqual(feats_b["course_completion_pct"], 0.0)
            self.assertTrue(feats_b["has_missing_data"])

            pred_b = engine.compute_student_risk(stu_b, db)
            self.assertTrue(pred_b["is_preliminary"])
            self.assertIn("disclaimer", pred_b)

            overview = engine.get_overview_analytics(db)
            periods = [pt["period"] for pt in overview.get("risk_trend", [])]
            self.assertNotIn("Week 1", periods)
        finally:
            db.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
