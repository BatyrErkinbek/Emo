from __future__ import annotations

from dataclasses import dataclass
import time
from pathlib import Path

import numpy as np

from .emotion import EmotionAnalyzer
from .faceid import FaceIdEngine
from .known_faces import KnownPerson, known_faces_path, load_known_people
from .tracking import SimpleFaceTracker, Track


@dataclass
class PipelineConfig:
    faceid_every_n_frames: int = 15
    faceid_min_confidence: float = 0.2
    iou_threshold: float = 0.2
    max_miss: int = 15
    draw: bool = True
    font_scale: float = 0.55
    thickness: int = 2


class VideoFacePipeline:
    """
    Unified per-frame pipeline:
      - one-pass face detect (prefer InsightFace) -> list[bbox + embedding]
      - tracking to keep stable IDs across frames
      - FaceID only for new/unknown tracks (cached)
      - emotions for each track with smoothing (EMA + short window cache)
      - OpenCV drawing: name/position above, emotion below
    """

    def __init__(self, face_engine: FaceIdEngine | None = None, emotion: EmotionAnalyzer | None = None, cfg: PipelineConfig | None = None) -> None:
        self.face_engine = face_engine or FaceIdEngine()
        self.emotion = emotion or EmotionAnalyzer()
        self.cfg = cfg or PipelineConfig()

        self.tracker = SimpleFaceTracker(iou_threshold=self.cfg.iou_threshold, max_miss=self.cfg.max_miss)
        self.frame_idx = 0

        self.known_people: list[KnownPerson] = load_known_people()
        self._known_path: Path = known_faces_path()
        self._known_mtime: float = self._known_path.stat().st_mtime if self._known_path.exists() else 0.0
        self._known_check_t: float = time.time()

    def reload_known(self) -> None:
        self.known_people = load_known_people()
        self._known_path = known_faces_path()
        self._known_mtime = self._known_path.stat().st_mtime if self._known_path.exists() else 0.0
        self._known_check_t = time.time()

    def _auto_reload_known_if_changed(self) -> None:
        # Cheap periodic mtime check (so admin edits apply without restart)
        now = time.time()
        if now - self._known_check_t < 1.0:
            return
        self._known_check_t = now
        p = known_faces_path()
        try:
            m = p.stat().st_mtime if p.exists() else 0.0
        except Exception:
            return
        if p != self._known_path or m > self._known_mtime + 1e-6:
            self._known_path = p
            self._known_mtime = m
            self.known_people = load_known_people()

    def _known_for_match(self, embedding_len: int) -> list[tuple[int, str, list[float]]]:
        out: list[tuple[int, str, list[float]]] = []
        for p in self.known_people:
            if len(p.embedding) != embedding_len:
                continue
            # `FaceIdEngine.match` expects (soldier_id:int, name:str, embedding:list[float])
            # We'll map person_id string to a stable int hash for compatibility.
            try:
                pid_int = int(p.person_id)
            except Exception:
                pid_int = abs(hash(p.person_id)) % (2**31 - 1)
            out.append((pid_int, p.name, p.embedding))
        return out

    def process_frame_bgr(self, frame_bgr: np.ndarray) -> tuple[np.ndarray, list[Track]]:
        """
        Input/Output: BGR frame (OpenCV).
        Returns annotated BGR frame and current tracks.
        """
        self.frame_idx += 1
        self._auto_reload_known_if_changed()
        h, w = frame_bgr.shape[:2]

        # Convert once (shared pre-processing)
        try:
            import cv2  # type: ignore

            frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        except Exception:
            frame_rgb = frame_bgr[:, :, ::-1].copy()

        # 1) Detect faces ONCE (prefer one-pass bbox+embedding)
        detected = self.face_engine.detect_faces_with_embeddings_rgb(frame_rgb) if self.face_engine.enabled else []
        det_boxes = [d.bbox for d in detected]

        # 2) Track
        tracks = self.tracker.update(det_boxes, frame_idx=self.frame_idx, frame_w=w, frame_h=h)

        # Helper: map matched detection box -> embedding (if any)
        emb_by_box_key: dict[tuple[int, int, int, int], list[float] | None] = {}
        for d in detected:
            b = d.bbox
            key = (int(b["x"]), int(b["y"]), int(b["w"]), int(b["h"]))
            emb_by_box_key[key] = d.embedding

        # 3) Per-track branches: (FaceID if needed) + emotions always
        for t in tracks:
            box = t.box
            x, y, bw, bh = int(box["x"]), int(box["y"]), int(box["w"]), int(box["h"])
            x2, y2 = min(w, x + bw), min(h, y + bh)
            if x2 <= x or y2 <= y:
                continue
            face_crop_rgb = frame_rgb[y:y2, x:x2]

            # FaceID for new/unknown tracks, throttled
            need_faceid = t.person_id is None
            throttled = (self.frame_idx - t.last_faceid_frame) < max(1, int(self.cfg.faceid_every_n_frames))
            if need_faceid and (not throttled) and self.face_engine.enabled:
                key = (x, y, bw, bh)
                emb = emb_by_box_key.get(key)
                if emb is None:
                    # best-effort: try compute from the known bbox (doesn't re-detect for face_recognition)
                    emb = self.face_engine.compute_embedding_from_rgb_and_box(frame_rgb, box)

                if emb is not None:
                    known = self._known_for_match(len(emb))
                    match = self.face_engine.match(emb, known)
                    t.last_faceid_frame = self.frame_idx
                    if match.soldier_id is not None and float(match.confidence) >= float(self.cfg.faceid_min_confidence):
                        # attach extra metadata from JSON DB
                        chosen: KnownPerson | None = None
                        for p in self.known_people:
                            # best effort mapping
                            if p.name == match.soldier_name:
                                chosen = p
                                break
                        t.person_id = chosen.person_id if chosen else str(match.soldier_id)
                        t.name = chosen.name if chosen else match.soldier_name
                        t.position = chosen.position if chosen else None
                        t.face_confidence = float(match.confidence)

            # Emotion always (shared crop)
            er = self.emotion.analyze_face_crop_rgb(face_crop_rgb)
            t.emotion_history.append((er.emotion_ru, float(er.confidence)))
            sm_label, sm_conf = t.smoother.update(er.emotion_ru, float(er.confidence))
            t.emotion = sm_label
            t.emotion_confidence = sm_conf

        # 4) Draw
        if self.cfg.draw:
            self._draw(frame_bgr, tracks)
        return frame_bgr, tracks

    def _draw(self, frame_bgr: np.ndarray, tracks: list[Track]) -> None:
        try:
            import cv2  # type: ignore
        except Exception:
            return

        for t in tracks:
            b = t.box
            x, y, w, h = int(b["x"]), int(b["y"]), int(b["w"]), int(b["h"])
            x2, y2 = x + w, y + h

            # Color: green if identified, yellow otherwise
            color = (0, 200, 0) if t.person_id is not None else (0, 200, 200)
            cv2.rectangle(frame_bgr, (x, y), (x2, y2), color, int(self.cfg.thickness))

            name = t.name or "Неизвестный"
            pos = t.position or ""
            top_text = f"{name}" + (f" | {pos}" if pos else "")
            emo = t.emotion or "—"
            conf = int(round(100.0 * float(t.emotion_confidence or 0.0)))
            bottom_text = f"{emo} ({conf}%)"

            # Top label
            ty = max(15, y - 10)
            cv2.putText(
                frame_bgr,
                top_text,
                (x, ty),
                cv2.FONT_HERSHEY_SIMPLEX,
                float(self.cfg.font_scale),
                (255, 255, 255),
                2,
                cv2.LINE_AA,
            )
            cv2.putText(
                frame_bgr,
                top_text,
                (x, ty),
                cv2.FONT_HERSHEY_SIMPLEX,
                float(self.cfg.font_scale),
                (0, 0, 0),
                1,
                cv2.LINE_AA,
            )

            # Bottom label
            by = min(frame_bgr.shape[0] - 8, y2 + 18)
            cv2.putText(
                frame_bgr,
                bottom_text,
                (x, by),
                cv2.FONT_HERSHEY_SIMPLEX,
                float(self.cfg.font_scale),
                (255, 255, 255),
                2,
                cv2.LINE_AA,
            )
            cv2.putText(
                frame_bgr,
                bottom_text,
                (x, by),
                cv2.FONT_HERSHEY_SIMPLEX,
                float(self.cfg.font_scale),
                (0, 0, 0),
                1,
                cv2.LINE_AA,
            )

