"""FAISS index management singleton.

The index lives in memory. Reads are thread-safe. All writes must hold _write_lock.
The index is persisted to disk after every enrolment finalisation.
"""
import os
import threading
import logging
from typing import Optional, Tuple, List

import numpy as np
import faiss

from backend.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

_index: Optional[faiss.IndexFlatIP] = None
# Maps FAISS position (int) → student UUID (str)
_id_map: List[str] = []
_write_lock = threading.Lock()
EMBEDDING_DIM = 512


def _index_path() -> str:
    return settings.FAISS_INDEX_PATH


def load_index() -> None:
    """Called on server startup. Always rebuilds from DB (the authoritative source).

    The disk file is a write-cache only; loading it risks using stale or
    corrupted data from a previous buggy session, so we ignore it here.
    """
    global _index, _id_map
    _index = faiss.IndexFlatIP(EMBEDDING_DIM)
    _id_map = []
    with _write_lock:
        _rebuild_from_db()


def rebuild_from_db() -> None:
    """Public helper: resync the FAISS index with the database (e.g. after manual DB edits)."""
    with _write_lock:
        _rebuild_from_db()


def save_index() -> None:
    """Persist the current index and ID map to disk."""
    path = _index_path()
    os.makedirs(os.path.dirname(path) if os.path.dirname(path) else ".", exist_ok=True)
    faiss.write_index(_index, path)
    with open(path + ".ids", "w") as f:
        f.write("\n".join(_id_map))
    logger.info("FAISS index saved to disk. %d embeddings.", _index.ntotal)


def add_embedding(student_uuid: str, embedding: np.ndarray) -> None:
    """Add (or replace) a student embedding in the index.

    For re-enrolment (UUID already present) the whole index is rebuilt from the
    database, which is authoritative and avoids fragile in-memory vector
    extraction.  For new students the embedding is simply appended.

    NOTE: enrolment.finalise_enrolment commits the updated blob to the DB
    *before* calling this function, so a DB rebuild always reflects the new
    embedding correctly.
    """
    with _write_lock:
        if student_uuid in _id_map:
            # Re-enrolment path: DB already has the fresh blob — rebuild from it.
            _rebuild_from_db()
        else:
            vec = _normalise(embedding).reshape(1, -1)
            _index.add(vec)
            _id_map.append(student_uuid)
            save_index()


def _rebuild_from_db() -> None:
    """Rebuild the in-memory index and ID map from encrypted blobs in the DB.

    Caller must already hold _write_lock.
    """
    global _id_map
    from backend.database import SessionLocal
    from backend.models.student import StudentEmbedding
    from backend.utils.encryption import decrypt_embedding

    db = SessionLocal()
    try:
        rows = db.query(StudentEmbedding).all()
        _index.reset()
        _id_map.clear()
        for row in rows:
            try:
                vec = decrypt_embedding(row.embedding_blob).astype(np.float32)
                _index.add(_normalise(vec).reshape(1, -1))
                _id_map.append(row.student_id)
            except Exception as exc:
                logger.error("Skipping corrupted embedding student=%s: %s", row.student_id, exc)
        save_index()
        logger.info("FAISS index rebuilt from DB: %d embeddings.", _index.ntotal)
    finally:
        db.close()


def search(embedding: np.ndarray, top_k: int = 1) -> List[Tuple[str, float]]:
    """Return top-k matches as (student_uuid, cosine_similarity) pairs."""
    if _index is None or _index.ntotal == 0:
        return []
    vec = _normalise(embedding).reshape(1, -1)
    distances, indices = _index.search(vec, min(top_k, _index.ntotal))
    results = []
    for dist, idx in zip(distances[0], indices[0]):
        if idx >= 0 and idx < len(_id_map):
            results.append((_id_map[idx], float(dist)))
    return results


def _normalise(vec: np.ndarray) -> np.ndarray:
    """L2-normalise a float32 vector so inner product == cosine similarity."""
    vec = vec.astype(np.float32)
    norm = np.linalg.norm(vec)
    if norm == 0:
        return vec
    return vec / norm


def get_index_size() -> int:
    return _index.ntotal if _index is not None else 0
