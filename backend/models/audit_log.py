from uuid import uuid4
from sqlalchemy import Column, String, DateTime, Text
from backend.database import Base


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    actor_id = Column(String(36), nullable=False, index=True)
    actor_role = Column(String(20), nullable=False)
    action = Column(String(100), nullable=False)
    target_type = Column(String(50), nullable=True)   # e.g. "attendance_record", "student"
    target_id = Column(String(36), nullable=True)
    detail = Column(Text, nullable=True)              # JSON blob with before/after state
    ip_address = Column(String(50), nullable=True)
    created_at = Column(DateTime, nullable=False)
    # INSERT-ONLY — no update/delete methods exist on this model
