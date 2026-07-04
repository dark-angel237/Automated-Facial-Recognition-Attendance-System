"""OpenCV webcam capture — exposes a frame generator and helpers for the recognition loop."""
import logging
import threading
from concurrent.futures import ThreadPoolExecutor
from typing import Generator, Optional, Callable
import cv2
import numpy as np

from backend.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

# Module-level camera instance (shared across requests)
_cap: Optional[cv2.VideoCapture] = None
_cap_index: int = -1
_cap_lock = threading.Lock()


def _get_camera_index() -> int:
    """Read camera_index from SystemConfig (DB), fall back to settings.CAMERA_INDEX."""
    try:
        from backend.database import SessionLocal
        from backend.models.course import SystemConfig
        db = SessionLocal()
        try:
            cfg = db.query(SystemConfig).filter_by(key="camera_index").first()
            if cfg is not None:
                return int(cfg.value)
        finally:
            db.close()
    except Exception:
        pass
    return settings.CAMERA_INDEX


def open_camera(index: int) -> cv2.VideoCapture:
    """Open the camera at *index*. Raises RuntimeError if it cannot be opened."""
    cap = cv2.VideoCapture(index)
    if not cap.isOpened():
        raise RuntimeError(
            f"Cannot open camera at index {index}. "
            "Use Admin → System Config → camera_index to pick a different device, "
            "or Admin → System Config → Scan Cameras to find the right index."
        )
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = cap.get(cv2.CAP_PROP_FPS)
    logger.info("Camera opened: index=%d resolution=%dx%d fps=%.1f", index, w, h, fps)
    return cap


def get_camera() -> cv2.VideoCapture:
    global _cap, _cap_index
    with _cap_lock:
        desired = _get_camera_index()
        if _cap is None or not _cap.isOpened() or _cap_index != desired:
            if _cap is not None:
                _cap.release()
                logger.info("Camera released (switching from index %d to %d).", _cap_index, desired)
            _cap = open_camera(desired)
            _cap_index = desired
        return _cap


def release_camera() -> None:
    global _cap, _cap_index
    with _cap_lock:
        if _cap is not None:
            _cap.release()
            _cap = None
            _cap_index = -1
            logger.info("Camera released.")


def _windows_camera_names() -> list[str]:
    """Return camera friendly-names in MSMF enumeration order (Windows only)."""
    import subprocess, sys
    if sys.platform != "win32":
        return []
    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "Get-PnpDevice -Class Camera,Image | Where-Object Status -eq 'OK' | "
             "Sort-Object InstanceId | Select-Object -ExpandProperty FriendlyName"],
            capture_output=True, text=True, timeout=8,
        )
        return [line.strip() for line in result.stdout.splitlines() if line.strip()]
    except Exception:
        return []


def scan_cameras(max_index: int = 5) -> list[dict]:
    """Try indices 0..max_index and return every camera that opens successfully.

    Each entry includes a base64 JPEG thumbnail so the admin UI can show a
    preview frame — making it easy to identify the USB camera vs the built-in.
    """
    import base64
    names = _windows_camera_names()   # best-effort; empty list on non-Windows
    available = []
    for i in range(max_index + 1):
        cap = cv2.VideoCapture(i)
        if not cap.isOpened():
            continue
        w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        # Grab a preview frame
        preview_b64: str | None = None
        for _ in range(5):          # discard first few frames (exposure settling)
            cap.read()
        ret, frame = cap.read()
        if ret and frame is not None:
            thumb = cv2.resize(frame, (160, 120))
            _, buf = cv2.imencode(".jpg", thumb, [cv2.IMWRITE_JPEG_QUALITY, 70])
            preview_b64 = base64.b64encode(buf.tobytes()).decode("utf-8")
        cap.release()
        available.append({
            "index": i,
            "resolution": f"{w}x{h}",
            "name": names[i] if i < len(names) else None,
            "preview": preview_b64,
        })
    return available


def get_frames() -> Generator[bytes, None, None]:
    """Yield JPEG-encoded frames as bytes.

    Used by the MJPEG endpoint and the recognition loop.
    """
    cap = get_camera()
    while True:
        ret, frame = cap.read()
        if not ret:
            logger.warning("Camera read failed — attempting to reconnect.")
            release_camera()
            cap = get_camera()
            continue
        _, jpeg = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
        yield jpeg.tobytes()


def read_frame() -> Optional[np.ndarray]:
    """Read a single BGR frame. Returns None on failure."""
    cap = get_camera()
    ret, frame = cap.read()
    return frame if ret else None


