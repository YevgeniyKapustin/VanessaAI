"""Old talk keeps its gist: details go first, unless the moment stirred her."""

from __future__ import annotations

import time
from dataclasses import replace

from ...core.messages import ContextMessage
from ...db import Database
from . import trace_store

# Held half as well after so many days, times the strength the talk left.
_DAYS, _DAY = 30, 86400
# A trace this close to the words is of that talk.
_NEAR = 3600
# Lines around the one that came back and length of each, of a fresh talk.
_AROUND, _LONG, _SHORT = 2, 250, 80
_ROUGH = 0.5


def gist(
    db: Database,
    chat_id: int,
    head: str,
    talk: list[ContextMessage],
    came: ContextMessage,
) -> tuple[str, list[ContextMessage]]:
    """``head``: the opening of the place; ``came``: the line that came back."""
    at = came.created_at.timestamp()
    held, days = _held(db, chat_id, at), int((time.time() - at) / _DAY)
    marks = (f' days_ago="{days}"' if days else "") + (
        ' remembered="roughly"' if held < _ROUGH else ""
    )
    head = f"{head.removesuffix('>')}{marks}>"
    length = max(_SHORT, round(_LONG * held))
    return head, [cut(item, length) for item in _near(talk, came, held)]


def _held(db: Database, chat_id: int, at: float) -> float:
    traces = trace_store.select(
        db, "chat_id = ? AND at BETWEEN ? AND ?", chat_id, at - _NEAR, at + _NEAR
    )
    strength = max((trace.strength for trace in traces), default=1)
    days = max(0.0, time.time() - at) / _DAY
    return 1 / (1 + days / (_DAYS * strength))


def _near(
    talk: list[ContextMessage], came: ContextMessage, held: float
) -> list[ContextMessage]:
    """The nearest to it stay, the one before it first."""
    here = talk.index(came)
    order = sorted(range(len(talk)), key=lambda n: (abs(n - here), n > here))
    kept = sorted(order[: 1 + int(_AROUND * held + 0.5)])
    return [talk[number] for number in kept]


def cut(item: ContextMessage, length: int) -> ContextMessage:
    """The words alone are cut, never the line around them."""
    text = item.content
    if len(text) > length:
        text = f"{text[:length]}…"
    return replace(item, content=text, reply_to_text=None)
