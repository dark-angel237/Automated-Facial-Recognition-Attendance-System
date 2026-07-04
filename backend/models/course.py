from uuid import uuid4
from sqlalchemy import Column, String, DateTime, Boolean, Integer
from backend.database import Base


class SystemConfig(Base):
    """Key-value store for runtime-configurable system parameters."""
    __tablename__ = "system_config"

    key = Column(String(100), primary_key=True)
    value = Column(String(500), nullable=False)
    updated_by = Column(String(36), nullable=True)
    updated_at = Column(DateTime, nullable=True)


class Course(Base):
    __tablename__ = "courses"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    code = Column(String(20), unique=True, nullable=False)
    title = Column(String(300), nullable=False)
    department = Column(String(200), nullable=True)
    lecturer_id = Column(String(36), nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False)


class TimetableSlot(Base):
    """One recurring weekly class slot: day + course + start/end times."""
    __tablename__ = "timetable_slots"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    day = Column(String(3), nullable=False)         # mon/tue/wed/thu/fri/sat/sun
    course_id = Column(String(36), nullable=False)  # references courses.id
    start_hour = Column(Integer, nullable=False)
    start_minute = Column(Integer, nullable=False)
    end_hour = Column(Integer, nullable=False)
    end_minute = Column(Integer, nullable=False)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False)
