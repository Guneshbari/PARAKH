"""Database connection engine, session management, and dependencies."""
from collections.abc import Generator
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from app.core.config import settings
from app.models.base import Base

# Create SQLAlchemy engine using configured DATABASE_URL
# pool_pre_ping=True tests connections for liveness before checking them out
_connect_args = (
    {"connect_timeout": 10}
    if settings.DATABASE_URL.startswith("postgresql")
    else {}
)
engine = create_engine(
    settings.DATABASE_URL,
    pool_pre_ping=True,
    pool_size=settings.DB_POOL_SIZE,
    max_overflow=settings.DB_MAX_OVERFLOW,
    pool_timeout=settings.DB_POOL_TIMEOUT,
    pool_recycle=settings.DB_POOL_RECYCLE,
    connect_args=_connect_args,
)

# Session factory for generating independent database sessions
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency providing a database session per request.

    Yields:
        Session: Active SQLAlchemy session.

    Ensures the session is closed reliably upon request completion.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


__all__ = ["engine", "SessionLocal", "Base", "get_db"]
