"""Métricas operativas por caja / puesto de trabajo.

Se miden ESTACIONES (caja 3, autopago 2, puesto de farmacia), no personas
identificadas. La relación turno ↔ colaborador la hace el negocio con su propio
horario, de forma transparente y comunicada al personal.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from .models import POSEvent


@dataclass
class LaneStats:
    transactions: int = 0
    items: int = 0
    revenue: float = 0.0
    voids: int = 0
    scan_gaps: list[float] = field(default_factory=list)   # segundos entre escaneos
    tx_durations: list[float] = field(default_factory=list)
    _open: float | None = None
    _last_scan: float | None = None

    def as_dict(self) -> dict:
        avg_gap = sum(self.scan_gaps) / len(self.scan_gaps) if self.scan_gaps else 0.0
        avg_tx = sum(self.tx_durations) / len(self.tx_durations) if self.tx_durations else 0.0
        return {
            "transacciones": self.transactions,
            "articulos": self.items,
            "ventas": round(self.revenue, 2),
            "anulaciones": self.voids,
            "tasa_anulacion": round(self.voids / self.items, 3) if self.items else 0.0,
            "seg_por_articulo": round(avg_gap, 1),
            "seg_por_transaccion": round(avg_tx, 1),
            "articulos_por_minuto": round(60 / avg_gap, 1) if avg_gap else 0.0,
        }


class OpsMetrics:
    def __init__(self) -> None:
        self.lanes: dict[str, LaneStats] = defaultdict(LaneStats)
        self.queue_samples: dict[str, list[int]] = defaultdict(list)
        self.station_presence: dict[str, list[int]] = defaultdict(list)   # 1 atendido / 0 vacío

    def on_pos(self, ev: POSEvent) -> None:
        s = self.lanes[ev.lane]
        if ev.type == "open":
            s._open, s._last_scan = ev.ts, None
        elif ev.type == "scan":
            s.items += 1
            s.revenue += ev.price
            if s._last_scan is not None:
                s.scan_gaps.append(ev.ts - s._last_scan)
            s._last_scan = ev.ts
        elif ev.type == "void":
            s.voids += 1
        elif ev.type in ("pay", "close"):
            s.transactions += 1
            if s._open is not None:
                s.tx_durations.append(ev.ts - s._open)
            s._open = None

    def sample_queue(self, camera_id: str, n: int) -> None:
        self.queue_samples[camera_id].append(n)

    def sample_station(self, station: str, staffed: bool) -> None:
        self.station_presence[station].append(1 if staffed else 0)

    def summary(self) -> dict:
        return {
            "cajas": {k: v.as_dict() for k, v in sorted(self.lanes.items())},
            "colas": {k: {"promedio": round(sum(v) / len(v), 1), "max": max(v)}
                      for k, v in self.queue_samples.items() if v},
            "cobertura_puestos": {k: round(100 * sum(v) / len(v), 1)
                                  for k, v in self.station_presence.items() if v},
        }
