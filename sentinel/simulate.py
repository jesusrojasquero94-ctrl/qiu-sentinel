"""Simulador de tienda: genera detecciones y eventos POS sintéticos para probar
QIU Sentinel de punta a punta sin cámaras ni GPU.

    python -m sentinel.simulate            # imprime alertas, métricas y ahorro
    python -m sentinel.simulate --json     # salida JSON (la usa el panel)
"""
from __future__ import annotations

import argparse
import json
import random
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Callable, Optional

from .alerts import AlertBus
from .metrics import OpsMetrics
from .models import AlertKind, Detection, POSEvent, ReviewStatus
from .rules import RuleConfig, RuleEngine
from .savings import SavingsInputs, project, realized
from .tracker import IoUTracker
from .zones import Zone, rect

FPS = 5
T0 = datetime(2026, 12, 3, 9, 0, tzinfo=timezone(timedelta(hours=-4))).timestamp()

Pos = Callable[[float], Optional[tuple[float, float]]]


def path(*wps: tuple[float, float, float]) -> Pos:
    """Interpolación lineal entre puntos (t, x, y). Fuera del rango → no visible."""
    def f(t: float):
        if t < wps[0][0] or t > wps[-1][0]:
            return None
        for (t1, x1, y1), (t2, x2, y2) in zip(wps, wps[1:]):
            if t1 <= t <= t2:
                k = 0 if t2 == t1 else (t - t1) / (t2 - t1)
                return x1 + (x2 - x1) * k, y1 + (y2 - y1) * k
        return wps[-1][1], wps[-1][2]
    return f


@dataclass
class Actor:
    camera: str
    cls: str
    w: float
    h: float
    pos: Pos
    label: str = ""

    def det(self, t: float) -> Optional[Detection]:
        p = self.pos(t)
        if p is None:
            return None
        x, y = p
        return Detection(self.camera, self.cls, (x - self.w / 2, y - self.h / 2, x + self.w / 2, y + self.h / 2),
                         0.9, T0 + t)


def held(person: Pos, t0: float, t1: float, dx: float, dy: float, before: Pos | None = None,
         after: Pos | None = None) -> Pos:
    """Producto que va en la mano de una persona entre t0 y t1."""
    def f(t: float):
        if t0 <= t <= t1:
            p = person(t)
            return None if p is None else (p[0] + dx, p[1] + dy)
        if t < t0 and before:
            return before(t)
        if t > t1 and after:
            return after(t)
        return None
    return f


def store_layout() -> dict[str, list[Zone]]:
    return {
        "cam-pasillo": [
            rect("Anaqueles", "shelf", 0, 0, 1280, 300),
            rect("Dermocosmética", "high_value", 860, 0, 1280, 300),
            rect("Hacia cajas", "checkout", 0, 300, 110, 720),
            rect("Salida", "exit", 1170, 420, 1280, 720),
        ],
        "cam-autopago": [
            rect("Escáner SCO-1", "sco_scan", 520, 260, 700, 440, lane="SCO-1"),
            rect("Bolsas SCO-1", "sco_bag", 720, 260, 900, 440, lane="SCO-1"),
            rect("Fila", "queue", 0, 380, 420, 720),
            rect("Puesto asistente", "staff", 1000, 150, 1200, 450),
        ],
    }


