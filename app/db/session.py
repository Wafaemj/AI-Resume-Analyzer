import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase

# ── Database URL from environment ────────────────────────────────────────────
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg2://mercure:mercure123@postgres:5432/mercure_cv",
)

# ── Engine (connection pool) ─────────────────────────────────────────────────
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,   # detects stale connections automatically
    pool_size=5,
    max_overflow=10,
    connect_args={"connect_timeout": 2}, # fail fast if DB is down
)

# ── Session factory ───────────────────────────────────────────────────────────
SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
)


# ── Base class for all ORM models ─────────────────────────────────────────────
class Base(DeclarativeBase):
    pass


def create_all_tables() -> None:
    """Create all tables defined in ORM models. Called once at startup."""
    # Import models here to ensure they are registered on Base.metadata
    from app.db import models  # noqa: F401
    Base.metadata.create_all(bind=engine)


def get_db():
    """FastAPI dependency: yields a DB session and closes it after the request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
