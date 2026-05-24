from __future__ import annotations

import datetime as dt
from typing import Any

from pydantic import BaseModel, Field


class Message(BaseModel):
    ok: bool = True
    message: str


class AuthRegisterIn(BaseModel):
    commander_full_name: str = Field(min_length=2, max_length=200)
    company: str = Field(min_length=1, max_length=120)
    username: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=6, max_length=128)


class AuthLoginIn(BaseModel):
    username: str
    password: str


class UserOut(BaseModel):
    id: int
    username: str
    commander_full_name: str | None = None
    company: str | None = None
    created_at: dt.datetime


class SoldierIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=200)
    age: int = Field(ge=16, le=80)
    unit: str = Field(min_length=1, max_length=120)
    notes: str | None = None


class SoldierOut(BaseModel):
    id: int
    full_name: str
    age: int
    unit: str
    notes: str | None
    created_at: dt.datetime


class SoldierFaceImageOut(BaseModel):
    id: int
    soldier_id: int
    image_path: str
    created_at: dt.datetime


class SessionStartIn(BaseModel):
    soldier_id: int | None = None


class SessionOut(BaseModel):
    id: int
    soldier_id: int | None
    started_at: dt.datetime
    ended_at: dt.datetime | None
    is_active: bool
    summary_json: str | None


class FrameAnalyzeIn(BaseModel):
    session_id: int
    image_b64: str
    ts_ms: int | None = None


class FrameAnalyzeOut(BaseModel):
    session_id: int
    emotion: str
    confidence: float
    soldier_id: int | None = None
    soldier_name: str | None = None
    face_box: dict[str, Any] | None = None
    warnings: list[str] | None = None
    face_engine: str | None = None
    face_confidence: float | None = None
    face_distance: float | None = None


class SessionAnalyticsOut(BaseModel):
    session_id: int
    timeline: list[dict[str, Any]]
    percentages: dict[str, float]
    conclusion: str
    recommendations: list[str]


class KnownFacePersonOut(BaseModel):
    id: str
    name: str
    position: str
    embedding_dim: int


class KnownFacesExportOut(BaseModel):
    path: str
    count: int
    embedding_dim: int | None = None


class CabinetOverviewOut(BaseModel):
    commander_full_name: str | None = None
    company: str | None = None
    username: str
    soldiers_total: int
    soldiers_with_face_id: int
    sessions_total: int
    active_sessions: int
    system_ok: bool
    emotion_mode: str
    face_id_enabled: bool
    summary: str


class SoldierSessionBriefOut(BaseModel):
    id: int
    started_at: dt.datetime
    ended_at: dt.datetime | None
    is_active: bool
    events_count: int
    stress_score: float
    top_emotion: str | None = None


class SoldierProfileOut(BaseModel):
    soldier: SoldierOut
    has_avatar: bool
    face_images_count: int
    sessions_count: int
    events_count: int
    last_activity: dt.datetime | None
    current_emotion: str | None
    current_confidence: float | None
    percentages: dict[str, float]
    stress_score: float
    anxiety_score: float
    stability_score: float
    status: str
    status_label: str
    timeline: list[dict[str, Any]]
    recent_sessions: list[SoldierSessionBriefOut]
    conclusion: str
    recommendations: list[str]

