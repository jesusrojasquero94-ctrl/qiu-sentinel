"""Modelos de datos compartidos por todo el sistema."""
from __future__ import annotations

import itertools
import time
from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Optional

BBox = tuple[float, float, float, float]  # x1, y1, x2, y2 (píxeles)

_alert_ids = itertools.count(1)


class Severity(str, Enum):
    INFO = "info"          # operativo (colas, cobertura)
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class AlertKind(str, Enum):
    CONCEALMENT = "posible_ocultamiento"
    SCO_NON_SCAN = "autopago_no_escaneado"
    SCO_SCAN_AVOIDANCE = "autopago_evasion_escaner"
    EXIT_WITHOUT_PAY = "salida_sin_pagar"
    LOITERING = "permanencia_zona_alto_valor"
    QUEUE = "cola_larga"
    WATCHLIST_REVIEW = "coincidencia_lista_revision"


class ReviewStatus(str, Enum):
    PENDING = "pendiente"
    CONFIRMED = "confirmada"     # un operador vio el video y confirmó
    DISMISSED = "descartada"     # falso positivo


@dataclass
class Detection:
    camera_id: str
    cls: str                 # "person" | "product" | "cart" ...
    bbox: BBox
    conf: float
    ts: float


@dataclass
class Track:
    track_id: int
    camera_id: str
    cls: str
    bbox: BBox
    first_seen: float
    last_seen: float
    missed: int = 0
    zones: set[str] = field(default_factory=set)          # zonas actuales
    visited: list[str] = field(default_factory=list)      # historial ordenado de zonas
    zone_enter_ts: dict[str, float] = field(default_factory=dict)

    @property
    def center(self) -> tuple[float, float]:
        x1, y1, x2, y2 = self.bbox
        return ((x1 + x2) / 2, (y1 + y2) / 2)


@dataclass
class POSEvent:
    """Evento del punto de venta (caja tradicional o autopago)."""
    lane: str
    ts: float
    type: str                 # "scan" | "void" | "pay" | "open" | "close"
    sku: Optional[str] = None
    price: float = 0.0
    transaction_id: Optional[str] = None


@dataclass
class Alert:
    kind: AlertKind
    severity: Severity
    camera_id: str
    ts: float
    message: str
    score: float = 0.0                       # 0..1 confianza de la regla
    estimated_value: float = 0.0             # valor de mercancía en riesgo (moneda local)
    track_ids: list[int] = field(default_factory=list)
    clip_start: Optional[float] = None       # para pedir el clip al VMS
    clip_end: Optional[float] = None
    store_id: str = "store-001"
    status: ReviewStatus = ReviewStatus.PENDING
    recovered_value: float = 0.0
    reviewer: Optional[str] = None
    id: int = field(default_factory=lambda: next(_alert_ids))
    created_at: float = field(default_factory=time.time)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["kind"] = self.kind.value
        d["severity"] = self.severity.value
        d["status"] = self.status.value
        return d


def iou(a: BBox, b: BBox) -> float:
    ix1, iy1 = max(a[0], b[0]), max(a[1], b[1])
    ix2, iy2 = min(a[2], b[2]), min(a[3], b[3])
    iw, ih = max(0.0, ix2 - ix1), max(0.0, iy2 - iy1)
    inter = iw * ih
    if inter == 0:
        return 0.0
    area_a = (a[2] - a[0]) * (a[3] - a[1])
    area_b = (b[2] - b[0]) * (b[3] - b[1])
    return inter / (area_a + area_b - inter)


def overlap_ratio(inner: BBox, outer: BBox) -> float:
    """Fracción del área de `inner` que queda dentro de `outer`."""
    ix1, iy1 = max(inner[0], outer[0]), max(inner[1], outer[1])
    ix2, iy2 = min(inner[2], outer[2]), min(inner[3], outer[3])
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    area = (inner[2] - inner[0]) * (inner[3] - inner[1])
    return inter / area if area > 0 else 0.0
