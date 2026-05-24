from __future__ import annotations

from dataclasses import dataclass, field
from typing import Deque

from collections import deque


def _clip_box(box: dict, w: int, h: int) -> dict:
    x = max(0, min(int(box["x"]), w - 1))
    y = max(0, min(int(box["y"]), h - 1))
    bw = max(1, min(int(box["w"]), w - x))
    bh = max(1, min(int(box["h"]), h - y))
    return {"x": x, "y": y, "w": bw, "h": bh}


def box_iou(a: dict, b: dict) -> float:
    ax1, ay1, ax2, ay2 = int(a["x"]), int(a["y"]), int(a["x"]) + int(a["w"]), int(a["y"]) + int(a["h"])
    bx1, by1, bx2, by2 = int(b["x"]), int(b["y"]), int(b["x"]) + int(b["w"]), int(b["y"]) + int(b["h"])

    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    iw, ih = max(0, ix2 - ix1), max(0, iy2 - iy1)
    inter = iw * ih
    if inter <= 0:
        return 0.0
    area_a = max(1, (ax2 - ax1)) * max(1, (ay2 - ay1))
    area_b = max(1, (bx2 - bx1)) * max(1, (by2 - by1))
    return float(inter) / float(area_a + area_b - inter + 1e-9)


@dataclass
class EmotionSmoother:
    """
    Exponential moving average over per-label scores.
    We only get (label, confidence), so we:
      - decay all labels by (1-alpha)
      - add alpha*confidence to the predicted label
    """

    alpha: float = 0.35
    scores: dict[str, float] = field(default_factory=dict)

    def update(self, label: str, confidence: float) -> tuple[str, float]:
        a = float(max(0.01, min(0.95, self.alpha)))
        for k in list(self.scores.keys()):
            self.scores[k] *= 1.0 - a
            if self.scores[k] < 1e-4:
                self.scores.pop(k, None)
        self.scores[label] = self.scores.get(label, 0.0) + a * float(max(0.0, min(1.0, confidence)))
        best = max(self.scores.items(), key=lambda kv: kv[1]) if self.scores else (label, confidence)
        best_label, best_score = best[0], float(best[1])
        # map to a pseudo-confidence
        total = sum(self.scores.values()) + 1e-9
        conf = float(best_score / total)
        return best_label, max(0.0, min(1.0, conf))


@dataclass
class Track:
    track_id: int
    box: dict
    last_seen_frame: int
    hits: int = 1
    miss: int = 0

    # identity cache
    person_id: str | None = None
    name: str | None = None
    position: str | None = None
    face_confidence: float | None = None
    last_faceid_frame: int = -10_000

    # emotion cache
    emotion: str | None = None
    emotion_confidence: float | None = None
    smoother: EmotionSmoother = field(default_factory=EmotionSmoother)
    emotion_history: Deque[tuple[str, float]] = field(default_factory=lambda: deque(maxlen=10))

    def update_box(self, box: dict, frame_idx: int) -> None:
        self.box = box
        self.last_seen_frame = frame_idx
        self.hits += 1
        self.miss = 0

    def mark_missed(self) -> None:
        self.miss += 1


class SimpleFaceTracker:
    """
    Lightweight tracker: IoU greedy matching between detections and existing tracks.
    Good enough to avoid FaceID on every frame.
    """

    def __init__(self, iou_threshold: float = 0.2, max_miss: int = 15) -> None:
        self.iou_threshold = float(iou_threshold)
        self.max_miss = int(max_miss)
        self._next_id = 1
        self.tracks: dict[int, Track] = {}

    def update(self, detections: list[dict], frame_idx: int, frame_w: int, frame_h: int) -> list[Track]:
        detections = [_clip_box(d, frame_w, frame_h) for d in detections if int(d.get("w", 0)) > 0 and int(d.get("h", 0)) > 0]
        track_ids = list(self.tracks.keys())

        # greedy IoU matching
        unmatched_dets = set(range(len(detections)))
        unmatched_tracks = set(track_ids)
        matches: list[tuple[int, int, float]] = []
        for tid in track_ids:
            t = self.tracks[tid]
            best = (-1, 0.0)
            for di in list(unmatched_dets):
                iou = box_iou(t.box, detections[di])
                if iou > best[1]:
                    best = (di, iou)
            if best[0] >= 0 and best[1] >= self.iou_threshold:
                matches.append((tid, best[0], best[1]))

        # sort by score so one det isn't assigned twice
        matches.sort(key=lambda x: x[2], reverse=True)
        used_dets: set[int] = set()
        used_tracks: set[int] = set()
        for tid, di, _ in matches:
            if tid in used_tracks or di in used_dets:
                continue
            used_tracks.add(tid)
            used_dets.add(di)
            unmatched_tracks.discard(tid)
            unmatched_dets.discard(di)
            self.tracks[tid].update_box(detections[di], frame_idx)

        # mark missed
        for tid in list(unmatched_tracks):
            self.tracks[tid].mark_missed()

        # create new tracks
        for di in list(unmatched_dets):
            tid = self._next_id
            self._next_id += 1
            self.tracks[tid] = Track(track_id=tid, box=detections[di], last_seen_frame=frame_idx)

        # delete stale
        for tid in list(self.tracks.keys()):
            if self.tracks[tid].miss > self.max_miss:
                self.tracks.pop(tid, None)

        # return active tracks sorted left-to-right for stable UI
        active = list(self.tracks.values())
        active.sort(key=lambda t: int(t.box["x"]))
        return active

