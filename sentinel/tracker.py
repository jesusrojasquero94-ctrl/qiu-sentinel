"""Seguimiento multi-objeto por IoU (ligero, sin GPU).

En producción puede sustituirse por ByteTrack/BoT-SORT de Ultralytics; la interfaz
(`update(detections, ts) -> (activos, perdidos)`) es la misma.
"""
from __future__ import annotations

import itertools

from .models import Detection, Track, iou


class IoUTracker:
    def __init__(self, iou_threshold: float = 0.3, max_missed: int = 15, dist_factor: float = 2.5) -> None:
        self.iou_threshold = iou_threshold
        self.max_missed = max_missed
        self.dist_factor = dist_factor
        self.tracks: dict[int, Track] = {}
        self._ids = itertools.count(1)

    def update(self, detections: list[Detection], ts: float) -> tuple[list[Track], list[Track]]:
        """Asocia detecciones a tracks. Devuelve (tracks_activos, tracks_terminados)."""
        unmatched = list(range(len(detections)))
        # Emparejamiento voraz por IoU, misma clase.
        pairs = []
        for tid, tr in self.tracks.items():
            for di in unmatched:
                d = detections[di]
                if d.cls != tr.cls or d.camera_id != tr.camera_id:
                    continue
                score = iou(tr.bbox, d.bbox)
                if score >= self.iou_threshold:
                    pairs.append((score, tid, di))
        pairs.sort(reverse=True)
        used_t, used_d = set(), set()
        for _, tid, di in pairs:
            if tid in used_t or di in used_d:
                continue
            tr = self.tracks[tid]
            tr.bbox = detections[di].bbox
            tr.last_seen = ts
            tr.missed = 0
            used_t.add(tid)
            used_d.add(di)

        # 2ª etapa: objetos rápidos (mano pasando por el escáner) sin solape → distancia de centros.
        near = []
        for tid, tr in self.tracks.items():
            if tid in used_t:
                continue
            tx, ty = tr.center
            size = max(tr.bbox[2] - tr.bbox[0], tr.bbox[3] - tr.bbox[1])
            for di, d in enumerate(detections):
                if di in used_d or d.cls != tr.cls or d.camera_id != tr.camera_id:
                    continue
                dx = (d.bbox[0] + d.bbox[2]) / 2 - tx
                dy = (d.bbox[1] + d.bbox[3]) / 2 - ty
                dist = (dx * dx + dy * dy) ** 0.5
                if dist <= self.dist_factor * size:
                    near.append((dist, tid, di))
        near.sort()
        for _, tid, di in near:
            if tid in used_t or di in used_d:
                continue
            tr = self.tracks[tid]
            tr.bbox, tr.last_seen, tr.missed = detections[di].bbox, ts, 0
            used_t.add(tid)
            used_d.add(di)

        finished: list[Track] = []
        for tid in list(self.tracks):
            if tid not in used_t:
                tr = self.tracks[tid]
                tr.missed += 1
                if tr.missed > self.max_missed:
                    finished.append(self.tracks.pop(tid))

        for di in unmatched:
            if di in used_d:
                continue
            d = detections[di]
            tid = next(self._ids)
            self.tracks[tid] = Track(tid, d.camera_id, d.cls, d.bbox, ts, ts)

        active = [t for t in self.tracks.values() if t.missed == 0]
        return active, finished
