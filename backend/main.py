"""AFRAS — FastAPI application entrypoint."""
import logging
import logging.handlers
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect, text

from backend.config import get_settings
from backend.database import engine, Base

# Import all models so Alembic / create_all can discover them
from backend.models import *  # noqa: F401, F403

from backend.routers import auth, enrolment, recognition, attendance, dashboard, reports
from backend.scheduler.scheduler import scheduler, register_jobs
from backend.services import faiss_service
from backend.seed import seed_database, seed_config
from backend.database import SessionLocal

settings = get_settings()


def ensure_runtime_schema():
    """Apply tiny SQLite-compatible schema fixes for local dev databases."""
    inspector = inspect(engine)
    if "sessions" in inspector.get_table_names():
        columns = {column["name"] for column in inspector.get_columns("sessions")}
        if "lecturer_name" not in columns:
            with engine.begin() as conn:
                conn.execute(text("ALTER TABLE sessions ADD COLUMN lecturer_name VARCHAR(200)"))

# ─── Logging Setup ────────────────────────────────────────────────────────────

os.makedirs(settings.LOG_DIR, exist_ok=True)
os.makedirs("data", exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
)
recognition_logger = logging.getLogger("recognition")
handler = logging.handlers.RotatingFileHandler(
    f"{settings.LOG_DIR}/recognition.log",
    maxBytes=5 * 1024 * 1024,  # 5 MB
    backupCount=3,
)
recognition_logger.addHandler(handler)


# ─── Lifespan ─────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    Base.metadata.create_all(bind=engine)
    ensure_runtime_schema()
    db = SessionLocal()
    try:
        seed_database(db)
        seed_config(db)
    finally:
        db.close()
    faiss_service.load_index()
    register_jobs()
    scheduler.start()
    from backend.scheduler.timetable import resume_in_progress_slots
    resume_in_progress_slots()
    logging.info("AFRAS startup complete.")
    yield
    # Shutdown
    scheduler.shutdown(wait=False)
    from backend.camera.stream import release_camera
    release_camera()
    logging.info("AFRAS shutdown complete.")


# ─── Application ──────────────────────────────────────────────────────────────

app = FastAPI(
    title="AFRAS — Automated Facial Recognition Attendance System",
    description="Real-time face recognition attendance system — v1 (local machine, SQLite)",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── Routers ──────────────────────────────────────────────────────────────────

app.include_router(auth.router)
app.include_router(enrolment.router)
app.include_router(recognition.router)
app.include_router(attendance.router)
app.include_router(dashboard.router)
app.include_router(reports.router)


@app.get("/health")
def health():
    return {
        "status": "ok",
        "faiss_index_size": faiss_service.get_index_size(),
        "version": "1.0.0",
    }
