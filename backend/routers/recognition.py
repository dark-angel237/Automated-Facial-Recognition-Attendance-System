"""Recognition endpoints: start/stop session loop, live WebSocket feed."""
import asyncio
import logging
import threading
from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session as DBSession
import cv2
import numpy as np

import os

from backend.database import get_db, SessionLocal
from backend.models.session import Session as ClassSession
from backend.models.course import Course
from backend.camera.stream import RecognitionLoop, get_frames, read_frame

RECORDINGS_DIR = "data/recordings"
from backend.services.attendance_service import record_recognition, infer_absences
from backend.services import notification_service
from backend.utils.auth import require_role
from backend.utils.image_utils import draw_recognition_overlay

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/recognition", tags=["Recognition"])

# Active recognition loops: session_id → RecognitionLoop
_active_loops: dict[str, RecognitionLoop] = {}
# Live recognised students per session: session_id → list of {student_uuid, score, name}
_live_recognised: dict[str, list[dict]] = {}
# Latest frame per session for WebSocket streaming: session_id -> (sequence, jpeg bytes)
_frame_buffer: dict[str, tuple[int, bytes | None]] = {}
_frame_buffer_lock = threading.Lock()


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def add_frame_to_buffer(session_id: str, frame_bytes: bytes) -> None:
    """Store the latest frame for WebSocket streaming."""
    with _frame_buffer_lock:
        if session_id in _frame_buffer:
            sequence, _ = _frame_buffer[session_id]
            _frame_buffer[session_id] = (sequence + 1, frame_bytes)


def _make_on_recognition(session_id: str):
    """Factory: returns the callback used by RecognitionLoop."""
    def on_recognition(student_uuid: str, score: float, frame: np.ndarray):
        from backend.models.student import Student
        db = SessionLocal()
        try:
            record_recognition(db, student_uuid, session_id, score, _now())
            live = _live_recognised.setdefault(session_id, [])
            if not any(r["student_uuid"] == student_uuid for r in live):
                student = db.query(Student).filter_by(id=student_uuid).first()
                live.append({
                    "student_uuid": student_uuid,
                    "score": score,
                    "name": student.full_name if student else student_uuid,
                })
        finally:
            db.close()
    return on_recognition


