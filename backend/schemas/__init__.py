from __future__ import annotations
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, EmailStr


# ─── Auth ──────────────────────────────────────────────────────────────────────

class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class LoginRequest(BaseModel):
    username: str
    password: str


class StudentLoginRequest(BaseModel):
    matricule: str
    full_name: str


class RefreshRequest(BaseModel):
    refresh_token: str


# ─── User ──────────────────────────────────────────────────────────────────────

class UserCreate(BaseModel):
    username: str
    email: str
    full_name: str
    password: str
    role: str  # admin | lecturer | student


class UserOut(BaseModel):
    id: str
    username: str
    email: str
    full_name: str
    role: str
    is_active: bool
    created_at: datetime
    student_uuid: Optional[str] = None

    class Config:
        from_attributes = True


# ─── Student ───────────────────────────────────────────────────────────────────

class StudentCreate(BaseModel):
    student_id: str
    full_name: str
    email: Optional[str] = None
    programme: str
    year_of_study: int


class StudentUpdate(BaseModel):
    student_id: Optional[str] = None
    full_name: Optional[str] = None
    email: Optional[str] = None
    programme: Optional[str] = None
    year_of_study: Optional[int] = None
    is_active: Optional[bool] = None


class StudentOut(BaseModel):
    id: str
    student_id: str
    full_name: str
    email: Optional[str]
    programme: str
    year_of_study: int
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


class EnrolmentFinaliseResponse(BaseModel):
    student_uuid: str
    full_name: str
    frames_used: int
    message: str


class CaptureResponse(BaseModel):
    accepted: bool
    frame_count: int
    total_required: int
    reason: Optional[str] = None
    next_pose: Optional[str] = None


# ─── Course ────────────────────────────────────────────────────────────────────

class CourseCreate(BaseModel):
    code: str
    title: str
    department: Optional[str] = None
    lecturer_id: Optional[str] = None


class CourseUpdate(BaseModel):
    code: Optional[str] = None
    title: Optional[str] = None
    department: Optional[str] = None
    lecturer_id: Optional[str] = None
    is_active: Optional[bool] = None


class CourseOut(BaseModel):
    id: str
    code: str
    title: str
    department: Optional[str]
    lecturer_id: Optional[str]
    lecturer_name: Optional[str] = None
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


# ─── Session ───────────────────────────────────────────────────────────────────

class SessionCreate(BaseModel):
    course_id: str
    lecturer_name: Optional[str] = None
    scheduled_start: datetime
    grace_period_minutes: int = 10


class SessionUpdate(BaseModel):
    course_id: Optional[str] = None
    lecturer_name: Optional[str] = None
    scheduled_start: Optional[datetime] = None
    grace_period_minutes: Optional[int] = None
    status: Optional[str] = None


class SessionOut(BaseModel):
    id: str
    course_id: str
    course_code: Optional[str] = None
    course_title: Optional[str] = None
    lecturer_id: str
    lecturer_name: Optional[str] = None
    scheduled_start: datetime
    actual_start: Optional[datetime]
    actual_end: Optional[datetime]
    grace_period_minutes: int
    status: str

    class Config:
        from_attributes = True


# ─── Attendance ────────────────────────────────────────────────────────────────

class AttendanceOut(BaseModel):
    id: str
    student_id: str
    student_name: Optional[str] = None
    student_matricule: Optional[str] = None
    session_id: str
    course_id: str
    first_recognised_at: Optional[datetime]
    status: str
    similarity_score: Optional[float]
    manually_overridden: bool
    override_reason: Optional[str]
    override_by: Optional[str]
    override_at: Optional[datetime]

    class Config:
        from_attributes = True


class AttendanceOverride(BaseModel):
    status: str
    reason: str


# ─── Dashboard ─────────────────────────────────────────────────────────────────

class DashboardStats(BaseModel):
    total_students: int
    total_courses: int
    active_sessions: int
    sessions_today: int
    overall_attendance_pct: float


class StudentAttendanceSummary(BaseModel):
    course_id: str
    course_code: str
    course_title: str
    total_sessions: int
    attended: int
    late: int
    absent: int
    attendance_pct: float


# ─── Audit Log ─────────────────────────────────────────────────────────────────

class AuditLogOut(BaseModel):
    id: str
    actor_id: str
    actor_name: Optional[str] = None
    actor_role: str
    action: str
    target_type: Optional[str]
    target_id: Optional[str]
    detail: Optional[str]
    ip_address: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


# ─── System Config ─────────────────────────────────────────────────────────────

class ConfigUpdate(BaseModel):
    key: str
    value: str


class ConfigOut(BaseModel):
    key: str
    value: str
    updated_at: Optional[datetime]

    class Config:
        from_attributes = True


# ─── Timetable ─────────────────────────────────────────────────────────────────

class TimetableSlotOut(BaseModel):
    id: str
    day: str
    course_id: str
    course_code: Optional[str] = None
    course_title: Optional[str] = None
    lecturer_name: Optional[str] = None
    start_time: str   # HH:MM
    end_time: str     # HH:MM
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


class TimetableUploadResult(BaseModel):
    created_courses: int
    updated_courses: int
    created_lecturers: int
    created_slots: int
    errors: List[str]


# ─── Student bulk import ────────────────────────────────────────────────────────

class StudentUploadResult(BaseModel):
    created_students: int
    updated_students: int
    enrolled_courses: int
    skipped_enrolments: int
    errors: List[str]
