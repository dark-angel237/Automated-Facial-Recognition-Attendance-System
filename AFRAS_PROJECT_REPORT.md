# AFRAS — Automated Facial Recognition Attendance System
## Complete Project Technical Report
**Version:** 1.0 · **Date:** 2026-07-01 · **Environment:** Local Machine (Windows/Linux/Raspberry Pi)

---

## 1. What This System Does

AFRAS is a fully offline, on-premises attendance management system for academic institutions. It uses a USB webcam and HOG-based face recognition to automatically mark students Present, Late, or Absent during class sessions. Staff (admins and lecturers) manage everything through a web dashboard running locally. No cloud services, no internet dependency, no external APIs.

**Core workflow:**
1. Admin creates courses, enrols students, uploads a timetable CSV
2. The system automatically starts a recognition session when class time begins (APScheduler cron)
3. The webcam streams live video; the recognition loop detects and identifies faces in real time
4. Recognised students are marked Present (or Late if after the grace period)
5. When the session ends, all enrolled students with no record are bulk-marked Absent
6. Lecturers and admins review attendance, can manually override records, and export reports
7. Students can log in to view their own attendance history

---

## 2. Technology Stack

### Backend
| Layer | Technology |
|---|---|
| Language | Python 3.11+ |
| Web framework | FastAPI (ASGI, async-capable) |
| Database | SQLite via SQLAlchemy ORM |
| Migrations | SQLAlchemy `create_all` + runtime schema patches |
| Authentication | JWT (HS256) — access + refresh tokens; refresh stored in DB for revocation |
| Face detection | OpenCV Haar / MTCNN (configurable via `DETECTOR` env) |
| Face embeddings | Custom HOG descriptor — 512-dimensional float32 vector |
| Similarity search | FAISS `IndexFlatIP` (cosine similarity via L2-normalised inner product) |
| Embedding security | AES-256-CBC encryption (Fernet-compatible) of float32 blobs in DB |
| Scheduling | APScheduler with cron triggers (timetable-driven auto-start/stop) |
| Video streaming | OpenCV → JPEG frames → WebSocket binary messages |
| Video recording | OpenCV `VideoWriter` → MP4 files in `data/recordings/` |
| Reports | CSV (server-side) and PDF (html→pdf) export |
| Notifications | SMTP email + Twilio SMS (stubbed by default) |
| Server | Uvicorn |

### Frontend
| Layer | Technology |
|---|---|
| Framework | React 18 + Vite 5 |
| Routing | React Router v6 |
| Styling | Tailwind CSS 3 (custom design system) |
| Charts | Recharts 2 |
| Icons | Lucide React |
| HTTP | Axios |
| Toast | react-hot-toast |
| Date formatting | date-fns 3 |
| i18n | Custom `LanguageProvider` / `useT()` hook (en/fr, localStorage persistence) |

---

## 3. Project File Structure

