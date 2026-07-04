"""Authentication endpoints: login, refresh, logout, register."""
import logging
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session as DBSession

from backend.database import get_db
from backend.models.user import User
from backend.schemas import TokenResponse, LoginRequest, StudentLoginRequest, UserCreate, UserOut
from backend.models.student import Student
from backend.utils.auth import (
    hash_password, verify_password, create_access_token,
    create_refresh_token, revoke_refresh_token, decode_token,
    get_current_user, require_role,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["Auth"])


def _now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: DBSession = Depends(get_db)):
    user = db.query(User).filter_by(username=payload.username, is_active=True).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid credentials.")
    access_token = create_access_token(user)
    refresh_token = create_refresh_token(db, user)
    return TokenResponse(access_token=access_token, refresh_token=refresh_token)


@router.post("/refresh", response_model=TokenResponse)
def refresh(payload: dict, db: DBSession = Depends(get_db)):
    import hashlib
    from backend.models.user import RefreshToken
    raw = payload.get("refresh_token")
    if not raw:
        raise HTTPException(status_code=400, detail="refresh_token required.")
    token_hash = hashlib.sha256(raw.encode()).hexdigest()
    rt = db.query(RefreshToken).filter_by(token_hash=token_hash, revoked=False).first()
    if not rt or rt.expires_at < _now():
        raise HTTPException(status_code=401, detail="Invalid or expired refresh token.")
    user = db.query(User).filter_by(id=rt.user_id, is_active=True).first()
    if not user:
        raise HTTPException(status_code=401, detail="User not found.")
    # Rotate: revoke old, issue new
    rt.revoked = True
    db.commit()
    access_token = create_access_token(user)
    new_refresh = create_refresh_token(db, user)
    return TokenResponse(access_token=access_token, refresh_token=new_refresh)


@router.post("/logout")
def logout(payload: dict, db: DBSession = Depends(get_db)):
    raw = payload.get("refresh_token")
    if raw:
        revoke_refresh_token(db, raw)
    return {"detail": "Logged out."}


@router.post("/register", response_model=UserOut)
def register(
    payload: UserCreate,
    db: DBSession = Depends(get_db),
    _admin=Depends(require_role(["admin"])),
):
    """Admin-only: create a new user account."""
    if db.query(User).filter_by(username=payload.username).first():
        raise HTTPException(status_code=409, detail="Username already taken.")
    if db.query(User).filter_by(email=payload.email).first():
        raise HTTPException(status_code=409, detail="Email already registered.")
    user = User(
        id=str(uuid4()),
        username=payload.username,
        email=payload.email,
        full_name=payload.full_name,
        hashed_password=hash_password(payload.password),
        role=payload.role,
        created_at=_now(),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.post("/student-login", response_model=TokenResponse)
def student_login(payload: StudentLoginRequest, db: DBSession = Depends(get_db)):
    """Student login using matricule (student_id) and full name — no password required."""
    student = (
        db.query(Student)
        .filter_by(student_id=payload.matricule.strip(), is_active=True)
        .first()
    )
    if not student or student.full_name.strip().lower() != payload.full_name.strip().lower():
        raise HTTPException(status_code=401, detail="Invalid matricule or name.")

    if not student.user_id:
        raise HTTPException(status_code=401, detail="No account linked to this student.")

    user = db.query(User).filter_by(id=student.user_id, is_active=True).first()
    if not user:
        raise HTTPException(status_code=401, detail="Student account not found.")

    access_token = create_access_token(user)
    refresh_token = create_refresh_token(db, user)
    return TokenResponse(access_token=access_token, refresh_token=refresh_token)


@router.get("/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user), db: DBSession = Depends(get_db)):
    student_uuid = None
    if current_user.role == "student":
        student = db.query(Student).filter_by(user_id=current_user.id, is_active=True).first()
        if student:
            student_uuid = student.id
    return {
        "id": current_user.id,
        "username": current_user.username,
        "email": current_user.email,
        "full_name": current_user.full_name,
        "role": current_user.role,
        "is_active": current_user.is_active,
        "created_at": current_user.created_at,
        "student_uuid": student_uuid,
    }
