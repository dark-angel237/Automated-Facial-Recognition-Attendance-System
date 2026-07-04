from uuid import uuid4
from sqlalchemy import Column, String, Integer, DateTime
from backend.database import Base


class Session(Base):
    __tablename__ = "sessions"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    course_id = Column(String(36), nullable=False, index=True)
    lecturer_id = Column(String(36), nullable=False, index=True)
    lecturer_name = Column(String(200), nullable=True)
    scheduled_start = Column(DateTime, nullable=False)   # stored as UTC
    actual_start = Column(DateTime, nullable=True)
    actual_end = Column(DateTime, nullable=True)
    grace_period_minutes = Column(Integer, nullable=False, default=10)
    status = Column(String(20), nullable=False, default="pending")
    # status values: pending | active | closed
