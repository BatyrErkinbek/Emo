from __future__ import annotations

import datetime as dt
import json
import os
from pathlib import Path

from fastapi import Depends, FastAPI, File, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from . import auth
from .db import Base, db_session, engine
from .models import EmotionEvent, EmotionSession, Soldier, SoldierFaceImage, User
from .schemas import (
    AuthLoginIn,
    AuthRegisterIn,
    CabinetOverviewOut,
    FrameAnalyzeIn,
    FrameAnalyzeOut,
    KnownFacePersonOut,
    KnownFacesExportOut,
    Message,
    SessionAnalyticsOut,
    SessionOut,
    SessionStartIn,
    SoldierFaceImageOut,
    SoldierIn,
    SoldierOut,
    SoldierProfileOut,
    SoldierSessionBriefOut,
    UserOut,
)
from .vision.emotion import EmotionAnalyzer
from .vision.faceid import FaceIdEngine, embedding_from_json, embedding_to_json
from .vision.known_faces import known_faces_path
from .vision.utils import decode_base64_image, frame_quality_warnings


APP_NAME = "DefenseMood AI"

STATIC_DIR = Path(__file__).resolve().parents[2] / "static"
DATA_DIR = Path(os.getenv("DATA_DIR", Path(__file__).resolve().parents[2] / "data")).resolve()
DATA_DIR.mkdir(parents=True, exist_ok=True)
(DATA_DIR / "faces").mkdir(parents=True, exist_ok=True)


app = FastAPI(title=APP_NAME)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


def _get_db() -> Session:
    with db_session() as db:
        yield db


emotion_analyzer = EmotionAnalyzer()
face_engine = FaceIdEngine()


def _export_known_faces_from_db(db: Session) -> tuple[str, int, int | None]:
    """
    Internal helper: export Soldier+Face embeddings into known_faces.json.
    Returns (path, count, embedding_dim).
    """
    known: list[dict] = []
    embedding_dim: int | None = None

    soldiers = db.execute(select(Soldier).order_by(Soldier.id.asc())).scalars().all()
    for s in soldiers:
        imgs = sorted((s.face_images or []), key=lambda r: r.created_at or dt.datetime.min, reverse=True)
        emb: list[float] | None = None
        for img in imgs:
            e = embedding_from_json(img.embedding_json)
            if e:
                emb = e
                break
        if emb is None:
            continue
        if embedding_dim is None:
            embedding_dim = len(emb)
        if embedding_dim is not None and len(emb) != embedding_dim:
            continue
        known.append({"id": str(s.id), "name": s.full_name, "position": s.unit, "embedding": emb})

    path = known_faces_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    # Ensure stable UTF-8 for Cyrillic
    path.write_text(json.dumps(known, ensure_ascii=False), encoding="utf-8")
    return str(path), len(known), embedding_dim


@app.on_event("startup")
def _startup() -> None:
    Base.metadata.create_all(bind=engine)
    # Lightweight migration for existing SQLite databases
    with engine.connect() as conn:
        try:
            cols = conn.execute(text("PRAGMA table_info(users)")).fetchall()
            names = {c[1] for c in cols}  # (cid, name, type, notnull, dflt, pk)
            if "commander_full_name" not in names:
                conn.execute(text("ALTER TABLE users ADD COLUMN commander_full_name VARCHAR(200)"))
            if "company" not in names:
                conn.execute(text("ALTER TABLE users ADD COLUMN company VARCHAR(120)"))
            conn.commit()
        except Exception:
            pass


@app.get("/", response_class=HTMLResponse)
def login_page() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard_page(user: User = Depends(auth.require_auth)) -> FileResponse:
    return FileResponse(STATIC_DIR / "dashboard.html")


@app.get("/admin", response_class=HTMLResponse)
def admin_page(user: User = Depends(auth.require_auth)) -> FileResponse:
    return FileResponse(STATIC_DIR / "admin.html")


@app.get("/cabinet", response_class=HTMLResponse)
def cabinet_page(user: User = Depends(auth.require_auth)) -> FileResponse:
    return FileResponse(STATIC_DIR / "admin.html")