```
afras/
├── backend/
│   ├── main.py                    ← FastAPI app, lifespan, CORS, router registration
│   ├── config.py                  ← Pydantic Settings (reads .env)
│   ├── database.py                ← SQLAlchemy engine + SessionLocal + Base
│   ├── seed.py                    ← Seed admin user + default system config on startup
│   ├── models/
│   │   ├── user.py                ← User, RefreshToken
│   │   ├── student.py             ← Student, StudentEmbedding, CourseEnrolment
│   │   ├── course.py              ← Course, TimetableSlot, SystemConfig
│   │   ├── session.py             ← Session (class session)
│   │   ├── attendance.py          ← AttendanceRecord
│   │   └── audit_log.py           ← AuditLog
│   ├── schemas/
│   │   └── __init__.py            ← All Pydantic request/response schemas
│   ├── routers/
│   │   ├── auth.py                ← Login, refresh, logout, student login
│   │   ├── dashboard.py           ← Admin CRUD: stats, sessions, courses, students,
│   │   │                             timetable, config, audit log, cameras, trend
│   │   ├── recognition.py         ← Start/stop recognition sessions, WebSocket feed
│   │   ├── attendance.py          ← Get/override attendance records per session
│   │   ├── enrolment.py           ← Student face enrolment wizard endpoint
│   │   └── reports.py             ← CSV/PDF exports, recordings, course analytics
│   ├── services/
│   │   ├── faiss_service.py       ← FAISS index management (add, search, rebuild from DB)
│   │   ├── face_service.py        ← HOG embedding extraction from face crop
│   │   ├── detection_service.py   ← Face detection (MTCNN or Haar cascade)
│   │   ├── attendance_service.py  ← Write Present/Late, infer Absent, threshold checks
│   │   ├── liveness_service.py    ← Anti-spoofing liveness detection
│   │   └── notification_service.py← Email + SMS notifications (at-risk alerts)
│   ├── camera/
│   │   └── stream.py              ← RecognitionLoop: camera capture, detect, recognise,
│   │                                 draw bounding boxes, WebSocket frame broadcast
│   ├── scheduler/
│   │   ├── scheduler.py           ← APScheduler instance
│   │   ├── timetable.py           ← register_jobs(), auto_run_session(),
│   │   │                             resume_in_progress_slots()
│   │   └── email_jobs.py          ← Scheduled email digest jobs
│   └── utils/
│       ├── auth.py                ← JWT helpers, get_current_user, require_role
│       ├── encryption.py          ← AES-256 encrypt/decrypt embedding blobs
│       └── image_utils.py         ← Image preprocessing helpers
│
├── frontend/
│   ├── index.html
│   ├── vite.config.js
│   ├── tailwind.config.js         ← Design token definitions (colors, radii, shadows)
│   ├── postcss.config.js
│   ├── package.json
│   └── src/
│       ├── main.jsx               ← React root, Router, AuthProvider, LanguageProvider
│       ├── App.jsx                ← Route definitions + protected route wrapper
│       ├── AuthContext.jsx        ← Auth state, login/logout, token refresh
│       ├── api/
│       │   └── client.js          ← Axios instance with JWT interceptor
│       ├── utils/
│       │   └── dates.js           ← parseApiDate() — handles UTC ISO strings
│       ├── i18n/
│       │   ├── index.jsx          ← LanguageProvider, useT() hook
│       │   ├── en.js              ← English strings (dot-notation keys)
│       │   └── fr.js              ← French strings
│       ├── components/
│       │   ├── StitchShell.jsx    ← Main layout: sidebar nav + top bar + content area
│       │   ├── LiveFeed.jsx       ← WebSocket video canvas + recognised student panel
│       │   ├── AttendanceTable.jsx← Session attendance list with manual override UI
│       │   ├── CourseAnalytics.jsx← Analytics: chart + student table + CSV export
│       │   ├── StudentCard.jsx    ← Student info card component
│       │   ├── AuditLog.jsx       ← Audit log table component
│       │   └── ConfirmDialog.jsx  ← Reusable confirm modal
│       └── pages/
│           ├── Login.jsx          ← Unified login (staff + student, single form)
│           ├── AdminDashboard.jsx ← Full admin panel (9 tabs)
│           ├── LecturerView.jsx   ← Lecturer live session + attendance view
│           ├── StudentPortal.jsx  ← Student attendance history self-view
│           └── EnrolmentWizard.jsx← Multi-step face capture + enrolment flow
│
├── data/
│   ├── afras.db                   ← SQLite database file
│   ├── faiss_index.bin            ← FAISS index write-cache (rebuilt from DB on startup)
│   └── recordings/                ← MP4 session recordings
├── logs/
│   └── recognition.log            ← Rotating recognition event log
└── .env                           ← Environment configuration (not committed)
```

---

## 4. Database Schema

### `users`
| Column | Type | Notes |
|---|---|---|
| id | UUID string | PK |
| username | String(100) | Unique |
| email | String(200) | Unique |
| full_name | String(200) | |
| hashed_password | String(200) | bcrypt |
| role | String(20) | `admin` \| `lecturer` \| `student` |
| is_active | Boolean | |
| created_at / updated_at | DateTime | UTC naive |

### `refresh_tokens`
| Column | Type | Notes |
|---|---|---|
| id | UUID | PK |
| token_hash | String(200) | SHA-256 of raw token, indexed |
| user_id | UUID | FK → users |
| expires_at | DateTime | |
| revoked | Boolean | Revocation check without deleting |

