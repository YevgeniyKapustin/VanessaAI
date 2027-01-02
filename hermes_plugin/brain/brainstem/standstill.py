"""Tells her owner that her work in a chat stands.

A turn that a restart of Hermes cut off is never done again by itself: whether to ask
anew only the one who asked knows, so Hermes keeps all that came after it waiting. In the
chat it does not show, her quick look goes on answering there. So her owner hears of it,
and her look knows that nothing is done there now.
"""

from __future__ import annotations

import asyncio
import json
import logging
import sys
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from ...db import Database
from ..hippocampus.journal import Journal

logger = logging.getLogger(__name__)

# The newest lost turn her owner has heard of.
_TOLD = "lost_turn_told"
# What a person wrote, as Hermes marks it: [profile, platform, chat, thread, person].
_WRITTEN = "messaging:"
# Fixed words: no turn of hers can write them there.
_TEXT = (
    "{where} моя работа стоит: мой ход оборвался при перезапуске, за ним ждёт "
    "сообщений: {waiting}. Напиши мне там /discard: этот ход отбросится, остальное "
    "пойдёт по очереди."
)

# Chat and text; None when the message did not go.
Post = Callable[[int, str], Awaitable[int | None]]


@dataclass(frozen=True, slots=True)
class _Lost:
    number: int
    chat_id: int
    waiting: int


class Standstill:
    def __init__(self, db: Database, journal: Journal, post: Post, owner: int) -> None:
        self._db = db
        self._journal = journal
        self._post = post
        self._owner = owner
        self._chats: frozenset[int] = frozenset()

    def at(self, chat_id: int) -> bool:
        return chat_id in self._chats

    async def tick(self) -> None:
        lost = await asyncio.to_thread(_lost)
        self._chats = frozenset(one.chat_id for one in lost)
        told = self._db.mark(_TOLD) or 0
        for one in lost:
            if one.number > told and self._owner:
                await self._tell(one)

    async def _tell(self, one: _Lost) -> None:
        title = self._journal.groups().get(one.chat_id)
        where = "У нас в личке" if title is None else f"В чате «{title}»"
        text = _TEXT.format(where=where, waiting=one.waiting)
        if await self._post(self._owner, text) is not None:
            self._db.set_mark(_TOLD, one.number)
            logger.warning("her work stands in chat %s, her owner is told", one.chat_id)


def _lost() -> list[_Lost]:
    """Of this profile, the oldest first. Hermes settles by itself those turns that
    nobody waits for."""
    store = _store()
    if store is None:
        return []
    found = []
    for row in store.list_unknown():
        chat_id = _chat(row.principal_id)
        if chat_id is not None:
            rows = store.list(session_id=row.target_session_id)
            waiting = sum(one.status == "queued" for one in rows)
            found.append(_Lost(row.seq, chat_id, waiting))
    return found


def _store() -> Any:
    """What Hermes has taken in and not done yet; None where it keeps no such list."""
    gateway = sys.modules.get("gateway.run")
    running = getattr(gateway, "_gateway_runner_ref", lambda: None)()
    if running is None:
        return None
    try:
        from gateway.session_authorities import active_authority
    except ImportError:
        return None
    authority = active_authority(running)
    return getattr(getattr(authority, "persistence", None), "admissions", None)


def _chat(writer: str) -> int | None:
    """An app is no matter here: it shows by itself what waits."""
    if not writer.startswith(_WRITTEN):
        return None
    try:
        return int(json.loads(writer.removeprefix(_WRITTEN))[2])
    except (ValueError, TypeError, LookupError):
        return None
