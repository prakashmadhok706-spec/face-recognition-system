# CoopSync AI – AI-Enabled Cooperative ERP, Biometrics & Employment Ecosystem

[![Smart India Hackathon 2026](https://img.shields.io/badge/SIH-2026-blue.svg)](https://sih.gov.in)
[![Problem Statement ID](https://img.shields.io/badge/PS_ID-SIH26087-emerald.svg)](https://sih.gov.in)
[![FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688.svg)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/Frontend-React_19_+_Vite-61DAFB.svg)](https://react.dev)
[![OpenCV](https://img.shields.io/badge/Computer_Vision-OpenCV_+_LBPH-5C3EE8.svg)](https://opencv.org)
[![GPS Geofencing](https://img.shields.io/badge/Geofence-Real_Browser_GPS-brightgreen.svg)](https://developer.mozilla.org/en-US/docs/Web/API/Geolocation_API)

---

## 📌 Problem Statement Overview
- **Theme:** Smart Education / Cooperative Digital Transformation
- **Problem Statement ID:** `SIH26087`
- **Solution:** **CoopSync AI** transforms basic face recognition into an enterprise-grade Cooperative ERP and Employment Ecosystem featuring **Real Browser GPS Geofencing**, **Anti-Spoofing Biometrics**, **30-Second Dynamic QR Attendance**, **Interactive Student Performance Graphs**, and **AI Job Placement Matching**.

---

## 🚀 Key Modules
1. **Real Browser GPS Geofencing (Haversine Formula Verification):** Real device `navigator.geolocation` acquisition, zero-trust backend Haversine distance validation, configurable campus radius ($\le 50\text{m}$ default) via `/api/institution/config` with RBAC, and offline GPS revalidation.
2. **Student Portal Interactive Performance Graphs:** Personal weekly attendance trend, course-wise attendance breakdown doughnut, verified skill competency ratings, cooperative job match projections, and 75% statutory exam eligibility warning indicator.
3. **AI Face Recognition Biometric Attendance:** OpenCV LBPH model, anti-spoof texture frequency check, duplicate prevention, and desktop OpenCV launcher bridge (`facedetector.py`).
4. **Web Face Biometric Enrollment & Retraining:** 50-sample burst web enrollment with pose guidance, real-time quality metrics (sharpness $\ge 28$, brightness $38-230$), and automated asynchronous LBPH recognizer retraining with rollback backups.
5. **Dynamic 30-Second Expiring QR Attendance:** Rotating cryptographic SHA-256 HMAC salt, 30s auto-expiry, circular timer, and one-time scan validation.
6. **Student ERP & Capacity Building:** Unified student rosters with Roll Numbers, Attendance percentage rings, in-place tech stack editor, and card-level "📊 Graphs" modal.
7. **Cooperative Course & Trainer LMS:** Course creation, YouTube video lecture embeds, auto-thumbnail detection, one-click Study Mode, and automatic skill synchronization.
8. **Tamper-Proof Digital Certificates:** ReportLab PDF certificate generation with dynamic QR verification code embedded linking to `/api/certificates/verify/{cert_id}`.
9. **AI-Enabled Employment Portal:** AI Skill-to-Job matching engine with match score badges and 1-click apply.
10. **Interactive Analytics Dashboard:** Multi-metric cards, Chart.js trends, and department distribution for institution administrators.
11. **CoopSync AI Advisor & Cloud LLM Chatbot:** Dual-engine conversational AI assistant querying live ERP database records and powered by free Cloud Generative AI APIs (Groq / Gemini / Pollinations).
12. **Offline Attendance Sync:** Local storage queue that auto-syncs when reconnected and enforces backend GPS revalidation.
13. **Role-Based Access Control (RBAC):** 5 configured roles (Student, Trainer, Institution Admin, NCCT Admin, Employer).

---

## ⚡ Quick Start

### 1-Click Batch Launcher (Windows)
From the project root directory, run:
```powershell
start_coopsync.bat
```

### Manual Development Mode
```bash
# Terminal 1 - FastAPI Backend (modular app/routers/*)
cd CoopSyncAI/backend
python -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload

# Terminal 2 - React Vite Frontend
cd CoopSyncAI/frontend
npm run dev
```

- **Frontend App:** `http://localhost:5173`
- **Backend API Docs (Swagger):** `http://127.0.0.1:8000/docs`
- **Backend API Docs (ReDoc):** `http://127.0.0.1:8000/redoc`

### Automated Verification Test Suites
```bash
# Backend
cd CoopSyncAI/backend
python -m ruff check . --select E9,F63,F7,F82
python test_security_auth.py
python test_lms_database_integration.py
python test_student_risk_system.py
python test_gps_attendance.py
python test_face_enrollment_retrain.py
python test_phase4_business_logic.py
python tests/test_phase5_unit_and_coverage.py

# Frontend
cd CoopSyncAI/frontend
npm run lint
npx tsc --noEmit
npm test
npm run build
```

For full workflow diagrams, modular architecture, and progress status, see:
- [FLOWCHART.md](../FLOWCHART.md)
- [ARCHITECTURE.md](ARCHITECTURE.md)
- [PROGRESS.md](PROGRESS.md)
- [Root README.md](../README.md)

---

## 🐳 Docker & Docker Compose Setup

All three services (**PostgreSQL 15**, **FastAPI Backend**, and **Nginx-served React Frontend**) can be started together with a single command from `CoopSyncAI/`:

```bash
cd CoopSyncAI
docker compose up --build -d
```

- **Frontend (Nginx + SPA + `/api/` reverse proxy):** `http://localhost:5173`
- **Backend API & Docs:** `http://localhost:8000/docs`
- **Health Check:** `http://localhost:8000/api/health`

### Persistent Volumes
Private biometric datasets, trained models, and generated PDF certificates are **never** baked into container images (excluded via `.dockerignore`). Instead, `docker-compose.yml` mounts persistent named volumes:
- `postgres_data` → `/var/lib/postgresql/data`
- `backend_data` → `/app/data` (`classifier.xml`, `labels.csv`, `risk_classifier.joblib`)
- `backend_storage` → `/app/storage` (`dataset/`, `students.csv`)
- `backend_certs` → `/app/certificates` (generated PDF certificates)

---

## ⚙️ Environment Variables

Copy the example files before deploying:
- Backend: [`CoopSyncAI/backend/.env.example`](backend/.env.example) → `.env`
- Frontend: [`CoopSyncAI/frontend/.env.example`](frontend/.env.example) → `.env`

| Variable | Scope | Description |
| :--- | :--- | :--- |
| `APP_ENV` | Backend | `development`, `staging`, or `production` (enforces strong `JWT_SECRET_KEY` and strict CORS in `production`). |
| `LOG_LEVEL` | Backend | Logging level (`INFO`, `WARNING`, `DEBUG`). |
| `DATABASE_URL` | Backend | Defaults to local SQLite (`coopsync.db`). Set `postgresql://user:pass@host:5432/db` in PostgreSQL/Render. |
| `JWT_SECRET_KEY` | Backend | Cryptographic signing key (>= 32 chars required in production). |
| `ALLOWED_ORIGINS` | Backend | Comma-separated frontend URLs allowed by CORS (no `*` with credentials). |
| `DATA_DIR` / `STORAGE_ROOT` / `CERTIFICATES_DIR` | Backend | Runtime directories for ML models, biometric datasets, and PDFs (`/app/...` in Docker). |
| `VITE_API_URL` | Frontend | Build-time API base URL (`/api` for Docker Nginx proxy; `https://<backend>.onrender.com/api` for Vercel). |

---

## 🐘 PostgreSQL & Alembic Migrations

1. Set `DATABASE_URL=postgresql://postgres:postgrespassword@localhost:5432/coopsyncdb` in `CoopSyncAI/backend/.env`.
2. Run Alembic migrations:
   ```bash
   cd CoopSyncAI/backend
   alembic -c alembic.ini upgrade head
   ```
3. To roll back the latest migration:
   ```bash
   alembic -c alembic.ini downgrade -1
   ```

---

## ☁️ Production Build & Cloud Deployment (Render + Vercel)

### Backend on Render
- Blueprint provided at [`CoopSyncAI/render.yaml`](render.yaml).
- Uses Docker runtime (`CoopSyncAI/backend/Dockerfile`), managed PostgreSQL (`coopsync-db`), persistent disk mounted at `/app/storage`, and health check at `/api/health`.
- Set `ALLOWED_ORIGINS` to your Vercel production URL and `GEMINI_API_KEY` / `JWT_SECRET_KEY` in the Render dashboard.

### Frontend on Vercel
- SPA rewrite configuration provided at [`CoopSyncAI/frontend/vercel.json`](frontend/vercel.json).
- Set Root Directory to `CoopSyncAI/frontend`, Build Command to `npm run build`, Output Directory to `dist`.
- Set environment variable `VITE_API_URL=https://<your-render-service>.onrender.com/api`.

---

## 💾 Backup & Recovery

### PostgreSQL (Docker / Production)
```bash
# Backup
docker exec coopsync-postgres pg_dump -U postgres -Fc coopsyncdb > backup_$(date +%Y%m%d).dump

# Restore
docker exec -i coopsync-postgres pg_restore -U postgres -d coopsyncdb --clean --if-exists < backup_YYYYMMDD.dump
```

### SQLite (Local Development)
```powershell
# Safe online backup using SQLite backup API
py -3.11 -c "import sqlite3; src=sqlite3.connect('CoopSyncAI/backend/coopsync.db'); dst=sqlite3.connect('CoopSyncAI/backend/coopsync.db.bak'); src.backup(dst); dst.close(); src.close()"
```

### Persistent Files Volume Backup
```bash
docker run --rm -v coopsyncai_backend_data:/data -v $(pwd):/backup alpine tar czf /backup/backend_data.tar.gz -C /data .
```

---

## 🛠️ Troubleshooting

- **Production startup fails with `FATAL: JWT_SECRET_KEY must be set...`**: Set a strong random 32+ character `JWT_SECRET_KEY` in production (`APP_ENV=production`).
- **404 on nested React routes in Docker**: Ensure `CoopSyncAI/frontend/nginx.conf` is copied into `/etc/nginx/conf.d/default.conf` with `try_files $uri $uri/ /index.html;`.
- **OpenCV `cv2.face` missing in Linux container**: Ensure `opencv-contrib-python-headless` (not `opencv-python`) is installed from `CoopSyncAI/backend/requirements.txt`.
- **SQLite `database is locked`**: Verify WAL mode and `busy_timeout=5000` are active via `database.py` connection PRAGMA listeners.