def scenario() -> tuple[list[Actor], list[POSEvent]]:
    A: list[Actor] = []
    P: list[POSEvent] = []
    cam_a, cam_s = "cam-pasillo", "cam-autopago"
    PW, PH, IW, IH = 90, 230, 32, 42

    # 1) Cliente honesto: toma un producto, lo pone en la cesta y va a caja.
    honest = path((0, 300, 520), (10, 420, 230), (16, 420, 230), (30, 60, 520))
    cart = path((0, 340, 600), (10, 460, 310), (16, 460, 310), (30, 100, 600))
    A += [Actor(cam_a, "person", PW, PH, honest, "cliente honesto"),
          Actor(cam_a, "cart", 120, 90, cart, "cesta")]
    shelf_item = path((0, 430, 120), (11, 430, 120))
    to_cart = path((13.0, 430, 170), (14, 460, 300), (15, 460, 300))   # mano → cesta
    A.append(Actor(cam_a, "product", IW, IH,
                   held(honest, 11.2, 13.0, 10, -60, before=shelf_item, after=to_cart),
                   "producto en cesta"))

    # 2) Devuelve el producto al anaquel: no debe alertar.
    browser = path((35, 200, 520), (45, 250, 240), (60, 250, 240), (75, 60, 520))
    A.append(Actor(cam_a, "person", PW, PH, browser, "cliente que compara"))
    A.append(Actor(cam_a, "product", IW, IH,
                   held(browser, 47, 55, 0, -70, before=path((35, 250, 120), (47, 250, 120)),
                        after=path((55, 250, 120), (200, 250, 120))), "producto devuelto"))

    # 3) Ocultamiento en dermocosmética + permanencia + salida sin pagar.
    thief = path((80, 700, 520), (92, 1000, 240), (200, 1000, 240), (225, 1220, 560))
    A.append(Actor(cam_a, "person", PW, PH, thief, "ocultamiento"))
    for k, (t_pick, ox) in enumerate([(150, -20), (170, 20)]):
        shelf = path((80, 1000 + ox, 120), (t_pick, 1000 + ox, 120))
        A.append(Actor(cam_a, "product", IW, IH,
                       held(thief, t_pick + 0.2, t_pick + 6, ox, -20, before=shelf), f"producto oculto {k + 1}"))

    # 4) Autopago honesto: 3 artículos, 3 escaneos.
    def sco_items(t_start: float, n: int, scanned: list[bool], skip_scanner: list[bool], label: str):
        for i in range(n):
            t = t_start + i * 8
            if skip_scanner[i]:
                p = path((t, 400, 560), (t + 3, 860, 560), (t + 4, 810, 350), (t + 5, 810, 350))   # rodea el escáner
            else:
                p = path((t, 450, 350), (t + 2, 610, 350), (t + 4, 810, 350), (t + 5, 810, 350))
            A.append(Actor(cam_s, "product", IW, IH, p, f"{label} art {i + 1}"))
            if scanned[i]:
                P.append(POSEvent("SCO-1", T0 + t + 2.2, "scan", sku=f"SKU-{i:03d}", price=round(4 + 3 * i, 2)))

    def tx(t_open: float, t_pay: float):
        P.append(POSEvent("SCO-1", T0 + t_open, "open"))
        P.append(POSEvent("SCO-1", T0 + t_pay, "pay"))

    A.append(Actor(cam_s, "person", PW, PH, path((0, 560, 200), (60, 560, 200)), "cliente SCO 1"))
    tx(1, 40); sco_items(5, 3, [True] * 3, [False] * 3, "sco-honesto")

    # 5) "Pase falso": 4 artículos pasan por el escáner, solo 2 se cobran.
    A.append(Actor(cam_s, "person", PW, PH, path((70, 560, 200), (130, 560, 200)), "cliente SCO 2"))
    tx(71, 120); sco_items(75, 4, [True, False, True, False], [False] * 4, "sco-pase-falso")

    # 6) Evasión del escáner: artículo directo a la bolsa.
    A.append(Actor(cam_s, "person", PW, PH, path((140, 560, 200), (190, 560, 200)), "cliente SCO 3"))
    tx(141, 180); sco_items(145, 2, [True, False], [False, True], "sco-evasion")

    # 7) Fila larga (7 personas por 80 s).
    for i in range(7):
        A.append(Actor(cam_s, "person", 70, 180, path((200, 60 + i * 50, 600 - (i % 2) * 40), (290, 60 + i * 50, 600 - (i % 2) * 40)),
                       f"fila {i + 1}"))

    # 8) Asistente del autopago: en su puesto salvo un descanso de 60 s.
    A.append(Actor(cam_s, "person", PW, PH, path((0, 1100, 300), (210, 1100, 300)), "asistente"))
    A.append(Actor(cam_s, "person", PW, PH, path((270, 1100, 300), (300, 1100, 300)), "asistente (regresa)"))

    # Cajas atendidas: actividad POS para métricas operativas.
    rng = random.Random(7)
    for lane, speed in (("CAJA-1", 3.2), ("CAJA-2", 4.6)):
        t = 0.0
        while t < 280:
            P.append(POSEvent(lane, T0 + t, "open"))
            for _ in range(rng.randint(2, 9)):
                t += rng.uniform(speed * 0.7, speed * 1.3)
                P.append(POSEvent(lane, T0 + t, "scan", price=round(rng.uniform(1.5, 25), 2)))
                if rng.random() < 0.03:
                    P.append(POSEvent(lane, T0 + t + 0.5, "void"))
            t += rng.uniform(8, 20)
            P.append(POSEvent(lane, T0 + t, "pay"))
            t += rng.uniform(5, 25)
    return A, sorted(P, key=lambda e: e.ts)


