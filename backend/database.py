import os
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, DeclarativeBase

from backend.config import get_settings

settings = get_settings()

# Ensure the data directory exists before SQLite tries to create the file
os.makedirs("data", exist_ok=True)

engine = create_engine(
    settings.DATABASE_URL,
    connect_args={
        "check_same_thread": False,  # required for multi-threaded FastAPI
        "timeout": 10,               # wait up to 10 s on a locked DB before raising
    },
)


# Enable WAL mode on every new connection.
# WAL allows concurrent readers alongside a writer — essential because
# the recognition pipeline writes attendance records in a background thread
# while the API is simultaneously serving dashboard requests.
@event.listens_for(engine, "connect")
def set_wal_mode(dbapi_conn, _):
    dbapi_conn.execute("PRAGMA journal_mode=WAL;")
    dbapi_conn.execute("PRAGMA foreign_keys=ON;")
    dbapi_conn.execute("PRAGMA synchronous=NORMAL;")  # safe with WAL; faster than FULL


SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    """FastAPI dependency: yields a DB session and ensures cleanup."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
