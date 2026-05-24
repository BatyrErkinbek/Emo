from __future__ import annotations

import os
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, declarative_base, sessionmaker


def _db_url() -> str:
    # Can be overridden with DATABASE_URL, e.g. sqlite:///./data.db
    url = os.getenv("DATABASE_URL")
    if url:
        return url

    # Default: pin DB next to backend/ so CWD doesn't create a second empty DB.
    # backend/app/db.py -> backend/defensemood.db
    backend_dir = Path(__file__).resolve().parents[1]
    preferred = (backend_dir / "defensemood.db").resolve()

    # Backward compat: if old root DB exists and preferred doesn't, use old root.
    old_root = (backend_dir.parent / "defensemood.db").resolve()
    path = old_root if (old_root.exists() and not preferred.exists()) else preferred

    # SQLAlchemy expects posix-like absolute path on Windows: sqlite:///C:/...
    return f"sqlite:///{path.as_posix()}"


engine = create_engine(
    _db_url(),
    connect_args={"check_same_thread": False},
    future=True,
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)

Base = declarative_base()


@contextmanager
def db_session() -> Session:
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

