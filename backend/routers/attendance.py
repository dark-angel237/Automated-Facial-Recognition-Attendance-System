"""Attendance CRUD and override endpoints."""
import logging
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session as DBSession

from backend.database import get_db
from backend.models.attendance import AttendanceRecord
from backend.models.session import Session as ClassSession
from backend.models.course import Course
from backend.schemas import AttendanceOut, AttendanceOverride
from backend.services.attendance_service import manual_override, get_student_course_summary
from backend.utils.auth import get_current_user, require_role
from backend.models.user import User
from backend.models.student import Student

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/attendance", tags=["Attendance"])


def _student_profile_for_user(db: DBSession, user: User) -> Student:
    student = db.query(Student).filter_by(user_id=user.id, is_active=True).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student profile not linked to this account.")
    return student


def _enrich_records(records: list, db: DBSession) -> list[dict]:
    """Join Student table to add student_name and student_matricule."""
    student_ids = {r.student_id for r in records}
    student_map: dict[str, Student] = {}
    if student_ids:
        for s in db.query(Student).filter(Student.id.in_(student_ids)).all():
            student_map[s.id] = s
    result = []
    for r in records:
        s = student_map.get(r.student_id)
        result.append({
            "id": r.id,
            "student_id": r.student_id,
            "student_name": s.full_name if s else None,
            "student_matricule": s.student_id if s else None,
            "session_id": r.session_id,
            "course_id": r.course_id,
            "first_recognised_at": r.first_recognised_at,
            "status": r.status,
            "similarity_score": r.similarity_score,
            "manually_overridden": r.manually_overridden,
            "override_reason": r.override_reason,
            "override_by": r.override_by,
            "override_at": r.override_at,
        })
    return result


@router.get("/{session_id}", response_model=list[AttendanceOut])
def get_session_attendance(
    session_id: str,
    status: Optional[str] = Query(None, description="Filter by status: Present|Late|Absent"),
    db: DBSession = Depends(get_db),
    _user=Depends(require_role(["admin", "lecturer"])),
):
    q = db.query(AttendanceRecord).filter_by(session_id=session_id)
    if status:
        q = q.filter_by(status=status)
    return _enrich_records(q.all(), db)


@router.patch("/{record_id}", response_model=AttendanceOut)
def override_attendance(
    record_id: str,
    payload: AttendanceOverride,
    db: DBSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Manual status override. Update + audit log in one transaction."""
    if current_user.role not in ("admin", "lecturer"):
        raise HTTPException(status_code=403, detail="Not authorised to override attendance.")

    valid_statuses = {"Present", "Late", "Absent"}
    if payload.status not in valid_statuses:
        raise HTTPException(status_code=422, detail=f"status must be one of {valid_statuses}")
    if not payload.reason.strip():
        raise HTTPException(status_code=422, detail="Override reason is required.")

    try:
        record = manual_override(
            db,
            record_id=record_id,
            new_status=payload.status,
            reason=payload.reason,
            override_by=current_user.id,
            actor_role=current_user.role,
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

    return record


@router.get("/student/me/course/{course_id}/summary")
def my_course_summary(
    course_id: str,
    db: DBSession = Depends(get_db),
    current_user: User = Depends(require_role(["student"])),
):
    student = _student_profile_for_user(db, current_user)
    return get_student_course_summary(db, student.id, course_id)


@router.get("/student/me/all")
def my_attendance(
    db: DBSession = Depends(get_db),
    current_user: User = Depends(require_role(["student"])),
):
    student = _student_profile_for_user(db, current_user)
    records = (
        db.query(AttendanceRecord)
        .filter_by(student_id=student.id)
        .order_by(AttendanceRecord.first_recognised_at.desc())
        .all()
    )

    # Enrich with session + course info
    session_ids = {r.session_id for r in records}
    sessions_map: dict[str, ClassSession] = {}
    if session_ids:
        for s in db.query(ClassSession).filter(ClassSession.id.in_(session_ids)).all():
            sessions_map[s.id] = s

    course_ids = {s.course_id for s in sessions_map.values()}
    courses_map: dict[str, Course] = {}
    if course_ids:
        for c in db.query(Course).filter(Course.id.in_(course_ids)).all():
            courses_map[c.id] = c

    result = []
    for r in records:
        sess = sessions_map.get(r.session_id)
        course = courses_map.get(sess.course_id) if sess else None
        result.append({
            "id": r.id,
            "session_id": r.session_id,
            "course_id": r.course_id,
            "status": r.status,
            "first_recognised_at": r.first_recognised_at,
            "similarity_score": r.similarity_score,
            "manually_overridden": r.manually_overridden,
            "override_reason": r.override_reason,
            "override_by": r.override_by,
            "override_at": r.override_at,
            # Enriched
            "course_code": course.code if course else None,
            "course_title": course.title if course else None,
            "lecturer_name": sess.lecturer_name if sess else None,
            "session_start": sess.scheduled_start if sess else None,
        })
    return result


@router.get("/student/{student_id}/course/{course_id}/summary")
def student_course_summary(
    student_id: str,
    course_id: str,
    db: DBSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role == "student":
        student = _student_profile_for_user(db, current_user)
        if student.id != student_id:
            raise HTTPException(status_code=403, detail="Students may only view their own attendance.")
    elif current_user.role not in ("admin", "lecturer"):
        raise HTTPException(status_code=403, detail="Not authorised.")
    return get_student_course_summary(db, student_id, course_id)


@router.get("/student/{student_id}/all")
def student_all_attendance(
    student_id: str,
    db: DBSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Full attendance log for a student across all courses (student sees own data only)."""
    if current_user.role == "student" and current_user.id != student_id:
        raise HTTPException(status_code=403, detail="Students may only view their own attendance.")
    records = db.query(AttendanceRecord).filter_by(student_id=student_id).order_by(
        AttendanceRecord.first_recognised_at.desc()
    ).all()
    return records