@app.get("/api/me", response_model=UserOut)
def api_me(user: User = Depends(auth.require_auth)) -> UserOut:
    return UserOut(
        id=user.id,
        username=user.username,
        commander_full_name=user.commander_full_name,
        company=user.company,
        created_at=user.created_at,
    )


@app.post("/api/auth/register", response_model=UserOut)
def api_register(payload: AuthRegisterIn, response: Response, db: Session = Depends(_get_db)) -> UserOut:
    existing = db.execute(select(User).where(User.username == payload.username)).scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=400, detail="Username already exists")
    user = User(
        username=payload.username,
        password_hash=auth.hash_password(payload.password),
        commander_full_name=payload.commander_full_name,
        company=payload.company,
    )
    db.add(user)
    db.flush()

    token = auth.create_token(user_id=user.id, username=user.username)
    auth.set_auth_cookie(response, token)
    return UserOut(
        id=user.id,
        username=user.username,
        commander_full_name=user.commander_full_name,
        company=user.company,
        created_at=user.created_at,
    )


@app.post("/api/auth/login", response_model=UserOut)
def api_login(payload: AuthLoginIn, response: Response, db: Session = Depends(_get_db)) -> UserOut:
    user = db.execute(select(User).where(User.username == payload.username)).scalar_one_or_none()
    if not user or not auth.verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=400, detail="Invalid username or password")
    token = auth.create_token(user_id=user.id, username=user.username)
    auth.set_auth_cookie(response, token)
    return UserOut(
        id=user.id,
        username=user.username,
        commander_full_name=user.commander_full_name,
        company=user.company,
        created_at=user.created_at,
    )


@app.post("/api/auth/logout", response_model=Message)
def api_logout(response: Response) -> Message:
    auth.clear_auth_cookie(response)
    return Message(message="Logged out")


@app.get("/api/health", response_model=dict)
def api_health() -> dict:
    return {"ok": True, "emotion_mode": emotion_analyzer.mode, "face_id_enabled": face_engine.enabled}


# --- Soldiers (Admin) ---


@app.get("/api/soldiers", response_model=list[SoldierOut])
def api_list_soldiers(
    q: str | None = None,
    unit: str | None = None,
    user: User = Depends(auth.require_auth),
    db: Session = Depends(_get_db),
) -> list[SoldierOut]:
    stmt = select(Soldier)
    if q:
        stmt = stmt.where(Soldier.full_name.ilike(f"%{q}%"))
    if unit:
        stmt = stmt.where(Soldier.unit == unit)
    stmt = stmt.order_by(Soldier.created_at.desc())
    rows = db.execute(stmt).scalars().all()
    return [
        SoldierOut(
            id=s.id,
            full_name=s.full_name,
            age=s.age,
            unit=s.unit,
            notes=s.notes,
            created_at=s.created_at,
        )
        for s in rows
    ]


@app.post("/api/soldiers", response_model=SoldierOut)
def api_create_soldier(
    payload: SoldierIn,
    user: User = Depends(auth.require_auth),
    db: Session = Depends(_get_db),
) -> SoldierOut:
    soldier = Soldier(full_name=payload.full_name, age=payload.age, unit=payload.unit, notes=payload.notes)
    db.add(soldier)
    db.flush()
    return SoldierOut(
        id=soldier.id,
        full_name=soldier.full_name,
        age=soldier.age,
        unit=soldier.unit,
        notes=soldier.notes,
        created_at=soldier.created_at,
    )


@app.put("/api/soldiers/{soldier_id}", response_model=SoldierOut)
def api_update_soldier(
    soldier_id: int,
    payload: SoldierIn,
    user: User = Depends(auth.require_auth),
    db: Session = Depends(_get_db),
) -> SoldierOut:
    soldier = db.get(Soldier, soldier_id)
    if not soldier:
        raise HTTPException(status_code=404, detail="Soldier not found")
    soldier.full_name = payload.full_name
    soldier.age = payload.age
    soldier.unit = payload.unit
    soldier.notes = payload.notes
    db.add(soldier)
    db.flush()
    return SoldierOut(
        id=soldier.id,
        full_name=soldier.full_name,
        age=soldier.age,
        unit=soldier.unit,
        notes=soldier.notes,
        created_at=soldier.created_at,
    )


