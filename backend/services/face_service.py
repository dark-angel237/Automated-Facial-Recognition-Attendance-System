"""Face embedding service — pure OpenCV/numpy, no model downloads required.

Uses MTCNN for detection (already working) and a HOG-based face descriptor
for embedding.  Produces 512-d L2-normalised float32 vectors compatible with
the existing FAISS index.
"""
import logging
from typing import Optional, Tuple

import cv2
import numpy as np

logger = logging.getLogger(__name__)

EMBEDDING_DIM = 512

# Haar cascade for fast face detection fallback
_haar: Optional[cv2.CascadeClassifier] = None


def _get_haar() -> cv2.CascadeClassifier:
    global _haar
    if _haar is None:
        _haar = cv2.CascadeClassifier(
            cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        )
    return _haar


# ─── Face alignment ────────────────────────────────────────────────────────────

def _align_face(
    img: np.ndarray,
    left_eye: Tuple[float, float],
    right_eye: Tuple[float, float],
    out_size: int = 64,
) -> np.ndarray:
    """Rotate + crop so that the eyes are horizontal. Returns out_size×out_size."""
    dx = right_eye[0] - left_eye[0]
    dy = right_eye[1] - left_eye[1]
    angle = float(np.degrees(np.arctan2(dy, dx)))

    cx = (left_eye[0] + right_eye[0]) / 2.0
    cy = (left_eye[1] + right_eye[1]) / 2.0

    h, w = img.shape[:2]
    M = cv2.getRotationMatrix2D((cx, cy), angle, 1.0)
    rotated = cv2.warpAffine(img, M, (w, h), flags=cv2.INTER_LINEAR)

    eye_dist = max(np.sqrt(dx * dx + dy * dy), 1.0)
    crop_half = int(eye_dist * 1.8)
    x1 = max(0, int(cx) - crop_half)
    y1 = max(0, int(cy) - crop_half)
    x2 = min(w, int(cx) + crop_half)
    y2 = min(h, int(cy) + crop_half)

    crop = rotated[y1:y2, x1:x2]
    if crop.size == 0:
        crop = img  # nothing to crop — use full image

    return cv2.resize(crop, (out_size, out_size), interpolation=cv2.INTER_LINEAR)


# ─── HOG-based face descriptor ─────────────────────────────────────────────────

def _hog_embedding(face_gray: np.ndarray) -> np.ndarray:
    """Compute a 512-d HOG descriptor from a 64×64 grayscale face.

    Layout: 8×8 cells, 8 orientation bins (unsigned, 0°–180°).
    8 × 8 × 8 = 512 features → L2-normalised.
    """
    face = cv2.resize(face_gray, (64, 64))

    # CLAHE: makes the descriptor lighting-invariant
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    face = clahe.apply(face)

    gx = cv2.Sobel(face, cv2.CV_32F, 1, 0, ksize=1)
    gy = cv2.Sobel(face, cv2.CV_32F, 0, 1, ksize=1)
    mag = np.sqrt(gx * gx + gy * gy)
    ang = (np.arctan2(gy, gx) * (180.0 / np.pi)) % 180.0  # unsigned

    cell = 8
    n_bins = 8
    cells_per_row = 64 // cell  # 8

    features = np.zeros((cells_per_row, cells_per_row, n_bins), dtype=np.float32)
    for i in range(cells_per_row):
        for j in range(cells_per_row):
            cm = mag[i * cell:(i + 1) * cell, j * cell:(j + 1) * cell]
            ca = ang[i * cell:(i + 1) * cell, j * cell:(j + 1) * cell]
            hist, _ = np.histogram(ca, bins=n_bins, range=(0.0, 180.0), weights=cm)
            features[i, j] = hist

    emb = features.ravel()  # 512-d
    norm = np.linalg.norm(emb)
    if norm > 1e-6:
        emb /= norm
    return emb.astype(np.float32)


# ─── Public API ────────────────────────────────────────────────────────────────

def embedding_from_landmarks(
    img_bgr: np.ndarray,
    landmarks: np.ndarray,
) -> np.ndarray:
    """Align face using MTCNN 5-point landmarks then compute HOG embedding."""
    left_eye = (landmarks[0][0], landmarks[0][1])
    right_eye = (landmarks[1][0], landmarks[1][1])
    aligned = _align_face(img_bgr, left_eye, right_eye, out_size=64)
    gray = cv2.cvtColor(aligned, cv2.COLOR_BGR2GRAY)
    return _hog_embedding(gray)


def embedding_from_bbox(
    img_bgr: np.ndarray,
    bbox: Tuple[int, int, int, int],
) -> np.ndarray:
    """Crop face using bounding box, add 20% padding, compute HOG embedding."""
    x1, y1, x2, y2 = bbox
    h, w = img_bgr.shape[:2]
    pad_x = int((x2 - x1) * 0.20)
    pad_y = int((y2 - y1) * 0.20)
    x1p = max(0, x1 - pad_x)
    y1p = max(0, y1 - pad_y)
    x2p = min(w, x2 + pad_x)
    y2p = min(h, y2 + pad_y)
    crop = img_bgr[y1p:y2p, x1p:x2p]
    if crop.size == 0:
        crop = img_bgr
    gray = cv2.cvtColor(cv2.resize(crop, (64, 64)), cv2.COLOR_BGR2GRAY)
    return _hog_embedding(gray)


def extract_embedding(img_bgr: np.ndarray) -> Optional[np.ndarray]:
    """Detect first face in the full frame and return HOG embedding.

    Uses MTCNN first; falls back to Haar cascade.
    Returns None only if no face is found at all.
    """
    # Try MTCNN
    try:
        from backend.services.detection_service import detect_faces
        results = detect_faces(img_bgr)
        if results:
            bbox, _, landmarks = results[0]
            if landmarks is not None:
                return embedding_from_landmarks(img_bgr, landmarks)
            return embedding_from_bbox(img_bgr, bbox)
    except Exception as e:
        logger.debug("MTCNN detection failed: %s", e)

    # Haar fallback
    try:
        gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
        faces = _get_haar().detectMultiScale(
            gray, scaleFactor=1.05, minNeighbors=2, minSize=(30, 30)
        )
        if len(faces) > 0:
            x, y, fw, fh = max(faces, key=lambda f: f[2] * f[3])
            bbox = (int(x), int(y), int(x + fw), int(y + fh))
            return embedding_from_bbox(img_bgr, bbox)
    except Exception as e:
        logger.debug("Haar fallback failed: %s", e)

    return None


def extract_embedding_from_crop(face_crop_bgr: np.ndarray) -> Optional[np.ndarray]:
    """Compute HOG embedding directly from a face crop (no detection needed)."""
    try:
        if face_crop_bgr is None or face_crop_bgr.size == 0:
            return None
        gray = cv2.cvtColor(
            cv2.resize(face_crop_bgr, (64, 64)), cv2.COLOR_BGR2GRAY
        )
        return _hog_embedding(gray)
    except Exception as e:
        logger.debug("Crop embedding failed: %s", e)
        return None


def extract_embedding_multiscale(img_bgr: np.ndarray) -> Optional[np.ndarray]:
    """Alias kept for backward compatibility — delegates to extract_embedding."""
    return extract_embedding(img_bgr)
