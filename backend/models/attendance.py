from uuid import uuid4
from sqlalchemy import Column, String, Float, Boolean, DateTime, Text, UniqueConstraint, ForeignKey
from backend.database import Base


class AttendanceRecord(Base):
    __tablename__ = "attendance_records"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    student_id = Column(String(36), ForeignKey("students.id"), nullable=False, index=True)
    session_id = Column(String(36), ForeignKey("sessions.id"), nullable=False, index=True)
    course_id = Column(String(36), nullable=False)
    first_recognised_at = Column(DateTime, nullable=True)
    status = Column(String(10), nullable=False)  # Present | Late | Absent
    similarity_score = Column(Float, nullable=True)
    manually_overridden = Column(Boolean, nullable=False, default=False)
    override_reason = Column(Text, nullable=True)
    override_by = Column(String(36), nullable=True)
    override_at = Column(DateTime, nullable=True)

    __table_args__ = (UniqueConstraint("student_id", "session_id"),)
