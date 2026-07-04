# AFRAS — Automated Facial Recognition Attendance System
### Version 1 · Local Machine · SQLite · No Docker

---

## What is AFRAS?

AFRAS automates student attendance tracking using real-time facial recognition from a standard webcam. It runs entirely on your local development machine — no cloud, no Docker, no external services required.

```
┌─────────────────────┐     WebSocket / REST      ┌────────────────────────┐
│   React SPA         │◄──────────────────────────►│   FastAPI Backend       │
│   (Vite, Tailwind)  │                            │   (Python 3.11)        │
│   :5173             │                            │   :8000                │
└─────────────────────┘                            └──────────┬─────────────┘
                                                              │
                        ┌─────────────────────────────────────┤
                        │              │              │        │
                  ┌─────▼───┐   ┌─────▼──┐   ┌──────▼─┐  ┌──▼───────┐
                  │ SQLite  │   │ FAISS  │   │ArcFace │  │APSched.  │
                  │ (WAL)   │   │ Index  │   │buffalo │  │(emails)  │
                  └─────────┘   └────────┘   └────────┘  └──────────┘
```

---

## Prerequisites

| Tool | Version | Notes |
|------|---------|-------|
| Python | 3.11+ | pyenv or system install |
| Node.js | 18+ | for the React frontend |
| npm | 9+ | bundled with Node |
| Webcam | any | built-in (index 0) or USB (index 1) |

> **macOS only**: `brew install cairo pango gdk-pixbuf` before installing WeasyPrint.  
> **Ubuntu/Debian**: `sudo apt-get install libcairo2 libpango-1.0-0 libgdk-pixbuf2.0-0`

---

## Quick Start (3 terminals)

### 1. Clone and configure

```bash
git clone <your-repo> afras
cd afras
cp .env.example .env
# Edit .env — set SECRET_KEY and EMBEDDING_KEY to random 64-char hex strings:
python -c "import secrets; print(secrets.token_hex(32))"  # run twice
```

### 2. Terminal 1 — Backend

```bash
cd afras
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt    # ~3–5 min first time (downloads ML models)
alembic upgrade head               # creates data/afras.db on first run
uvicorn backend.main:app --reload --port 8000
```

> On first launch, insightface downloads the `buffalo_l` model bundle (~340 MB) automatically.

### 3. Terminal 2 — Frontend

```bash
cd afras/frontend
npm install
npm run dev                         # http://localhost:5173
```

### 4. Terminal 3 — (Optional) Recognition log

```bash
tail -f afras/logs/recognition.log
```

### 5. Create the first admin account

With the backend running:

```bash
# Register admin (requires an existing admin token — bootstrap via script):
python -c "
from backend.database import SessionLocal
from backend.models.user import User
from backend.utils.auth import hash_password
from datetime import datetime, timezone
from uuid import uuid4

db = SessionLocal()
admin = User(
    id=str(uuid4()),
    username='admin',
    email='admin@afras.local',
    full_name='System Admin',
    hashed_password=hash_password('changeme123'),
    role='admin',
    is_active=True,
    created_at=datetime.now(timezone.utc).replace(tzinfo=None),
)
db.add(admin)
db.commit()
print('Admin created. Username: admin, Password: changeme123')
"
```

---

## Project Structure

```
afras/
├── backend/
│   ├── main.py                  # FastAPI app + lifespan (APScheduler, FAISS load)
│   ├── config.py                # Pydantic Settings from .env
│   ├── database.py              # SQLAlchemy + WAL mode
│   ├── models/                  # ORM models (Student, Session, Attendance, …)
│   ├── schemas/                 # Pydantic request/response schemas
│   ├── routers/                 # FastAPI route handlers
│   │   ├── auth.py              # Login / refresh / logout / register
│   │   ├── enrolment.py         # Profile → capture → finalise
│   │   ├── recognition.py       # Start/stop loop, WebSocket stream
│   │   ├── attendance.py        # Records, override, student summary
│   │   ├── dashboard.py         # Stats, sessions, courses, audit log, config
│   │   └── reports.py           # CSV + PDF exports
│   ├── services/
│   │   ├── face_service.py      # ArcFace embedding extraction
│   │   ├── detection_service.py # MTCNN / YOLOv8-face
│   │   ├── liveness_service.py  # Texture-based passive liveness
│   │   ├── faiss_service.py     # FAISS index singleton (thread-safe)
│   │   ├── attendance_service.py
│   │   └── notification_service.py
│   ├── camera/stream.py         # OpenCV webcam + RecognitionLoop thread
│   ├── scheduler/               # APScheduler + weekly digest job
│   └── utils/
│       ├── auth.py              # JWT, bcrypt, role dependencies
│       ├── encryption.py        # AES-256 CBC for embeddings
│       └── image_utils.py       # Normalisation, blur, overlay
├── frontend/src/
│   ├── pages/
│   │   ├── Login.jsx
│   │   ├── AdminDashboard.jsx   # Stats, courses, sessions, audit log, config
│   │   ├── LecturerView.jsx     # Live feed, override, export
│   │   ├── StudentPortal.jsx    # Per-course history + attendance bar
│   │   └── EnrolmentWizard.jsx  # 3-step face capture wizard
│   ├── components/
│   │   ├── LiveFeed.jsx         # WebSocket MJPEG canvas
│   │   ├── AttendanceTable.jsx
│   │   ├── StudentCard.jsx
│   │   ├── AuditLog.jsx
│   │   └── ConfirmDialog.jsx
│   └── hooks/useWebSocket.js    # Exponential-backoff reconnect
├── data/                        # Auto-created: afras.db + faiss_index.bin
├── logs/                        # recognition.log (rotating, 5 MB × 3)
├── alembic/                     # DB migrations
├── requirements.txt
└── .env
```

