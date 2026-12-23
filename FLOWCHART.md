# CoopSync AI — Complete Project Workflow & Flowchart

**Smart India Hackathon 2026** | **Problem Statement:** `SIH26087`  
**Theme:** Smart Education / Cooperative Digital Transformation

This document maps the end-to-end **data flow, authentication/RBAC flow, biometric & QR attendance workflow, LMS-to-certificate pipeline, placement workflow, AI risk & chatbot workflow, and offline synchronization** across the current CoopSync AI platform (plus the legacy Tkinter desktop bridge).

---

## 1. End-to-End System Architecture & Workflow

```mermaid
flowchart TB
    subgraph Client ["Client Layer (React 19 + TypeScript + Vite)"]
        Landing["LandingPage.tsx\n(Admin & Student Portals)"]
        Shell["App.tsx\n(ErrorBoundary + React.lazy Views)"]
        API["api.ts\n(apiFetch + Bearer JWT + Refresh)"]
        Legacy["Legacy Desktop Tkinter Suite\n(main.py / facedetector.py / student.py)"]
    end

    subgraph Security ["Security & Middleware Layer (FastAPI)"]
        MW["logging_config.py\n(X-Request-ID + Sanitized Errors)"]
        CORS["CORSMiddleware\n(Explicit ALLOWED_ORIGINS)"]
        Auth["auth/\n(bcrypt + HS256 JWT + RBAC)"]
    end

    subgraph Routers ["Modular Backend Routers (CoopSyncAI/backend/app/routers/)"]
        RAuth["auth_router.py\n(/api/auth/*, /api/users/me)"]
        RInst["institution_router.py\n(/api/institution/config, /api/health)"]
        RStu["students_router.py\n(/api/students*, /api/admins, Skills)"]
        RAtt["attendance_router.py\n(/api/train*, /api/attendance/*)"]
        RLMS["lms_router.py\n(/api/courses*, Enrollments & Progress)"]
        RCert["certificates_router.py\n(/api/certificates*)"]
        RJob["placement_router.py\n(/api/jobs*, Applications & Status)"]
        RAna["analytics_router.py\n(/api/analytics*, /api/ai/chat, /config)"]
        RRisk["risk_router.py\n(/api/risk/*, Interventions, Metrics)"]
    end

    subgraph Engines ["Core AI & Utility Engines"]
        Face["face_engine.py\n(OpenCV LBPH + Laplacian Liveness)"]
        QR["qr_engine.py\n(HMAC-SHA256 30s QR + Replay Guard)"]
        Geo["app/services/geofence.py\n(Haversine Distance Validation)"]
        Cert["certificate_engine.py\n(ReportLab PDF + QR Code)"]
        AI["ai_engine.py\n(Skill Overlap + Gemini/Local RAG)"]
        Risk["risk_engine.py\n(Scikit-Learn RandomForest)"]
    end

    subgraph Storage ["Persistence Layer"]
        DB[("SQLite (WAL + FK ON) /\nPostgreSQL (Docker/Render)")]
        Models[("data/\nclassifier.xml, labels.csv")]
        Dataset[("dataset/<student_id>/*.jpg")]
        PDFs[("certificates/*.pdf")]
        CSV[("Legacy CSVs\nstudents.csv, attendance.csv")]
    end

    Landing --> API
    Shell --> API
    API -->|HTTPS + Bearer JWT| MW
    MW --> CORS --> Auth
    Auth --> RAuth & RInst & RStu & RAtt & RLMS & RCert & RJob & RAna & RRisk

    RAtt --> Face & QR & Geo
    RCert --> Cert
    RJob & RAna --> AI
    RRisk --> Risk

    Face --> Models
    RAtt --> Dataset
    RCert --> PDFs
    RAuth & RInst & RStu & RAtt & RLMS & RCert & RJob & RAna & RRisk --> DB

    Legacy -.->|Shared Model & CSV| Models & CSV
```

---

## 2. Authentication & Session Workflow

```mermaid
sequenceDiagram
    actor User
    participant UI as LandingPage / App.tsx
    participant API as auth_router.py
    participant Sec as auth/security.py & jwt_handler.py
    participant DB as SQLite / PostgreSQL

    User->>UI: Enter email/student_id + password
    UI->>API: POST /api/auth/login
    API->>DB: Lookup User by email / student_id / name
    API->>Sec: verify_and_migrate_password() (bcrypt)
    alt Invalid credentials
        API-->>UI: 401 Unauthorized
    else Valid credentials
        Sec-->>API: Issue HS256 access (60m) + refresh (7d) JWT
        API-->>UI: Tokens + User Profile
        UI->>UI: Store tokens in sessionStorage (coopsync_access_token)
        UI->>API: GET /api/users/me (on page refresh)
    end
    Note over UI,API: On 401, apiFetch() calls POST /api/auth/refresh and retries once
```

---

## 3. Attendance, Biometrics, QR & Offline Sync Workflow

