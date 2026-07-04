"""Notification service: email via aiosmtplib and SMS (stubbed in v1)."""
import logging
import aiosmtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

from backend.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


async def _send_email(to: str, subject: str, body_html: str) -> None:
    """Send an HTML email. Raises on failure."""
    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = settings.EMAIL_FROM
    msg["To"] = to
    msg.attach(MIMEText(body_html, "html"))

    try:
        await aiosmtplib.send(
            msg,
            hostname=settings.SMTP_HOST,
            port=settings.SMTP_PORT,
            username=settings.SMTP_USER or None,
            password=settings.SMTP_PASS or None,
            start_tls=True,
        )
        logger.info("Email sent to %s: %s", to, subject)
    except Exception as e:
        logger.error("Email send failed to %s: %s", to, e)
        raise


async def _send_sms(to_number: str, body: str) -> None:
    """Send an SMS. v1: stubbed — logs to console."""
    if settings.SMS_PROVIDER == "stub":
        logger.info("[SMS STUB] To: %s | Body: %s", to_number, body)
        return

    if settings.SMS_PROVIDER == "twilio":
        try:
            from twilio.rest import Client
            client = Client(settings.TWILIO_SID, settings.TWILIO_TOKEN)
            client.messages.create(body=body, from_=settings.TWILIO_FROM, to=to_number)
        except Exception as e:
            logger.error("Twilio SMS failed: %s", e)


async def send_post_session_confirmation(student_email: str, student_name: str, session_info: dict) -> None:
    """Triggered by attendance_service after session close.

    Sends each student their recorded status for the session.
    """
    status = session_info.get("status", "N/A")
    course = session_info.get("course_title", "your course")
    date = session_info.get("date", "")

    body = f"""
    <h2>Attendance Confirmation — {course}</h2>
    <p>Dear {student_name},</p>
    <p>Your attendance for the session on <strong>{date}</strong> has been recorded as:
    <strong>{status}</strong>.</p>
    <p>If you believe this is incorrect, please contact your lecturer.</p>
    <br><p>— AFRAS Attendance System</p>
    """
    await _send_email(student_email, f"Attendance Confirmation: {course}", body)


async def send_weekly_digest(lecturer_email: str, lecturer_name: str, digest: dict) -> None:
    """Runs every Monday 08:00 via APScheduler.

    Per lecturer: all courses, attendance summary, at-risk students flagged.
    """
    rows = ""
    for course in digest.get("courses", []):
        rows += f"""
        <tr>
          <td>{course['code']}</td>
          <td>{course['title']}</td>
          <td>{course['avg_attendance_pct']}%</td>
          <td>{course['at_risk_count']}</td>
        </tr>"""

    body = f"""
    <h2>Weekly Attendance Digest</h2>
    <p>Dear {lecturer_name},</p>
    <table border="1" cellpadding="6">
      <tr><th>Code</th><th>Course</th><th>Avg Attendance</th><th>At Risk</th></tr>
      {rows}
    </table>
    <br><p>— AFRAS Attendance System</p>
    """
    await _send_email(lecturer_email, "AFRAS Weekly Digest", body)


async def send_threshold_breach_alert(student_id: str, course_id: str, current_pct: float) -> None:
    """Triggered when cumulative attendance drops below MIN_ATTENDANCE_PERCENT.

    Sends email + SMS (stub) to student; email to lecturer and admin.
    In v1 we log a warning because we may not have email addresses at hand here.
    In production, look up emails from the DB.
    """
    logger.warning(
        "THRESHOLD BREACH: student=%s course=%s attendance=%.1f%% (threshold=%d%%)",
        student_id, course_id, current_pct, settings.MIN_ATTENDANCE_PERCENT,
    )
    # TODO: look up student.email and lecturer.email from DB and call _send_email
    # Stubbed here to avoid a circular DB dependency in the service layer.
