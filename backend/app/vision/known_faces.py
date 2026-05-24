from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

from .model_store import data_dir


@dataclass(frozen=True)
class KnownPerson:
    person_id: str
    name: str
    position: str
    embedding: list[float]


def known_faces_path() -> Path:
    p = os.getenv("KNOWN_FACES_JSON")
    if p:
        return Path(p).expanduser().resolve()
    return (data_dir() / "known_faces.json").resolve()


def load_known_people() -> list[KnownPerson]:
    """
    Simple JSON database for embeddings of known people.

    Format (list):
      [
        {"id":"101","name":"Иванов И.И.","position":"Командир","embedding":[...512 floats...]},
        ...
      ]
    """
    path = known_faces_path()
    if not path.exists():
        return []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, list):
            return []
        out: list[KnownPerson] = []
        for item in raw:
            if not isinstance(item, dict):
                continue
            pid = str(item.get("id") or item.get("person_id") or "")
            name = str(item.get("name") or item.get("full_name") or "").strip()
            position = str(item.get("position") or item.get("role") or item.get("unit") or "").strip()
            emb = item.get("embedding")
            if not pid or not name or not isinstance(emb, list) or not emb:
                continue
            try:
                embedding = [float(x) for x in emb]
            except Exception:
                continue
            out.append(KnownPerson(person_id=pid, name=name, position=position, embedding=embedding))
        return out
    except Exception:
        return []

