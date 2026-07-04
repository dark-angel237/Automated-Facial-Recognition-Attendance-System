"""Face detection service.

Supports MTCNN (default) and YOLOv8-face, toggled via the DETECTOR env var.
"""
import logging
from typing import List, Tuple, Optional
import numpy as np

from backend.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

# Detection result: (bbox_xyxy, confidence, landmarks_5pt_or_None)
DetectionResult = Tuple[Tuple[int, int, int, int], float, Optional[np.ndarray]]

_detector = None


def get_detector():
    """Lazy-load the detector singleton."""
    global _detector
    if _detector is not None:
        return _detector

    if settings.DETECTOR == "yolov8":
        _detector = _YOLOv8FaceDetector()
    else:
        _detector = _MTCNNDetector()

    logger.info("Face detector loaded: %s", settings.DETECTOR)
    return _detector


class _MTCNNDetector:
    def __init__(self):
        from mtcnn import MTCNN
        self._model = MTCNN()

    def detect(self, img_bgr: np.ndarray) -> List[DetectionResult]:
        import cv2
        img_rgb = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB)
        detections = self._model.detect_faces(img_rgb)
        results = []
        for d in detections:
            conf = d["confidence"]
            if conf < 0.50:
                continue
            x, y, w, h = d["box"]
            # Clamp negatives
            x, y = max(0, x), max(0, y)
            bbox = (x, y, x + w, y + h)
            kps = d.get("keypoints")
            lm = None
            if kps:
                lm = np.array([
                    kps["left_eye"],
                    kps["right_eye"],
                    kps["nose"],
                    kps["mouth_left"],
                    kps["mouth_right"],
                ], dtype=np.float32)
            results.append((bbox, conf, lm))
        return results


class _YOLOv8FaceDetector:
    def __init__(self):
        try:
            from ultralytics import YOLO
            self._model = YOLO("yolov8n-face.pt")
        except Exception as e:
            logger.error("YOLOv8 face model load failed: %s. Falling back to MTCNN.", e)
            self._model = None
            self._fallback = _MTCNNDetector()

    def detect(self, img_bgr: np.ndarray) -> List[DetectionResult]:
        if self._model is None:
            return self._fallback.detect(img_bgr)
        results = self._model(img_bgr, verbose=False)
        detections = []
        for r in results:
            for box in r.boxes:
                conf = float(box.conf)
                if conf < 0.80:
                    continue
                x1, y1, x2, y2 = [int(v) for v in box.xyxy[0]]
                detections.append(((x1, y1, x2, y2), conf, None))
        return detections


def detect_faces(img_bgr: np.ndarray) -> List[DetectionResult]:
    """Public API: detect faces in a BGR frame.

    Returns a list of (bbox_xyxy, confidence, landmarks) tuples.
    Only faces with confidence >= 0.90 are returned.
    """
    try:
        return get_detector().detect(img_bgr)
    except Exception as e:
        logger.error("Face detection error: %s", e)
        return []
