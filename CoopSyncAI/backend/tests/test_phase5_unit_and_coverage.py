"""Phase 5 Backend Unit, Regression, Observability & Coverage Tests."""

import os
import sys
import unittest

backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from fastapi.testclient import TestClient  # noqa: E402
import ai_engine  # noqa: E402
from app.core.config import validate_runtime_config  # noqa: E402
from main import app  # noqa: E402
import qr_engine  # noqa: E402


class TestPhase5UnitAndObservability(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def test_01_request_id_correlation_and_sanitized_errors(self):
        r = self.client.get("/api/health")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.headers.get("X-Request-ID"))

        # Custom X-Request-ID is echoed back
        r2 = self.client.get("/api/health", headers={"X-Request-ID": "trace-p5-abc123"})
        self.assertEqual(r2.headers.get("X-Request-ID"), "trace-p5-abc123")

        # HTTPException returns request_id without leaking stack trace
        r_err = self.client.get("/api/users/me")
        self.assertEqual(r_err.status_code, 401)
        body = r_err.json()
        self.assertIn("detail", body)
        self.assertIn("request_id", body)

    def test_02_qr_engine_hmac_expiry_and_replay_protection(self):
        qr_payload = qr_engine.generate_dynamic_attendance_qr(valid_seconds=60)
        raw_token = qr_payload["raw_token"]
        session_id = qr_payload["session_id"]

        # Valid token succeeds
        res_ok = qr_engine.verify_attendance_qr(raw_token, "P5_STU_01")
        self.assertTrue(res_ok["valid"])
        self.assertEqual(res_ok["session_id"], session_id)

        # Replay after mark_qr_session_used is blocked
        qr_engine.mark_qr_session_used(session_id, "P5_STU_01")
        res_replay = qr_engine.verify_attendance_qr(raw_token, "P5_STU_01")
        self.assertFalse(res_replay["valid"])

        # Tampered HMAC signature is rejected
        parts = raw_token.split(":")
        parts[3] = "0" * len(parts[3])
        tampered = ":".join(parts)
        self.assertFalse(qr_engine.verify_attendance_qr(tampered, "P5_STU_02")["valid"])

        # Expired token is rejected
        expired_payload = qr_engine.generate_dynamic_attendance_qr(valid_seconds=-10)
        self.assertFalse(qr_engine.verify_attendance_qr(expired_payload["raw_token"], "P5_STU_03")["valid"])

        # Malformed tokens are rejected
        self.assertFalse(qr_engine.verify_attendance_qr("", "P5_STU_03")["valid"])
        self.assertFalse(qr_engine.verify_attendance_qr("COOPSYNC-ATTENDANCE:bad", "P5_STU_03")["valid"])
        self.assertFalse(qr_engine.verify_attendance_qr("COOPSYNC-ATTENDANCE:id:notint:sig", "P5_STU_03")["valid"])

    def test_03_ai_engine_skill_match_and_local_semantic_context(self):
        self.assertEqual(ai_engine.calculate_skill_match("", "Python, SQL"), 0)
        self.assertEqual(ai_engine.calculate_skill_match("Accounting", ""), 0)
        self.assertGreater(ai_engine.calculate_skill_match("Python, FastAPI, SQL", "Python, SQL"), 50)

        cfg = ai_engine.get_ai_config()
        self.assertIn("provider", cfg)
        self.assertNotIn("api_key", cfg)  # Never expose raw key

        # Local semantic responder respects student vs staff cohort summary
        stu_resp = ai_engine.get_local_semantic_response(
            query="What is my attendance and courses?",
            user_profile={"name": "Ananya", "role": "student", "department": "Finance", "skills": "Audit"},
            attendance_count=4,
            jobs=[{"title": "Auditor", "company": "CoopBank", "salary": "5 LPA", "required_skills": "Audit", "is_demo": True}],
            courses=[{"title": "Audit 101", "duration": "4 Weeks", "category": "Finance"}],
            total_sessions=5,
            enrollments=[{"course_title": "Audit 101", "progress_percentage": 80, "status": "In Progress"}],
            certificates_count=1,
            applications_count=1,
        )
        self.assertIn("80.0%", stu_resp["reply"])
        self.assertNotIn("/ 26", stu_resp["reply"])

        admin_resp = ai_engine.get_local_semantic_response(
            query="Show cohort attendance",
            user_profile={"name": "Admin", "role": "admin", "department": "Admin", "skills": ""},
            attendance_count=0,
            jobs=[],
            courses=[],
            total_sessions=5,
            cohort_summary={
                "total_students": 10,
                "present_today": 8,
                "attendance_rate": 80.0,
                "total_courses": 3,
                "at_risk_students": 2,
            },
        )
        self.assertIn("10", admin_resp["reply"])
        self.assertIn("80.0%", admin_resp["reply"])

    def test_04_production_config_validation_rejects_weak_secrets(self):
        import app.core.config as cfg_mod

        orig_env = cfg_mod.APP_ENV
        orig_secret = os.environ.get("JWT_SECRET_KEY")
        try:
            cfg_mod.APP_ENV = "production"
            os.environ["JWT_SECRET_KEY"] = "change_this_jwt_secret_in_production"
            with self.assertRaises(RuntimeError):
                validate_runtime_config()
        finally:
            cfg_mod.APP_ENV = orig_env
            if orig_secret is None:
                os.environ.pop("JWT_SECRET_KEY", None)
            else:
                os.environ["JWT_SECRET_KEY"] = orig_secret


if __name__ == "__main__":
    unittest.main(verbosity=2)
