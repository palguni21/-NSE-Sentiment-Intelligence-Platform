"""
db/session.py – SQLAlchemy engine & session factory, plus DB init.
Uses synchronous SQLAlchemy (sqlite3 built-in, no aiosqlite needed).
"""
import logging
import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from typing import Generator

logger = logging.getLogger(__name__)


def _get_database_url() -> str:
    """
    Build the DB URL. Always use synchronous sqlite:// driver.
    The DATABASE_URL env var might contain aiosqlite from a parent .env;
    we normalise it here.
    """
    url = os.environ.get("DATABASE_URL", "sqlite:///./crowdwisdom.db")
    # Normalise aiosqlite variant → plain sqlite
    url = url.replace("sqlite+aiosqlite", "sqlite")
    return url


_db_url = _get_database_url()

engine = create_engine(
    _db_url,
    connect_args={"check_same_thread": False},
    echo=False,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db() -> None:
    """Create all tables if they don't exist."""
    from crowdwisdom.db.models import Base  # lazy import to avoid circular
    logger.info("Initialising database tables…")
    Base.metadata.create_all(bind=engine)
    logger.info("Database ready.")


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency – yields a DB session and closes it afterwards."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
