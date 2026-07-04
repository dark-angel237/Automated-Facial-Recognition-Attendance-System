"""Student enrolment endpoints — MTCNN detect + HOG embed (no model downloads)."""
import logging
from datetime import datetime, timezone
from uuid import uuid4

import cv2
import numpy as np
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session as DBSession

from backend.database import get_db
from backend.models.student import Student, StudentEmbedding
from backend.models.user import User
from backend.schemas import StudentCreate, StudentOut, CaptureResponse, EnrolmentFinaliseResponse
from backend.services.detection_service import detect_faces
from backend.services.face_service import (
    embedding_from_landmarks,
    embedding_from_bbox,
    _get_haar,
)
from backend.services import faiss_service
from backend.utils.encryption import encrypt_embedding
from backend.utils.image_utils import decode_base64_image
from backend.utils.auth import require_role, get_current_user

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/enrol", tags=["Enrolment"])

_staging: dict[str, list[np.ndarray]] = {}

REQUIRED_FRAMES = 5
POSE_HINTS = [
    "Look straight at the camera",
    "Turn slightly left",
    "Turn slightly right",
    "Tilt your head up",
    "Tilt your head down",
]


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _detect_and_embed(img: np.ndarray):
    """Detect a face and return its HOG embedding.

    Returns (embedding, reason_string_if_failed).
    Tries MTCNN (with landmarks for alignment) then Haar cascade.
    """
    # ── Try MTCNN ─────────────────────────────────────────────────────────────
    try:
        results = detect_faces(img)
        if results:
            bbox, conf, landmarks = results[0]
            if landmarks is not None:
                emb = embedding_from_landmarks(img, landmarks)
            else:
                emb = embedding_from_bbox(img, bbox)
            return emb, None
    except Exception as e:
        logger.debug("MTCNN detect failed: %s", e)

    # ── Try Haar cascade ──────────────────────────────────────────────────────
    try:
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        faces = _get_haar().detectMultiScale(
            gray, scaleFactor=1.05, minNeighbors=2, minSize=(30, 30)
        )
        if len(faces) > 0:
            x, y, fw, fh = max(faces, key=lambda f: f[2] * f[3])
            emb = embedding_from_bbox(img, (int(x), int(y), int(x + fw), int(y + fh)))
            return emb, None
    except Exception as e:
        logger.debug("Haar detect failed: %s", e)

    return None, "No face detected. Move closer to the camera and ensure good lighting."


# ─── Admin / Lecturer: create student profile ─────────────────────────────────

@router.post("/profile", response_model=StudentOut)
def create_profile(
    payload: StudentCreate,
    db: DBSession = Depends(get_db),
    _user=Depends(require_role(["admin", "lecturer"])),
):
    if db.query(Student).filter_by(student_id=payload.student_id).first():
        raise HTTPException(status_code=409, detail="Student ID already registered.")
    student = Student(
        id=str(uuid4()),
        student_id=payload.student_id,
        full_name=payload.full_name,
        email=payload.email,
        programme=payload.programme,
        year_of_study=payload.year_of_study,
        created_at=_now(),
    )
    db.add(student)
    db.commit()
    db.refresh(student)
    return student


# ─── Student: fetch own profile ────────────────────────────────────────────────

@router.get("/my-profile", response_model=StudentOut)
def my_profile(
    db: DBSession = Depends(get_db),
    current_user: User = Depends(require_role(["student"])),
):
    student = db.query(Student).filter_by(user_id=current_user.id, is_active=True).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student profile not found.")
    return student


# ─── Face capture ──────────────────────────────────────────────────────────────

@router.post("/capture/{student_uuid}", response_model=CaptureResponse)
async def capture_frame(
    student_uuid: str,
    payload: dict,
    db: DBSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role not in ("admin", "lecturer", "student"):
        raise HTTPException(status_code=403, detail="Insufficient permissions.")

    student = db.query(Student).filter_by(id=student_uuid).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found.")

    if current_user.role == "student" and student.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="You may only register your own face.")

    image_b64 = payload.get("image")
    if not image_b64:
        raise HTTPException(status_code=400, detail="Missing 'image' field.")

    staged = _staging.get(student_uuid, [])

    if len(staged) >= REQUIRED_FRAMES:
        return CaptureResponse(
            accepted=False, frame_count=len(staged),
            total_required=REQUIRED_FRAMES, reason=None,
        )

    img = decode_base64_image(image_b64)
    if img is None:
        return CaptureResponse(
            accepted=False, frame_count=len(staged),
            total_required=REQUIRED_FRAMES, reason="Could not decode image.",
        )

    embedding, reason = _detect_and_embed(img)

    if embedding is None:
        return CaptureResponse(
            accepted=False, frame_count=len(staged),
            total_required=REQUIRED_FRAMES, reason=reason,
        )

    _staging.setdefault(student_uuid, []).append(embedding)
    count = len(_staging[student_uuid])
    pose_idx = min(count - 1, len(POSE_HINTS) - 1)

    return CaptureResponse(
        accepted=True,
        frame_count=count,
        total_required=REQUIRED_FRAMES,
        next_pose=POSE_HINTS[pose_idx],
    )


# ─── Finalise ──────────────────────────────────────────────────────────────────

@router.post("/finalise/{student_uuid}", response_model=EnrolmentFinaliseResponse)
def finalise_enrolment(
    student_uuid: str,
    db: DBSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role not in ("admin", "lecturer", "student"):
        raise HTTPException(status_code=403, detail="Insufficient permissions.")

    student = db.query(Student).filter_by(id=student_uuid).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found.")

    if current_user.role == "student" and student.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="You may only finalise your own enrolment.")

    frames = _staging.get(student_uuid, [])
    if len(frames) < REQUIRED_FRAMES:
        raise HTTPException(
            status_code=400,
            detail=f"Need at least {REQUIRED_FRAMES} frames; got {len(frames)}.",
        )

    mean_embedding = np.mean(np.stack(frames), axis=0).astype(np.float32)
    norm = np.linalg.norm(mean_embedding)
    if norm > 1e-6:
        mean_embedding /= norm  # re-normalise after averaging

    blob = encrypt_embedding(mean_embedding)

    existing = db.query(StudentEmbedding).filter_by(student_id=student_uuid).first()
    if existing:
        existing.embedding_blob = blob
        existing.updated_at = _now()
    else:
        db.add(StudentEmbedding(
            id=str(uuid4()), student_id=student_uuid,
            embedding_blob=blob, created_at=_now(),
        ))
    db.commit()

    faiss_service.add_embedding(student_uuid, mean_embedding)
    _staging.pop(student_uuid, None)

    logger.info("Enrolment finalised: %s (%d frames)", student.full_name, len(frames))
    return EnrolmentFinaliseResponse(
        student_uuid=student_uuid,
        full_name=student.full_name,
        frames_used=len(frames),
        message="Enrolment complete.",
    )
