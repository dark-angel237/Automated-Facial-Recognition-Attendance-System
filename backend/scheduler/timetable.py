"""Fully automated attendance timetable.

Every slot fires TWO jobs:
  1. auto_run_session   — fires at the slot start time: creates the session
                          (idempotent) and immediately starts recognition.
  2. auto_stop_session  — fires at the slot end time: stops recognition
                          and infers absences for enrolled students.

Timetable slots are stored in the `timetable_slots` DB table.
Upload a CSV from Admin → Timetable to manage the schedule.

On first startup with an empty `timetable_slots` table the hardcoded
_FALLBACK_TIMETABLE below is seeded automatically so existing deployments
continue working without any manual action.
"""
import logging
from datetime import datetime
from uuid import uuid4

from apscheduler.triggers.cron import CronTrigger

from backend.database import SessionLocal
from backend.models.session import Session as ClassSession
from backend.models.course import Course
from backend.models.user import User

logger = logging.getLogger(__name__)


# ─── Fallback (used only when timetable_slots table is empty) ─────────────────

_FALLBACK_TIMETABLE: dict[str, list[dict]] = {
    "mon": [
        {"code": "CE301", "sh": 8,  "sm": 0,  "eh": 9,  "em": 30},
        {"code": "EE201", "sh": 10, "sm": 0,  "eh": 11, "em": 30},
        {"code": "CV101", "sh": 14, "sm": 0,  "eh": 15, "em": 30},
    ],
    "tue": [
        {"code": "CE402", "sh": 8,  "sm": 0,  "eh": 9,  "em": 30},
        {"code": "EE305", "sh": 10, "sm": 0,  "eh": 11, "em": 30},
        {"code": "CV101", "sh": 13, "sm": 0,  "eh": 14, "em": 30},
    ],
    "wed": [
        {"code": "CE301", "sh": 8,  "sm": 0,  "eh": 9,  "em": 30},
        {"code": "EE201", "sh": 10, "sm": 0,  "eh": 11, "em": 30},
    ],
    "thu": [
        {"code": "CV101", "sh": 8,  "sm": 0,  "eh": 9,  "em": 30},
        {"code": "CE402", "sh": 14, "sm": 0,  "eh": 15, "em": 30},
    ],
    "fri": [
        {"code": "EE305", "sh": 8,  "sm": 0,  "eh": 9,  "em": 30},
    ],
}


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _local_now() -> datetime:
    """Current local wall-clock time (no tzinfo)."""
    return datetime.now()


def _find_or_create_session(db, course: Course, scheduled: datetime) -> ClassSession:
    """Return the existing session for this course+time, or create a new pending one."""
    day_start = scheduled.replace(hour=0, minute=0, second=0, microsecond=0)
    day_end   = scheduled.replace(hour=23, minute=59, second=59, microsecond=0)

    existing = db.query(ClassSession).filter(
        ClassSession.course_id == course.id,
        ClassSession.scheduled_start >= day_start,
        ClassSession.scheduled_start <= day_end,
    ).first()

    if existing:
        return existing

    lecturer_name = None
    if course.lecturer_id:
        user = db.query(User).filter_by(id=course.lecturer_id).first()
        if user:
            lecturer_name = user.full_name

    session = ClassSession(
        id=str(uuid4()),
        course_id=course.id,
        lecturer_id=course.lecturer_id or "",
        lecturer_name=lecturer_name,
        scheduled_start=scheduled,
        grace_period_minutes=10,
        status="pending",
    )
    db.add(session)
    db.flush()
    logger.info("Timetable: created session %s @ %s", course.code, scheduled)
    return session


# ─── Job functions ────────────────────────────────────────────────────────────

def auto_run_session(course_code: str, sh: int, sm: int) -> None:
    """Create (if needed) and immediately start the recognition loop for a slot."""
    db = SessionLocal()
    try:
        course = db.query(Course).filter_by(code=course_code, is_active=True).first()
        if not course:
            logger.warning("Timetable: course %s not found — skipping auto_run", course_code)
            return

        now = _local_now()
        scheduled = now.replace(hour=sh, minute=sm, second=0, microsecond=0)

        session = _find_or_create_session(db, course, scheduled)

        if session.status == "active":
            logger.info("Timetable: session for %s already active — skipping start", course_code)
            return
        if session.status == "closed":
            logger.info("Timetable: session for %s already closed — skipping start", course_code)
            return

        db.commit()

        from backend.routers.recognition import start_session_recognition
        started = start_session_recognition(session.id)
        if started:
            logger.info("Timetable: auto-started recognition for %s (session %s)", course_code, session.id)
        else:
            logger.warning("Timetable: recognition loop did not start for session %s", session.id)

    except Exception as exc:
        logger.error("auto_run_session error (%s): %s", course_code, exc)
        db.rollback()
    finally:
        db.close()


def auto_stop_session(course_code: str, sh: int, sm: int) -> None:
    """Stop the recognition loop and infer absences for the running session."""
    db = SessionLocal()
    try:
        course = db.query(Course).filter_by(code=course_code, is_active=True).first()
        if not course:
            return

        now = _local_now()
        day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        day_end   = now.replace(hour=23, minute=59, second=59, microsecond=0)

        session = db.query(ClassSession).filter(
            ClassSession.course_id == course.id,
            ClassSession.scheduled_start >= day_start,
            ClassSession.scheduled_start <= day_end,
            ClassSession.status == "active",
        ).first()

        if not session:
            logger.warning("Timetable: no active session for %s to stop", course_code)
            return

        from backend.routers.recognition import stop_session_recognition
        absent_count = stop_session_recognition(session.id)
        logger.info(
            "Timetable: auto-stopped %s (session %s) — %d absent",
            course_code, session.id, absent_count,
        )

    except Exception as exc:
        logger.error("auto_stop_session error (%s): %s", course_code, exc)
    finally:
        db.close()


