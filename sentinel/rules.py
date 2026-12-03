"""Motor de reglas: convierte tracks + zonas + eventos POS en alertas.

Principio de diseño: el sistema NO acusa a nadie. Cada alerta es una señal con
puntaje y ventana de video para que un operador humano la revise y decida.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from .models import Alert, AlertKind, POSEvent, Severity, Track, overlap_ratio
from .zones import Zone

PAID_ZONES = {"cart", "sco_scan", "sco_bag", "checkout"}
PAYMENT_ZONES = {"sco_scan", "sco_bag", "checkout"}


@dataclass
class RuleConfig:
    avg_item_value: float = 6.5            # USD promedio por artículo
    high_value_multiplier: float = 3.0     # anaqueles de alto valor
    hand_overlap: float = 0.5              # producto "en mano" si ≥50% dentro de la persona
    loiter_seconds: float = 90.0
    max_queue: int = 5
    queue_seconds: float = 60.0
    queue_cooldown: float = 300.0
    clip_padding: float = 8.0              # segundos antes/después para pedir el clip


@dataclass
class _LaneState:
    open_ts: float | None = None
    passes: list[float] = field(default_factory=list)   # artículos que pasaron por el escáner
    scans: list[POSEvent] = field(default_factory=list)
    voids: int = 0
    camera_id: str = ""


class RuleEngine:
    def __init__(self, zones: dict[str, list[Zone]], config: RuleConfig | None = None,
                 store_id: str = "store-001") -> None:
        self.zones = zones                      # camera_id -> zonas
        self.cfg = config or RuleConfig()
        self.store_id = store_id
        # Claves (camera_id, track_id): los IDs de seguimiento son locales a cada cámara.
        self._product_holder: dict[tuple, tuple] = {}      # producto -> persona que lo sostiene
        self._product_last_zones: dict[tuple, set[str]] = {}
        self._person_items: dict[tuple, int] = defaultdict(int)      # artículos tomados
        self._person_concealed: dict[tuple, int] = defaultdict(int)  # artículos que "desaparecieron"
        self._loiter_alerted: set[tuple] = set()
        self._exit_alerted: set[tuple] = set()
        self._queue_since: dict[str, float] = {}
        self._queue_last_alert: dict[str, float] = {}
        self.lanes: dict[str, _LaneState] = defaultdict(_LaneState)

    # ------------------------------------------------------------------ zonas
    def _assign_zones(self, track: Track, ts: float) -> tuple[set[str], set[str]]:
        cx, cy = track.center
        now = {z.kind for z in self.zones.get(track.camera_id, []) if z.contains(cx, cy)}
        entered = now - track.zones
        for k in entered:
            track.visited.append(k)
            track.zone_enter_ts[k] = ts
        for k in track.zones - now:
            track.zone_enter_ts.pop(k, None)
        track.zones = now
        return now, entered

    def _lane_for(self, camera_id: str, kind: str, track: Track) -> str | None:
        cx, cy = track.center
        for z in self.zones.get(camera_id, []):
            if z.kind == kind and z.contains(cx, cy):
                return z.lane
        return None

    def _alert(self, kind, sev, cam, ts, msg, score, value, tids) -> Alert:
        return Alert(kind=kind, severity=sev, camera_id=cam, ts=ts, message=msg,
                     score=round(min(max(score, 0.0), 1.0), 2), estimated_value=round(value, 2),
                     track_ids=list(tids), clip_start=ts - self.cfg.clip_padding,
                     clip_end=ts + self.cfg.clip_padding, store_id=self.store_id)

    # ---------------------------------------------------------------- frames
    def process(self, camera_id: str, active: list[Track], finished: list[Track], ts: float) -> list[Alert]:
        alerts: list[Alert] = []
        persons = [t for t in active if t.cls == "person"]
        products = [t for t in active if t.cls == "product"]
        carts = [t for t in active if t.cls == "cart"]      # cestas/carritos detectados

        for t in active:
            _, entered = self._assign_zones(t, ts)
            if t.cls == "product" and "sco_bag" in entered:
                alerts += self._on_item_bagged(camera_id, t, ts)

        # ¿Quién sostiene cada producto?
        for p in products:
            holder = max(persons, key=lambda h: overlap_ratio(p.bbox, h.bbox), default=None)
            pk = (camera_id, p.track_id)
            if holder and overlap_ratio(p.bbox, holder.bbox) >= self.cfg.hand_overlap:
                hk = (camera_id, holder.track_id)
                if self._product_holder.get(pk) != hk:
                    self._person_items[hk] += 1
                self._product_holder[pk] = hk
            elif pk in self._product_holder:
                # Soltó el producto (anaquel, cesta, mostrador): ya no está "en mano".
                prev = self._product_holder.pop(pk)
                if "shelf" in p.zones or "high_value" in p.zones:
                    self._person_items[prev] = max(0, self._person_items[prev] - 1)
            zones = set(p.zones)
            if any(overlap_ratio(p.bbox, c.bbox) >= self.cfg.hand_overlap for c in carts):
                zones.add("cart")
            self._product_last_zones[pk] = zones

        for t in finished:
            if t.cls == "product":
                alerts += self._on_product_vanished(camera_id, t, ts)

        for person in persons:
            alerts += self._check_person(camera_id, person, ts)

        alerts += self._check_queue(camera_id, persons, ts)
        return alerts

    def _on_product_vanished(self, cam: str, prod: Track, ts: float) -> list[Alert]:
        holder = self._product_holder.pop((cam, prod.track_id), None)
        last_zones = self._product_last_zones.pop((cam, prod.track_id), set())
        if holder is None or last_zones & PAID_ZONES:
            return []          # devuelto al anaquel, o terminó en carrito/caja: normal
        self._person_concealed[holder] += 1
        high = "high_value" in last_zones or "high_value" in prod.visited
        value = self.cfg.avg_item_value * (self.cfg.high_value_multiplier if high else 1)
        score = 0.55 + (0.25 if high else 0) + min(0.15, 0.05 * self._person_concealed[holder])
        return [self._alert(
            AlertKind.CONCEALMENT, Severity.HIGH if high else Severity.MEDIUM, cam, prod.last_seen,
            "Producto dejó de verse mientras estaba en mano, fuera de cesta/carrito/caja.",
            score, value, [holder[1], prod.track_id])]

    def _on_item_bagged(self, cam: str, prod: Track, ts: float) -> list[Alert]:
        lane = self._lane_for(cam, "sco_bag", prod) or "SCO-?"
        st = self.lanes[lane]
        st.camera_id = cam
        if "sco_scan" in prod.visited:
            st.passes.append(ts)
            return []
        # Llegó al área de bolsas sin pasar por el escáner
        return [self._alert(
            AlertKind.SCO_SCAN_AVOIDANCE, Severity.HIGH, cam, ts,
            f"Autopago {lane}: artículo llevado a la bolsa sin pasar por el escáner.",
            0.8, self.cfg.avg_item_value, [prod.track_id])]

    def _check_person(self, cam: str, p: Track, ts: float) -> list[Alert]:
        out: list[Alert] = []
        key = (cam, p.track_id)
        if "high_value" in p.zones and key not in self._loiter_alerted:
            if ts - p.zone_enter_ts.get("high_value", ts) >= self.cfg.loiter_seconds:
                self._loiter_alerted.add(key)
                out.append(self._alert(
                    AlertKind.LOITERING, Severity.LOW, cam, ts,
                    "Permanencia prolongada en anaquel de alto valor.", 0.4, 0.0, [p.track_id]))
        took = self._person_items[key]
        if ("exit" in p.zones and took > 0 and key not in self._exit_alerted
                and not (set(p.visited) & PAYMENT_ZONES)):
            self._exit_alerted.add(key)
            concealed = self._person_concealed[key]
            hidden = f" ({concealed} no visibles)" if concealed else ""
            out.append(self._alert(
                AlertKind.EXIT_WITHOUT_PAY, Severity.HIGH, cam, ts,
                f"Persona se dirige a la salida con {took} artículo(s){hidden} sin pasar por caja.",
                0.6 + min(0.3, 0.15 * concealed),
                # el valor de lo ya reportado como ocultamiento no se cuenta dos veces
                max(0, took - concealed) * self.cfg.avg_item_value, [p.track_id]))
        return out

    def _check_queue(self, cam: str, persons: list[Track], ts: float) -> list[Alert]:
        n = sum(1 for p in persons if "queue" in p.zones)
        if n <= self.cfg.max_queue:
            self._queue_since.pop(cam, None)
            return []
        since = self._queue_since.setdefault(cam, ts)
        last = self._queue_last_alert.get(cam, -1e18)
        if ts - since >= self.cfg.queue_seconds and ts - last >= self.cfg.queue_cooldown:
            self._queue_last_alert[cam] = ts
            return [self._alert(AlertKind.QUEUE, Severity.INFO, cam, ts,
                                f"{n} personas en fila por más de {int(self.cfg.queue_seconds)} s: abrir otra caja.",
                                0.9, 0.0, [p.track_id for p in persons if "queue" in p.zones])]
        return []

    # ------------------------------------------------------------------- POS
    def on_pos(self, ev: POSEvent) -> list[Alert]:
        st = self.lanes[ev.lane]
        if ev.type == "open":
            st.open_ts, st.passes, st.scans, st.voids = ev.ts, [], [], 0
        elif ev.type == "scan":
            st.scans.append(ev)
        elif ev.type == "void":
            st.voids += 1
        elif ev.type in ("pay", "close"):
            return self._reconcile(ev.lane, ev.ts)
        return []

    def _reconcile(self, lane: str, ts: float) -> list[Alert]:
        st = self.lanes[lane]
        start = st.open_ts if st.open_ts is not None else ts - 600
        passes = [p for p in st.passes if start <= p <= ts]
        net_scans = max(0, len(st.scans) - st.voids)
        missing = len(passes) - net_scans
        avg_price = (sum(s.price for s in st.scans) / len(st.scans)) if st.scans else self.cfg.avg_item_value
        st.open_ts, st.passes, st.scans, st.voids = None, [], [], 0
        if missing <= 0:
            return []
        score = min(0.95, 0.6 + 0.1 * missing)
        a = self._alert(AlertKind.SCO_NON_SCAN, Severity.HIGH, st.camera_id or lane, ts,
                        f"Autopago {lane}: {len(passes)} artículos vistos vs {net_scans} cobrados ({missing} sin escanear).",
                        score, missing * avg_price, [])
        a.clip_start = start
        return [a]