### `students`
| Column | Type | Notes |
|---|---|---|
| id | UUID | PK |
| student_id | String(50) | Matricule — unique, indexed |
| full_name | String(200) | |
| email | String(200) | Optional, unique |
| programme | String(200) | Degree programme |
| year_of_study | Integer | |
| is_active | Boolean | |
| user_id | UUID | Optional link to users table |

### `student_embeddings`
| Column | Type | Notes |
|---|---|---|
| id | UUID | PK |
| student_id | UUID | FK → students (indexed) |
| embedding_blob | LargeBinary | AES-256-CBC encrypted 512-d float32 array |

### `course_enrolments`
| Column | Type | Notes |
|---|---|---|
| id | UUID | PK |
| student_id | UUID | FK → students |
| course_id | UUID | FK → courses |
| enrolled_at | DateTime | |
| is_active | Boolean | Soft delete |

### `courses`
| Column | Type | Notes |
|---|---|---|
| id | UUID | PK |
| code | String(20) | Unique course code (e.g. CE301) |
| title | String(300) | |
| department | String(200) | Optional |
| lecturer_id | UUID | Optional FK → users |
| is_active | Boolean | |

### `timetable_slots`
| Column | Type | Notes |
|---|---|---|
| id | UUID | PK |
| day | String(3) | `mon/tue/wed/thu/fri/sat/sun` |
| course_id | UUID | FK → courses |
| start_hour / start_minute | Integer | 24-hour time components |
| end_hour / end_minute | Integer | |
| is_active | Boolean | |

### `sessions`
| Column | Type | Notes |
|---|---|---|
| id | UUID | PK |
| course_id | UUID | FK → courses |
| lecturer_id | UUID | FK → users |
| lecturer_name | String(200) | Denormalised for display |
| scheduled_start | DateTime | UTC |
| actual_start / actual_end | DateTime | Set when recognition starts/stops |
| grace_period_minutes | Integer | Present vs Late cutoff |
| status | String(20) | `pending` \| `active` \| `closed` |

### `attendance_records`
| Column | Type | Notes |
|---|---|---|
| id | UUID | PK |
| student_id | UUID | FK → students |
| session_id | UUID | FK → sessions |
| course_id | UUID | Denormalised |
| first_recognised_at | DateTime | Timestamp of first confirmed recognition |
| status | String(10) | `Present` \| `Late` \| `Absent` |
| similarity_score | Float | Cosine similarity from FAISS (0–1) |
| manually_overridden | Boolean | |
| override_reason | Text | Optional justification |
| override_by / override_at | UUID / DateTime | Who overrode and when |
| **Unique constraint** | | `(student_id, session_id)` — one record per student per session |

### `system_config`
Key-value store. Defaults seeded on startup:

| Key | Default | Description |
|---|---|---|
| `recognition_threshold` | 0.70 | Min cosine similarity to confirm a face match |
| `grace_period_minutes` | 10 | Minutes after start within which arrival = Present |
| `min_attendance_percent` | 75 | At-risk threshold |
| `frame_skip` | 3 | Process every Nth frame (higher = faster, less accurate) |
| `min_consecutive_frames` | 3 | Frames a face must appear in consecutively to confirm |
| `camera_index` | 0 | USB camera device index |

### `audit_log`
Append-only log of all significant system actions (login, enrolment, session start/stop, config change, override, export).

---

## 5. Backend API Endpoints

All endpoints are prefixed as shown. Authentication is JWT Bearer token unless noted.

### Auth — `/auth`
| Method | Path | Auth | Description |
|---|---|---|---|
| POST | `/auth/login` | None | Staff login (username + password) → access + refresh tokens |
| POST | `/auth/student-login` | None | Student login (matricule + full name) |
| POST | `/auth/refresh` | Refresh token | Issue new access token |
| POST | `/auth/logout` | Bearer | Revoke refresh token |
| GET | `/auth/me` | Bearer | Current user info |

