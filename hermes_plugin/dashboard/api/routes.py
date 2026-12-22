"""Routes under /api/plugins/vanessa/. The dashboard checks sign-in first."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request

from .app import app
from .growth import growth
from .memory import memory, note
from .plans import plans
from .silence import silence
from .stats import stats
from .thoughts import sources, thoughts
from .vault_search import search

# The sign-in of the mini app, see ``miniapp/door.py``.
_DOOR, _OWNER = "vanessa-telegram", "owner"

router = APIRouter()


@router.get("/app")
def get_app(
    request: Request, day: str = Query("", pattern=r"^(\d{4}-\d\d-\d\d)?$")
) -> dict[str, Any]:
    """The only route open to Telegram's signature; it says whose data to show."""
    visitor = getattr(request.state, "token_principal", None)
    if visitor is None or visitor.provider != _DOOR:
        raise HTTPException(status_code=403, detail="open it from Telegram")
    return app(visitor.principal, day, owner=_OWNER in visitor.scopes)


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


@router.get("/memory")
def get_memory() -> dict[str, Any]:
    return memory()


@router.get("/note")
def get_note(name: str = Query(..., min_length=1, max_length=200)) -> dict[str, Any]:
    found = note(name)
    if found is None:
        raise HTTPException(status_code=404, detail="no such note")
    return found


@router.get("/search")
def get_search(q: str = Query(..., min_length=1, max_length=100)) -> dict[str, Any]:
    return {"found": search(q)}