@router.post("/start/{session_id}")
def start_recognition(
    session_id: str,
    db: DBSession = Depends(get_db),
    _user=Depends(require_role(["admin", "lecturer"])),
):
    if session_id in _active_loops:
        raise HTTPException(status_code=409, detail="Recognition already running for this session.")

    session = db.query(ClassSession).filter_by(id=session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found.")

    session.status = "active"
    session.actual_start = _now()
    db.commit()

    def frame_callback(frame_bytes: bytes):
        add_frame_to_buffer(session_id, frame_bytes)

    os.makedirs(RECORDINGS_DIR, exist_ok=True)
    recording_path = os.path.join(RECORDINGS_DIR, f"{session_id}.mp4")

    loop = RecognitionLoop(
        session_id,
        on_recognition=_make_on_recognition(session_id),
        frame_callback=frame_callback,
        recording_path=recording_path,
    )
    loop.start()
    _active_loops[session_id] = loop
    _live_recognised[session_id] = []
    _frame_buffer[session_id] = (0, None)

    return {"detail": "Recognition started.", "session_id": session_id}


@router.post("/stop/{session_id}")
def stop_recognition(
    session_id: str,
    background_tasks: BackgroundTasks,
    db: DBSession = Depends(get_db),
    _user=Depends(require_role(["admin", "lecturer"])),
):
    loop = _active_loops.pop(session_id, None)
    if loop:
        loop.stop()

    session = db.query(ClassSession).filter_by(id=session_id).first()
    if session:
        session.status = "closed"
        session.actual_end = _now()
        db.commit()

    absent_count = infer_absences(db, session_id)

    background_tasks.add_task(_send_post_session_notifications, session_id)

    return {
        "detail": "Recognition stopped. Absences inferred.",
        "session_id": session_id,
        "absent_count": absent_count,
    }


@router.get("/live/{session_id}")
def get_live_recognised(
    session_id: str,
    _user=Depends(require_role(["admin", "lecturer"])),
):
    """Polling fallback: returns the list of students recognised so far in the session."""
    return _live_recognised.get(session_id, [])


@router.websocket("/ws/stream/{session_id}")
async def ws_stream(websocket: WebSocket, session_id: str):
    """WebSocket: push frames and recognition data to the dashboard client in real time."""
    await websocket.accept()
    logger.info("WebSocket client connected: session=%s", session_id)

    # Initialize frame buffer for this session
    with _frame_buffer_lock:
        if session_id not in _frame_buffer:
            _frame_buffer[session_id] = (0, None)

    try:
        last_frame_sequence = 0
        while True:
            # Copy the latest frame while holding the lock, then send it outside
            # the lock so slow clients never block camera capture.
            frame_to_send = None
            with _frame_buffer_lock:
                frame_sequence, frame_bytes = _frame_buffer.get(session_id, (0, None))
                if frame_bytes is not None and frame_sequence != last_frame_sequence:
                    frame_to_send = frame_bytes
                    last_frame_sequence = frame_sequence

            if frame_to_send is not None:
                await websocket.send_bytes(frame_to_send)

            # Send recognition data
            current_recognised = _live_recognised.get(session_id, [])
            if current_recognised:
                await websocket.send_json({"recognised": current_recognised})

            await asyncio.sleep(0.033)  # ~30 fps cap
    except WebSocketDisconnect:
        logger.info("WebSocket disconnected: session=%s", session_id)
    except Exception as e:
        logger.error("WebSocket error (session=%s): %s", session_id, e)


def start_session_recognition(session_id: str) -> bool:
    """Start a recognition loop for a session from outside the HTTP request context (e.g. scheduler).
    Returns True if started, False if already running or session not found.
    """
    if session_id in _active_loops:
        return False

    db = SessionLocal()
    try:
        session = db.query(ClassSession).filter_by(id=session_id).first()
        if not session:
            logger.warning("start_session_recognition: session %s not found", session_id)
            return False

        session.status = "active"
        session.actual_start = _now()
        db.commit()

        def frame_cb(frame_bytes: bytes):
            add_frame_to_buffer(session_id, frame_bytes)

        os.makedirs(RECORDINGS_DIR, exist_ok=True)
        rec_path = os.path.join(RECORDINGS_DIR, f"{session_id}.mp4")

        loop = RecognitionLoop(
            session_id,
            on_recognition=_make_on_recognition(session_id),
            frame_callback=frame_cb,
            recording_path=rec_path,
        )
        loop.start()
        _active_loops[session_id] = loop
        _live_recognised[session_id] = []
        _frame_buffer[session_id] = (0, None)
        logger.info("Auto-started recognition for session %s", session_id)
        return True
    except Exception as exc:
        logger.error("start_session_recognition error: %s", exc)
        return False
    finally:
        db.close()


def stop_session_recognition(session_id: str) -> int:
    """Stop the recognition loop and infer absences. Returns absent count."""
    loop = _active_loops.pop(session_id, None)
    if loop:
        loop.stop()

    db = SessionLocal()
    try:
        session = db.query(ClassSession).filter_by(id=session_id).first()
        if session:
            session.status = "closed"
            session.actual_end = _now()
            db.commit()

        absent_count = infer_absences(db, session_id)
        logger.info("Auto-stopped session %s — %d absent records", session_id, absent_count)
        return absent_count
    except Exception as exc:
        logger.error("stop_session_recognition error: %s", exc)
        return 0
    finally:
        db.close()


async def _send_post_session_notifications(session_id: str):
    """Fire post-session email to each student. Non-blocking."""
    db = SessionLocal()
    try:
        from backend.models.attendance import AttendanceRecord
        from backend.models.student import Student

        records = db.query(AttendanceRecord).filter_by(session_id=session_id).all()
        session = db.query(ClassSession).filter_by(id=session_id).first()
        course = db.query(Course).filter_by(id=session.course_id).first() if session else None
        for record in records:
            student = db.query(Student).filter_by(id=record.student_id).first()
            if student and student.email:
                await notification_service.send_post_session_confirmation(
                    student.email,
                    student.full_name,
                    {
                        "status": record.status,
                        "course_title": course.title if course else "N/A",
                        "date": session.scheduled_start.strftime("%Y-%m-%d %H:%M") if session else "",
                    },
                )
    except Exception as e:
        logger.error("Post-session notification error: %s", e)
    finally:
        db.close()
