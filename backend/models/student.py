from uuid import uuid4
from sqlalchemy import Column, String, Integer, DateTime, Boolean, Text, LargeBinary
from backend.database import Base


class Student(Base):
    __tablename__ = "students"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    student_id = Column(String(50), unique=True, nullable=False, index=True)
    full_name = Column(String(200), nullable=False)
    email = Column(String(200), unique=True, nullable=True)
    programme = Column(String(200), nullable=False)
    year_of_study = Column(Integer, nullable=False)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False)
    updated_at = Column(DateTime, nullable=True)

    # User account link (optional; students can log in)
    user_id = Column(String(36), nullable=True)


class StudentEmbedding(Base):
    __tablename__ = "student_embeddings"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    student_id = Column(String(36), nullable=False, index=True)
    embedding_blob = Column(LargeBinary, nullable=False)  # AES-256 encrypted 512-d float32 array
    created_at = Column(DateTime, nullable=False)
    updated_at = Column(DateTime, nullable=True)


class CourseEnrolment(Base):
    """Maps students to courses (roster)."""
    __tablename__ = "course_enrolments"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    student_id = Column(String(36), nullable=False, index=True)
    course_id = Column(String(36), nullable=False, index=True)
    enrolled_at = Column(DateTime, nullable=False)
    is_active = Column(Boolean, nullable=False, default=True)
