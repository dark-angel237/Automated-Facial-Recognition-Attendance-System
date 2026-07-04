"""Initial schema + audit_log immutability trigger.

Revision ID: 001_initial
Revises:
Create Date: 2026-01-01 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa

revision = "001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # All tables are auto-created by SQLAlchemy via Base.metadata.create_all,
    # but we define them here for Alembic tracking.

    op.create_table(
        "users",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("username", sa.String(100), unique=True, nullable=False),
        sa.Column("email", sa.String(200), unique=True, nullable=False),
        sa.Column("full_name", sa.String(200), nullable=False),
        sa.Column("hashed_password", sa.String(200), nullable=False),
        sa.Column("role", sa.String(20), nullable=False),
        sa.Column("is_active", sa.Boolean, nullable=False, default=True),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.Column("updated_at", sa.DateTime),
    )

    op.create_table(
        "refresh_tokens",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("token_hash", sa.String(200), unique=True, nullable=False),
        sa.Column("user_id", sa.String(36), nullable=False),
        sa.Column("expires_at", sa.DateTime, nullable=False),
        sa.Column("revoked", sa.Boolean, nullable=False, default=False),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )

    op.create_table(
        "students",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("student_id", sa.String(50), unique=True, nullable=False),
        sa.Column("full_name", sa.String(200), nullable=False),
        sa.Column("email", sa.String(200), unique=True),
        sa.Column("programme", sa.String(200), nullable=False),
        sa.Column("year_of_study", sa.Integer, nullable=False),
        sa.Column("is_active", sa.Boolean, nullable=False, default=True),
        sa.Column("user_id", sa.String(36)),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.Column("updated_at", sa.DateTime),
    )

    op.create_table(
        "student_embeddings",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("student_id", sa.String(36), nullable=False),
        sa.Column("embedding_blob", sa.LargeBinary, nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.Column("updated_at", sa.DateTime),
    )

    op.create_table(
        "courses",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("code", sa.String(20), unique=True, nullable=False),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("department", sa.String(200)),
        sa.Column("lecturer_id", sa.String(36)),
        sa.Column("is_active", sa.Boolean, nullable=False, default=True),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )

    op.create_table(
        "course_enrolments",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("student_id", sa.String(36), nullable=False),
        sa.Column("course_id", sa.String(36), nullable=False),
        sa.Column("enrolled_at", sa.DateTime, nullable=False),
        sa.Column("is_active", sa.Boolean, nullable=False, default=True),
    )

    op.create_table(
        "sessions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("course_id", sa.String(36), nullable=False),
        sa.Column("lecturer_id", sa.String(36), nullable=False),
        sa.Column("lecturer_name", sa.String(200)),
        sa.Column("scheduled_start", sa.DateTime, nullable=False),
        sa.Column("actual_start", sa.DateTime),
        sa.Column("actual_end", sa.DateTime),
        sa.Column("grace_period_minutes", sa.Integer, nullable=False, default=10),
        sa.Column("status", sa.String(20), nullable=False, default="pending"),
    )

    op.create_table(
        "attendance_records",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("student_id", sa.String(36), sa.ForeignKey("students.id"), nullable=False),
        sa.Column("session_id", sa.String(36), sa.ForeignKey("sessions.id"), nullable=False),
        sa.Column("course_id", sa.String(36), nullable=False),
        sa.Column("first_recognised_at", sa.DateTime),
        sa.Column("status", sa.String(10), nullable=False),
        sa.Column("similarity_score", sa.Float),
        sa.Column("manually_overridden", sa.Boolean, nullable=False, default=False),
        sa.Column("override_reason", sa.Text),
        sa.Column("override_by", sa.String(36)),
        sa.Column("override_at", sa.DateTime),
        sa.UniqueConstraint("student_id", "session_id"),
    )

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("actor_id", sa.String(36), nullable=False),
        sa.Column("actor_role", sa.String(20), nullable=False),
        sa.Column("action", sa.String(100), nullable=False),
        sa.Column("target_type", sa.String(50)),
        sa.Column("target_id", sa.String(36)),
        sa.Column("detail", sa.Text),
        sa.Column("ip_address", sa.String(50)),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )

    op.create_table(
        "system_config",
        sa.Column("key", sa.String(100), primary_key=True),
        sa.Column("value", sa.String(500), nullable=False),
        sa.Column("updated_by", sa.String(36)),
        sa.Column("updated_at", sa.DateTime),
    )

    # Insert default system config values
    op.execute("""
        INSERT INTO system_config (key, value) VALUES
        ('recognition_threshold', '0.70'),
        ('grace_period_minutes', '10'),
        ('min_attendance_percent', '75')
    """)

    # Immutability trigger for audit_logs
    op.execute("""
        CREATE TRIGGER prevent_audit_update
        BEFORE UPDATE ON audit_logs
        BEGIN SELECT RAISE(ABORT, 'audit_logs is immutable'); END;
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS prevent_audit_update")
    for table in ["system_config", "audit_logs", "attendance_records", "sessions",
                  "course_enrolments", "courses", "student_embeddings", "students",
                  "refresh_tokens", "users"]:
        op.drop_table(table)
