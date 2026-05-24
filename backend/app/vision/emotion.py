from __future__ import annotations

import os
import random
from dataclasses import dataclass

import numpy as np

from .utils import enhance_low_light_rgb
from .model_store import models_dir
from .download import download_file


FER_LABELS_RU = {
    "angry": "злость",
    "disgust": "отвращение",
    "fear": "страх",
    "happy": "радость",
    "sad": "грусть",
    "surprise": "удивление",
    "neutral": "нейтрально",
}

# Extra operational labels for UI (mapped heuristically when real model isn't available)
EXTRA_RU = ["стресс", "усталость"]


@dataclass
class EmotionResult:
    emotion_ru: str
    confidence: float
    face_box: dict | None = None


class EmotionAnalyzer:
    def __init__(self) -> None:
        self._mode = "fallback"
        self._fer = None
        self._tf_model = None
        self._ort_session = None
        self._hse = None

        # Prefer HSEmotion when installed (high-speed FER).
        # Keep best-effort: this project should run even without it.
        try:
            from hsemotion.facial_emotions import HSEmotionRecognizer  # type: ignore

            # "en" labels, fast CPU inference; model name depends on the package version.
            # Most common: "enet_b0_8_best_afew", "enet_b0_8_best_vgaf"
            model_name = os.getenv("HSEMOTION_MODEL", "enet_b0_8_best_afew")
            self._hse = HSEmotionRecognizer(model_name=model_name)
            self._mode = "hsemotion"
        except Exception:
            self._hse = None

        # Optional: use `fer` library if available (FER2013 pre-trained).
        # This is a best-effort integration; on some Windows setups TensorFlow can be heavy.
        try:
            from fer import FER  # type: ignore

            self._fer = FER(mtcnn=True)
            self._mode = "fer"
        except Exception:
            self._fer = None
            self._mode = "fallback"

        # Try direct FER2013 .h5 model if TensorFlow is available
        self._h5_path = os.getenv("FER2013_MODEL_PATH", "./fer2013_model.h5")
        if self._fer is None and os.path.exists(self._h5_path):
            try:
                import tensorflow as tf  # type: ignore

                self._tf_model = tf.keras.models.load_model(self._h5_path, compile=False)
                self._mode = "tf_fer2013_h5"
            except Exception:
                self._tf_model = None

        # Prefer ONNX FER+ model (stable on Windows, no TF required)
        if self._tf_model is None:
            try:
                import onnxruntime as ort  # type: ignore

                onnx_path = models_dir() / "emotion-ferplus-8.onnx"
                if not onnx_path.exists():
                    # Official ONNX Model Zoo link
                    url = "https://github.com/onnx/models/raw/main/vision/body_analysis/emotion_ferplus/model/emotion-ferplus-8.onnx"
                    download_file(url, onnx_path)
                self._ort_session = ort.InferenceSession(str(onnx_path), providers=["CPUExecutionProvider"])
                self._mode = "onnx_ferplus"
            except Exception:
                self._ort_session = None

    @property
    def mode(self) -> str:
        return self._mode

    def analyze_face_crop_rgb(self, face_rgb: np.ndarray) -> EmotionResult:
        """
        Fast path: analyze an already-cropped face (RGB).
        Used by video pipeline to avoid re-detecting faces inside the emotion model.
        """
        face_rgb = enhance_low_light_rgb(face_rgb)

        if self._hse is not None:
            try:
                # HSEmotion returns (label, score) for a face crop in RGB or BGR depending on version.
                # We'll try RGB; if it fails, fall back to BGR.
                label_en, score = self._hse.predict_emotions(face_rgb, logits=False)  # type: ignore[arg-type]
                ru = FER_LABELS_RU.get(str(label_en), "нейтрально")
                return EmotionResult(emotion_ru=ru, confidence=float(max(0.0, min(1.0, float(score)))), face_box=None)
            except Exception:
                try:
                    import cv2  # type: ignore

                    bgr = cv2.cvtColor(face_rgb, cv2.COLOR_RGB2BGR)
                    label_en, score = self._hse.predict_emotions(bgr, logits=False)  # type: ignore[arg-type]
                    ru = FER_LABELS_RU.get(str(label_en), "нейтрально")
                    return EmotionResult(emotion_ru=ru, confidence=float(max(0.0, min(1.0, float(score)))), face_box=None)
                except Exception:
                    pass

        # Fallback: run the existing full-frame pipeline on the crop.
        return self.analyze(face_rgb)

    def analyze(self, rgb: np.ndarray) -> EmotionResult:
        rgb = enhance_low_light_rgb(rgb)

        if self._hse is not None:
            # If caller passes a full frame, we still need a face crop.
            # Use the existing OpenCV face detection below (or center crop) and run HSEmotion on that crop.
            try:
                import cv2  # type: ignore

                gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
                face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
                faces = face_cascade.detectMultiScale(gray, scaleFactor=1.15, minNeighbors=4, minSize=(60, 60))
                if len(faces) > 0:
                    x, y, w, h = sorted(faces, key=lambda f: f[2] * f[3], reverse=True)[0]
                    crop = rgb[y : y + h, x : x + w]
                    face_box = {"x": int(x), "y": int(y), "w": int(w), "h": int(h)}
                else:
                    h0, w0 = rgb.shape[:2]
                    s = int(min(h0, w0) * 0.6)
                    cx, cy = w0 // 2, h0 // 2
                    x1, y1 = max(0, cx - s // 2), max(0, cy - s // 2)
                    crop = rgb[y1 : y1 + s, x1 : x1 + s]
                    face_box = None
                r = self.analyze_face_crop_rgb(crop)
                r.face_box = face_box
                return r
            except Exception:
                pass

        if self._ort_session is not None:
            try:
                import cv2  # type: ignore

                # detect face; if none, center crop
                gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
                face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
                faces = face_cascade.detectMultiScale(gray, scaleFactor=1.15, minNeighbors=4, minSize=(60, 60))

                if len(faces) > 0:
                    x, y, w, h = sorted(faces, key=lambda f: f[2] * f[3], reverse=True)[0]
                    crop = gray[y : y + h, x : x + w]
                    face_box = {"x": int(x), "y": int(y), "w": int(w), "h": int(h)}
                else:
                    h0, w0 = gray.shape[:2]
                    s = int(min(h0, w0) * 0.6)
                    cx, cy = w0 // 2, h0 // 2
                    x1, y1 = max(0, cx - s // 2), max(0, cy - s // 2)
                    crop = gray[y1 : y1 + s, x1 : x1 + s]
                    face_box = None

                # FER+ expects 64x64, NCHW (1,1,64,64)
                crop = cv2.resize(crop, (64, 64), interpolation=cv2.INTER_AREA)
                inp = crop.astype("float32")
                # normalize similarly to many FER+ examples: mean subtraction
                inp = (inp - inp.mean()) / (inp.std() + 1e-6)
                inp = np.expand_dims(inp, axis=(0, 1))  # (1,1,64,64)

                in_name = self._ort_session.get_inputs()[0].name
                out_name = self._ort_session.get_outputs()[0].name
                preds = self._ort_session.run([out_name], {in_name: inp})[0][0]  # (8,)

                labels_en = ["neutral", "happy", "surprise", "sad", "angry", "disgust", "fear", "contempt"]
                # map "contempt" to a russian label close to "презрение/неуважение"
                ru_map = {
                    "neutral": "нейтрально",
                    "happy": "радость",
                    "surprise": "удивление",
                    "sad": "грусть",
                    "angry": "злость",
                    "disgust": "отвращение",
                    "fear": "страх",
                    "contempt": "презрение",
                }
                idx = int(np.argmax(preds))
                conf = float(preds[idx])
                ru = ru_map.get(labels_en[idx], "нейтрально")
                # softmax if output isn't normalized
                if conf > 1.0 or conf < 0.0:
                    ex = np.exp(preds - np.max(preds))
                    probs = ex / (ex.sum() + 1e-9)
                    idx = int(np.argmax(probs))
                    conf = float(probs[idx])
                    ru = ru_map.get(labels_en[idx], "нейтрально")
                return EmotionResult(emotion_ru=ru, confidence=max(0.0, min(1.0, conf)), face_box=face_box)
            except Exception:
                pass

        if self._tf_model is not None:
            try:
                # FER2013 typical input: 48x48 grayscale face.
                # We'll do a simple face detect with OpenCV; if not found, use center crop.
                import cv2  # type: ignore

                gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
                face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
                faces = face_cascade.detectMultiScale(gray, scaleFactor=1.15, minNeighbors=4, minSize=(60, 60))

                if len(faces) > 0:
                    x, y, w, h = sorted(faces, key=lambda f: f[2] * f[3], reverse=True)[0]
                    crop = gray[y : y + h, x : x + w]
                    face_box = {"x": int(x), "y": int(y), "w": int(w), "h": int(h)}
                else:
                    h0, w0 = gray.shape[:2]
                    s = int(min(h0, w0) * 0.6)
                    cx, cy = w0 // 2, h0 // 2
                    x1, y1 = max(0, cx - s // 2), max(0, cy - s // 2)
                    crop = gray[y1 : y1 + s, x1 : x1 + s]
                    face_box = None

                crop = cv2.resize(crop, (48, 48), interpolation=cv2.INTER_AREA)
                inp = crop.astype("float32") / 255.0
                inp = np.expand_dims(inp, axis=(0, -1))  # (1,48,48,1)

                preds = self._tf_model.predict(inp, verbose=0)[0]
                idx = int(np.argmax(preds))
                conf = float(preds[idx])
                labels_en = ["angry", "disgust", "fear", "happy", "sad", "surprise", "neutral"]
                ru = FER_LABELS_RU.get(labels_en[idx], "нейтрально")
                return EmotionResult(emotion_ru=ru, confidence=max(0.0, min(1.0, conf)), face_box=face_box)
            except Exception:
                pass

        if self._fer is not None:
            # fer expects RGB image (numpy)
            try:
                top = self._fer.top_emotion(rgb)
                if not top or not top[0]:
                    return EmotionResult(emotion_ru="нейтрально", confidence=0.2)
                label_en, score = top[0], float(top[1])
                ru = FER_LABELS_RU.get(label_en, "нейтрально")
                return EmotionResult(emotion_ru=ru, confidence=max(0.0, min(1.0, score)))
            except Exception:
                # Fall back if FER fails on a frame
                pass

        # Fallback: deterministic-ish heuristic based on brightness/contrast
        gray = rgb.mean(axis=2)
        mean = float(gray.mean())
        std = float(gray.std())

        if mean < 70 and std < 35:
            return EmotionResult(emotion_ru="усталость", confidence=0.65)
        if std > 70:
            return EmotionResult(emotion_ru="стресс", confidence=0.6)
        # choose among base labels for variability
        ru = random.choice(["нейтрально", "радость", "грусть"])
        conf = 0.45 if ru == "нейтрально" else 0.4
        return EmotionResult(emotion_ru=ru, confidence=conf)