# ─── DB helpers ───────────────────────────────────────────────────────────────

def _load_timetable_from_db(db) -> dict[str, list[dict]]:
    """Build a timetable dict from active DB slots."""
    from backend.models.course import TimetableSlot
    result: dict[str, list[dict]] = {}
    slots = db.query(TimetableSlot).filter_by(is_active=True).all()
    for slot in slots:
        course = db.query(Course).filter_by(id=slot.course_id, is_active=True).first()
        if not course:
            continue
        day = slot.day
        if day not in result:
            result[day] = []
        result[day].append({
            "code": course.code,
            "sh": slot.start_hour,
            "sm": slot.start_minute,
            "eh": slot.end_hour,
            "em": slot.end_minute,
        })
    return result


def _seed_fallback_to_db(db) -> None:
    """Persist _FALLBACK_TIMETABLE into timetable_slots (one-time migration)."""
    from backend.models.course import TimetableSlot
    added = 0
    for day, entries in _FALLBACK_TIMETABLE.items():
        for entry in entries:
            course = db.query(Course).filter_by(code=entry["code"], is_active=True).first()
            if not course:
                logger.warning("Seed timetable: course %s not found — skipping", entry["code"])
                continue
            slot = TimetableSlot(
                id=str(uuid4()),
                day=day,
                course_id=course.id,
                start_hour=entry["sh"],
                start_minute=entry["sm"],
                end_hour=entry["eh"],
                end_minute=entry["em"],
                is_active=True,
                created_at=datetime.utcnow(),
            )
            db.add(slot)
            added += 1
    db.commit()
    logger.info("Timetable: seeded %d fallback slots to DB.", added)


# ─── Job registration ─────────────────────────────────────────────────────────

def _register_from_dict(scheduler, timetable: dict[str, list[dict]]) -> int:
    """Add APScheduler cron jobs for the given timetable dict. Returns slot count."""
    total = 0
    for day, entries in timetable.items():
        for entry in entries:
            code   = entry["code"]
            sh, sm = entry["sh"], entry["sm"]
            eh, em = entry["eh"], entry["em"]
            key    = f"{day}_{code}_{sh:02d}{sm:02d}"

            scheduler.add_job(
                auto_run_session,
                CronTrigger(day_of_week=day, hour=sh, minute=sm),
                args=[code, sh, sm],
                id=f"tt_start_{key}",
                replace_existing=True,
            )
            scheduler.add_job(
                auto_stop_session,
                CronTrigger(day_of_week=day, hour=eh, minute=em),
                args=[code, sh, sm],
                id=f"tt_stop_{key}",
                replace_existing=True,
            )
            total += 1

    logger.info("Timetable: registered %d slots (%d jobs total).", total, total * 2)
    return total


def resume_in_progress_slots() -> None:
    """Called once on startup: start recognition for any timetable slot whose
    window currently includes the current local time.

    This handles server restarts that happen mid-session so the attendance
    loop resumes without waiting for the next cron trigger.
    """
    _DAY = {0: "mon", 1: "tue", 2: "wed", 3: "thu", 4: "fri", 5: "sat", 6: "sun"}
    db = SessionLocal()
    to_start: list[tuple[str, int, int]] = []
    try:
        from backend.models.course import TimetableSlot
        now = _local_now()
        today = _DAY.get(now.weekday(), "")
        if not today:
            return
        current_minutes = now.hour * 60 + now.minute
        slots = db.query(TimetableSlot).filter_by(day=today, is_active=True).all()
        for slot in slots:
            if slot.start_hour * 60 + slot.start_minute <= current_minutes < slot.end_hour * 60 + slot.end_minute:
                course = db.query(Course).filter_by(id=slot.course_id, is_active=True).first()
                if course:
                    to_start.append((course.code, slot.start_hour, slot.start_minute))
    except Exception as exc:
        logger.error("resume_in_progress_slots: error scanning slots: %s", exc)
    finally:
        db.close()

    for code, sh, sm in to_start:
        try:
            logger.info("Startup: resuming in-progress slot %s (%02d:%02d).", code, sh, sm)
            auto_run_session(code, sh, sm)
        except Exception as exc:
            logger.error("Startup: failed to resume %s: %s", code, exc)


def register_timetable_jobs(scheduler) -> None:
    """Load timetable from DB and register cron jobs.

    On the very first startup (empty timetable_slots table) the hardcoded
    _FALLBACK_TIMETABLE is persisted to DB so existing deployments keep working.
    """
    db = SessionLocal()
    try:
        from backend.models.course import TimetableSlot
        if db.query(TimetableSlot).filter_by(is_active=True).count() == 0:
            logger.info("Timetable: no DB slots — seeding from fallback timetable.")
            _seed_fallback_to_db(db)
        timetable = _load_timetable_from_db(db)
    finally:
        db.close()

    _register_from_dict(scheduler, timetable)


def reload_timetable_jobs(scheduler) -> None:
    """Remove all existing timetable cron jobs and re-register from DB.

    Called after a CSV upload so the live scheduler reflects the new schedule
    immediately without requiring a server restart.
    """
    for job in scheduler.get_jobs():
        if job.id.startswith("tt_"):
            job.remove()

    register_timetable_jobs(scheduler)
    logger.info("Timetable: jobs reloaded from DB.")