### Dashboard — `/dashboard`
| Method | Path | Roles | Description |
|---|---|---|---|
| GET | `/dashboard/stats` | admin, lecturer | Aggregate stats (totals, overall attendance %) |
| GET | `/dashboard/stats/attendance-trend` | admin, lecturer | Last N closed sessions with real attendance % |
| GET/POST | `/dashboard/sessions` | admin, lecturer | List / create sessions |
| PATCH/DELETE | `/dashboard/sessions/{id}` | admin | Edit / delete session |
| GET/POST | `/dashboard/courses` | admin, lecturer | List / create courses |
| PATCH/DELETE | `/dashboard/courses/{id}` | admin | Edit / delete course |
| GET | `/dashboard/lecturers` | admin | List all lecturer accounts |
| GET | `/dashboard/students` | admin, lecturer | List all students |
| PATCH/DELETE | `/dashboard/students/{id}` | admin | Edit / delete student |
| GET | `/dashboard/students/template` | admin | Download student CSV import template |
| POST | `/dashboard/students/upload` | admin | Bulk import students from CSV |
| GET | `/dashboard/audit-log` | admin | Paginated audit log with filters |
| GET/PUT | `/dashboard/config` | admin | Read / update system config key-value |
| GET | `/dashboard/cameras` | admin | Scan USB cameras and return previews |
| GET | `/dashboard/timetable` | admin, lecturer | List active timetable slots |
| GET | `/dashboard/timetable/template` | admin | Download timetable CSV template |
| POST | `/dashboard/timetable/upload` | admin | Bulk upload timetable from CSV |
| POST | `/dashboard/courses/{id}/enrol/{student_id}` | admin | Manually enrol a student in a course |

### Recognition — `/recognition`
| Method | Path | Auth | Description |
|---|---|---|---|
| POST | `/recognition/start/{session_id}` | Bearer | Start live face recognition for a session |
| POST | `/recognition/stop/{session_id}` | Bearer | Stop recognition, infer absences |
| GET | `/recognition/stream/{session_id}` | `?token=` | WebSocket: binary JPEG frames + JSON recognition events |

**WebSocket message format:**
```json
{ "type": "recognition", "student_uuid": "...", "name": "John Doe", "score": 0.91 }
```

### Attendance — `/attendance`
| Method | Path | Roles | Description |
|---|---|---|---|
| GET | `/attendance/{session_id}` | admin, lecturer | Full attendance list for a session |
| PATCH | `/attendance/{session_id}/{student_id}` | admin, lecturer | Manual override (Present/Late/Absent + reason) |

### Reports — `/reports`
| Method | Path | Roles | Description |
|---|---|---|---|
| GET | `/reports/session/{session_id}` | admin, lecturer | Export session attendance (CSV or PDF) |
| GET | `/reports/course/{course_id}` | admin, lecturer | Export course attendance over date range |
| GET | `/reports/course/{course_id}/analytics` | admin, lecturer | Full analytics: chart data + student summaries |
| GET | `/reports/at-risk` | admin, lecturer | Export at-risk students list |
| GET | `/reports/recordings` | admin, lecturer | List all recorded session videos |
| GET | `/reports/recordings/{session_id}` | `?token=` | Download recording MP4 |
| DELETE | `/reports/recordings/{session_id}` | admin | Delete recording file |
| GET | `/reports/recordings/{session_id}/stream` | `?token=` | Stream recording video |

### Enrolment — `/enrolment`
| Method | Path | Auth | Description |
|---|---|---|---|
| POST | `/enrolment/enrol` | Bearer | Submit student data + face images → extract embedding + save |
| GET | `/enrolment/students` | Bearer | List students (for enrolment wizard) |

---

## 6. Face Recognition Pipeline (Technical Detail)

### Face Embedding
- **Algorithm:** Custom HOG (Histogram of Oriented Gradients) descriptor
- **Preprocessing:** Face crop resized to 64×64 → CLAHE histogram equalisation → Sobel edge gradient → HOG feature extraction
- **Output:** 512-dimensional float32 vector
- **Storage:** AES-256-CBC encrypted blob in `student_embeddings.embedding_blob`

### FAISS Index (`backend/services/faiss_service.py`)
- **Index type:** `faiss.IndexFlatIP` (inner product — equivalent to cosine similarity after L2 normalisation)
- **Source of truth:** Database (`student_embeddings` table) — not the disk file
- **Startup:** Always rebuilds index from DB by decrypting all blobs
- **Re-enrolment:** Replaces old embedding → triggers full DB rebuild to ensure correctness
- **Thread safety:** `threading.Lock` (`_write_lock`) wraps all mutating operations
- **Key invariant:** Disk FAISS file is a write-cache only. The DB is always authoritative.

