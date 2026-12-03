"""Detectores intercambiables.

* `UltralyticsDetector`: YOLO (personas + modelo de productos entrenado por el cliente).
  Recomendado en producción con GPU/Jetson/NPU.
* `HOGPersonDetector`: respaldo solo-CPU incluido en OpenCV, para pruebas sin GPU.
"""
from __future__ import annotations

import logging
from typing import Protocol

import numpy as np

from .models import Detection

log = logging.getLogger("sentinel.vision")

# Clases COCO que funcionan como "producto" mientras no exista un modelo propio por SKU.
COCO_PRODUCT_CLASSES = {"bottle", "cup", "cell phone", "book", "toothbrush", "scissors",
                        "hair drier", "remote", "handbag", "backpack"}


class Detector(Protocol):
    def detect(self, frame: np.ndarray, camera_id: str, ts: float) -> list[Detection]: ...


class UltralyticsDetector:
    def __init__(self, person_model: str = "yolo11n.pt", product_model: str | None = None,
                 conf: float = 0.35, device: str | None = None) -> None:
        from ultralytics import YOLO  # import diferido: dependencia opcional
        self.person = YOLO(person_model)
        self.product = YOLO(product_model) if product_model else None
        self.conf, self.device = conf, device

    def _run(self, model, frame, camera_id, ts, mapper) -> list[Detection]:
        out = []
        res = model.predict(frame, conf=self.conf, device=self.device, verbose=False)[0]
        names = res.names
        for box, c, s in zip(res.boxes.xyxy.tolist(), res.boxes.cls.tolist(), res.boxes.conf.tolist()):
            cls = mapper(names[int(c)])
            if cls:
                out.append(Detection(camera_id, cls, tuple(box), float(s), ts))
        return out

    def detect(self, frame, camera_id, ts):
        dets = self._run(self.person, frame, camera_id, ts,
                         lambda n: "person" if n == "person" else ("product" if n in COCO_PRODUCT_CLASSES and not self.product else None))
        if self.product:
            dets += self._run(self.product, frame, camera_id, ts, lambda n: "product")
        return dets


class HOGPersonDetector:
    def __init__(self, scale: float = 1.05) -> None:
        import cv2
        self.cv2 = cv2
        self.hog = cv2.HOGDescriptor()
        self.hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
        self.scale = scale

    def detect(self, frame, camera_id, ts):
        rects, weights = self.hog.detectMultiScale(frame, winStride=(8, 8), padding=(8, 8), scale=self.scale)
        return [Detection(camera_id, "person", (float(x), float(y), float(x + w), float(y + h)), float(s), ts)
                for (x, y, w, h), s in zip(rects, np.ravel(weights)) if s > 0.3]


def best_available(**kw) -> Detector:
    try:
        return UltralyticsDetector(**kw)
    except Exception as e:  # sin ultralytics/torch instalado
        log.warning("Ultralytics no disponible (%s). Usando detector HOG solo-CPU.", e)
        return HOGPersonDetector()