def run(duration: float = 300, auto_review: bool = True, savings: SavingsInputs | None = None) -> dict:
    zones = store_layout()
    engine = RuleEngine(zones, RuleConfig())
    bus, ops = AlertBus(), OpsMetrics()
    trackers = {cam: IoUTracker(max_missed=15) for cam in zones}
    actors, pos_events = scenario()
    pi = 0
    steps = int(duration * FPS)
    for i in range(steps + 1):
        t = i / FPS
        while pi < len(pos_events) and pos_events[pi].ts <= T0 + t:
            ev = pos_events[pi]
            ops.on_pos(ev)
            for a in engine.on_pos(ev):
                bus.publish(a)
            pi += 1
        for cam, tracker in trackers.items():
            dets = [d for d in (a.det(t) for a in actors if a.camera == cam) if d]
            active, finished = tracker.update(dets, T0 + t)
            for a in engine.process(cam, active, finished, T0 + t):
                bus.publish(a)
            persons = [x for x in active if x.cls == "person"]
            if i % FPS == 0:
                ops.sample_queue(cam, sum(1 for p in persons if "queue" in p.zones))
                if cam == "cam-autopago":
                    ops.sample_station("Asistente SCO-1", any("staff" in p.zones for p in persons))

    alerts = bus.all()
    if auto_review:   # en la demo todos los incidentes guionizados son reales
        for a in alerts:
            if a.kind not in (AlertKind.QUEUE, AlertKind.LOITERING):
                bus.review(a.id, ReviewStatus.CONFIRMED, "demo", a.estimated_value)
    return {
        "alertas": [a.to_dict() for a in sorted(alerts, key=lambda a: a.ts)],
        "operacion": ops.summary(),
        "ahorro_real": realized(alerts),
        "ahorro_proyectado": project(savings or SavingsInputs()),
        "bus": bus,
        "ops": ops,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Demo sin cámaras de QIU Sentinel")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    out = run()
    out.pop("bus"); out.pop("ops")
    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return
    print("\nQIU Sentinel — simulación de tienda (5 min, 2 cámaras)\n")
    for a in out["alertas"]:
        hora = datetime.fromtimestamp(a["ts"], timezone(timedelta(hours=-4))).strftime("%H:%M:%S")
        print(f"  {hora}  [{a['severity']:<6}] {a['kind']:<32} {a['camera_id']:<13} score={a['score']:.2f}  ${a['estimated_value']:>6.2f}  {a['message']}")
    r, p = out["ahorro_real"], out["ahorro_proyectado"]
    print(f"\n  Recuperado en la simulación: ${r['recuperado']:.2f} ({r['confirmadas']} incidentes confirmados)")
    print(f"  Proyección mensual: ahorro ${p['ahorro_mensual_estimado']:,.2f} · neto ${p['beneficio_neto_mensual']:,.2f} · ROI {p['roi_pct']}%\n")
    print(json.dumps(out["operacion"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