### Recognition Loop (`backend/camera/stream.py`)
```
Camera frame → every FRAME_SKIP frames:
  ↓
Face detection (MTCNN or Haar) → bounding boxes
  ↓
For each detected face:
  → Crop + preprocess
  → Extract 512-d HOG embedding
  → FAISS search (cosine similarity)
  → If score >= RECOGNITION_THRESHOLD AND appears in MIN_CONSECUTIVE_FRAMES:
      → Mark attendance (Present or Late based on grace period)
      → Emit WebSocket recognition event
  ↓
Draw bounding boxes on frame (green = recognised, red = unknown)
  ↓
Encode as JPEG → broadcast via WebSocket to all connected clients
```

### Consecutive Frame Confirmation
A face must be recognised in `MIN_CONSECUTIVE_FRAMES` (default: 3) consecutive frames before attendance is written. This prevents single-frame false positives.

---

## 7. Attendance Logic

### Status Determination
```
first_recognised_at <= session.actual_start + grace_period_minutes  →  Present
first_recognised_at >  session.actual_start + grace_period_minutes  →  Late
No recognition during session                                         →  Absent (bulk-inferred at session stop)
```

### Absence Inference (at session stop)
When `POST /recognition/stop/{session_id}` is called:
1. Query all enrolled students for the course
2. Query existing attendance records for this session
3. For each enrolled student with no record → INSERT `Absent`
4. Check if any student's cumulative attendance has dropped below `MIN_ATTENDANCE_PERCENT` → trigger notification

### At-Risk Threshold Check
After every attendance write, the system checks: `(present_count + late_count) / total_sessions * 100 < MIN_ATTENDANCE_PERCENT`. If true, a notification is queued (email/SMS, stubbed by default).

---

## 8. Automated Session Scheduling

### APScheduler Setup (`backend/scheduler/timetable.py`)

When a timetable CSV is uploaded:
1. Each slot becomes a cron job: `start_hour:start_minute` → call `auto_run_session(course_code, ...)`
2. A stop job is also scheduled at `end_hour:end_minute`
3. Jobs are registered with APScheduler and fire daily on the correct weekday

### `auto_run_session(course_code, start_hour, start_minute)`
- Creates a new session for today's date if one doesn't already exist for this course today
- Starts face recognition immediately
- Idempotent — skips if a session for this course is already active

### `resume_in_progress_slots()` (called at startup)
- Checks current wall-clock time against all active timetable slots
- If a slot's window contains now (start ≤ now < end), calls `auto_run_session()` for that course
- Ensures sessions are resumed if the server is restarted mid-class

---

## 9. Frontend Architecture

### Routing (`App.jsx`)
```
/              → Login (unified — staff + student)
/admin         → AdminDashboard (role: admin)
/lecturer      → LecturerView (role: admin | lecturer)
/student       → StudentPortal (role: student)
/enrol         → EnrolmentWizard (role: admin | lecturer)
```
Protected routes check JWT role. Unauthorised access → redirect to `/`.

### Auth Flow (`AuthContext.jsx`)
- `login(username, password)` → POST `/auth/login` → store access + refresh token in `localStorage`
- `studentLogin(matricule, fullName)` → POST `/auth/student-login`
- Axios interceptor: attach Bearer token to every request; on 401 → attempt silent refresh → retry
- `logout()` → POST `/auth/logout` → clear localStorage

### Login Page (`Login.jsx`) — Unified
Single form. On submit:
1. Try staff login (username + password)
2. On 401/422 → fall back to student login (matricule + full name)
3. On staff success → check for active sessions → redirect directly to live feed if one exists

### AdminDashboard (`pages/AdminDashboard.jsx`) — 9 Tabs
| Tab | Content |
|---|---|
| Overview | Live stats cards + real attendance trend chart (last 30 closed sessions) |
| Students | Student cards grid + CSV bulk import |
| Courses | Course cards with lecturer assignment |
| Sessions | Sessions table with start/stop/edit/delete actions |
| Timetable | CSV upload + slot viewer |
| Recordings | Video player for recorded sessions with download/delete |
| Audit Log | Filterable append-only audit log |
| System Config | All SystemConfig keys editable + camera scanner with live previews |
| Analytics | Course analytics (chart + student table + CSV export) |

