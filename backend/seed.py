"""Seed the database with predefined programs, lecturers, courses, students, and enrolments.

Run once at startup (idempotent — checks for existing lecturers before seeding).
"""
import logging
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy.orm import Session as DBSession

from backend.models.user import User
from backend.models.student import Student, CourseEnrolment
from backend.models.course import Course, SystemConfig
from backend.utils.auth import hash_password

logger = logging.getLogger(__name__)


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


PROGRAMS = [
    "Computer Engineering",
    "Electrical Engineering",
    "Civil Engineering",
]

LECTURERS = [
    {"username": "james.obi",     "full_name": "Prof. James Obi",      "email": "james.obi@university.edu",     "department": "Computer Engineering"},
    {"username": "sarah.ngozi",   "full_name": "Dr. Sarah Ngozi",      "email": "sarah.ngozi@university.edu",   "department": "Electrical Engineering"},
    {"username": "emmanuel.tabi", "full_name": "Prof. Emmanuel Tabi",  "email": "emmanuel.tabi@university.edu", "department": "Civil Engineering"},
    {"username": "ama.fouda",     "full_name": "Dr. Ama Fouda",        "email": "ama.fouda@university.edu",     "department": "Computer Engineering"},
    {"username": "roger.mbassi",  "full_name": "Prof. Roger Mbassi",   "email": "roger.mbassi@university.edu",  "department": "Electrical Engineering"},
]

COURSES_DEF = [
    {"code": "CE301", "title": "Data Structures and Algorithms", "department": "Computer Engineering",  "lecturer_idx": 0},
    {"code": "EE201", "title": "Circuit Analysis",               "department": "Electrical Engineering","lecturer_idx": 1},
    {"code": "CV101", "title": "Engineering Mechanics",          "department": "Civil Engineering",     "lecturer_idx": 2},
    {"code": "CE402", "title": "Software Engineering",           "department": "Computer Engineering",  "lecturer_idx": 3},
    {"code": "EE305", "title": "Digital Electronics",            "department": "Electrical Engineering","lecturer_idx": 4},
]

# Each programme → list of course codes the student is enrolled in
PROGRAM_COURSES: dict[str, list[str]] = {
    "Computer Engineering":  ["CE301", "CE402", "EE201"],
    "Electrical Engineering": ["EE201", "EE305", "CE301"],
    "Civil Engineering":     ["CV101", "CE402", "EE305"],
}

STUDENTS_DEF = [
    {"student_id": "21CE001", "full_name": "Alice Nkemdirim", "email": "alice.nkemdirim@student.edu", "programme": "Computer Engineering",  "year_of_study": 3},
    {"student_id": "21EE002", "full_name": "Bob Tchamba",     "email": "bob.tchamba@student.edu",     "programme": "Electrical Engineering", "year_of_study": 3},
    {"student_id": "21CV003", "full_name": "Carol Manga",     "email": "carol.manga@student.edu",     "programme": "Civil Engineering",      "year_of_study": 3},
    {"student_id": "21CE004", "full_name": "David Fon",       "email": "david.fon@student.edu",       "programme": "Computer Engineering",  "year_of_study": 3},
    {"student_id": "21EE005", "full_name": "Eve Mbarga",      "email": "eve.mbarga@student.edu",      "programme": "Electrical Engineering", "year_of_study": 3},
    {"student_id": "21CV006", "full_name": "Frank Ndi",       "email": "frank.ndi@student.edu",       "programme": "Civil Engineering",      "year_of_study": 3},
    {"student_id": "21CE007", "full_name": "Grace Biya",      "email": "grace.biya@student.edu",      "programme": "Computer Engineering",  "year_of_study": 2},
    {"student_id": "21EE008", "full_name": "Henry Abong",     "email": "henry.abong@student.edu",     "programme": "Electrical Engineering", "year_of_study": 2},
    {"student_id": "21CV009", "full_name": "Iris Fokou",      "email": "iris.fokou@student.edu",      "programme": "Civil Engineering",      "year_of_study": 2},
    {"student_id": "21CE010", "full_name": "James Eteki",     "email": "james.eteki@student.edu",     "programme": "Computer Engineering",  "year_of_study": 2},
]


