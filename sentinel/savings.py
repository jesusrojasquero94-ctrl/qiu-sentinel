"""Cálculo de ahorro y retorno de inversión (ROI).

Dos fuentes, siempre separadas en el reporte para no inflar cifras:
  1. Recuperado: valor de mercancía de alertas CONFIRMADAS por un operador.
  2. Prevenido (estimado): reducción de merma esperada sobre la línea base del negocio.
"""
from __future__ import annotations

from dataclasses import dataclass

from .models import Alert, AlertKind, ReviewStatus

LOSS_KINDS = {AlertKind.CONCEALMENT, AlertKind.SCO_NON_SCAN, AlertKind.SCO_SCAN_AVOIDANCE,
              AlertKind.EXIT_WITHOUT_PAY}


@dataclass
class SavingsInputs:
    monthly_sales: float = 150_000.0       # ventas mensuales de la tienda
    shrink_rate: float = 0.02              # merma actual (supuesto editable)
    theft_share: float = 0.60              # porción de la merma atribuible a robo externo/interno
    expected_reduction: float = 0.40       # reducción esperada con disuasión + detección
    monthly_cost: float = 290.0            # costo mensual de QIU Sentinel por tienda
    stores: int = 1


def project(inp: SavingsInputs) -> dict:
    theft_loss = inp.monthly_sales * inp.shrink_rate * inp.theft_share
    prevented = theft_loss * inp.expected_reduction
    net = prevented - inp.monthly_cost
    return {
        "perdida_mensual_por_robo": round(theft_loss * inp.stores, 2),
        "ahorro_mensual_estimado": round(prevented * inp.stores, 2),
        "costo_mensual": round(inp.monthly_cost * inp.stores, 2),
        "beneficio_neto_mensual": round(net * inp.stores, 2),
        "ahorro_anual_estimado": round(prevented * 12 * inp.stores, 2),
        "roi_pct": round(100 * net / inp.monthly_cost, 1) if inp.monthly_cost else None,
        "meses_recuperacion": round(inp.monthly_cost / prevented, 2) if prevented else None,
    }


def realized(alerts: list[Alert]) -> dict:
    loss = [a for a in alerts if a.kind in LOSS_KINDS]
    confirmed = [a for a in loss if a.status == ReviewStatus.CONFIRMED]
    dismissed = [a for a in loss if a.status == ReviewStatus.DISMISSED]
    reviewed = len(confirmed) + len(dismissed)
    by_kind: dict[str, float] = {}
    for a in confirmed:
        by_kind[a.kind.value] = round(by_kind.get(a.kind.value, 0) + (a.recovered_value or a.estimated_value), 2)
    return {
        "alertas_perdida": len(loss),
        "confirmadas": len(confirmed),
        "descartadas": len(dismissed),
        "pendientes": len(loss) - reviewed,
        "precision": round(len(confirmed) / reviewed, 3) if reviewed else None,
        "recuperado": round(sum(a.recovered_value or a.estimated_value for a in confirmed), 2),
        "en_riesgo_pendiente": round(sum(a.estimated_value for a in loss
                                         if a.status == ReviewStatus.PENDING), 2),
        "recuperado_por_tipo": by_kind,
    }
