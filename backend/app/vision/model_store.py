from __future__ import annotations

import hashlib
import os
from pathlib import Path


def data_dir() -> Path:
    base = Path(os.getenv("DATA_DIR", Path(__file__).resolve().parents[3] / "data")).resolve()
    base.mkdir(parents=True, exist_ok=True)
    return base


def models_dir() -> Path:
    d = data_dir() / "models"
    d.mkdir(parents=True, exist_ok=True)
    return d


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

