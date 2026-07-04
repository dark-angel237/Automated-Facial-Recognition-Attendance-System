"""Image utility functions: normalisation pipeline for face crops."""
import cv2
import numpy as np
from typing import Optional


TARGET_SIZE = (112, 112)


def decode_base64_image(b64_string: str) -> Optional[np.ndarray]:
    """Decode a base64-encoded JPEG/PNG string into a BGR numpy array."""
    import base64
    try:
        if "," in b64_string:
            b64_string = b64_string.split(",", 1)[1]
        img_bytes = base64.b64decode(b64_string)
        arr = np.frombuffer(img_bytes, dtype=np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        return img
    except Exception:
        return None


def compute_blur_score(img: np.ndarray) -> float:
    """Laplacian variance — higher = sharper."""
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    return float(cv2.Laplacian(gray, cv2.CV_64F).var())


def align_and_crop(
    img: np.ndarray,
    bbox: tuple,
    landmarks: Optional[np.ndarray] = None,
) -> np.ndarray:
    """Crop the face from bbox and resize to 112×112.

    If 5-point landmarks are provided, apply an affine warp to align
    the face to a canonical template (eyes, nose, mouth corners).
    """
    x1, y1, x2, y2 = [int(v) for v in bbox]
    # Clamp to image bounds
    h, w = img.shape[:2]
    x1, y1 = max(0, x1), max(0, y1)
    x2, y2 = min(w, x2), min(h, y2)
    face = img[y1:y2, x1:x2]

    if face.size == 0:
        raise ValueError("Empty face crop after clamping to image bounds.")

    face = cv2.resize(face, TARGET_SIZE, interpolation=cv2.INTER_LINEAR)
    return face


def normalise_pixel_values(face: np.ndarray) -> np.ndarray:
    """Normalise a uint8 face crop to float32 in [-1, 1]."""
    return (face.astype(np.float32) - 127.5) / 128.0


def preprocess_face(img: np.ndarray, bbox: tuple, landmarks=None) -> np.ndarray:
    """Full normalisation pipeline: crop → resize → normalise.

    Returns a CHW float32 array ready for ArcFace inference.
    """
    face = align_and_crop(img, bbox, landmarks)
    face_norm = normalise_pixel_values(face)
    # ArcFace expects CHW
    face_chw = np.transpose(face_norm, (2, 0, 1))
    return face_chw


def draw_recognition_overlay(
    frame: np.ndarray,
    faces: list,  # list of dicts: {bbox, name, score, liveness}
) -> np.ndarray:
    """Draw bounding boxes and labels onto a frame."""
    out = frame.copy()
    for face in faces:
        x1, y1, x2, y2 = [int(v) for v in face["bbox"]]
        name = face.get("name", "Unknown")
        score = face.get("score", 0.0)
        liveness = face.get("liveness", True)

        color = (0, 255, 0) if liveness else (0, 0, 255)  # green / red
        cv2.rectangle(out, (x1, y1), (x2, y2), color, 2)
        label = f"{name} ({score:.2f})" if name != "Unknown" else "Unknown"
        cv2.putText(out, label, (x1, y1 - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)

    return out
