from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .utils import enhance_low_light_rgb


@dataclass
class FaceMatch:
    soldier_id: int | None
    soldier_name: str | None
    confidence: float
    distance: float | None = None
    engine: str | None = None


@dataclass
class DetectedFace:
    """
    Face detected in an RGB frame.

    bbox: {x,y,w,h} in the original frame coordinates.
    embedding: ArcFace/FR embedding (if available).
    """

    bbox: dict
    embedding: list[float] | None = None


class FaceIdEngine:
    """
    Best-effort Face ID.

    - If `face_recognition` is installed, uses embeddings and compares.
    - Otherwise returns no match and lets UI work without identity.
    """

    def __init__(self) -> None:
        self._enabled = False
        self._fr = None
        self._insight = None
        try:
            import face_recognition  # type: ignore

            self._fr = face_recognition
            self._enabled = True
        except Exception:
            self._fr = None
            self._enabled = False

        # Better engine for low-light: InsightFace (ArcFace).
        # Works on CPU via onnxruntime and often more robust than dlib/face_recognition.
        try:
            from insightface.app import FaceAnalysis  # type: ignore

            self._insight = FaceAnalysis(name=os.getenv("INSIGHTFACE_MODEL", "buffalo_l"))
            self._insight.prepare(ctx_id=-1, det_size=(640, 640))
            self._enabled = True
        except Exception:
            self._insight = None

        self._faces_dir = Path(os.getenv("FACES_DIR", "./data/faces")).resolve()
        self._faces_dir.mkdir(parents=True, exist_ok=True)

    @property
    def enabled(self) -> bool:
        return self._enabled

    @property
    def faces_dir(self) -> Path:
        return self._faces_dir

    def compute_embedding_from_rgb(self, rgb: np.ndarray) -> list[float] | None:
        if not self._enabled:
            return None
        try:
            rgb2 = enhance_low_light_rgb(rgb)

            if self._insight is not None:
                # InsightFace expects BGR
                import cv2  # type: ignore

                bgr = cv2.cvtColor(rgb2, cv2.COLOR_RGB2BGR)
                faces = self._insight.get(bgr)
                if not faces:
                    return None
                faces = sorted(faces, key=lambda f: float((f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1])), reverse=True)
                emb = faces[0].embedding
                if emb is None:
                    return None
                return [float(x) for x in emb.tolist()]

            if self._fr is None:
                return None
            # upsample helps on small/dark faces; keep small default for performance
            upsample = int(os.getenv("FACE_UPSAMPLE", "1"))
            model = os.getenv("FACE_LOC_MODEL", "hog")  # "hog" is default; "cnn" requires heavy dlib build
            locs = self._fr.face_locations(rgb2, number_of_times_to_upsample=upsample, model=model)
            if not locs:
                return None
            enc = self._fr.face_encodings(rgb2, known_face_locations=locs, num_jitters=int(os.getenv("FACE_JITTERS", "1")))
            if not enc:
                return None
            return [float(x) for x in enc[0]]
        except Exception:
            return None

    def compute_embedding_from_rgb_and_box(self, rgb: np.ndarray, face_box: dict) -> list[float] | None:
        """
        Compute embedding using a known face box, avoiding an extra face detection pass
        when using `face_recognition`.

        Note: InsightFace pipeline is "detect+embed" and does not support passing a box here.
        Prefer `detect_faces_with_embeddings_rgb()` when InsightFace is available.
        """
        if not self._enabled:
            return None
        try:
            if self._fr is None:
                return None
            rgb2 = enhance_low_light_rgb(rgb)
            x, y, w, h = int(face_box["x"]), int(face_box["y"]), int(face_box["w"]), int(face_box["h"])
            top, right, bottom, left = y, x + w, y + h, x
            enc = self._fr.face_encodings(
                rgb2,
                known_face_locations=[(top, right, bottom, left)],
                num_jitters=int(os.getenv("FACE_JITTERS", "1")),
            )
            if not enc:
                return None
            return [float(v) for v in enc[0]]
        except Exception:
            return None

    def detect_faces_with_embeddings_rgb(self, rgb: np.ndarray) -> list[DetectedFace]:
        """
        One-pass face detection + embeddings for all faces in the frame (best effort).

        - If InsightFace is available: uses `FaceAnalysis.get()` and returns bbox+embedding per face.
        - Else if face_recognition is available: uses locations+encodings (embedding per detected face).

        Returns bboxes in the provided RGB image coordinates as {x,y,w,h}.
        """
        if not self._enabled:
            return []
        try:
            rgb2 = enhance_low_light_rgb(rgb)

            if self._insight is not None:
                import cv2  # type: ignore

                bgr = cv2.cvtColor(rgb2, cv2.COLOR_RGB2BGR)
                faces = self._insight.get(bgr) or []
                out: list[DetectedFace] = []
                for f in faces:
                    x1, y1, x2, y2 = [float(v) for v in f.bbox.tolist()]
                    bbox = {
                        "x": int(max(0, x1)),
                        "y": int(max(0, y1)),
                        "w": int(max(0, x2 - x1)),
                        "h": int(max(0, y2 - y1)),
                    }
                    emb = None
                    if getattr(f, "embedding", None) is not None:
                        emb = [float(x) for x in f.embedding.tolist()]
                    out.append(DetectedFace(bbox=bbox, embedding=emb))
                # biggest first (helps stable primary selection)
                out.sort(key=lambda d: int(d.bbox["w"]) * int(d.bbox["h"]), reverse=True)
                return out

            if self._fr is None:
                return []

            upsample = int(os.getenv("FACE_UPSAMPLE", "1"))
            model = os.getenv("FACE_LOC_MODEL", "hog")
            locs = self._fr.face_locations(rgb2, number_of_times_to_upsample=upsample, model=model)
            if not locs:
                return []
            encs = self._fr.face_encodings(rgb2, known_face_locations=locs, num_jitters=int(os.getenv("FACE_JITTERS", "1")))
            out: list[DetectedFace] = []
            for loc, enc in zip(locs, encs):
                top, right, bottom, left = loc
                bbox = {"x": int(left), "y": int(top), "w": int(right - left), "h": int(bottom - top)}
                out.append(DetectedFace(bbox=bbox, embedding=[float(x) for x in enc]))
            out.sort(key=lambda d: int(d.bbox["w"]) * int(d.bbox["h"]), reverse=True)
            return out
        except Exception:
            return []

    def detect_primary_face_box_rgb(self, rgb: np.ndarray) -> dict | None:
        """
        Returns face box as {x,y,w,h} in the provided RGB image coordinates.
        Uses InsightFace when available; falls back to face_recognition locations.
        """
        if not self._enabled:
            return None
        try:
            rgb2 = enhance_low_light_rgb(rgb)

            if self._insight is not None:
                import cv2  # type: ignore

                bgr = cv2.cvtColor(rgb2, cv2.COLOR_RGB2BGR)
                faces = self._insight.get(bgr)
                if not faces:
                    return None
                faces = sorted(
                    faces,
                    key=lambda f: float((f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1])),
                    reverse=True,
                )
                x1, y1, x2, y2 = faces[0].bbox.tolist()
                x1, y1, x2, y2 = float(x1), float(y1), float(x2), float(y2)
                return {"x": int(max(0, x1)), "y": int(max(0, y1)), "w": int(max(0, x2 - x1)), "h": int(max(0, y2 - y1))}

            if self._fr is None:
                return None
            upsample = int(os.getenv("FACE_UPSAMPLE", "1"))
            model = os.getenv("FACE_LOC_MODEL", "hog")
            locs = self._fr.face_locations(rgb2, number_of_times_to_upsample=upsample, model=model)
            if not locs:
                return None
            # choose biggest
            def area(l):
                top, right, bottom, left = l
                return (right - left) * (bottom - top)
            top, right, bottom, left = sorted(locs, key=area, reverse=True)[0]
            return {"x": int(left), "y": int(top), "w": int(right - left), "h": int(bottom - top)}
        except Exception:
            return None

    def match(self, embedding: list[float], known: list[tuple[int, str, list[float]]]) -> FaceMatch:
        """
        known: list of (soldier_id, full_name, embedding)
        """
        if not self._enabled:
            return FaceMatch(None, None, 0.0, None, self.engine_name())

        if not known:
            return FaceMatch(None, None, 0.0, None, self.engine_name())

        emb = np.array(embedding, dtype=np.float32)
        known_embs = np.array([k[2] for k in known], dtype=np.float32)

        # ArcFace-style embeddings should be compared in normalized space (cosine / L2).
        # Without normalization, Euclidean thresholds become unstable and often reject true matches.
        emb = emb / (np.linalg.norm(emb) + 1e-9)
        known_norm = np.linalg.norm(known_embs, axis=1, keepdims=True) + 1e-9
        known_embs = known_embs / known_norm

        # Euclidean distance on unit vectors (equivalent to cosine similarity monotonic transform)
        dists = np.linalg.norm(known_embs - emb, axis=1)
        best_idx = int(np.argmin(dists))
        best_dist = float(dists[best_idx])

        # Convert distance to a soft confidence
        # For normalized embeddings typical Euclidean distance ranges:
        # - same person often ~0.6..1.0
        # - different person often >~1.1..1.4
        # We'll use a forgiving threshold and expose a confidence value for UI/debugging.
        conf = max(0.0, min(1.0, 1.0 - (best_dist - 0.6) / 0.7))  # [0.6..1.3] -> [1..0]
        if best_dist > 1.15:
            return FaceMatch(None, None, conf, best_dist, self.engine_name())
        sid, name, _ = known[best_idx]
        return FaceMatch(sid, name, conf, best_dist, self.engine_name())

    def engine_name(self) -> str:
        if self._insight is not None:
            return "insightface"
        if self._fr is not None:
            return "face_recognition"
        return "disabled"


def embedding_to_json(embedding: list[float] | None) -> str | None:
    if embedding is None:
        return None
    return json.dumps(embedding, ensure_ascii=False)


def embedding_from_json(raw: str | None) -> list[float] | None:
    if not raw:
        return None
    try:
        data = json.loads(raw)
        if isinstance(data, list):
            return [float(x) for x in data]
    except Exception:
        return None
    return None