@app.delete("/api/soldiers/{soldier_id}", response_model=Message)
def api_delete_soldier(
    soldier_id: int,
    user: User = Depends(auth.require_auth),
    db: Session = Depends(_get_db),
) -> Message:
    soldier = db.get(Soldier, soldier_id)
    if not soldier:
        raise HTTPException(status_code=404, detail="Soldier not found")
    db.delete(soldier)
    return Message(message="Deleted")


@app.get("/api/soldiers/{soldier_id}/faces", response_model=list[SoldierFaceImageOut])
def api_list_faces(
    soldier_id: int,
    user: User = Depends(auth.require_auth),
    db: Session = Depends(_get_db),
) -> list[SoldierFaceImageOut]:
    soldier = db.get(Soldier, soldier_id)
    if not soldier:
        raise HTTPException(status_code=404, detail="Soldier not found")
    return [
        SoldierFaceImageOut(id=img.id, soldier_id=img.soldier_id, image_path=img.image_path, created_at=img.created_at)
        for img in soldier.face_images
    ]


@app.post("/api/soldiers/{soldier_id}/faces", response_model=SoldierFaceImageOut)
async def api_add_face_image(
    soldier_id: int,
    file: UploadFile = File(...),
    user: User = Depends(auth.require_auth),
    db: Session = Depends(_get_db),
) -> SoldierFaceImageOut:
    soldier = db.get(Soldier, soldier_id)
    if not soldier:
        raise HTTPException(status_code=404, detail="Soldier not found")

    ext = (Path(file.filename or "").suffix or ".jpg").lower()
    safe_name = f"soldier_{soldier_id}_{int(dt.datetime.utcnow().timestamp())}{ext}"
    out_path = (DATA_DIR / "faces" / safe_name).resolve()
    content = await file.read()
    out_path.write_bytes(content)

    embedding = None
    try:
        # Compute embedding best-effort
        import numpy as np
        from PIL import Image

        img = Image.open(out_path).convert("RGB")
        rgb = np.array(img)
        embedding = face_engine.compute_embedding_from_rgb(rgb)
    except Exception:
        embedding = None

    if embedding is None:
        raise HTTPException(status_code=400, detail="Лицо не найдено на фото. Загрузите более чёткое фото лица.")

    row = SoldierFaceImage(soldier_id=soldier_id, image_path=str(out_path), embedding_json=embedding_to_json(embedding))
    db.add(row)
    db.flush()
    # Auto-export so video pipeline works immediately (no manual steps)
    try:
        _export_known_faces_from_db(db)
    except Exception:
        pass
    return SoldierFaceImageOut(id=row.id, soldier_id=row.soldier_id, image_path=row.image_path, created_at=row.created_at)


@app.post("/api/soldiers/{soldier_id}/faces/capture", response_model=SoldierFaceImageOut)
def api_capture_face_image(
    soldier_id: int,
    payload: dict,
    user: User = Depends(auth.require_auth),
    db: Session = Depends(_get_db),
) -> SoldierFaceImageOut:
    soldier = db.get(Soldier, soldier_id)
    if not soldier:
        raise HTTPException(status_code=404, detail="Soldier not found")
    image_b64 = payload.get("image_b64")
    if not image_b64:
        raise HTTPException(status_code=422, detail="image_b64 is required")

    rgb = decode_base64_image(image_b64)

    out_path = (DATA_DIR / "faces" / f"soldier_{soldier_id}_{int(dt.datetime.utcnow().timestamp())}.jpg").resolve()
    try:
        from PIL import Image

        Image.fromarray(rgb).save(out_path, format="JPEG", quality=92)
    except Exception:
        out_path.write_bytes(b"")

    embedding = face_engine.compute_embedding_from_rgb(rgb)
    if embedding is None:
        raise HTTPException(status_code=400, detail="Лицо не найдено на кадре. Улучшите освещение и попробуйте снова.")
    row = SoldierFaceImage(soldier_id=soldier_id, image_path=str(out_path), embedding_json=embedding_to_json(embedding))
    db.add(row)
    db.flush()
    # Auto-export so video pipeline works immediately (no manual steps)
    try:
        _export_known_faces_from_db(db)
    except Exception:
        pass
    return SoldierFaceImageOut(id=row.id, soldier_id=row.soldier_id, image_path=row.image_path, created_at=row.created_at)


