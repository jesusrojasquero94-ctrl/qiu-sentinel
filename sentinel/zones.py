"""Zonas poligonales dibujadas sobre cada cámara (anaqueles, autopago, salida...)."""
from __future__ import annotations

from dataclasses import dataclass

ZONE_KINDS = {
    "shelf",          # anaquel / góndola
    "high_value",     # anaquel de alto valor (dermocosmética, fórmulas, licores)
    "cart",           # zona de cesta/carrito (para saber si el producto "se fue al carrito")
    "sco_scan",       # área del escáner del autopago
    "sco_bag",        # área de embolsado del autopago
    "checkout",       # caja atendida
    "queue",          # fila de espera
    "exit",           # salida de la tienda
    "staff",          # puesto de trabajo del personal
}


@dataclass
class Zone:
    name: str
    kind: str
    polygon: list[tuple[float, float]]
    lane: str | None = None   # para cajas/autopago: id de la caja en el POS

    def __post_init__(self) -> None:
        if self.kind not in ZONE_KINDS:
            raise ValueError(f"Tipo de zona desconocido: {self.kind!r}")
        if len(self.polygon) < 3:
            raise ValueError(f"La zona {self.name!r} necesita al menos 3 vértices")

    def contains(self, x: float, y: float) -> bool:
        """Ray casting point-in-polygon."""
        inside = False
        pts = self.polygon
        j = len(pts) - 1
        for i in range(len(pts)):
            xi, yi = pts[i]
            xj, yj = pts[j]
            if (yi > y) != (yj > y):
                x_cross = (xj - xi) * (y - yi) / (yj - yi) + xi
                if x < x_cross:
                    inside = not inside
            j = i
        return inside


def rect(name: str, kind: str, x1: float, y1: float, x2: float, y2: float, lane: str | None = None) -> Zone:
    return Zone(name, kind, [(x1, y1), (x2, y1), (x2, y2), (x1, y2)], lane)
