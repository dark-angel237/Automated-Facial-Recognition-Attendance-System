"""Dashboard: stats, session management, audit log, config, timetable."""
import csv
import io
import logging
from datetime import datetime, timezone, date
from uuid import uuid4
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from fastapi.responses import Response
from sqlalchemy.orm import Session as DBSession
from sqlalchemy import func

from backend.database import get_db
from backend.models.student import Student, CourseEnrolment
from backend.models.session import Session as ClassSession
from backend.models.attendance import AttendanceRecord
from backend.models.audit_log import AuditLog
from backend.models.course import SystemConfig, Course, TimetableSlot
from backend.schemas import (
    DashboardStats, SessionCreate, SessionOut, SessionUpdate, AuditLogOut, ConfigUpdate, ConfigOut,
    CourseCreate, CourseUpdate, CourseOut, StudentOut, StudentUpdate,
    TimetableSlotOut, TimetableUploadResult, StudentUploadResult,
)
from backend.utils.auth import get_current_user, require_role
from backend.models.user import User

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _session_out(session: ClassSession, course: Course | None = None) -> dict:
    return {
        "id": session.id,
        "course_id": session.course_id,
        "course_code": course.code if course else None,
        "course_title": course.title if course else None,
        "lecturer_id": session.lecturer_id,
        "lecturer_name": session.lecturer_name,
        "scheduled_start": session.scheduled_start,
        "actual_start": session.actual_start,
        "actual_end": session.actual_end,
        "grace_period_minutes": session.grace_period_minutes,
        "status": session.status,
    }


# ─── Admin Stats ───────────────────────────────────────────────────────────────

@router.get("/stats", response_model=DashboardStats)
def get_stats(
    db: DBSession = Depends(get_db),
    _user=Depends(require_role(["admin", "lecturer"])),
):
    total_students = db.query(func.count(Student.id)).scalar()
    total_courses = db.query(func.count(Course.id)).scalar()
    active_sessions = db.query(func.count(ClassSession.id)).filter_by(status="active").scalar()
    today_start = datetime.combine(date.today(), datetime.min.time())
    sessions_today = db.query(func.count(ClassSession.id)).filter(
        ClassSession.scheduled_start >= today_start
    ).scalar()

    # Overall attendance %
    total_records = db.query(func.count(AttendanceRecord.id)).scalar()
    if total_records:
        attended = db.query(func.count(AttendanceRecord.id)).filter(
            AttendanceRecord.status.in_(["Present", "Late"])
        ).scalar()
        overall_pct = round(attended / total_records * 100, 2)
    else:
        overall_pct = 0.0

    return DashboardStats(
        total_students=total_students,
        total_courses=total_courses,
        active_sessions=active_sessions,
        sessions_today=sessions_today,
        overall_attendance_pct=overall_pct,
    )


# ─── Attendance Trend ─────────────────────────────────────────────────────────

@router.get("/stats/attendance-trend")
def attendance_trend(
    days: int = 30,
    db: DBSession = Depends(get_db),
    _user=Depends(require_role(["admin", "lecturer"])),
):
    """Return per-session attendance % for the last N closed sessions, oldest first."""
    sessions = (
        db.query(ClassSession)
        .filter_by(status="closed")
        .order_by(ClassSession.scheduled_start.desc())
        .limit(days)
        .all()
    )
    sessions = list(reversed(sessions))  # oldest → newest for chart left-to-right

    result = []
    for sess in sessions:
        recs = (
            db.query(AttendanceRecord)
            .filter_by(session_id=sess.id)
            .all()
        )
        total = len(recs)
        attended = sum(1 for r in recs if r.status in ("Present", "Late"))
        pct = round(attended / total * 100, 1) if total else 0.0
        result.append({
            "date": sess.scheduled_start,
            "attendance": pct,
        })

    return result


# ─── Sessions ─────────────────────────────────────────────────────────────────

