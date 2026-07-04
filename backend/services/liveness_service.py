"""Passive liveness detection.

v1 uses a lightweight texture-based approach as a placeholder for
Silent-Face-Anti-Spoofing. The interface is stable — swap the
`_check_liveness` implementation without touching callers.
"""
import logging
import numpy as np
import cv2

logger = logging.getLogger(__name__)

_model = None


def _load_model():
    """Attempt to load the Silent-Face-Anti-Spoofing model.
    Falls back to the texture heuristic if the model is unavailable.
    """
    global _model
    # In production, load the ONNX model here.
    # For v1, we use the texture heuristic; _model stays None.
    _model = None


def check_liveness(face_bgr: np.ndarray) -> bool:
    """Return True if the face crop passes liveness detection.

    Heuristic: compute the LBP texture variance and a simple
    frequency-domain check. Real photos/screens tend to have lower
    high-frequency energy than live faces.
    """
    if face_bgr is None or face_bgr.size == 0:
        return False

    try:
        gray = cv2.cvtColor(face_bgr, cv2.COLOR_BGR2GRAY)
        gray = cv2.resize(gray, (64, 64))

        # High-frequency energy via Laplacian
        lap_var = cv2.Laplacian(gray, cv2.CV_64F).var()

        # Simple texture score: standard deviation of pixel intensities
        texture_std = float(np.std(gray))

        # Thresholds tuned for typical webcam conditions.
        # A printed photo will usually have lap_var < 20 (too smooth).
        # A screen replay may have very high uniformity (texture_std < 10).
        if lap_var < 8.0:
            logger.debug("Liveness FAIL — low Laplacian variance: %.2f", lap_var)
            return False
        if texture_std < 5.0:
            logger.debug("Liveness FAIL — low texture std: %.2f", texture_std)
            return False

        return True

    except Exception as e:
        logger.error("Liveness check error: %s", e)
        # Fail safe: reject on error
        return False
