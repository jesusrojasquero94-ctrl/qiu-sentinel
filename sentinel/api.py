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
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import __version__, simulate
from .alerts import AlertBus, log_sink, webhook_sink
from .auth import UserStore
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
        self.users = UserStore.from_config(self.cfg.users)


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


_cors = [o.strip() for o in os.environ.get("SENTINEL_CORS_ORIGINS", "*").split(",") if o.strip()]
app.add_middleware(CORSMiddleware, allow_origins=_cors, allow_methods=["*"],
                   allow_headers=["Authorization", "Content-Type", "X-API-Key"])


def auth(x_api_key: str = Header(default=""), authorization: str = Header(default="")) -> dict | None:
    """Acepta la sesión de la app (Bearer) o la clave de integración (X-API-Key).

    Abierto solo en modo demo local: sin SENTINEL_API_KEY y sin usuarios configurados.
    """
    if authorization.lower().startswith("bearer "):
        claims = state.users.verify(authorization[7:].strip())
        if claims:
            return claims
        raise HTTPException(401, "Sesión vencida o inválida. Inicia sesión de nuevo.")
    if API_KEY and secrets.compare_digest(x_api_key, API_KEY):
        return None
    if not API_KEY and state.users.demo:
        return None
    raise HTTPException(401, "Credenciales requeridas")


class LoginIn(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=256)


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
    return {"ok": True, "version": __version__, "store": state.cfg.store_id, "store_name": state.cfg.store_name,
            "demo": state.users.demo,
            "cameras": [w.cam.id for w in state.workers if w.is_alive()]}


@app.post("/auth/login")
def login(body: LoginIn):
    email = body.email.strip().lower()
    wait = state.users.locked_for(email)
    if wait:
        raise HTTPException(429, f"Demasiados intentos. Espera {wait} s e inténtalo de nuevo.")
    user = state.users.authenticate(email, body.password)
    if not user:
        raise HTTPException(401, "Correo o contraseña incorrectos.")
    token, exp = state.users.issue(user)
    return {"token": token, "expires_at": exp, "user": user.public(),
            "store": {"id": state.cfg.store_id, "name": state.cfg.store_name, "currency": state.cfg.currency},
            "demo": state.users.demo}


@app.get("/auth/me")
def me(claims: dict | None = Depends(auth)):
    if not claims:
        raise HTTPException(401, "Esta ruta requiere una sesión de usuario.")
    return {"user": {k: claims[k] for k in ("email", "name", "role")}, "expires_at": claims["exp"],
            "store": {"id": state.cfg.store_id, "name": state.cfg.store_name, "currency": state.cfg.currency}}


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
