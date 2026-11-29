"""Database engine, session factory and transaction helpers (SQLite + WAL)."""
import logging
import threading
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import get_settings

logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    pass


def _make_engine():
    settings = get_settings()
    db_path = settings.resolved_database_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False},
        pool_pre_ping=True,
        # 25 concurrent readers + writers need more than the default 5+10 connections;
        # SQLite itself serializes writes via busy_timeout regardless of pool size.
        pool_size=20,
        max_overflow=30,
    )

    @event.listens_for(engine, "connect")
    def _set_pragmas(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.close()

    return engine


engine = _make_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_session() -> Session:
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


# Single-process application-level write mutex. SQLite allows only one writer at a time,
# and we need the read-check-write sequence of financial mutations to be atomic with respect
# to other threads in this process. Combined with WAL mode + busy_timeout this serializes
# writers cleanly instead of deadlocking mid-transaction. Documented trade-off vs Postgres.
WRITE_LOCK = threading.RLock()


@contextmanager
def write_transaction():
    """Transaction for financial mutations.

    Serializes all write transactions within this process (SQLite single-writer model) so that
    concurrent submit/approve/PO operations cannot interleave their budget checks. Callers must
    do ALL DB work inside this block; no external HTTP calls allowed here.
    """
    with WRITE_LOCK:
        session = SessionLocal()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()


def init_db():
    from . import models  # noqa: F401 — register models

    Base.metadata.create_all(engine)


def check_health() -> bool:
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        logger.exception("Database health check failed")
        return False
