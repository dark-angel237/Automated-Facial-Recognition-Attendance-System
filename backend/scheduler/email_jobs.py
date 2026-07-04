"""Scheduled email jobs invoked by APScheduler."""
import logging
from backend.database import SessionLocal
from backend.models.user import User
from backend.models.course import Course
from backend.models.session import Session as ClassSession
from backend.models.attendance import AttendanceRecord
from backend.services.notification_service import send_weekly_digest
from backend.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


async def send_weekly_digest_job():
    """Runs every Monday 08:00. Sends a per-lecturer weekly digest email."""
    db = SessionLocal()
    try:
        lecturers = db.query(User).filter_by(role="lecturer", is_active=True).all()
        for lecturer in lecturers:
            if not lecturer.email:
                continue

            courses = db.query(Course).filter_by(lecturer_id=lecturer.id, is_active=True).all()
            digest_courses = []
            for course in courses:
                sessions = db.query(ClassSession).filter_by(course_id=course.id, status="closed").all()
                at_risk_count = 0
                total_pct_sum = 0.0
                total_records = 0

                for session in sessions:
                    records = db.query(AttendanceRecord).filter_by(session_id=session.id).all()
                    total = len(records)
                    if total == 0:
                        continue
                    attended = sum(1 for r in records if r.status in ("Present", "Late"))
                    total_pct_sum += attended / total * 100
                    total_records += 1

                avg_pct = round(total_pct_sum / total_records, 2) if total_records else 0.0
                if avg_pct < settings.MIN_ATTENDANCE_PERCENT:
                    at_risk_count += 1

                digest_courses.append({
                    "code": course.code,
                    "title": course.title,
                    "avg_attendance_pct": avg_pct,
                    "at_risk_count": at_risk_count,
                })

            await send_weekly_digest(
                lecturer_email=lecturer.email,
                lecturer_name=lecturer.full_name,
                digest={"courses": digest_courses},
            )
    except Exception as e:
        logger.error("Weekly digest job error: %s", e)
    finally:
        db.close()
