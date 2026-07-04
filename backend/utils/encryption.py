"""AES-256-CBC helpers for embedding encryption/decryption."""
import os
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad, unpad
import numpy as np
from backend.config import get_settings


def _get_key() -> bytes:
    """Derive a 32-byte key from the EMBEDDING_KEY env var."""
    raw = get_settings().EMBEDDING_KEY
    key_bytes = raw.encode("utf-8")[:32]
    # Pad to 32 bytes if shorter (dev only; production keys should be 64-char hex)
    return key_bytes.ljust(32, b"\x00")


def encrypt_embedding(embedding: np.ndarray) -> bytes:
    """Serialise a float32 numpy array and encrypt it with AES-256-CBC.

    Returns: IV (16 bytes) + ciphertext (variable length).
    """
    raw = embedding.astype(np.float32).tobytes()
    iv = os.urandom(16)
    cipher = AES.new(_get_key(), AES.MODE_CBC, iv)
    ciphertext = cipher.encrypt(pad(raw, AES.block_size))
    return iv + ciphertext


def decrypt_embedding(blob: bytes) -> np.ndarray:
    """Decrypt a blob produced by encrypt_embedding and return a float32 array."""
    iv = blob[:16]
    ciphertext = blob[16:]
    cipher = AES.new(_get_key(), AES.MODE_CBC, iv)
    raw = unpad(cipher.decrypt(ciphertext), AES.block_size)
    return np.frombuffer(raw, dtype=np.float32)