### LecturerView (`pages/LecturerView.jsx`)
- Selects active session from query param `?session=<id>` or dropdown
- Polls attendance records every 5 seconds (silent background refresh)
- Contains embedded `LiveFeed` component (WebSocket video + recognised students panel)
- Admin users see an "Admin Panel" back button in the header

### LiveFeed (`components/LiveFeed.jsx`)
- Connects to WebSocket at `/recognition/stream/{session_id}?token=...`
- Binary messages → decoded as JPEG → drawn to `<canvas>` (1280×720)
- JSON messages → update recognised student list below the canvas
- Recognised panel shows: name, confidence score %, green status dot

### CourseAnalytics (`components/CourseAnalytics.jsx`)
- Course dropdown → fetches `GET /reports/course/{id}/analytics`
- **Summary cards:** Total sessions / Enrolled / At Risk / Overall Rate
- **Composed chart:** Bar (per-session attendance %) + Line (cumulative %) + dashed ReferenceLine (threshold)
- **Student table:** Filter (all/below/above threshold) + Sort (most absent/lowest rate/name) + Expandable rows showing every session's status
- **CSV export:** Client-side, no extra endpoint needed

### Enrolment Wizard (`pages/EnrolmentWizard.jsx`)
Multi-step flow:
1. Student search or create
2. Course selection (enrolment)
3. Face capture (multiple frames via webcam)
4. POST to `/enrolment/enrol` → embedding extracted + encrypted + stored

---

## 10. Design System (Tailwind)

### Color Tokens (`tailwind.config.js`)
Current theme: **Charcoal & Violet**

| Token | Value | Usage |
|---|---|---|
| `primary` | `#1E1B2E` | Buttons, sidebar background |
| `accent` | `#7C3AED` | Links, focus rings, active states |
| `success` | `#059669` | Present status, positive indicators |
| `warning` | `#D97706` | Late status, caution states |
| `danger` | `#DC2626` | Absent status, delete actions, at-risk |
| `background` | `#F7F6FB` | Page background |
| `surface` | `#FFFFFF` | Card backgrounds |
| `border` | `#E4E2F0` | Card and input borders |
| `text.primary` | `#0F0D1A` | Body text |
| `text.secondary` | `#6B6785` | Labels, subtitles |
| `sidebar.DEFAULT` | `#1E1B2E` | Sidebar background |
| `sidebar.text` | `#C4B5FD` | Sidebar nav text (soft lavender) |
| `sidebar.active` | `#2D2447` | Active sidebar item background |

### Component Classes (`index.css`)
- `.card` — rounded white card with border and shadow
- `.btn-primary` — filled violet button
- `.btn-secondary` — outlined white button
- `.input` — form input with violet focus ring
- `.skeleton` — shimmer loading placeholder

---

## 11. Internationalisation (i18n)

- **Languages:** English (`en.js`) and French (`fr.js`)
- **Hook:** `useT()` returns a translation function `t(key)` with dot-notation (`t('nav.overview')`)
- **Persistence:** Selected language stored in `localStorage`
- **Toggle:** Language switcher in the sidebar (all pages)
- **Coverage:** All UI strings are translated; backend error messages are in English

---

## 12. Configuration (`.env` file)

```env
SECRET_KEY=your-secure-jwt-secret-here
EMBEDDING_KEY=64-char-hex-key-for-aes-256-encryption

DATABASE_URL=sqlite:///./data/afras.db
FAISS_INDEX_PATH=data/faiss_index.bin

CAMERA_INDEX=0
DETECTOR=mtcnn                # or haar
RECOGNITION_THRESHOLD=0.70    # 0–1, higher = stricter matching
FRAME_SKIP=3                  # process every 3rd frame
MIN_CONSECUTIVE_FRAMES=3      # frames to confirm identity

GRACE_PERIOD_MINUTES=10       # minutes after start → Present; after → Late
MIN_ATTENDANCE_PERCENT=75     # below this % → at-risk flag

LOG_DIR=logs
APP_ENV=production
ACCESS_TOKEN_EXPIRE_HOURS=8
REFRESH_TOKEN_EXPIRE_DAYS=7

# Optional email (leave blank to disable)
SMTP_HOST=smtp.yourserver.com
SMTP_PORT=587
SMTP_USER=user@domain.com
SMTP_PASS=yourpassword
EMAIL_FROM=noreply@afras.local

# Optional SMS via Twilio (leave blank to disable)
SMS_PROVIDER=stub             # or twilio
TWILIO_SID=...
TWILIO_TOKEN=...
TWILIO_FROM=+1234567890
```