```mermaid
flowchart LR
    Start([Start Attendance]) --> Method{Check-In Method}

    Method -->|Face AI| Cam[Webcam Frame Capture]
    Cam --> FaceAPI["POST /api/attendance/face-recognize"]
    FaceAPI --> Liveness["OpenCV LBPH + Laplacian\nLiveness Check"]
    Liveness --> IdentityCheck["Match DB User &\nStudent Self-Ownership"]

    Method -->|Dynamic QR| GenQR["Trainer/Admin:\nPOST /api/attendance/qr/generate"]
    GenQR --> ScanQR["Student Scans 30s\nHMAC-SHA256 Token"]
    ScanQR --> QRAPI["POST /api/attendance/qr/verify"]
    QRAPI --> Replay["Validate HMAC, Expiry &\nReplay Guard"]

    Method -->|Offline Queue| Queue["Buffer in localStorage\n(when offline)"]
    Queue -->|Reconnect| SyncAPI["POST /api/attendance/sync-offline"]

    IdentityCheck --> GPS["validate_student_gps()\n(Haversine <= allowed_radius_m\n& accuracy <= max_accuracy_m)"]
    Replay --> GPS
    SyncAPI --> GPS

    GPS -->|Valid & Not Duplicate Today| Save[("Insert into attendances\n(DB Transaction)")]
    GPS -->|Outside Radius / Poor GPS| Flag["Reject (QR/Face) or Flag\nPending Verification (Offline)"]
```

---

## 4. LMS, Verified Skills & Digital Certificate Workflow

```mermaid
flowchart LR
    Enroll["POST /api/courses/{id}/enroll"] --> EnrDB[("course_enrollments +\n5x course_module_progress")]
    EnrDB --> Mod["PUT /api/courses/{id}/modules/{m}/progress"]
    Mod --> Calc["Server Calculates\nprogress_percentage"]
    Calc -->|100% Complete| Skills["Award Verified Skills\n(student_skills table)"]
    Calc -->|100% Complete| CertGen["POST /api/certificates/generate"]
    Calc -->|< 100% Complete| Block["400 Bad Request\n(Cannot Issue Certificate)"]
    CertGen --> PDF["Generate ReportLab PDF +\nQR Code (CS-<ts>-<rand>)"]
    PDF --> CertDB[("certificates table\nstatus='Valid'")]
    CertDB --> Download["GET /api/certificates/download/{cert_id}\n(Auth + Ownership; Regenerates\nMissing PDF from DB)"]
    CertDB --> Verify["GET /api/certificates/verify/{cert_id}\n(Public Authenticity Check)"]
    CertDB --> Revoke["POST /api/certificates/{cert_id}/revoke\n(Admin Only -> status='Revoked')"]
```

---

## 5. Employment & Placement Workflow

```mermaid
flowchart LR
    Post["Employer / Admin:\nPOST /api/jobs (is_demo=False)"] --> Board["GET /api/jobs\n(AI Skill Overlap Match %)"]
    Board --> Apply["Student:\nPOST /api/jobs/apply\n(Open, Deadline & Min Attendance Checks)"]
    Apply -->|Duplicate Active| Dup["409 Conflict"]
    Apply -->|Eligible| AppDB[("job_applications\nstatus='Applied' + status_history_json")]
    AppDB --> Review["Employer (Own Jobs) / Admin:\nPUT /api/jobs/applications/{id}/status"]
    Review --> States["Applied -> Shortlisted ->\nInterviewed -> Hired / Rejected"]
    AppDB --> Withdraw["Student (Own App):\nPUT status='Withdrawn'"]
```

---

## 6. Analytics, Early Warning AI & Chatbot Workflow

- **Analytics (`GET /api/analytics`, `GET /api/analytics/me`)**: Computes live SQL aggregations (students, active students, attendance rate via batch `GROUP BY`, course completion rate, average assessment score, high-risk count, placement rate, issued certificates, department distribution, in-demand skills).
- **Early Warning Risk AI (`/api/risk/*`)**: `risk_engine.py` reads per-student attendance, assessments, and `CourseEnrollment` completion to produce 0–100 risk scores, explainable factors, `is_preliminary` flags when data is missing, and faculty intervention lifecycle tracking.
- **AI Advisor (`POST /api/ai/chat`)**: Authenticates caller, blocks cross-student `user_id` probing (`403`), injects real DB counts (attendance, enrollments, certificates, applications, and staff cohort summary), and calls Gemini/Groq/OpenRouter when configured or falls back to the local semantic responder.

---

## 7. Legacy Desktop Suite Workflow (Preserved for Backward Compatibility)

The original root-level Tkinter scripts remain available and share `data/classifier.xml`, `data/labels.csv`, `students.csv`, and `attendance.csv`:
- `main.py` → Desktop GUI Hub (`student.py`, `train.py`, `facedetector.py`, `attendence.py`).
- Can be launched from the web backend bridge via `POST /api/attendance/launch-opencv-camera` (Admin/Trainer only).

---

## 8. Known Workflow Gaps (from Phase 6 Final Audit)

- `ProgrammesView.tsx` currently manages programme cards in React state (`DEFAULT_PROGRAMMES`) without a backing DB table.
- `POST /api/attendance/sync-offline` currently uses `get_optional_current_user` (recommended hardening: require JWT).
- `POST /api/auth/logout` does not yet invoke `revoke_token()`, and `_REVOKED_TOKENS` is in-memory only.
- Alembic head is `62885d60ea90`; Phase 4 schema additions (`student_skills`, `jobs.*`, `job_applications.*`) are applied via `init_db()` auto-migrations.
- **Related Docs**: [ARCHITECTURE.md](CoopSyncAI/ARCHITECTURE.md) | [PROGRESS.md](CoopSyncAI/PROGRESS.md) | [README.md](README.md)
