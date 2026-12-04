"""Carga de configuración YAML: tienda, cámaras, zonas, reglas y ahorro."""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field, fields
from pathlib import Path

import yaml

from .rules import RuleConfig
from .savings import SavingsInputs
from .zones import Zone

_ENV = re.compile(r"\$\{([A-Z0-9_]+)\}")


def _expand(value):
    """Permite ${VAR} en el YAML para no guardar credenciales RTSP en el repo."""
    if isinstance(value, str):
        return _ENV.sub(lambda m: os.environ.get(m.group(1), ""), value)
    if isinstance(value, list):
        return [_expand(v) for v in value]
    if isinstance(value, dict):
        return {k: _expand(v) for k, v in value.items()}
    return value


@dataclass
class CameraConfig:
    id: str
    source: str
    fps: float = 8.0
    zones: list[Zone] = field(default_factory=list)


@dataclass
class SentinelConfig:
    store_id: str = "store-001"
    store_name: str = "Tienda"
    currency: str = "USD"
    cameras: list[CameraConfig] = field(default_factory=list)
    rules: RuleConfig = field(default_factory=RuleConfig)
    savings: SavingsInputs = field(default_factory=SavingsInputs)
    webhook_url: str | None = None
    webhook_token: str | None = None
    watchlist_enabled: bool = False
    users: list[dict] = field(default_factory=list)

    @property
    def zones_by_camera(self) -> dict[str, list[Zone]]:
        return {c.id: c.zones for c in self.cameras}


def _pick(cls, data: dict | None):
    allowed = {f.name for f in fields(cls)}
    return cls(**{k: v for k, v in (data or {}).items() if k in allowed})


def load(path: str | Path) -> SentinelConfig:
    raw = _expand(yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {})
    store = raw.get("store", {})
    cams = []
    for c in raw.get("cameras", []):
        zones = [Zone(z["name"], z["kind"], [tuple(p) for p in z["polygon"]], z.get("lane"))
                 for z in c.get("zones", [])]
        cams.append(CameraConfig(id=c["id"], source=str(c["source"]), fps=float(c.get("fps", 8)), zones=zones))
    alerts = raw.get("alerts", {})
    return SentinelConfig(
        store_id=store.get("id", "store-001"),
        store_name=store.get("name", "Tienda"),
        currency=store.get("currency", "USD"),
        cameras=cams,
        rules=_pick(RuleConfig, raw.get("rules")),
        savings=_pick(SavingsInputs, raw.get("savings")),
        webhook_url=alerts.get("webhook_url") or None,
        webhook_token=alerts.get("webhook_token") or None,
        watchlist_enabled=bool(raw.get("watchlist", {}).get("enabled", False)),
        users=raw.get("users") or [],
    )