---

## 13. How to Run the System

### Backend
```bash
cd afras/
pip install -r requirements.txt
cp .env.example .env          # edit with your SECRET_KEY and EMBEDDING_KEY
uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
```
The backend:
- Creates `data/afras.db` and all tables on first run
- Seeds an admin user (`admin` / `admin123` — change immediately)
- Seeds default system config values
- Loads/rebuilds FAISS index from DB
- Registers APScheduler cron jobs from timetable
- Resumes any sessions already in progress

### Frontend
```bash
cd afras/frontend/
npm install
npm run dev                   # development server on http://localhost:5173
```
For production:
```bash
npm run build                 # outputs to frontend/dist/
# Serve dist/ with nginx or FastAPI StaticFiles mount
```

---

## 14. Security Architecture

| Concern | Implementation |
|---|---|
| Password storage | bcrypt hashing |
| JWT | HS256, short-lived access (8h) + long-lived refresh (7d) |
| Token revocation | Refresh tokens stored as SHA-256 hash in DB; revoked on logout |
| Face data | AES-256-CBC encrypted before storage; key never in DB |
| Role enforcement | `require_role(["admin"])` dependency on every sensitive endpoint |
| Audit trail | Every create/edit/delete/override/export writes to `audit_log` |
| Video streaming | `?token=` query param (JWT) for WebSocket and video endpoints |
| CORS | Restricted to `localhost:5173` and `localhost:5174` |

---

## 15. Known Limitations and Design Decisions

1. **Single-camera only** — the system supports one USB camera at a time. Multi-camera would require refactoring `RecognitionLoop` to support parallel streams.

2. **SQLite** — suitable for a single institution. For multi-site or concurrent-heavy deployments, migrate to PostgreSQL by changing `DATABASE_URL`.

3. **HOG embeddings** — computationally cheaper than deep learning models (good for Raspberry Pi). Less accurate than FaceNet/ArcFace for challenging lighting or partial occlusion.

4. **FAISS rebuild cost** — full DB rebuild on re-enrolment is O(n) over all enrolled students. Acceptable for hundreds of students; at thousands, consider an incremental approach.

5. **No real-time DB sync between tabs** — the AdminDashboard polls data on tab switch. No live push from server to admin UI (except the WebSocket live feed).

6. **Timetable is replace-on-upload** — uploading a new CSV replaces existing cron jobs. There is no per-slot editing UI; all slot management is done via CSV.

7. **Raspberry Pi deployment** — works as-is with USB camera. Reduce `FRAME_SKIP` to 5–8 and disable video recording to manage Pi 4 CPU load. Use `DETECTOR=haar` for faster (but less accurate) detection.

---

## 16. Feature Status Summary

| Feature | Status |
|---|---|
| Staff login (admin + lecturer) | Complete |
| Student login (matricule + full name) | Complete |
| Unified single login form | Complete |
| Face enrolment wizard | Complete |
| Live face recognition + WebSocket stream | Complete |
| Real bounding boxes on live feed | Complete |
| Recognised students panel (below feed) | Complete |
| Automatic session start/stop (timetable) | Complete |
| Resume sessions on server restart | Complete |
| Manual attendance override | Complete |
| Attendance reports (CSV + PDF) | Complete |
| Session video recording + playback | Complete |
| Admin dashboard — all 9 tabs | Complete |
| Live Session button (pulsing, from admin) | Complete |
| Admin Panel back button (from lecturer view) | Complete |
| Course analytics page (chart + table + CSV) | Complete |
| Real attendance trend chart (overview) | Complete |
| At-risk notifications (email/SMS) | Stubbed — infrastructure ready, providers configurable |
| Multi-language (EN/FR) | Complete |
| Charcoal & Violet design theme | Complete |
| Audit log | Complete |
| CSV bulk student import | Complete |
| CSV timetable import | Complete |
| System config editor (in-app) | Complete |
| Camera scanner with live previews | Complete |

---

*This report was generated from the live codebase on 2026-07-01. All file paths, model definitions, and API specifications reflect the actual implemented code.*