class RecognitionLoop:
    """Background thread that drives the recognition pipeline for a session.

    Frame capture and face detection run on separate threads so that slow
    MTCNN inference never blocks the camera read / streaming path.
    """

    def __init__(
        self,
        session_id: str,
        on_recognition: Callable,
        frame_callback: Optional[Callable] = None,
        recording_path: Optional[str] = None,
    ):
        self.session_id = session_id
        self.on_recognition = on_recognition
        self.frame_callback = frame_callback
        self.recording_path = recording_path
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._writer: Optional[cv2.VideoWriter] = None
        self._rec_frame_n = 0

        # Detection runs in a single-worker pool so it never overlaps itself
        self._exec = ThreadPoolExecutor(max_workers=1, thread_name_prefix=f"detect-{session_id[:8]}")
        self._detect_lock = threading.Lock()
        self._detecting = False

        # Recognition state — shared between capture thread and detection worker
        self._state_lock = threading.Lock()
        self._consecutive: dict[str, int] = {}
        self._confirmed: set[str] = set()

        # Latest face boxes for overlay on streamed frames
        # Each entry: {"bbox": (x1,y1,x2,y2), "recognized": bool, "name": str|None}
        self._faces_lock = threading.Lock()
        self._latest_faces: list[dict] = []

    def start(self) -> None:
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, daemon=True, name=f"recog-{self.session_id}")
        self._thread.start()
        logger.info("Recognition loop started for session %s.", self.session_id)

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=10)
        self._exec.shutdown(wait=False, cancel_futures=True)
        if self._writer is not None:
            self._writer.release()
            self._writer = None
            logger.info("Recording saved: %s", self.recording_path)
        logger.info("Recognition loop stopped for session %s.", self.session_id)

    # ── Detection worker (runs in thread pool, never blocks capture loop) ──────

    def _do_detect(self, frame: np.ndarray, threshold: float, min_consecutive: int) -> None:
        from backend.services.detection_service import detect_faces
        from backend.services.face_service import embedding_from_landmarks, embedding_from_bbox
        from backend.services.faiss_service import search

        try:
            detections = detect_faces(frame)
            detected_uuids: set[str] = set()
            current_faces: list[dict] = []

            for bbox, conf, landmarks in detections:
                embedding = (
                    embedding_from_landmarks(frame, landmarks)
                    if landmarks is not None
                    else embedding_from_bbox(frame, bbox)
                )
                if embedding is None:
                    current_faces.append({"bbox": bbox, "recognized": False, "name": None})
                    continue

                matches = search(embedding, top_k=1)
                if not matches:
                    current_faces.append({"bbox": bbox, "recognized": False, "name": None})
                    continue

                student_uuid, score = matches[0]
                if score < threshold:
                    current_faces.append({"bbox": bbox, "recognized": False, "name": None})
                    continue

                detected_uuids.add(student_uuid)

                with self._state_lock:
                    self._consecutive[student_uuid] = self._consecutive.get(student_uuid, 0) + 1
                    count = self._consecutive[student_uuid]
                    already = student_uuid in self._confirmed
                    if count >= min_consecutive and not already:
                        self._confirmed.add(student_uuid)
                        should_fire = True
                    else:
                        should_fire = False

                # Face is recognized (above threshold); show green box with name
                current_faces.append({"bbox": bbox, "recognized": True, "name": None})

                if should_fire:
                    self.on_recognition(student_uuid, score, frame)
                    logger.info(
                        "Confirmed recognition: student=%s score=%.3f session=%s",
                        student_uuid, score, self.session_id,
                    )

            # Store for the frame-overlay path
            with self._faces_lock:
                self._latest_faces = current_faces

            # Reset streak for students not seen this frame
            with self._state_lock:
                for uid in list(self._consecutive.keys()):
                    if uid not in detected_uuids:
                        self._consecutive[uid] = 0

        except Exception as exc:
            logger.error("Detection worker error (session=%s): %s", self.session_id, exc)
        finally:
            with self._detect_lock:
                self._detecting = False

    # ── Capture loop (never blocks on detection) ───────────────────────────────

    def _run(self) -> None:
        threshold = settings.RECOGNITION_THRESHOLD
        frame_skip = settings.FRAME_SKIP
        min_consecutive = settings.MIN_CONSECUTIVE_FRAMES

        cap = get_camera()
        frame_count = 0

        while not self._stop_event.is_set():
            ret, frame = cap.read()
            if not ret:
                continue

            frame_count += 1

            # ── Video recording (every 3rd frame → ~10 fps evidence video) ──
            if self.recording_path:
                if self._writer is None:
                    h, w = frame.shape[:2]
                    fourcc = cv2.VideoWriter_fourcc(*"avc1")  # H.264 — universally browser-playable
                    self._writer = cv2.VideoWriter(
                        self.recording_path, fourcc, 10.0, (w, h)
                    )
                    logger.info("Recording started: %s (%dx%d)", self.recording_path, w, h)
                if self._rec_frame_n % 3 == 0 and self._writer.isOpened():
                    self._writer.write(frame)
                self._rec_frame_n += 1

            # ── Stream frame to WebSocket clients (overlay detection boxes) ──
            if self.frame_callback:
                display = frame.copy()
                with self._faces_lock:
                    faces = list(self._latest_faces)
                for face in faces:
                    x1, y1, x2, y2 = [int(v) for v in face["bbox"]]
                    color = (0, 210, 0) if face["recognized"] else (0, 0,220)  # BGR
                    cv2.rectangle(display, (x1, y1), (x2, y2), color, 2)
                _, jpeg = cv2.imencode(".jpg", display, [cv2.IMWRITE_JPEG_QUALITY, 80])
                self.frame_callback(jpeg.tobytes())

            # ── Submit detection to worker thread if not already busy ────────
            if frame_count % frame_skip != 0:
                continue

            with self._detect_lock:
                if self._detecting:
                    continue  # previous detection still running — skip this frame
                self._detecting = True

            self._exec.submit(self._do_detect, frame.copy(), threshold, min_consecutive)
