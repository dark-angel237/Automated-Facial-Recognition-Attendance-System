"""Attendance service: all business logic for recording and querying attendance."""
import asyncio
import logging
from datetime import datetime, timezone
from typing import Optional
from uuid import uuid4

from sqlalchemy.orm import Session as DBSession

from backend.models.attendance import AttendanceRecord
from backend.models.session import Session as ClassSession
from backend.models.student import Student, CourseEnrolment
from backend.models.audit_log import AuditLog
from backend.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def record_recognition(
    db: DBSession,
    student_id: str,
    session_id: str,
    similarity_score: float,
    recognised_at: datetime,
) -> Optional[AttendanceRecord]:
    """Write (or idempotently update) an attendance record from a recognition event.

    Rules:
    - If no record exists: create one with status Present or Late.
    - If a record exists: only update similarity_score if the new score is higher.
      Never change status or first_recognised_at.
    """
    session = db.query(ClassSession).filter_by(id=session_id).first()
    if not session:
        logger.warning("record_recognition: session %s not found.", session_id)
        return None

    existing = (
        db.query(AttendanceRecord)
        .filter_by(student_id=student_id, session_id=session_id)
        .first()
    )

    if existing:
        # Idempotent: only update score if better
        if similarity_score > (existing.similarity_score or 0):
            existing.similarity_score = similarity_score
            db.commit()
        return existing

    # Determine status
    deadline = session.scheduled_start + __import__("datetime").timedelta(
        minutes=session.grace_period_minutes
    )
    status = "Present" if recognised_at <= deadline else "Late"

    record = AttendanceRecord(
        id=str(uuid4()),
        student_id=student_id,
        session_id=session_id,
        course_id=session.course_id,
        first_recognised_at=recognised_at,
        status=status,
        similarity_score=similarity_score,
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    # Fire threshold-breach check asynchronously (non-blocking)
    asyncio.create_task(_check_threshold_breach(student_id, session.course_id, db))

    logger.info(
        "Attendance recorded: student=%s session=%s status=%s score=%.3f",
        student_id, session_id, status, similarity_score,
    )
    return record


def infer_absences(db: DBSession, session_id: str) -> int:
    """Insert Absent records for all enrolled students with no record for this session.

    Called by recognition/stop. Returns number of absent records inserted.
    """
    session = db.query(ClassSession).filter_by(id=session_id).first()
    if not session:
        return 0

    enrolled = (
        db.query(CourseEnrolment.student_id)
        .filter_by(course_id=session.course_id, is_active=True)
        .all()
    )
    enrolled_ids = {row.student_id for row in enrolled}

    attended = (
        db.query(AttendanceRecord.student_id)
        .filter_by(session_id=session_id)
        .all()
    )
    attended_ids = {row.student_id for row in attended}

    absent_ids = enrolled_ids - attended_ids
    absent_records = []
    for sid in absent_ids:
        record = AttendanceRecord(
            id=str(uuid4()),
            student_id=sid,
            session_id=session_id,
            course_id=session.course_id,
            status="Absent",
        )
        absent_records.append(record)

    if absent_records:
        db.bulk_save_objects(absent_records)
        db.commit()

    logger.info("Absence inference: session=%s inserted %d absent records.", session_id, len(absent_records))
    return len(absent_records)


def manual_override(
    db: DBSession,
    record_id: str,
    new_status: str,
    reason: str,
    override_by: str,
    actor_role: str,
) -> AttendanceRecord:
    """Override attendance status. The update and audit log are in one transaction."""
    record = db.query(AttendanceRecord).filter_by(id=record_id).first()
    if not record:
        raise ValueError(f"Attendance record {record_id} not found.")

    now = _now()
    old_status = record.status

    # Both writes in the same transaction
    record.status = new_status
    record.manually_overridden = True
    record.override_reason = reason
    record.override_by = override_by
    record.override_at = now

    log = AuditLog(
        id=str(uuid4()),
        actor_id=override_by,
        actor_role=actor_role,
        action="attendance_override",
        target_type="attendance_record",
        target_id=record_id,
        detail=f'{{"old_status": "{old_status}", "new_status": "{new_status}", "reason": "{reason}"}}',
        created_at=now,
    )
    db.add(log)
    db.commit()
    db.refresh(record)
    return record


def get_student_course_summary(db: DBSession, student_id: str, course_id: str) -> dict:
    """Return attendance totals and percentage for one student in one course."""
    records = (
        db.query(AttendanceRecord)
        .filter_by(student_id=student_id, course_id=course_id)
        .all()
    )
    total = len(records)
    present = sum(1 for r in records if r.status == "Present")
    late = sum(1 for r in records if r.status == "Late")
    absent = sum(1 for r in records if r.status == "Absent")
    pct = ((present + late) / total * 100) if total > 0 else 0.0
    return {
        "total_sessions": total,
        "attended": present,
        "late": late,
        "absent": absent,
        "attendance_pct": round(pct, 2),
    }


async def _check_threshold_breach(student_id: str, course_id: str, db: DBSession):
    """Check if attendance has dropped below MIN_ATTENDANCE_PERCENT.

    This runs as a background task after each attendance write.
    Import here to avoid circular dependency.
    """
    try:
        from backend.services.notification_service import send_threshold_breach_alert

        summary = get_student_course_summary(db, student_id, course_id)
        threshold = settings.MIN_ATTENDANCE_PERCENT
        if summary["total_sessions"] >= 3 and summary["attendance_pct"] < threshold:
            await send_threshold_breach_alert(student_id, course_id, summary["attendance_pct"])
    except Exception as e:
        logger.error("Threshold breach check error: %s", e)
