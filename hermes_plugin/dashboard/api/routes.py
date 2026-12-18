"""Routes under /api/plugins/vanessa/. The dashboard checks sign-in first."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Query

from .growth import growth
from .plans import plans
from .silence import silence
from .stats import stats
from .thoughts import sources, thoughts

router = APIRouter()


@router.get("/thoughts")
def get_thoughts(
    limit: int = Query(30, ge=1, le=200),
    before: int | None = None,
    source: str = "",
) -> dict[str, Any]:
    return thoughts(limit, before, source) | {"sources": sources()}


@router.get("/silence")
def get_silence(
    days: int = Query(14, ge=1, le=365), recent: int = Query(60, ge=1, le=500)
) -> dict[str, Any]:
    return silence(days, recent)


@router.get("/plans")
def get_plans() -> dict[str, Any]:
    return plans()


@router.get("/growth")
def get_growth() -> dict[str, Any]:
    return growth()


@router.get("/stats")
def get_stats(days: int = Query(14, ge=1, le=365)) -> dict[str, Any]:
    return stats(days)
