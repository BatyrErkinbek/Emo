from __future__ import annotations

import base64
import io

import numpy as np
from PIL import Image


def decode_base64_image(image_b64: str) -> np.ndarray:
    """
    Accepts data URL (data:image/jpeg;base64,...) or raw base64.
    Returns an RGB numpy array.
    """
    if "," in image_b64 and image_b64.strip().startswith("data:"):
        image_b64 = image_b64.split(",", 1)[1]
    raw = base64.b64decode(image_b64)
    img = Image.open(io.BytesIO(raw)).convert("RGB")
    return np.array(img)


def enhance_low_light_rgb(rgb: np.ndarray) -> np.ndarray:
    """
    Improve visibility under плохое освещение:
    - CLAHE по яркости (LAB)
    - Gamma correction
    - лёгкое denoise
    Returns RGB image.
    """
    try:
        import cv2  # type: ignore

        img = rgb
        lab = cv2.cvtColor(img, cv2.COLOR_RGB2LAB)
        l, a, b = cv2.split(lab)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        l2 = clahe.apply(l)
        lab2 = cv2.merge((l2, a, b))
        rgb2 = cv2.cvtColor(lab2, cv2.COLOR_LAB2RGB)

        # gamma (auto-ish)
        gray = cv2.cvtColor(rgb2, cv2.COLOR_RGB2GRAY)
        mean = float(gray.mean())
        gamma = 1.0
        if mean < 85:
            gamma = 0.65
        elif mean < 110:
            gamma = 0.8
        inv = 1.0 / gamma
        table = (np.arange(256) / 255.0) ** inv * 255.0
        table = table.astype(np.uint8)
        rgb3 = cv2.LUT(rgb2, table)

        rgb4 = cv2.fastNlMeansDenoisingColored(rgb3, None, 5, 5, 7, 21)
        return rgb4
    except Exception:
        return rgb


def frame_quality_warnings(rgb: np.ndarray) -> list[str]:
    """
    Simple quality checks to explain плохое распознавание.
    """
    warnings: list[str] = []
    try:
        import cv2  # type: ignore

        gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
        mean = float(gray.mean())
        if mean < 55:
            warnings.append("Слишком темно: добавьте свет/подвиньтесь ближе к источнику.")
        # blur metric
        fm = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        if fm < 60:
            warnings.append("Кадр размытый: держите камеру неподвижно, сфокусируйтесь.")
    except Exception:
        pass
    return warnings

