"""Bus de alertas: guarda, despacha a la central de monitoreo y recibe la revisión humana."""
from __future__ import annotations

import json
import logging
import threading
import time
import urllib.request
from typing import Callable

from .models import Alert, ReviewStatus

log = logging.getLogger("sentinel.alerts")
Sink = Callable[[Alert], None]


class AlertBus:
    def __init__(self) -> None:
        self._alerts: dict[int, Alert] = {}
        self._sinks: list[Sink] = []
        self._lock = threading.Lock()

    def add_sink(self, sink: Sink) -> None:
        self._sinks.append(sink)

    def publish(self, alert: Alert) -> None:
        with self._lock:
            self._alerts[alert.id] = alert
        for sink in self._sinks:
            try:
                sink(alert)
            except Exception:  # un sink caído no debe tumbar la tienda
                log.exception("Fallo al despachar alerta %s", alert.id)

    def all(self) -> list[Alert]:
        with self._lock:
            return sorted(self._alerts.values(), key=lambda a: a.ts, reverse=True)

    def get(self, alert_id: int) -> Alert | None:
        return self._alerts.get(alert_id)

    def review(self, alert_id: int, status: ReviewStatus, reviewer: str, recovered_value: float = 0.0) -> Alert:
        a = self._alerts.get(alert_id)
        if a is None:
            raise KeyError(alert_id)
        a.status = status
        a.reviewer = reviewer
        a.recovered_value = recovered_value if status == ReviewStatus.CONFIRMED else 0.0
        return a

    def clear(self) -> None:
        with self._lock:
            self._alerts.clear()


def webhook_sink(url: str, token: str | None = None, timeout: float = 3.0) -> Sink:
    """Envía cada alerta como JSON a la central (VMS, PSIM, n8n, etc.)."""
    def _send(alert: Alert) -> None:
        body = json.dumps({"source": "qiu-sentinel", "sent_at": time.time(), "alert": alert.to_dict()}).encode()
        req = urllib.request.Request(url, data=body, method="POST",
                                     headers={"Content-Type": "application/json"})
        if token:
            req.add_header("Authorization", f"Bearer {token}")
        urllib.request.urlopen(req, timeout=timeout).close()
    return _send


def log_sink(alert: Alert) -> None:
    log.warning("[%s] %s cam=%s score=%.2f valor=%.2f — %s", alert.severity.value.upper(),
                alert.kind.value, alert.camera_id, alert.score, alert.estimated_value, alert.message)
