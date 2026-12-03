"""Módulo OPCIONAL de lista de revisión (reincidentes denunciados).

Apagado por defecto. Reglas que el código hace cumplir:
  * Solo se inscribe a alguien con un número de denuncia/incidente formal y una base legal.
  * Se guardan vectores (embeddings), nunca fotos, y expiran (retención configurable).
  * Una coincidencia genera una alerta de REVISIÓN para un humano; nunca una acción automática.
  * Todo queda en una bitácora de auditoría.

Antes de activarlo, valide el marco legal del país (p. ej. Colombia: Ley 1581 de 2012,
datos biométricos = datos sensibles; Venezuela: Art. 28 y 60 de la Constitución).
"""
from __future__ import annotations

import hashlib
import math
import time
from dataclasses import dataclass, field

from .models import Alert, AlertKind, Severity


@dataclass
class WatchEntry:
    entry_id: str
    embedding: list[float]
    incident_ref: str
    legal_basis: str
    enrolled_by: str
    enrolled_at: float
    expires_at: float


@dataclass
class Watchlist:
    enabled: bool = False
    threshold: float = 0.62
    retention_days: int = 180
    entries: dict[str, WatchEntry] = field(default_factory=dict)
    audit: list[dict] = field(default_factory=list)

    def _log(self, action: str, **kw) -> None:
        self.audit.append({"ts": time.time(), "accion": action, **kw})

    def enroll(self, embedding: list[float], incident_ref: str, legal_basis: str, enrolled_by: str) -> str:
        if not self.enabled:
            raise PermissionError("El módulo de lista de revisión está desactivado.")
        if not incident_ref.strip() or not legal_basis.strip():
            raise ValueError("Se requiere número de denuncia/incidente y base legal.")
        now = time.time()
        eid = hashlib.sha256(f"{incident_ref}|{now}".encode()).hexdigest()[:16]
        self.entries[eid] = WatchEntry(eid, _norm(embedding), incident_ref, legal_basis, enrolled_by,
                                       now, now + self.retention_days * 86400)
        self._log("inscripcion", entry_id=eid, incidente=incident_ref, por=enrolled_by)
        return eid

    def remove(self, entry_id: str, by: str) -> None:
        self.entries.pop(entry_id, None)
        self._log("eliminacion", entry_id=entry_id, por=by)

    def purge_expired(self, now: float | None = None) -> int:
        now = now or time.time()
        old = [k for k, e in self.entries.items() if e.expires_at <= now]
        for k in old:
            del self.entries[k]
        if old:
            self._log("purga_retencion", cantidad=len(old))
        return len(old)

    def match(self, embedding: list[float], camera_id: str, ts: float) -> Alert | None:
        if not self.enabled or not self.entries:
            return None
        self.purge_expired()
        q = _norm(embedding)
        best, score = None, -1.0
        for e in self.entries.values():
            s = sum(a * b for a, b in zip(q, e.embedding))
            if s > score:
                best, score = e, s
        if best is None or score < self.threshold:
            return None
        self._log("coincidencia", entry_id=best.entry_id, camara=camera_id, score=round(score, 3))
        return Alert(kind=AlertKind.WATCHLIST_REVIEW, severity=Severity.MEDIUM, camera_id=camera_id,
                     ts=ts, score=round(score, 2),
                     message=(f"Posible coincidencia con incidente {best.incident_ref}. "
                              "Requiere verificación humana; no actuar solo con esta señal."),
                     clip_start=ts - 5, clip_end=ts + 5)


def _norm(v: list[float]) -> list[float]:
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]