@router.post("/sessions", response_model=SessionOut)
def create_session(
    payload: SessionCreate,
    db: DBSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role not in ("admin", "lecturer"):
        raise HTTPException(status_code=403, detail="Not authorised.")
    course = db.query(Course).filter_by(id=payload.course_id, is_active=True).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found.")
    session = ClassSession(
        id=str(uuid4()),
        course_id=payload.course_id,
        lecturer_id=current_user.id,
        lecturer_name=payload.lecturer_name or current_user.full_name,
        scheduled_start=payload.scheduled_start,
        grace_period_minutes=payload.grace_period_minutes,
        status="pending",
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return _session_out(session, course)


@router.get("/sessions", response_model=list[SessionOut])
def list_sessions(
    course_id: Optional[str] = None,
    status: Optional[str] = None,
    db: DBSession = Depends(get_db),
    _user=Depends(require_role(["admin", "lecturer"])),
):
    q = db.query(ClassSession)
    if course_id:
        q = q.filter_by(course_id=course_id)
    if status:
        q = q.filter_by(status=status)
    sessions = q.order_by(ClassSession.scheduled_start.desc()).limit(100).all()
    course_ids = {session.course_id for session in sessions}
    courses = db.query(Course).filter(Course.id.in_(course_ids)).all() if course_ids else []
    course_by_id = {course.id: course for course in courses}
    return [_session_out(session, course_by_id.get(session.course_id)) for session in sessions]


@router.patch("/sessions/{session_id}", response_model=SessionOut)
def update_session(
    session_id: str,
    payload: SessionUpdate,
    db: DBSession = Depends(get_db),
    _user=Depends(require_role(["admin", "lecturer"])),
):
    session = db.query(ClassSession).filter_by(id=session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found.")

    data = payload.model_dump(exclude_unset=True)
    if "course_id" in data:
        course = db.query(Course).filter_by(id=data["course_id"], is_active=True).first()
        if not course:
            raise HTTPException(status_code=404, detail="Course not found.")
    valid_statuses = {"pending", "active", "closed"}
    if data.get("status") and data["status"] not in valid_statuses:
        raise HTTPException(status_code=422, detail=f"status must be one of {valid_statuses}")
    for key, value in data.items():
        setattr(session, key, value)
    db.commit()
    db.refresh(session)
    course = db.query(Course).filter_by(id=session.course_id).first()
    return _session_out(session, course)


@router.delete("/sessions/{session_id}")
def delete_session(
    session_id: str,
    db: DBSession = Depends(get_db),
    _user=Depends(require_role(["admin"])),
):
    session = db.query(ClassSession).filter_by(id=session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found.")
    # Must remove attendance records first — FK sessions.id → attendance_records.session_id
    # is enforced by PRAGMA foreign_keys=ON, so this prevents the constraint error.
    record_count = db.query(AttendanceRecord).filter_by(session_id=session_id).delete()
    db.delete(session)
    db.commit()
    return {"detail": "Session deleted.", "attendance_records_removed": record_count}


# ─── Courses ──────────────────────────────────────────────────────────────────

@router.post("/courses", response_model=CourseOut)
def create_course(
    payload: CourseCreate,
    db: DBSession = Depends(get_db),
    _user=Depends(require_role(["admin"])),
):
    course = Course(id=str(uuid4()), created_at=_now(), **payload.dict())
    db.add(course)
    db.commit()
    db.refresh(course)
    return _enrich_courses([course], db)[0]


@router.patch("/courses/{course_id}", response_model=CourseOut)
def update_course(
    course_id: str,
    payload: CourseUpdate,
    db: DBSession = Depends(get_db),
    _user=Depends(require_role(["admin"])),
):
    course = db.query(Course).filter_by(id=course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found.")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(course, key, value)
    db.commit()
    db.refresh(course)
    return _enrich_courses([course], db)[0]


@router.delete("/courses/{course_id}")
def delete_course(
    course_id: str,
    db: DBSession = Depends(get_db),
    _user=Depends(require_role(["admin"])),
):
    course = db.query(Course).filter_by(id=course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found.")
    db.delete(course)
    db.commit()
    return {"detail": "Course deleted."}


def _enrich_courses(courses: list, db: DBSession) -> list[dict]:
    """Join lecturer names onto a list of Course objects."""
    lecturer_ids = {c.lecturer_id for c in courses if c.lecturer_id}
    lecturer_map: dict[str, str] = {}
    if lecturer_ids:
        for u in db.query(User).filter(User.id.in_(lecturer_ids)).all():
            lecturer_map[u.id] = u.full_name
    return [
        {
            "id": c.id,
            "code": c.code,
            "title": c.title,
            "department": c.department,
            "lecturer_id": c.lecturer_id,
            "lecturer_name": lecturer_map.get(c.lecturer_id) if c.lecturer_id else None,
            "is_active": c.is_active,
            "created_at": c.created_at,
        }
        for c in courses
    ]


@router.get("/courses", response_model=list[CourseOut])
def list_courses(
    db: DBSession = Depends(get_db),
    current_user: User = Depends(require_role(["admin", "lecturer", "student"])),
):
    if current_user.role == "student":
        student = db.query(Student).filter_by(user_id=current_user.id, is_active=True).first()
        if not student:
            return []
        enrolled_course_ids = [
            row.course_id
            for row in db.query(CourseEnrolment.course_id).filter_by(student_id=student.id, is_active=True).all()
        ]
        if not enrolled_course_ids:
            return []
        courses = db.query(Course).filter(Course.id.in_(enrolled_course_ids), Course.is_active.is_(True)).all()
    else:
        courses = db.query(Course).filter_by(is_active=True).all()
    return _enrich_courses(courses, db)


@router.get("/lecturers")
def list_lecturers(
    db: DBSession = Depends(get_db),
    _user=Depends(require_role(["admin", "lecturer"])),
):
    """Return id + full_name for all active lecturer accounts."""
    return [
        {"id": u.id, "full_name": u.full_name}
        for u in db.query(User).filter_by(role="lecturer", is_active=True).order_by(User.full_name).all()
    ]


_STUDENT_CSV_TEMPLATE = (
    "student_id,full_name,email,programme,year_of_study,course_codes\n"
    "21CE001,John Doe,john.doe@university.edu,Computer Engineering,2,CE301;EE201;CV101\n"
    "21CE002,Jane Smith,jane.smith@university.edu,Electrical Engineering,3,EE201;EE305\n"
    "21CV003,Alice Brown,,Civil Engineering,1,CV101\n"
    "21EE004,Bob Nkomo,b.nkomo@university.edu,Electrical Engineering,2,\n"
)


@router.get("/students/template")
def download_students_template_route():
    """Return a ready-to-fill CSV template for bulk student import."""
    return Response(
        content=_STUDENT_CSV_TEMPLATE,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=students_template.csv"},
    )


@router.get("/students", response_model=list[StudentOut])
def list_students(
    db: DBSession = Depends(get_db),
    _user=Depends(require_role(["admin", "lecturer"])),
):
    """List all enrolled students."""
    return db.query(Student).order_by(Student.created_at.desc()).all()


@router.patch("/students/{student_id}", response_model=StudentOut)
def update_student(
    student_id: str,
    payload: StudentUpdate,
    db: DBSession = Depends(get_db),
    _user=Depends(require_role(["admin", "lecturer"])),
):
    student = db.query(Student).filter_by(id=student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found.")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(student, key, value)
    student.updated_at = _now()
    db.commit()
    db.refresh(student)
    return student


@router.delete("/students/{student_id}")
def delete_student(
    student_id: str,
    db: DBSession = Depends(get_db),
    _user=Depends(require_role(["admin"])),
):
    student = db.query(Student).filter_by(id=student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found.")
    db.delete(student)
    db.commit()
    return {"detail": "Student deleted."}


# ─── Student bulk import ───────────────────────────────────────────────────────

@router.post("/students/upload", response_model=StudentUploadResult)
async def upload_students(
    file: UploadFile = File(...),
    db: DBSession = Depends(get_db),
    current_user: User = Depends(require_role(["admin"])),
):
    """Parse a CSV and bulk-create or update students, then enrol them in courses.

    Required columns : student_id, full_name, programme
    Optional columns : email, year_of_study, course_codes

    course_codes is a semicolon-separated list of course codes, e.g. ``CE301;EE201``.

    Rules
    -----
    - Existing students (matched by student_id) are updated in place.
    - Existing enrolments are never removed — only new ones are added.
    - A blank email cell is stored as NULL; duplicate emails are skipped with a warning.
    - ``year_of_study`` defaults to 1 when the cell is blank or non-numeric.
    - Unknown course codes are logged as errors but do not abort the import.
    - Face-recognition data still needs to be captured via the Enrolment Wizard.
    """
    content = await file.read()
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(422, detail="File must be UTF-8 encoded.")

    reader = csv.DictReader(io.StringIO(text))
    rows = list(reader)
    if not rows:
        raise HTTPException(422, detail="CSV file is empty.")

    fieldnames = set(reader.fieldnames or [])
    required_cols = {"student_id", "full_name", "programme"}
    missing_cols = required_cols - fieldnames
    if missing_cols:
        raise HTTPException(
            422,
            detail=f"Missing required CSV columns: {', '.join(sorted(missing_cols))}. "
                   "Download the template for the expected format.",
        )

    created_students = 0
    updated_students = 0
    enrolled_courses = 0
    skipped_enrolments = 0
    errors: list[str] = []

    # Pre-load course code → id map to avoid N+1 queries
    course_map = {c.code: c for c in db.query(Course).filter_by(is_active=True).all()}

    for i, row in enumerate(rows, start=2):
        matricule = (row.get("student_id") or "").strip()
        if not matricule:
            errors.append(f"Row {i}: student_id is empty — skipped")
            continue

        full_name = (row.get("full_name") or "").strip()
        if not full_name:
            errors.append(f"Row {i} ({matricule}): full_name is empty — skipped")
            continue

        programme = (row.get("programme") or "").strip()
        if not programme:
            errors.append(f"Row {i} ({matricule}): programme is empty — skipped")
            continue

        raw_year = (row.get("year_of_study") or "").strip()
        try:
            year = int(raw_year) if raw_year else 1
        except ValueError:
            year = 1

        raw_email = (row.get("email") or "").strip() or None

        # ── Create or update student ───────────────────────────────────────────
        student = db.query(Student).filter_by(student_id=matricule).first()
        if student:
            student.full_name = full_name
            student.programme = programme
            student.year_of_study = year
            student.is_active = True
            student.updated_at = _now()
            if raw_email:
                clash = db.query(Student).filter(
                    Student.email == raw_email,
                    Student.id != student.id,
                ).first()
                if clash:
                    errors.append(
                        f"Row {i} ({matricule}): email '{raw_email}' already used by "
                        f"another student ({clash.student_id}) — email not updated"
                    )
                else:
                    student.email = raw_email
            updated_students += 1
        else:
            if raw_email:
                clash = db.query(Student).filter_by(email=raw_email).first()
                if clash:
                    errors.append(
                        f"Row {i} ({matricule}): email '{raw_email}' already used by "
                        f"another student ({clash.student_id}) — importing without email"
                    )
                    raw_email = None

            student = Student(
                id=str(uuid4()),
                student_id=matricule,
                full_name=full_name,
                email=raw_email,
                programme=programme,
                year_of_study=year,
                is_active=True,
                created_at=_now(),
            )
            db.add(student)
            created_students += 1

        db.flush()  # ensure student.id is available

        # ── Course enrolments ─────────────────────────────────────────────────
        raw_codes = (row.get("course_codes") or "").strip()
        if not raw_codes:
            continue

        for code in [c.strip().upper() for c in raw_codes.split(";") if c.strip()]:
            course = course_map.get(code)
            if not course:
                errors.append(
                    f"Row {i} ({matricule}): course '{code}' not found in the system — "
                    "create it first or upload a timetable CSV"
                )
                continue

            existing_enrolment = db.query(CourseEnrolment).filter_by(
                student_id=student.id, course_id=course.id,
            ).first()
            if existing_enrolment:
                if not existing_enrolment.is_active:
                    existing_enrolment.is_active = True
                    existing_enrolment.enrolled_at = _now()
                    enrolled_courses += 1
                else:
                    skipped_enrolments += 1
            else:
                db.add(CourseEnrolment(
                    id=str(uuid4()),
                    student_id=student.id,
                    course_id=course.id,
                    enrolled_at=_now(),
                    is_active=True,
                ))
                enrolled_courses += 1

    db.commit()

    return StudentUploadResult(
        created_students=created_students,
        updated_students=updated_students,
        enrolled_courses=enrolled_courses,
        skipped_enrolments=skipped_enrolments,
        errors=errors,
    )


# ─── Audit Log ─────────────────────────────────────────────────────────────────

@router.get("/audit-log", response_model=list[AuditLogOut])
def get_audit_log(
    actor_id: Optional[str] = None,
    action: Optional[str] = None,
    from_date: Optional[datetime] = None,
    to_date: Optional[datetime] = None,
    page: int = 1,
    page_size: int = 50,
    db: DBSession = Depends(get_db),
    _user=Depends(require_role(["admin"])),
):
    from backend.models.user import User as UserModel
    q = db.query(AuditLog)
    if actor_id:
        q = q.filter_by(actor_id=actor_id)
    if action:
        q = q.filter_by(action=action)
    if from_date:
        q = q.filter(AuditLog.created_at >= from_date)
    if to_date:
        q = q.filter(AuditLog.created_at <= to_date)
    offset = (page - 1) * page_size
    entries = q.order_by(AuditLog.created_at.desc()).offset(offset).limit(page_size).all()

    # Resolve actor UUIDs → full names in one query
    actor_ids = list({e.actor_id for e in entries})
    name_map = {
        u.id: u.full_name
        for u in db.query(UserModel).filter(UserModel.id.in_(actor_ids)).all()
    }

    return [
        AuditLogOut(
            id=e.id,
            actor_id=e.actor_id,
            actor_name=name_map.get(e.actor_id),
            actor_role=e.actor_role,
            action=e.action,
            target_type=e.target_type,
            target_id=e.target_id,
            detail=e.detail,
            ip_address=e.ip_address,
            created_at=e.created_at,
        )
        for e in entries
    ]


# ─── System Config ─────────────────────────────────────────────────────────────

@router.get("/config", response_model=list[ConfigOut])
def get_config(db: DBSession = Depends(get_db), _user=Depends(require_role(["admin"]))):
    return db.query(SystemConfig).all()


@router.put("/config", response_model=ConfigOut)
def update_config(
    payload: ConfigUpdate,
    db: DBSession = Depends(get_db),
    current_user: User = Depends(require_role(["admin"])),
):
    cfg = db.query(SystemConfig).filter_by(key=payload.key).first()
    if cfg:
        cfg.value = payload.value
        cfg.updated_by = current_user.id
        cfg.updated_at = _now()
    else:
        cfg = SystemConfig(key=payload.key, value=payload.value, updated_by=current_user.id, updated_at=_now())
        db.add(cfg)
    db.commit()
    db.refresh(cfg)

    # Release camera immediately so the next session picks up the new index
    if payload.key == "camera_index":
        from backend.camera.stream import release_camera
        release_camera()

    return cfg


@router.get("/cameras")
def list_cameras(_user=Depends(require_role(["admin"]))):
    """Scan camera indices 0–5 and return those that open successfully."""
    from backend.camera.stream import scan_cameras
    return scan_cameras()


# ─── Student roster ────────────────────────────────────────────────────────────

@router.post("/courses/{course_id}/enrol/{student_id}")
def enrol_student(
    course_id: str,
    student_id: str,
    db: DBSession = Depends(get_db),
    _user=Depends(require_role(["admin"])),
):
    existing = db.query(CourseEnrolment).filter_by(student_id=student_id, course_id=course_id, is_active=True).first()
    if existing:
        raise HTTPException(status_code=409, detail="Student already enrolled in this course.")
    enrolment = CourseEnrolment(id=str(uuid4()), student_id=student_id, course_id=course_id, enrolled_at=_now())
    db.add(enrolment)
    db.commit()
    return {"detail": "Enrolled."}


@router.delete("/test-delete")
def test_delete():
    return {"detail": "DELETE works!"}


# ─── Timetable ─────────────────────────────────────────────────────────────────

_CSV_TEMPLATE = (
    "day,course_code,course_title,department,start_time,end_time,"
    "lecturer_username,lecturer_name,lecturer_email\n"
    "mon,CS101,Introduction to Programming,Computer Science,08:00,09:30,"
    "jane.smith,Dr. Jane Smith,jane.smith@university.edu\n"
    "mon,MATH201,Calculus I,Mathematics,10:00,11:30,"
    "bob.jones,Prof. Bob Jones,bob.jones@university.edu\n"
    "tue,CS101,Introduction to Programming,Computer Science,10:00,11:30,"
    "jane.smith,Dr. Jane Smith,jane.smith@university.edu\n"
    "wed,PHYS101,Physics I,Physics,08:00,09:30,,,\n"
    "thu,MATH201,Calculus I,Mathematics,14:00,15:30,"
    "bob.jones,Prof. Bob Jones,bob.jones@university.edu\n"
    "fri,CS101,Introduction to Programming,Computer Science,08:00,09:30,"
    "jane.smith,Dr. Jane Smith,jane.smith@university.edu\n"
)

_VALID_DAYS = {"mon", "tue", "wed", "thu", "fri", "sat", "sun"}


@router.get("/timetable/template")
def download_timetable_template():
    """Return a ready-to-fill CSV template showing the required column layout."""
    return Response(
        content=_CSV_TEMPLATE,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=timetable_template.csv"},
    )


@router.get("/timetable", response_model=list[TimetableSlotOut])
def list_timetable(
    db: DBSession = Depends(get_db),
    _user=Depends(require_role(["admin"])),
):
    """Return all active timetable slots enriched with course and lecturer info."""
    slots = (
        db.query(TimetableSlot)
        .filter_by(is_active=True)
        .order_by(TimetableSlot.day, TimetableSlot.start_hour, TimetableSlot.start_minute)
        .all()
    )
    course_ids = {s.course_id for s in slots}
    courses = (
        {c.id: c for c in db.query(Course).filter(Course.id.in_(course_ids)).all()}
        if course_ids else {}
    )
    lecturer_ids = {c.lecturer_id for c in courses.values() if c.lecturer_id}
    lecturers = (
        {u.id: u for u in db.query(User).filter(User.id.in_(lecturer_ids)).all()}
        if lecturer_ids else {}
    )

    result = []
    for slot in slots:
        course = courses.get(slot.course_id)
        lecturer = lecturers.get(course.lecturer_id) if course and course.lecturer_id else None
        result.append(TimetableSlotOut(
            id=slot.id,
            day=slot.day,
            course_id=slot.course_id,
            course_code=course.code if course else None,
            course_title=course.title if course else None,
            lecturer_name=lecturer.full_name if lecturer else None,
            start_time=f"{slot.start_hour:02d}:{slot.start_minute:02d}",
            end_time=f"{slot.end_hour:02d}:{slot.end_minute:02d}",
            is_active=slot.is_active,
            created_at=slot.created_at,
        ))
    return result


@router.post("/timetable/upload", response_model=TimetableUploadResult)
async def upload_timetable(
    file: UploadFile = File(...),
    db: DBSession = Depends(get_db),
    current_user: User = Depends(require_role(["admin"])),
):
    """Parse an uploaded CSV and replace the current timetable.

    Required columns: day, course_code, course_title, start_time, end_time
    Optional columns: department, lecturer_username, lecturer_name, lecturer_email

    Rules
    -----
    - Existing courses are updated (title / department) or created.
    - Lecturers are matched by *username*. When a username is not found in the
      database and *both* lecturer_name and lecturer_email are supplied, a new
      lecturer account is created (default password = their username).
    - All previous timetable slots are replaced.
    - The live APScheduler is updated immediately — no restart required.
    """
    content = await file.read()
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(422, detail="File must be UTF-8 encoded.")

    reader = csv.DictReader(io.StringIO(text))
    rows = list(reader)
    if not rows:
        raise HTTPException(422, detail="CSV file is empty.")

    fieldnames = set(reader.fieldnames or [])
    required_cols = {"day", "course_code", "course_title", "start_time", "end_time"}
    missing_cols = required_cols - fieldnames
    if missing_cols:
        raise HTTPException(
            422,
            detail=f"Missing required CSV columns: {', '.join(sorted(missing_cols))}. "
                   f"Download the template for the expected format.",
        )

    created_courses = 0
    updated_courses = 0
    created_lecturers = 0
    new_slots: list[tuple] = []
    errors: list[str] = []
    seen_codes: dict[str, Course] = {}

    for i, row in enumerate(rows, start=2):  # row 1 = header
        day = (row.get("day") or "").strip().lower()
        if day not in _VALID_DAYS:
            errors.append(f"Row {i}: invalid day '{day}' — expected one of {sorted(_VALID_DAYS)}")
            continue

        code = (row.get("course_code") or "").strip().upper()
        if not code:
            errors.append(f"Row {i}: course_code is empty")
            continue

        title = (row.get("course_title") or "").strip()
        if not title:
            errors.append(f"Row {i} ({code}): course_title is empty")
            continue

        try:
            sh, sm = map(int, row["start_time"].strip().split(":"))
            eh, em = map(int, row["end_time"].strip().split(":"))
        except (ValueError, AttributeError):
            errors.append(f"Row {i} ({code}): invalid time format — expected HH:MM (e.g. 08:00)")
            continue

        if not (0 <= sh <= 23 and 0 <= sm <= 59 and 0 <= eh <= 23 and 0 <= em <= 59):
            errors.append(f"Row {i} ({code}): time values out of valid range")
            continue

        # ── Course ────────────────────────────────────────────────────────────
        if code not in seen_codes:
            course = db.query(Course).filter_by(code=code).first()
            dept = (row.get("department") or "").strip() or None
            if course:
                course.title = title
                if dept:
                    course.department = dept
                course.is_active = True
                updated_courses += 1
            else:
                course = Course(
                    id=str(uuid4()),
                    code=code,
                    title=title,
                    department=dept,
                    is_active=True,
                    created_at=_now(),
                )
                db.add(course)
                created_courses += 1
            seen_codes[code] = course
        else:
            course = seen_codes[code]

        # ── Lecturer ──────────────────────────────────────────────────────────
        lecturer_username = (row.get("lecturer_username") or "").strip()
        if lecturer_username:
            lecturer = db.query(User).filter_by(username=lecturer_username).first()
            if not lecturer:
                lname = (row.get("lecturer_name") or "").strip()
                lemail = (row.get("lecturer_email") or "").strip()
                if lname and lemail:
                    from backend.utils.auth import hash_password
                    lecturer = User(
                        id=str(uuid4()),
                        username=lecturer_username,
                        email=lemail,
                        full_name=lname,
                        hashed_password=hash_password(lecturer_username),
                        role="lecturer",
                        is_active=True,
                        created_at=_now(),
                        updated_at=_now(),
                    )
                    db.add(lecturer)
                    created_lecturers += 1
                else:
                    errors.append(
                        f"Row {i}: lecturer '{lecturer_username}' not found in DB; "
                        "provide lecturer_name and lecturer_email to auto-create."
                    )
                    lecturer = None
            if lecturer:
                course.lecturer_id = lecturer.id

        new_slots.append((day, code, sh, sm, eh, em))

    if not new_slots:
        raise HTTPException(
            422,
            detail=f"No valid rows found. Errors: {'; '.join(errors[:5])}",
        )

    # ── Flush courses + lecturers so IDs are available ────────────────────────
    db.flush()

    # ── Replace all existing slots ────────────────────────────────────────────
    db.query(TimetableSlot).delete()

    for day, code, sh, sm, eh, em in new_slots:
        course = seen_codes[code]
        db.add(TimetableSlot(
            id=str(uuid4()),
            day=day,
            course_id=course.id,
            start_hour=sh,
            start_minute=sm,
            end_hour=eh,
            end_minute=em,
            is_active=True,
            created_at=_now(),
        ))

    db.commit()

    # ── Hot-reload the scheduler without a restart ────────────────────────────
    try:
        from backend.scheduler.scheduler import scheduler
        from backend.scheduler.timetable import reload_timetable_jobs
        reload_timetable_jobs(scheduler)
    except Exception as exc:
        logger.warning("Timetable upload: scheduler reload failed: %s", exc)

    return TimetableUploadResult(
        created_courses=created_courses,
        updated_courses=updated_courses,
        created_lecturers=created_lecturers,
        created_slots=len(new_slots),
        errors=errors,
    )
