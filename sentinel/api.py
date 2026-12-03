"""API REST + panel del operador.

    uvicorn sentinel.api:app --port 8080         # o: python -m sentinel
    SENTINEL_CONFIG=config/sentinel.yaml SENTINEL_CAMERAS=1 python -m sentinel
"""
from __future__ import annotations

import logging
import os
import secrets
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import __version__, simulate
from .alerts import AlertBus, log_sink, webhook_sink
from .config import SentinelConfig, load
from .metrics import OpsMetrics
from .models import POSEvent, ReviewStatus
from .rules import RuleEngine
from .savings import SavingsInputs, project, realized

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
DASHBOARD = Path(__file__).resolve().parent.parent / "dashboard" / "index.html"
API_KEY = os.environ.get("SENTINEL_API_KEY", "")   # vacío = modo demo local sin clave


class State:
    def __init__(self) -> None:
        path = os.environ.get("SENTINEL_CONFIG")
        self.cfg: SentinelConfig = load(path) if path else SentinelConfig()
        self.bus = AlertBus()
        self.bus.add_sink(log_sink)
        if self.cfg.webhook_url:
            self.bus.add_sink(webhook_sink(self.cfg.webhook_url, self.cfg.webhook_token))
        self.metrics = OpsMetrics()
        self.engine = RuleEngine(self.cfg.zones_by_camera, self.cfg.rules, self.cfg.store_id)
        self.workers = []


state = State()


@asynccontextmanager
async def lifespan(_app):
    _start_cameras()
    yield
    for w in state.workers:
        w.stop()


app = FastAPI(title="QIU Sentinel API", version=__version__, lifespan=lifespan,
              description="Prevención de pérdidas y analítica operativa. "
                          "Desarrollado por Qiu Agency by Qiu Capital Group, C.A. (RIF J-50880192-0).")


def auth(x_api_key: str = Header(default="")) -> None:
    if API_KEY and not secrets.compare_digest(x_api_key, API_KEY):
        raise HTTPException(401, "X-API-Key inválida")


class POSIn(BaseModel):
    lane: str
    ts: float
    type: str = Field(pattern="^(scan|void|pay|open|close)$")
    sku: str | None = None
    price: float = 0.0
    transaction_id: str | None = None


class ReviewIn(BaseModel):
    status: ReviewStatus
    reviewer: str
    recovered_value: float = 0.0


class SavingsIn(BaseModel):
    monthly_sales: float = 150_000
    shrink_rate: float = 0.02
    theft_share: float = 0.6
    expected_reduction: float = 0.4
    monthly_cost: float = 290
    stores: int = 1


def _start_cameras() -> None:
    if os.environ.get("SENTINEL_CAMERAS") != "1" or not state.cfg.cameras:
        return
    from .pipeline import CameraWorker
    from .vision import best_available
    detector = best_available()
    for cam in state.cfg.cameras:
        w = CameraWorker(cam, detector, state.engine, state.bus, state.metrics)
        w.start()
        state.workers.append(w)


@app.get("/", include_in_schema=False)
def dashboard():
    return FileResponse(DASHBOARD)


@app.get("/health")
def health():
    return {"ok": True, "version": __version__, "store": state.cfg.store_id,
            "cameras": [w.cam.id for w in state.workers if w.is_alive()]}


@app.get("/alerts", dependencies=[Depends(auth)])
def list_alerts(status: ReviewStatus | None = None, limit: int = 200):
    items = [a for a in state.bus.all() if status is None or a.status == status]
    return [a.to_dict() for a in items[:limit]]


@app.post("/alerts/{alert_id}/review", dependencies=[Depends(auth)])
def review(alert_id: int, body: ReviewIn):
    try:
        return state.bus.review(alert_id, body.status, body.reviewer, body.recovered_value).to_dict()
    except KeyError:
        raise HTTPException(404, "Alerta no encontrada")


@app.post("/pos/events", dependencies=[Depends(auth)])
def pos_event(ev: POSIn):
    e = POSEvent(**ev.model_dump())
    state.metrics.on_pos(e)
    alerts = state.engine.on_pos(e)
    for a in alerts:
        state.bus.publish(a)
    return {"alerts": [a.to_dict() for a in alerts]}


@app.get("/metrics/ops", dependencies=[Depends(auth)])
def ops():
    return state.metrics.summary()


@app.get("/savings", dependencies=[Depends(auth)])
def savings():
    return {"real": realized(state.bus.all()), "proyectado": project(state.cfg.savings)}


@app.post("/savings/project")
def savings_project(body: SavingsIn):
    return project(SavingsInputs(**body.model_dump()))


@app.post("/demo/run", dependencies=[Depends(auth)])
def demo_run(auto_review: bool = True):
    """Carga la simulación de tienda (sin cámaras) en el panel."""
    out = simulate.run(auto_review=auto_review)
    sim_bus = out.pop("bus")
    state.bus.clear()
    for a in sim_bus.all():
        state.bus.publish(a)
    state.metrics = out.pop("ops")
    return {"alertas": len(out["alertas"]), "ahorro_real": out["ahorro_real"]}