def seed_database(db: DBSession) -> bool:
    """Populate the DB with predefined data. Returns True if seeding ran.

    Idempotent: skips if any lecturer accounts already exist.
    """
    if db.query(User).filter_by(role="lecturer").count() > 0:
        logger.info("Seed: data already present — skipping.")
        return False

    logger.info("Seed: populating predefined data...")

    # Admin (idempotent)
    if not db.query(User).filter_by(username="admin").first():
        db.add(User(
            id=str(uuid4()),
            username="admin",
            email="admin@university.edu",
            full_name="System Administrator",
            hashed_password=hash_password("admin123"),
            role="admin",
            is_active=True,
            created_at=_now(),
        ))
        db.flush()
        logger.info("Seed: admin created (password: admin123)")

    # Lecturers
    lecturer_ids: list[str] = []
    for lec in LECTURERS:
        u = User(
            id=str(uuid4()),
            username=lec["username"],
            email=lec["email"],
            full_name=lec["full_name"],
            hashed_password=hash_password("lecturer123"),
            role="lecturer",
            is_active=True,
            created_at=_now(),
        )
        db.add(u)
        db.flush()
        lecturer_ids.append(u.id)

    # Courses
    course_map: dict[str, str] = {}
    for cd in COURSES_DEF:
        c = Course(
            id=str(uuid4()),
            code=cd["code"],
            title=cd["title"],
            department=cd["department"],
            lecturer_id=lecturer_ids[cd["lecturer_idx"]],
            is_active=True,
            created_at=_now(),
        )
        db.add(c)
        db.flush()
        course_map[cd["code"]] = c.id

    # Students + linked User accounts + enrolments
    for sd in STUDENTS_DEF:
        u = User(
            id=str(uuid4()),
            username=sd["student_id"],
            email=sd["email"],
            full_name=sd["full_name"],
            hashed_password=hash_password(sd["student_id"]),
            role="student",
            is_active=True,
            created_at=_now(),
        )
        db.add(u)
        db.flush()

        s = Student(
            id=str(uuid4()),
            student_id=sd["student_id"],
            full_name=sd["full_name"],
            email=sd["email"],
            programme=sd["programme"],
            year_of_study=sd["year_of_study"],
            is_active=True,
            user_id=u.id,
            created_at=_now(),
        )
        db.add(s)
        db.flush()

        for code in PROGRAM_COURSES.get(sd["programme"], []):
            cid = course_map.get(code)
            if cid:
                db.add(CourseEnrolment(
                    id=str(uuid4()),
                    student_id=s.id,
                    course_id=cid,
                    enrolled_at=_now(),
                    is_active=True,
                ))

    db.commit()
    logger.info("Seed: complete — %d students, %d courses, %d lecturers.", len(STUDENTS_DEF), len(COURSES_DEF), len(LECTURERS))
    return True


DEFAULT_CONFIG = [
    ("recognition_threshold",   "0.40",  "Minimum cosine similarity score to confirm a face match"),
    ("grace_period_minutes",    "10",    "Minutes after session start within which arrivals are marked Present (not Late)"),
    ("min_attendance_percent",  "75",    "Minimum attendance percentage before a student is flagged at-risk"),
    ("frame_skip",              "3",     "Process every Nth frame during recognition (higher = faster, less accurate)"),
    ("min_consecutive_frames",  "15",    "Frames a student must appear in consecutively before attendance is confirmed"),
    ("camera_index",            "0",     "Camera device index — use Scan to find your USB camera (0 = built-in, 1/2/… = USB)"),
]


def seed_config(db: DBSession) -> None:
    """Ensure default SystemConfig rows exist. Safe to call on every startup."""
    for key, value, _ in DEFAULT_CONFIG:
        if not db.query(SystemConfig).filter_by(key=key).first():
            db.add(SystemConfig(key=key, value=value))
    db.commit()