@app.delete("/api/faces/{face_id}", response_model=Message)
def api_delete_face_image(
    face_id: int,
    user: User = Depends(auth.require_auth),
    db: Session = Depends(_get_db),
) -> Message:
    row = db.get(SoldierFaceImage, face_id)
    if not row:
        raise HTTPException(status_code=404, detail="Face image not found")
    try:
        Path(row.image_path).unlink(missing_ok=True)
    except Exception:
        pass
    db.delete(row)
    # Auto-export so deletions are reflected immediately
    try:
        _export_known_faces_from_db(db)
    except Exception:
        pass
    return Message(message="Deleted")


# --- Sessions & Frame analysis ---


@app.post("/api/sessions/start", response_model=SessionOut)
def api_session_start(
    payload: SessionStartIn,
    user: User = Depends(auth.require_auth),
    db: Session = Depends(_get_db),
) -> SessionOut:
    session = EmotionSession(soldier_id=payload.soldier_id, is_active=True)
    db.add(session)
    db.flush()
    return SessionOut(
        id=session.id,
        soldier_id=session.soldier_id,
        started_at=session.started_at,
        ended_at=session.ended_at,
        is_active=session.is_active,
        summary_json=session.summary_json,
    )


@app.post("/api/sessions/{session_id}/stop", response_model=SessionOut)
def api_session_stop(
    session_id: int,
    user: User = Depends(auth.require_auth),
    db: Session = Depends(_get_db),
) -> SessionOut:
    session = db.get(EmotionSession, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    session.is_active = False
    session.ended_at = dt.datetime.utcnow()
    db.add(session)
    db.flush()
    return SessionOut(
        id=session.id,
        soldier_id=session.soldier_id,
        started_at=session.started_at,
        ended_at=session.ended_at,
        is_active=session.is_active,
        summary_json=session.summary_json,
    )


@app.post("/api/analyze_frame", response_model=FrameAnalyzeOut)
def api_analyze_frame(
    payload: FrameAnalyzeIn,
    user: User = Depends(auth.require_auth),
    db: Session = Depends(_get_db),
) -> FrameAnalyzeOut:
    session = db.get(EmotionSession, payload.session_id)
    if not session or not session.is_active:
        raise HTTPException(status_code=400, detail="Session not active")

    rgb = decode_base64_image(payload.image_b64)
    warnings = frame_quality_warnings(rgb)
    primary_face_box = face_engine.detect_primary_face_box_rgb(rgb) if face_engine.enabled else None
    if primary_face_box is None:
        warnings = (warnings or []) + ["Лицо не найдено: подвиньтесь ближе и смотрите прямо в камеру."]

    # 1) Emotion
    er = emotion_analyzer.analyze(rgb)
    # If emotion detector didn't provide a box, use Face ID detector box for UI debug
    if er.face_box is None and primary_face_box is not None:
        er.face_box = primary_face_box

    # 2) Face ID (best-effort)
    matched_id = session.soldier_id
    matched_name = None
    face_engine_name = face_engine.engine_name() if face_engine.enabled else "disabled"
    face_confidence = None
    face_distance = None

    if session.soldier_id is None and face_engine.enabled:
        embedding = face_engine.compute_embedding_from_rgb(rgb)
        if embedding is not None:
            known_rows = (
                db.execute(select(SoldierFaceImage, Soldier).join(Soldier, Soldier.id == SoldierFaceImage.soldier_id))
                .all()
            )
            known: list[tuple[int, str, list[float]]] = []
            for face_row, soldier_row in known_rows:
                emb = embedding_from_json(face_row.embedding_json)
                if emb is None:
                    continue
                # Filter incompatible embeddings (e.g., old 128-d face_recognition vs 512-d insightface)
                if len(emb) != len(embedding):
                    continue
                known.append((soldier_row.id, soldier_row.full_name, emb))

            match = face_engine.match(embedding, known)
            matched_id = match.soldier_id
            matched_name = match.soldier_name
            face_engine_name = match.engine or face_engine_name
            face_confidence = float(match.confidence)
            face_distance = float(match.distance) if match.distance is not None else None

            if matched_id is not None:
                session.soldier_id = matched_id
                db.add(session)

    # 3) Persist event
    evt = EmotionEvent(
        session_id=session.id,
        emotion=er.emotion_ru,
        confidence=float(er.confidence),
        face_box_json=json.dumps(er.face_box, ensure_ascii=False) if er.face_box else None,
    )
    db.add(evt)
    db.flush()

    if matched_id is not None and matched_name is None:
        soldier = db.get(Soldier, matched_id)
        matched_name = soldier.full_name if soldier else None

    return FrameAnalyzeOut(
        session_id=session.id,
        emotion=er.emotion_ru,
        confidence=float(er.confidence),
        soldier_id=matched_id,
        soldier_name=matched_name,
        face_box=er.face_box,
        warnings=warnings or None,
        face_engine=face_engine_name,
        face_confidence=face_confidence,
        face_distance=face_distance,
    )


@app.get("/api/sessions/{session_id}/analytics", response_model=SessionAnalyticsOut)
def api_session_analytics(
    session_id: int,
    user: User = Depends(auth.require_auth),
    db: Session = Depends(_get_db),
) -> SessionAnalyticsOut:
    session = db.get(EmotionSession, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    events = db.execute(select(EmotionEvent).where(EmotionEvent.session_id == session_id).order_by(EmotionEvent.ts.asc())).scalars().all()
    if not events:
        return SessionAnalyticsOut(
            session_id=session_id,
            timeline=[],
            percentages={},
            conclusion="Недостаточно данных для вывода.",
            recommendations=["Проведите сессию дольше (30–60 секунд) для более точной картины."],
        )

    counts: dict[str, int] = {}
    timeline = []
    for e in events:
        counts[e.emotion] = counts.get(e.emotion, 0) + 1
        timeline.append(
            {"t": e.ts.isoformat(), "emotion": e.emotion, "confidence": e.confidence}
        )

    total = sum(counts.values())
    percentages = {k: round(v * 100.0 / total, 1) for k, v in sorted(counts.items(), key=lambda x: -x[1])}

    stress_score = (
        percentages.get("стресс", 0.0)
        + percentages.get("злость", 0.0) * 0.6
        + percentages.get("страх", 0.0) * 0.8
        + percentages.get("грусть", 0.0) * 0.4
        + percentages.get("усталость", 0.0) * 0.7
    )

    if stress_score >= 55:
        conclusion = "Высокая вероятность перегрузки/стресса. Рекомендуется психологическая поддержка."
        recs = [
            "Сделать перерыв 10–15 минут, дыхательная техника 4-7-8.",
            "Короткая прогулка/легкая физическая активность.",
            "При возможности — разговор с психологом/медиком.",
            "Оценить нагрузку и качество сна за последние 24 часа.",
        ]
    elif stress_score >= 30:
        conclusion = "Умеренный уровень напряжения. Желательно профилактические меры."
        recs = [
            "Перерыв и восстановление (вода, еда, 5–10 минут отдыха).",
            "Снижение стимулов: тишина, короткая релаксация.",
            "Проверка: есть ли факторы тревоги/конфликта в подразделении.",
        ]
    else:
        conclusion = "Состояние в пределах нормы. Продолжайте мониторинг."
        recs = [
            "Сохранять режим сна и питания.",
            "Периодический мониторинг в течение недели.",
        ]

    return SessionAnalyticsOut(
        session_id=session_id,
        timeline=timeline,
        percentages=percentages,
        conclusion=conclusion,
        recommendations=recs,
    )


# --- Cabinet / soldier analytics ---


def _percentages_from_counts(counts: dict[str, int]) -> dict[str, float]:
    total = sum(counts.values())
    if total <= 0:
        return {}
    return {k: round(v * 100.0 / total, 1) for k, v in sorted(counts.items(), key=lambda x: -x[1])}


def _stress_score_from_percentages(percentages: dict[str, float]) -> float:
    return float(
        percentages.get("стресс", 0.0)
        + percentages.get("злость", 0.0) * 0.6
        + percentages.get("страх", 0.0) * 0.8
        + percentages.get("грусть", 0.0) * 0.4
        + percentages.get("усталость", 0.0) * 0.7
    )


def _anxiety_score_from_percentages(percentages: dict[str, float]) -> float:
    return float(
        percentages.get("страх", 0.0) * 1.0
        + percentages.get("стресс", 0.0) * 0.7
        + percentages.get("удивление", 0.0) * 0.35
    )


def _stability_score_from_percentages(percentages: dict[str, float]) -> float:
    positive = percentages.get("нейтрально", 0.0) + percentages.get("радость", 0.0) * 1.1
    negative = _stress_score_from_percentages(percentages) * 0.85
    return max(0.0, min(100.0, positive - negative * 0.35 + 25.0))


def _status_from_stress(stress: float) -> tuple[str, str]:
    if stress >= 55:
        return "critical", "Критический"
    if stress >= 30:
        return "tense", "Напряжённый"
    return "stable", "Стабильный"


def _conclusion_from_stress(stress: float) -> tuple[str, list[str]]:
    if stress >= 55:
        return (
            "Высокая вероятность перегрузки/стресса. Рекомендуется психологическая поддержка.",
            [
                "Сделать перерыв 10–15 минут, дыхательная техника 4-7-8.",
                "Короткая прогулка или лёгкая физическая активность.",
                "При возможности — разговор с психологом/медиком.",
            ],
        )
    if stress >= 30:
        return (
            "Умеренный уровень напряжения. Желательны профилактические меры.",
            [
                "Перерыв и восстановление (вода, 5–10 минут отдыха).",
                "Снижение стимулов: тишина, короткая релаксация.",
            ],
        )
    return (
        "Состояние в пределах нормы. Продолжайте мониторинг.",
        ["Сохранять режим сна и питания.", "Периодический мониторинг в течение недели."],
    )


@app.get("/api/cabinet/overview", response_model=CabinetOverviewOut)
def api_cabinet_overview(
    user: User = Depends(auth.require_auth),
    db: Session = Depends(_get_db),
) -> CabinetOverviewOut:
    soldiers = db.execute(select(Soldier)).scalars().all()
    sessions = db.execute(select(EmotionSession)).scalars().all()
    with_faces = sum(1 for s in soldiers if (s.face_images or []))
    active = sum(1 for s in sessions if s.is_active)

    if not soldiers:
        summary = "База подчинённых пуста. Добавьте солдат в разделе управления."
    elif active:
        summary = f"Активных сессий мониторинга: {active}. Система работает в штатном режиме."
    else:
        summary = f"Под контролем {len(soldiers)} чел. Запустите сессию на Dashboard для нового анализа."

    return CabinetOverviewOut(
        commander_full_name=user.commander_full_name,
        company=user.company,
        username=user.username,
        soldiers_total=len(soldiers),
        soldiers_with_face_id=with_faces,
        sessions_total=len(sessions),
        active_sessions=active,
        system_ok=True,
        emotion_mode=emotion_analyzer.mode,
        face_id_enabled=face_engine.enabled,
        summary=summary,
    )


@app.get("/api/soldiers/{soldier_id}/avatar")
def api_soldier_avatar(
    soldier_id: int,
    user: User = Depends(auth.require_auth),
    db: Session = Depends(_get_db),
) -> FileResponse:
    soldier = db.get(Soldier, soldier_id)
    if not soldier:
        raise HTTPException(status_code=404, detail="Soldier not found")
    imgs = sorted((soldier.face_images or []), key=lambda r: r.created_at or dt.datetime.min, reverse=True)
    if not imgs:
        raise HTTPException(status_code=404, detail="No face image")
    path = Path(imgs[0].image_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Image file missing")
    return FileResponse(path)


@app.get("/api/soldiers/{soldier_id}/profile", response_model=SoldierProfileOut)
def api_soldier_profile(
    soldier_id: int,
    user: User = Depends(auth.require_auth),
    db: Session = Depends(_get_db),
) -> SoldierProfileOut:
    soldier = db.get(Soldier, soldier_id)
    if not soldier:
        raise HTTPException(status_code=404, detail="Soldier not found")

    sessions = (
        db.execute(
            select(EmotionSession)
            .where(EmotionSession.soldier_id == soldier_id)
            .order_by(EmotionSession.started_at.desc())
        )
        .scalars()
        .all()
    )

    counts: dict[str, int] = {}
    timeline: list[dict] = []
    last_event: EmotionEvent | None = None
    recent_sessions: list[SoldierSessionBriefOut] = []

    for sess in sessions[:12]:
        events = (
            db.execute(
                select(EmotionEvent)
                .where(EmotionEvent.session_id == sess.id)
                .order_by(EmotionEvent.ts.asc())
            )
            .scalars()
            .all()
        )
        sess_counts: dict[str, int] = {}
        for e in events:
            counts[e.emotion] = counts.get(e.emotion, 0) + 1
            sess_counts[e.emotion] = sess_counts.get(e.emotion, 0) + 1
            timeline.append({"t": e.ts.isoformat(), "emotion": e.emotion, "confidence": e.confidence})
            if last_event is None or e.ts > last_event.ts:
                last_event = e

        sess_pct = _percentages_from_counts(sess_counts)
        sess_stress = _stress_score_from_percentages(sess_pct)
        top_emotion = max(sess_counts.items(), key=lambda x: x[1])[0] if sess_counts else None
        recent_sessions.append(
            SoldierSessionBriefOut(
                id=sess.id,
                started_at=sess.started_at,
                ended_at=sess.ended_at,
                is_active=sess.is_active,
                events_count=len(events),
                stress_score=round(sess_stress, 1),
                top_emotion=top_emotion,
            )
        )

    percentages = _percentages_from_counts(counts)
    stress = _stress_score_from_percentages(percentages)
    anxiety = _anxiety_score_from_percentages(percentages)
    stability = _stability_score_from_percentages(percentages)
    status, status_label = _status_from_stress(stress)
    conclusion, recs = _conclusion_from_stress(stress)

    last_activity = None
    if last_event:
        last_activity = last_event.ts
    elif sessions:
        last_activity = sessions[0].ended_at or sessions[0].started_at

    timeline = timeline[-80:]

    return SoldierProfileOut(
        soldier=SoldierOut(
            id=soldier.id,
            full_name=soldier.full_name,
            age=soldier.age,
            unit=soldier.unit,
            notes=soldier.notes,
            created_at=soldier.created_at,
        ),
        has_avatar=bool(soldier.face_images),
        face_images_count=len(soldier.face_images or []),
        sessions_count=len(sessions),
        events_count=sum(counts.values()),
        last_activity=last_activity,
        current_emotion=last_event.emotion if last_event else None,
        current_confidence=float(last_event.confidence) if last_event else None,
        percentages=percentages,
        stress_score=round(stress, 1),
        anxiety_score=round(anxiety, 1),
        stability_score=round(stability, 1),
        status=status,
        status_label=status_label,
        timeline=timeline,
        recent_sessions=recent_sessions[:6],
        conclusion=conclusion if counts else "Недостаточно данных мониторинга. Проведите сессию на Dashboard.",
        recommendations=recs if counts else ["Запустите сессию с камерой на Dashboard (30–60 сек)."],
    )


# --- Known faces JSON (for video pipeline) ---


@app.get("/api/known_faces", response_model=list[KnownFacePersonOut])
def api_known_faces_list(user: User = Depends(auth.require_auth)) -> list[KnownFacePersonOut]:
    """
    Returns current known_faces.json contents (without full embeddings).
    """
    path = known_faces_path()
    if not path.exists():
        return []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return []
    if not isinstance(raw, list):
        return []
    out: list[KnownFacePersonOut] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        pid = str(item.get("id") or item.get("person_id") or "")
        name = str(item.get("name") or item.get("full_name") or "").strip()
        position = str(item.get("position") or item.get("role") or item.get("unit") or "").strip()
        emb = item.get("embedding") or []
        if not pid or not name or not isinstance(emb, list):
            continue
        out.append(KnownFacePersonOut(id=pid, name=name, position=position, embedding_dim=len(emb)))
    return out


@app.post("/api/known_faces/export", response_model=KnownFacesExportOut)
def api_known_faces_export(user: User = Depends(auth.require_auth), db: Session = Depends(_get_db)) -> KnownFacesExportOut:
    """
    Export embeddings from DB (Soldier + SoldierFaceImage.embedding_json) into known_faces.json.

    This allows using the existing Admin UI (soldiers + face images) as the "editor" for
    the lightweight JSON database used by the realtime video pipeline.
    """
    path, count, embedding_dim = _export_known_faces_from_db(db)
    return KnownFacesExportOut(path=path, count=count, embedding_dim=embedding_dim)

