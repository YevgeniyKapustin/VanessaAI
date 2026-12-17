"""The owner provokes Vanessa on purpose: that must not become a grudge."""

from __future__ import annotations

from dataclasses import replace

from ..core.metrics_schema import Distance, PersonMetrics

_CLOSE = (Distance.FRIENDLY, Distance.FAMILIAR)


def _at_least(value: float | None, floor: float) -> float:
    return floor if value is None else max(value, floor)


def _at_most(value: float | None, ceiling: float) -> float | None:
    return None if value is None else min(value, ceiling)


def owner_floor(metrics: PersonMetrics) -> PersonMetrics:
    return replace(
        metrics,
        trust_score=int(_at_least(metrics.trust_score, 70)),
        valence=_at_least(metrics.valence, 0.3),
        sympathy=_at_least(metrics.sympathy, 0.4),
        constructiveness=_at_least(metrics.constructiveness, 0.3),
        support_index=_at_least(metrics.support_index, 0.3),
        toxicity=_at_most(metrics.toxicity, 0.05),
        sarcasm_index=_at_most(metrics.sarcasm_index, 0.15),
        distance=metrics.distance if metrics.distance in _CLOSE else Distance.FRIENDLY,
    )