---

## API Reference

Interactive docs auto-generated at **http://localhost:8000/docs** (Swagger UI).

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| POST | `/auth/login` | — | Obtain access + refresh token |
| POST | `/auth/refresh` | — | Rotate refresh token |
| POST | `/auth/logout` | — | Revoke refresh token |
| POST | `/auth/register` | admin | Create user account |
| GET  | `/auth/me` | any | Current user info |
| POST | `/enrol/profile` | admin/lecturer | Create student profile |
| POST | `/enrol/capture/{uuid}` | admin/lecturer | Submit one face frame |
| POST | `/enrol/finalise/{uuid}` | admin/lecturer | Finalise enrolment |
| POST | `/recognition/start/{session_id}` | admin/lecturer | Start recognition loop |
| POST | `/recognition/stop/{session_id}` | admin/lecturer | Stop + infer absences |
| WS   | `/recognition/ws/stream/{session_id}` | — | Annotated JPEG stream |
| GET  | `/attendance/{session_id}` | admin/lecturer | Session attendance list |
| PATCH | `/attendance/{record_id}` | admin/lecturer | Manual override |
| GET  | `/dashboard/stats` | admin/lecturer | System statistics |
| GET  | `/dashboard/courses` | any | List courses |
| POST | `/dashboard/courses` | admin | Create course |
| GET  | `/dashboard/sessions` | admin/lecturer | List sessions |
| POST | `/dashboard/sessions` | admin/lecturer | Create session |
| GET  | `/dashboard/audit-log` | admin | Paginated audit log |
| GET  | `/dashboard/config` | admin | System config |
| PUT  | `/dashboard/config` | admin | Update config key |
| GET  | `/reports/session/{id}` | admin/lecturer | Session export (CSV/PDF) |
| GET  | `/reports/course/{id}` | admin/lecturer | Course export (CSV/PDF) |
| GET  | `/reports/at-risk` | admin/lecturer | At-risk students export |
| GET  | `/health` | — | Health check + FAISS size |

---

## Roles

| Role | Capabilities |
|------|-------------|
| `admin` | Full system access: CRUD for everything, user management, config, audit log |
| `lecturer` | Start/stop sessions, view live feed, override attendance, export reports |
| `student` | Read-only portal: own attendance history and progress bars per course |

---

## Face Recognition Pipeline

```
Frame from webcam
    │
    ▼
Face Detection (MTCNN or YOLOv8)
    │  conf ≥ 0.90, bbox ≥ 80×80, blur ≥ 100
    ▼
Passive Liveness Check (texture + frequency heuristic)
    │  fail → discard
    ▼
ArcFace Embedding (insightface buffalo_l, 512-d)
    │
    ▼
L2-normalise → FAISS IndexFlatIP search
    │  similarity ≥ RECOGNITION_THRESHOLD (default 0.70)
    ▼
Consecutive frame counter (need MIN_CONSECUTIVE_FRAMES = 3)
    │  confirmed
    ▼
Attendance Record (Present / Late based on grace period)
```

---

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `SECRET_KEY` | (required) | 64-char hex for JWT signing |
| `EMBEDDING_KEY` | (required) | 64-char hex for AES-256 encryption |
| `DATABASE_URL` | `sqlite:///./data/afras.db` | Change to PostgreSQL URL for production |
| `CAMERA_INDEX` | `0` | 0 = built-in, 1 = first USB webcam |
| `DETECTOR` | `mtcnn` | `mtcnn` or `yolov8` |
| `RECOGNITION_THRESHOLD` | `0.70` | Cosine similarity cutoff |
| `FRAME_SKIP` | `3` | Run inference every Nth frame |
| `MIN_CONSECUTIVE_FRAMES` | `3` | Frames needed before confirming recognition |
| `GRACE_PERIOD_MINUTES` | `10` | Late cutoff after scheduled start |
| `MIN_ATTENDANCE_PERCENT` | `75` | Threshold-breach alert trigger |
| `SMTP_HOST` | `smtp.mailtrap.io` | Use Mailtrap for local testing |

---

## Resetting the System

```bash
# Full reset (deletes all data)
rm data/afras.db data/faiss_index.bin data/faiss_index.bin.ids
alembic upgrade head
# Re-run the admin bootstrap script above
```

---

## Upgrading to PostgreSQL

```bash
# 1. Set DATABASE_URL in .env
DATABASE_URL=postgresql+psycopg2://user:pass@localhost/afras

# 2. Remove SQLite-specific connect_args in database.py
#    (check_same_thread, timeout) — and the WAL pragma listener

# 3. Run migrations against the new DB
alembic upgrade head
```

All application code is unchanged.

---

## Security Notes (v1 — Local Dev)

- Embeddings are AES-256-CBC encrypted before any DB write. The key is **only** in `.env`.
- Passwords are bcrypt-hashed with cost factor 12.
- JWT access tokens expire in 8 hours; refresh tokens in 7 days with DB-side revocation.
- `audit_logs` is INSERT-only — enforced at the service layer + SQLite trigger.
- v1 runs over plain HTTP on localhost. HTTPS is a deployment concern.

---

## License

MIT
