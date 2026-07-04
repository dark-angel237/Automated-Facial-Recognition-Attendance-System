from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Application
    APP_ENV: str = "development"
    SECRET_KEY: str = "insecure-dev-secret-change-me"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_HOURS: int = 8
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Database
    DATABASE_URL: str = "sqlite:///./data/afras.db"

    # Camera
    CAMERA_INDEX: int = 0

    # Face recognition
    DETECTOR: str = "mtcnn"
    RECOGNITION_THRESHOLD: float = 0.70
    FRAME_SKIP: int = 3
    MIN_CONSECUTIVE_FRAMES: int = 3

    # Attendance
    GRACE_PERIOD_MINUTES: int = 10
    MIN_ATTENDANCE_PERCENT: int = 75

    # Encryption
    EMBEDDING_KEY: str = "insecure-dev-key-change-me-64-char-hex-value-padded-to-length!!"

    # Email
    SMTP_HOST: str = "smtp.mailtrap.io"
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASS: str = ""
    EMAIL_FROM: str = "noreply@afras.local"

    # SMS
    SMS_PROVIDER: str = "stub"
    TWILIO_SID: str = ""
    TWILIO_TOKEN: str = ""
    TWILIO_FROM: str = ""

    # Paths
    FAISS_INDEX_PATH: str = "data/faiss_index.bin"
    LOG_DIR: str = "logs"


@lru_cache()
def get_settings() -> Settings:
    return Settings()
