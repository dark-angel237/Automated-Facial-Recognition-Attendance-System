"""Report generation: CSV and PDF exports for session/course/at-risk.
Also exposes session video recording endpoints.
"""
import csv
import io
import logging
import os
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse, FileResponse
from sqlalchemy.orm import Session as DBSession

from backend.database import get_db
from backend.models.attendance import AttendanceRecord
from backend.models.session import Session as ClassSession
from backend.models.student import Student, CourseEnrolment
from backend.models.audit_log import AuditLog
from backend.models.course import Course
from backend.utils.auth import get_current_user, require_role
from backend.models.user import User
from uuid import uuid4
from datetime import timezone

RECORDINGS_DIR = "data/recordings"

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/reports", tags=["Reports"])


def _now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _csv_response(rows: list[dict], filename: str) -> StreamingResponse:
    if not rows:
        raise HTTPException(status_code=404, detail="No data to export.")
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _pdf_bytes_from_rows(title: str, subtitle: str, headings: list[str], rows: list[list]) -> bytes:
    """Generate a PDF from tabular data using reportlab (pure Python, no system deps)."""
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib import colors
    from reportlab.lib.units import cm

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=landscape(A4),
        leftMargin=1.5 * cm, rightMargin=1.5 * cm,
        topMargin=1.5 * cm, bottomMargin=1.5 * cm,
    )
    styles = getSampleStyleSheet()

    # Status colour map
    status_colors = {
        "Present": colors.HexColor("#D1FAE5"),
        "Late":    colors.HexColor("#FEF3C7"),
        "Absent":  colors.HexColor("#FEE2E2"),
    }

    elements = [
        Paragraph(title, styles["Title"]),
        Spacer(1, 0.3 * cm),
        Paragraph(subtitle, styles["Normal"]),
        Spacer(1, 0.5 * cm),
    ]

    table_data = [headings] + rows
    col_count = len(headings)
    col_width = (landscape(A4)[0] - 3 * cm) / col_count

    tbl = Table(table_data, colWidths=[col_width] * col_count, repeatRows=1)

    # Base style
    style = [
        ("BACKGROUND",  (0, 0), (-1, 0),  colors.HexColor("#1E1B2E")),
        ("TEXTCOLOR",   (0, 0), (-1, 0),  colors.white),
        ("FONTNAME",    (0, 0), (-1, 0),  "Helvetica-Bold"),
        ("FONTSIZE",    (0, 0), (-1, 0),  9),
        ("ALIGN",       (0, 0), (-1, -1), "LEFT"),
        ("FONTNAME",    (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE",    (0, 1), (-1, -1), 8),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F7F6FB")]),
        ("GRID",        (0, 0), (-1, -1), 0.4, colors.HexColor("#E4E2F0")),
        ("VALIGN",      (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING",  (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]

    # Colour rows by status (look for "Status" column)
    if "Status" in headings:
        status_col = headings.index("Status")
        for row_idx, row in enumerate(rows, start=1):
            status_val = row[status_col] if status_col < len(row) else ""
            bg = status_colors.get(status_val)
            if bg:
                style.append(("BACKGROUND", (0, row_idx), (-1, row_idx), bg))

    tbl.setStyle(TableStyle(style))
    elements.append(tbl)
    doc.build(elements)
    return buf.getvalue()


def _pdf_response(pdf_bytes: bytes, filename: str) -> StreamingResponse:
    return StreamingResponse(
        iter([pdf_bytes]),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _build_session_rows(db: DBSession, session_id: str) -> list[dict]:
    records = (
        db.query(AttendanceRecord, Student)
        .join(Student, AttendanceRecord.student_id == Student.id)
        .filter(AttendanceRecord.session_id == session_id)
        .all()
    )
    return [
        {
            "student_id": s.student_id,
            "full_name": s.full_name,
            "programme": s.programme,
            "year": s.year_of_study,
            "status": r.status,
            "first_recognised_at": r.first_recognised_at.isoformat() if r.first_recognised_at else "",
            "similarity_score": round(r.similarity_score, 4) if r.similarity_score else "",
            "manually_overridden": r.manually_overridden,
        }
        for r, s in records
    ]


def _session_pdf_bytes(rows: list[dict], session: ClassSession, db: DBSession) -> bytes:
    from backend.models.course import Course
    course = db.query(Course).filter_by(id=session.course_id).first()
    course_label = f"{course.code} — {course.title}" if course else session.course_id
    title = "Attendance Register"
    subtitle = (
        f"Course: {course_label}   |   "
        f"Scheduled: {session.scheduled_start.strftime('%Y-%m-%d %H:%M')}   |   "
        f"Status: {session.status.capitalize()}"
    )
    headings = ["Matricule", "Full Name", "Programme", "Year", "Status",
                "Recognised At", "Score", "Overridden"]
    table_rows = [
        [
            r.get("student_id", ""),
            r.get("full_name", ""),
            r.get("programme", ""),
            str(r.get("year", "")),
            r.get("status", ""),
            r.get("first_recognised_at", "") or "—",
            str(r.get("similarity_score", "")) or "—",
            "Yes" if r.get("manually_overridden") else "No",
        ]
        for r in rows
    ]
    return _pdf_bytes_from_rows(title, subtitle, headings, table_rows)


@router.get("/session/{session_id}")
def session_report(
    session_id: str,
    format: str = Query("csv", regex="^(csv|pdf)$"),
    db: DBSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Full attendance register for one session."""
    session = db.query(ClassSession).filter_by(id=session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found.")

    rows = _build_session_rows(db, session_id)
    filename = f"attendance_{session_id[:8]}"

    # Audit log
    db.add(AuditLog(id=str(uuid4()), actor_id=current_user.id, actor_role=current_user.role,
                    action="report_export", target_type="session", target_id=session_id,
                    detail=f'{{"format": "{format}"}}', created_at=_now()))
    db.commit()

    if format == "csv":
        return _csv_response(rows, filename + ".csv")
    return _pdf_response(_session_pdf_bytes(rows, session, db), filename + ".pdf")


@router.get("/course/{course_id}")
def course_report(
    course_id: str,
    from_date: Optional[datetime] = None,
    to_date: Optional[datetime] = None,
    format: str = Query("csv", regex="^(csv|pdf)$"),
    db: DBSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Course attendance summary over a date range."""
    q = db.query(ClassSession).filter_by(course_id=course_id)
    if from_date:
        q = q.filter(ClassSession.scheduled_start >= from_date)
    if to_date:
        q = q.filter(ClassSession.scheduled_start <= to_date)
    sessions = q.all()

    all_rows = []
    for session in sessions:
        rows = _build_session_rows(db, session.id)
        for row in rows:
            row["session_date"] = session.scheduled_start.date().isoformat()
        all_rows.extend(rows)

    filename = f"course_{course_id[:8]}"
    db.add(AuditLog(id=str(uuid4()), actor_id=current_user.id, actor_role=current_user.role,
                    action="report_export", target_type="course", target_id=course_id,
                    detail=f'{{"format": "{format}"}}', created_at=_now()))
    db.commit()

    if format == "csv":
        return _csv_response(all_rows, filename + ".csv")

    from backend.models.course import Course as CourseModel
    course = db.query(CourseModel).filter_by(id=course_id).first()
    course_label = f"{course.code} — {course.title}" if course else course_id
    title = f"Course Attendance Report — {course_label}"
    subtitle = f"Sessions exported: {len(sessions)}"
    if all_rows:
        headings = list(all_rows[0].keys())
        table_rows = [[str(v) if v is not None else "—" for v in r.values()] for r in all_rows]
    else:
        headings, table_rows = [], []
    return _pdf_response(
        _pdf_bytes_from_rows(title, subtitle, headings, table_rows),
        filename + ".pdf",
    )


@router.get("/at-risk")
def at_risk_report(
    course_id: Optional[str] = None,
    department: Optional[str] = None,
    format: str = Query("csv", regex="^(csv|pdf)$"),
    db: DBSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Students below MIN_ATTENDANCE_PERCENT threshold."""
    from backend.config import get_settings
    threshold = get_settings().MIN_ATTENDANCE_PERCENT

    enrolments_q = db.query(CourseEnrolment).filter_by(is_active=True)
    if course_id:
        enrolments_q = enrolments_q.filter_by(course_id=course_id)
    enrolments = enrolments_q.all()

    at_risk = []
    for enrolment in enrolments:
        records = db.query(AttendanceRecord).filter_by(
            student_id=enrolment.student_id, course_id=enrolment.course_id
        ).all()
        total = len(records)
        if total < 3:
            continue
        attended = sum(1 for r in records if r.status in ("Present", "Late"))
        pct = attended / total * 100
        if pct < threshold:
            student = db.query(Student).filter_by(id=enrolment.student_id).first()
            if student:
                at_risk.append({
                    "student_id": student.student_id,
                    "full_name": student.full_name,
                    "course_id": enrolment.course_id,
                    "attendance_pct": round(pct, 2),
                    "attended": attended,
                    "total": total,
                })

    filename = "at_risk"
    db.add(AuditLog(id=str(uuid4()), actor_id=current_user.id, actor_role=current_user.role,
                    action="report_export", target_type="at_risk", target_id=None,
                    detail=f'{{"format": "{format}"}}', created_at=_now()))
    db.commit()

    if format == "csv":
        return _csv_response(at_risk, filename + ".csv")

    title = f"At-Risk Students Report"
    subtitle = f"Students with attendance below {threshold}%   |   Total at-risk: {len(at_risk)}"
    headings = ["Matricule", "Full Name", "Course", "Attendance %", "Sessions Attended", "Total Sessions"]
    table_rows = [
        [r["student_id"], r["full_name"], r["course_id"], f"{r['attendance_pct']}%",
         str(r["attended"]), str(r["total"])]
        for r in at_risk
    ]
    return _pdf_response(
        _pdf_bytes_from_rows(title, subtitle, headings, table_rows),
        filename + ".pdf",
    )


# ─── Course analytics ─────────────────────────────────────────────────────────

@router.get("/course/{course_id}/analytics")
def course_analytics(
    course_id: str,
    db: DBSession = Depends(get_db),
    _user=Depends(require_role(["admin", "lecturer"])),
):
    """Per-session chart data + per-student cumulative summary for one course."""
    from backend.config import get_settings as _cfg
    threshold = _cfg().MIN_ATTENDANCE_PERCENT

    course = db.query(Course).filter_by(id=course_id, is_active=True).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found.")

    # Only closed sessions have complete data (absences already inferred)
    sessions = (
        db.query(ClassSession)
        .filter_by(course_id=course_id, status="closed")
        .order_by(ClassSession.scheduled_start)
        .all()
    )
    session_ids = [s.id for s in sessions]

    all_records = (
        db.query(AttendanceRecord)
        .filter(AttendanceRecord.session_id.in_(session_ids))
        .all()
    ) if session_ids else []

    # Index by session and by student
    by_session: dict[str, list] = {}
    by_student: dict[str, dict[str, str]] = {}  # student_id → {session_id → status}
    for r in all_records:
        by_session.setdefault(r.session_id, []).append(r)
        by_student.setdefault(r.student_id, {})[r.session_id] = r.status

    # Per-session chart data + running cumulative
    session_data = []
    cum_attended = cum_total = 0
    for sess in sessions:
        recs = by_session.get(sess.id, [])
        total = len(recs)
        present = sum(1 for r in recs if r.status == "Present")
        late    = sum(1 for r in recs if r.status == "Late")
        absent  = sum(1 for r in recs if r.status == "Absent")
        s_pct   = round((present + late) / total * 100, 1) if total else 0.0
        cum_attended += present + late
        cum_total    += total
        c_pct = round(cum_attended / cum_total * 100, 1) if cum_total else 0.0
        session_data.append({
            "id":              sess.id,
            "scheduled_start": sess.scheduled_start,
            "total":           total,
            "present":         present,
            "late":            late,
            "absent":          absent,
            "attendance_pct":  s_pct,
            "cumulative_pct":  c_pct,
        })

    # Enrolled students
    enrolled    = db.query(CourseEnrolment).filter_by(course_id=course_id, is_active=True).all()
    student_ids = [e.student_id for e in enrolled]
    students    = (
        db.query(Student).filter(Student.id.in_(student_ids)).all()
        if student_ids else []
    )
    smap = {s.id: s for s in students}

    total_sessions = len(sessions)
    student_data   = []
    for sid in student_ids:
        st = smap.get(sid)
        if not st:
            continue
        srec    = by_student.get(sid, {})
        present = sum(1 for s in sessions if srec.get(s.id) == "Present")
        late    = sum(1 for s in sessions if srec.get(s.id) == "Late")
        absent  = sum(1 for s in sessions if srec.get(s.id) == "Absent")
        pct     = round((present + late) / total_sessions * 100, 1) if total_sessions else 0.0
        student_data.append({
            "id":             sid,
            "name":           st.full_name,
            "matricule":      st.student_id,
            "total_sessions": total_sessions,
            "present":        present,
            "late":           late,
            "absent":         absent,
            "attendance_pct": pct,
            "below_threshold": pct < threshold,
            "session_records": [
                {"session_id": s.id, "date": s.scheduled_start, "status": srec.get(s.id, "Absent")}
                for s in sessions
            ],
        })

    at_risk     = sum(1 for s in student_data if s["below_threshold"])
    overall_pct = (
        round(sum(s["attendance_pct"] for s in student_data) / len(student_data), 1)
        if student_data else 0.0
    )

    return {
        "course":    {"id": course.id, "code": course.code, "title": course.title, "department": course.department},
        "threshold": threshold,
        "sessions":  session_data,
        "students":  student_data,
        "summary":   {
            "total_sessions":        total_sessions,
            "total_enrolled":        len(student_data),
            "at_risk_count":         at_risk,
            "overall_attendance_pct": overall_pct,
        },
    }


# ─── Session recordings ────────────────────────────────────────────────────────

@router.get("/recordings")
def list_recordings(
    db: DBSession = Depends(get_db),
    _user=Depends(require_role(["admin", "lecturer"])),
):
    """List all saved session recordings with metadata."""
    if not os.path.exists(RECORDINGS_DIR):
        return []

    result = []
    seen = set()
    for fname in sorted(os.listdir(RECORDINGS_DIR), reverse=True):
        # Skip internal H.264 cache files — they aren't the canonical recording entry
        if fname.endswith(".h264.mp4"):
            continue
        ext = None
        if fname.endswith(".mp4"):
            ext = ".mp4"
        elif fname.endswith(".avi"):
            ext = ".avi"
        else:
            continue
        session_id = fname[: -len(ext)]
        if session_id in seen:          # prefer .mp4 over legacy .avi
            continue
        seen.add(session_id)
        fpath = os.path.join(RECORDINGS_DIR, fname)
        size_mb = os.path.getsize(fpath) / 1024 / 1024

        session = db.query(ClassSession).filter_by(id=session_id).first()
        course = db.query(Course).filter_by(id=session.course_id).first() if session else None

        result.append({
            "session_id": session_id,
            "filename": fname,
            "size_mb": round(size_mb, 1),
            "streamable": True,  # stream endpoint auto-transcodes AVI → MP4 on first request
            "course_code": course.code if course else None,
            "course_title": course.title if course else None,
            "lecturer_name": session.lecturer_name if session else None,
            "scheduled_start": session.scheduled_start.isoformat() if session else None,
            "status": session.status if session else "unknown",
        })
    return result


def _find_recording(session_id: str) -> tuple[str, str] | None:
    """Return (filepath, mime_type) for a session.

    Priority: cached H.264 MP4 > native MP4 > legacy AVI.
    The H.264 cache file ({id}.h264.mp4) is written by the stream endpoint
    when an FMP4/mp4v native recording needs re-encoding.
    """
    for fname, mime in [
        (f"{session_id}.h264.mp4", "video/mp4"),
        (f"{session_id}.mp4",      "video/mp4"),
        (f"{session_id}.avi",      "video/x-msvideo"),
    ]:
        fpath = os.path.join(RECORDINGS_DIR, fname)
        if os.path.exists(fpath):
            return fpath, mime
    return None


def _is_h264(fpath: str) -> bool:
    """Return True if the file is H.264 encoded (browser-playable)."""
    import cv2
    cap = cv2.VideoCapture(fpath)
    fourcc = int(cap.get(cv2.CAP_PROP_FOURCC))
    codec = "".join([chr((fourcc >> (8 * i)) & 0xFF) for i in range(4)])
    cap.release()
    return codec.lower() in ("h264", "avc1", "x264")


def _transcode_to_mp4(avi_path: str, mp4_path: str) -> bool:
    """Re-encode an AVI/XVID file to mp4v/MP4 using OpenCV so browsers can play it.

    Writes directly to mp4_path (no tmp rename) because on Windows the VideoWriter
    holds the file handle just long enough that os.replace() can produce a 0-byte file.
    """
    import cv2
    try:
        cap = cv2.VideoCapture(avi_path)
        if not cap.isOpened():
            return False
        fps = cap.get(cv2.CAP_PROP_FPS) or 10.0
        w   = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        h   = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        fourcc = cv2.VideoWriter_fourcc(*"avc1")  # H.264 — universally browser-playable
        writer = cv2.VideoWriter(mp4_path, fourcc, fps, (w, h))
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            writer.write(frame)
        cap.release()
        writer.release()
        if os.path.exists(mp4_path) and os.path.getsize(mp4_path) > 0:
            logger.info("Transcoded %s → %s", avi_path, mp4_path)
            return True
        if os.path.exists(mp4_path):
            os.remove(mp4_path)
    except Exception as exc:
        logger.error("Transcode error (%s): %s", avi_path, exc)
        if os.path.exists(mp4_path):
            os.remove(mp4_path)
    return False


def _auth_recording(token_param: Optional[str], db) -> User:
    """Resolve the user from a query-param token (used by <a> and <video> direct URLs)."""
    from backend.utils.auth import decode_token
    if not token_param:
        raise HTTPException(status_code=401, detail="Authentication required.")
    payload = decode_token(token_param)
    user = db.query(User).filter_by(id=payload.get("sub"), is_active=True).first()
    if not user or user.role not in ("admin", "lecturer"):
        raise HTTPException(status_code=403, detail="Forbidden.")
    return user


@router.get("/recordings/{session_id}")
def download_recording(
    session_id: str,
    token: str = Query(...),
    db: DBSession = Depends(get_db),
):
    """Download the recording for a session (attachment).

    Auth via ?token= query param — lets plain <a download> links work
    without JavaScript while still requiring a valid JWT.
    """
    current_user = _auth_recording(token, db)

    found = _find_recording(session_id)
    if not found:
        raise HTTPException(status_code=404, detail="No recording found for this session.")
    fpath, mime = found
    ext = os.path.splitext(fpath)[1]

    session = db.query(ClassSession).filter_by(id=session_id).first()
    course = db.query(Course).filter_by(id=session.course_id).first() if session else None
    label = f"{course.code}_{session.scheduled_start.strftime('%Y%m%d_%H%M')}" if (course and session) else session_id[:8]

    db.add(AuditLog(
        id=str(uuid4()), actor_id=current_user.id, actor_role=current_user.role,
        action="recording_download", target_type="session", target_id=session_id,
        detail=f'{{"file": "{label}{ext}"}}', created_at=_now(),
    ))
    db.commit()

    return FileResponse(fpath, media_type=mime, filename=f"{label}{ext}")


@router.delete("/recordings/{session_id}")
def delete_recording(
    session_id: str,
    db: DBSession = Depends(get_db),
    _user=Depends(require_role(["admin"])),
):
    """Delete all recording files for a session (admin only).

    Works even if the session row has already been deleted from the database.
    Removes the canonical file (.mp4 / .avi) and any cached H.264 transcodes.
    """
    candidates = [
        os.path.join(RECORDINGS_DIR, f"{session_id}{suffix}")
        for suffix in (".mp4", ".avi", ".h264.mp4")
    ]
    deleted = [p for p in candidates if os.path.exists(p)]
    if not deleted:
        raise HTTPException(status_code=404, detail="No recording found for this session.")

    for p in deleted:
        os.remove(p)
        logger.info("Deleted recording file: %s (actor=%s)", p, _user.id)

    db.add(AuditLog(
        id=str(uuid4()), actor_id=_user.id, actor_role=_user.role,
        action="recording_delete", target_type="session", target_id=session_id,
        detail=f'{{"files_deleted": {len(deleted)}}}', created_at=_now(),
    ))
    db.commit()

    return {"detail": "Recording deleted.", "files_deleted": len(deleted)}


@router.get("/recordings/{session_id}/stream")
def stream_recording_inline(
    session_id: str,
    request: Request,
    token: str = Query(...),
    db: DBSession = Depends(get_db),
):
    """Stream a recording inline (for in-browser playback). Auth via ?token= query param."""
    _auth_recording(token, db)

    found = _find_recording(session_id)
    if not found:
        raise HTTPException(status_code=404, detail="No recording found for this session.")
    fpath, mime = found

    # Ensure H.264 encoding — legacy AVI and old FMP4/mp4v MP4s can't be decoded by browsers.
    if not _is_h264(fpath):
        h264_path = os.path.join(RECORDINGS_DIR, f"{session_id}.h264.mp4")
        if not os.path.exists(h264_path):
            ok = _transcode_to_mp4(fpath, h264_path)
            if not ok:
                raise HTTPException(
                    status_code=500,
                    detail="Could not convert recording to a browser-playable format.",
                )
        fpath, mime = h264_path, "video/mp4"

    file_size = os.path.getsize(fpath)

    def _iter(start: int, length: int):
        with open(fpath, "rb") as f:
            f.seek(start)
            remaining = length
            while remaining > 0:
                chunk = f.read(min(65536, remaining))
                if not chunk:
                    break
                yield chunk
                remaining -= len(chunk)

    range_header = request.headers.get("range")
    if range_header:
        raw = range_header.replace("bytes=", "")
        s, _, e = raw.partition("-")
        start = int(s)
        end = int(e) if e else file_size - 1
        length = end - start + 1
        return StreamingResponse(
            _iter(start, length),
            status_code=206,
            media_type=mime,
            headers={
                "Content-Range": f"bytes {start}-{end}/{file_size}",
                "Accept-Ranges": "bytes",
                "Content-Length": str(length),
                "Content-Disposition": "inline",
            },
        )

    return StreamingResponse(
        _iter(0, file_size),
        media_type=mime,
        headers={
            "Accept-Ranges": "bytes",
            "Content-Length": str(file_size),
            "Content-Disposition": "inline",
        },
    )
