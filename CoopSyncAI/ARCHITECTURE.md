# CoopSync AI — Technical Architecture & Developer Guide

## 1. Backend Architecture (`CoopSyncAI/backend/`)

The FastAPI backend is organized into modular packages while preserving `main.py` as the ASGI entrypoint:

```text
CoopSyncAI/backend/
├── main.py                       # FastAPI app initialization, CORS, middleware, router registration
├── database.py                   # SQLAlchemy ORM models, SQLite/PostgreSQL engine, FK pragmas, migrations
├── auth/                         # Password hashing (bcrypt), JWT creation/revocation, RBAC dependencies
│   ├── security.py
│   ├── jwt_handler.py
│   ├── dependencies.py
│   └── permissions.py
├── app/
│   ├── core/
│   │   ├── config.py             # Environment config (APP_ENV, ALLOWED_ORIGINS, storage paths, validation)
│   │   └── logging_config.py     # Structured logging with X-Request-ID correlation & error handlers
│   ├── schemas/
│   │   └── all_schemas.py        # Centralized Pydantic request/response models
│   ├── services/
│   │   └── geofence.py           # Haversine distance & authoritative GPS geofence validation
│   └── routers/
│       ├── institution_router.py # /api/institution/config, /api/health
│       ├── auth_router.py        # /api/auth/*, /api/users/me
│       ├── students_router.py    # /api/students*, /api/admins, verified skills, biometric capture
│       ├── attendance_router.py  # /api/train*, /api/attendance/* (Face, QR, Offline Sync, Logs)
│       ├── lms_router.py         # /api/courses*, /api/students/me/enrollments & learning-progress
│       ├── certificates_router.py# /api/certificates* (Generate, Download, Public Verify, Revoke)
│       ├── placement_router.py   # /api/jobs* (CRUD, Apply, Applications, Status Lifecycle)
│       ├── analytics_router.py   # /api/analytics*, /api/ai/chat, /api/ai/config
│       └── risk_router.py        # /api/risk/* (Predictions, Interventions, Feedback, ML Metrics)
├── ai_engine.py                  # Skill overlap matching & Gemini/local semantic chatbot
├── certificate_engine.py         # ReportLab PDF + QR credential generator
├── face_engine.py                # OpenCV LBPH face recognizer & Laplacian liveness check
├── qr_engine.py                  # HMAC-SHA256 30s rotating QR generator & replay-guarded verifier
├── risk_engine.py                # Scikit-learn RandomForest early-warning prediction engine
├── alembic/                      # Alembic schema migration scripts
└── tests/                        # Unit & observability regression tests
```

## 2. Frontend Architecture (`CoopSyncAI/frontend/src/`)

- **Entry & Shell (`App.tsx`)**: Restores JWT sessions via `/api/users/me`, wraps feature views in `ErrorBoundary` (`components/ErrorBoundary.tsx`) and `React.lazy` + `Suspense` route-level code splitting.
- **API Client (`api.ts`)**: Centralized `apiFetch` helper with in-memory access token storage, automatic refresh-token retry, and typed request/response helpers.
- **Feature Views (`components/`)**: `AnalyticsView`, `AttendanceManagerView`, `FaceAttendanceView`, `QRAttendanceView`, `StudentERPView`, `CoursesView`, `CertificatesView`, `EmploymentView`, `EarlyWarningView`, `AIChatModal`, `ProgrammesView`, `LandingPage`, `Navbar`.

## 3. Database Relationships (`database.py`)

- `User` 1→N `Attendance` (`CASCADE`), `CourseEnrollment` (`CASCADE`), `Certificate` (`CASCADE`), `JobApplication` (`CASCADE`), `StudentSkill` (`CASCADE`, unique `(user_id, skill_name)`), `StudentAssessment`, `StudentRiskPrediction`, `StudentIntervention`.
- `Course` 1→N `CourseEnrollment` (`CASCADE`, unique `(student_id, course_id)`), `Certificate` (`SET NULL`).
- `CourseEnrollment` 1→N `CourseModuleProgress` (`CASCADE`, unique `(enrollment_id, module_id)`).
- `Job` 1→N `JobApplication` (`CASCADE`, unique `(job_id, user_id)`).
- SQLite connections enforce `PRAGMA foreign_keys = ON`, `PRAGMA journal_mode = WAL`, and `busy_timeout = 5000`.

## 4. Testing & Quality Gates

### Backend
```bash
cd CoopSyncAI/backend
python -m ruff check . --select E9,F63,F7,F82
python test_security_auth.py
python test_lms_database_integration.py
python test_student_risk_system.py
python test_gps_attendance.py
python test_face_enrollment_retrain.py
python test_phase4_business_logic.py
python tests/test_phase5_unit_and_coverage.py
```

### Frontend
```bash
cd CoopSyncAI/frontend
npm run lint
npx tsc --noEmit
npm test
npm run build
```

## 5. Known Limitations & Technical Debt

- `ProgrammesView.tsx` manages programme cards in client state (`DEFAULT_PROGRAMMES`) without a dedicated backend `Programmes` table.
- `FaceAttendanceView.tsx` retains a simulated camera fallback when no hardware webcam is available in headless/browser environments.
- `StudentRiskEngine` initializes its classifier with synthetic training samples when labeled historical outcomes are unavailable; predictions include `is_preliminary` and a `disclaimer`.
- Phase 4 schema additions (`student_skills`, `jobs.is_demo`, `jobs.status`, `jobs.min_attendance_pct`, `job_applications.status_history_json`) are applied via `init_db()` auto-migrations alongside Alembic head `62885d60ea90`.
- External Docker builds and Playwright interactive browser E2E tests require an environment with Docker Engine / Playwright browsers installed.
