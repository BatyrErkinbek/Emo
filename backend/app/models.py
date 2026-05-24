from __future__ import annotations

import datetime as dt

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    commander_full_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    company: Mapped[str | None] = mapped_column(String(120), nullable=True)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=lambda: dt.datetime.utcnow(), nullable=False)


class Soldier(Base):
    __tablename__ = "soldiers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    age: Mapped[int] = mapped_column(Integer, nullable=False)
    unit: Mapped[str] = mapped_column(String(120), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=lambda: dt.datetime.utcnow(), nullable=False)

    face_images: Mapped[list["SoldierFaceImage"]] = relationship(
        "SoldierFaceImage", back_populates="soldier", cascade="all, delete-orphan"
    )
    sessions: Mapped[list["EmotionSession"]] = relationship(
        "EmotionSession", back_populates="soldier", cascade="all, delete-orphan"
    )


class SoldierFaceImage(Base):
    __tablename__ = "soldier_face_images"
    __table_args__ = (UniqueConstraint("soldier_id", "image_path", name="uq_soldier_image"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    soldier_id: Mapped[int] = mapped_column(ForeignKey("soldiers.id", ondelete="CASCADE"), nullable=False, index=True)
    image_path: Mapped[str] = mapped_column(String(500), nullable=False)

    embedding_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=lambda: dt.datetime.utcnow(), nullable=False)

    soldier: Mapped["Soldier"] = relationship("Soldier", back_populates="face_images")


class EmotionSession(Base):
    __tablename__ = "emotion_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    soldier_id: Mapped[int | None] = mapped_column(ForeignKey("soldiers.id", ondelete="SET NULL"), nullable=True)

    started_at: Mapped[dt.datetime] = mapped_column(DateTime, default=lambda: dt.datetime.utcnow(), nullable=False)
    ended_at: Mapped[dt.datetime | None] = mapped_column(DateTime, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    summary_json: Mapped[str | None] = mapped_column(Text, nullable=True)

    soldier: Mapped["Soldier | None"] = relationship("Soldier", back_populates="sessions")
    events: Mapped[list["EmotionEvent"]] = relationship(
        "EmotionEvent", back_populates="session", cascade="all, delete-orphan"
    )


class EmotionEvent(Base):
    __tablename__ = "emotion_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("emotion_sessions.id", ondelete="CASCADE"), nullable=False, index=True)

    ts: Mapped[dt.datetime] = mapped_column(DateTime, default=lambda: dt.datetime.utcnow(), nullable=False)
    emotion: Mapped[str] = mapped_column(String(40), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    face_box_json: Mapped[str | None] = mapped_column(Text, nullable=True)

    session: Mapped["EmotionSession"] = relationship("EmotionSession", back_populates="events")

