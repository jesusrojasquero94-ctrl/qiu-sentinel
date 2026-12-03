"""Bucle de cámara: RTSP/ONVIF/archivo → detección → seguimiento → reglas → alertas."""
from __future__ import annotations

import logging
import threading
import time

from .alerts import AlertBus
from .config import CameraConfig
from .metrics import OpsMetrics
from .rules import RuleEngine
from .tracker import IoUTracker
from .vision import Detector

log = logging.getLogger("sentinel.pipeline")

COLORS = {"person": (186, 135, 64), "product": (30, 163, 242)}   # BGR: azul y amarillo QIU


class CameraWorker(threading.Thread):
    def __init__(self, cam: CameraConfig, detector: Detector, engine: RuleEngine, bus: AlertBus,
                 metrics: OpsMetrics, annotate_path: str | None = None, max_frames: int | None = None) -> None:
        super().__init__(daemon=True, name=f"cam-{cam.id}")
        self.cam, self.detector, self.engine, self.bus, self.metrics = cam, detector, engine, bus, metrics
        self.tracker = IoUTracker()
        self.annotate_path = annotate_path
        self.max_frames = max_frames
        self._stop = threading.Event()

    def stop(self) -> None:
        self._stop.set()

    def run(self) -> None:
        import cv2
        backoff = 1.0
        while not self._stop.is_set():
            cap = cv2.VideoCapture(self.cam.source)
            if not cap.isOpened():
                log.error("No se pudo abrir %s; reintento en %.0fs", self.cam.id, backoff)
                time.sleep(backoff)
                backoff = min(backoff * 2, 60)
                continue
            backoff = 1.0
            src_fps = cap.get(cv2.CAP_PROP_FPS) or 25
            step = max(1, round(src_fps / self.cam.fps))
            writer, n = None, 0
            while not self._stop.is_set():
                ok, frame = cap.read()
                if not ok:
                    break
                n += 1
                if n % step:
                    continue
                ts = time.time()
                dets = self.detector.detect(frame, self.cam.id, ts)
                active, finished = self.tracker.update(dets, ts)
                for alert in self.engine.process(self.cam.id, active, finished, ts):
                    self.bus.publish(alert)
                self.metrics.sample_queue(self.cam.id, sum(1 for t in active if "queue" in t.zones))
                if self.annotate_path:
                    if writer is None:
                        h, w = frame.shape[:2]
                        writer = cv2.VideoWriter(self.annotate_path, cv2.VideoWriter_fourcc(*"mp4v"), self.cam.fps, (w, h))
                    writer.write(self._draw(cv2, frame, active))
                if self.max_frames and n >= self.max_frames:
                    self._stop.set()
            cap.release()
            if writer:
                writer.release()
            if self.max_frames:
                break

    def _draw(self, cv2, frame, tracks):
        import numpy as np
        for z in self.cam.zones:
            pts = np.array(z.polygon, dtype=np.int32)
            cv2.polylines(frame, [pts], True, (255, 255, 255), 1)
            cv2.putText(frame, z.name, tuple(pts[0]), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1)
        for t in tracks:
            x1, y1, x2, y2 = map(int, t.bbox)
            c = COLORS.get(t.cls, (200, 200, 200))
            cv2.rectangle(frame, (x1, y1), (x2, y2), c, 2)
            cv2.putText(frame, f"{t.cls} #{t.track_id}", (x1, y1 - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.45, c, 1)
        return frame
