"""What she holds in mind about a chat: what she does, means to do and waits for.

She writes it anew with every answer (`thought.py`). It stays here because her
history does not keep it forever: a bare "yes" hours later finds her knowing what it
is about, and her free time sees what she left where. What she does about it is hers.
"""

from __future__ import annotations

import time
from dataclasses import replace
from datetime import datetime, timedelta, tzinfo
from html import escape

from ..db import Database
from .thought import Thought

# A person does not hold it forever either.
_FADES = timedelta(days=7).total_seconds()
# The word of her own answer, and how the same reads from outside of the chat.
_LINES = (
    ("DOING", "you were at"),
    ("MEAN TO", "you mean to do there"),
    ("WAITING FOR", "you wait there for"),
)


class Mind:
    def __init__(self, db: Database, zone: tzinfo) -> None:
        self._db = db
        self._zone = zone

    def keep(self, chat_id: int, thought: Thought) -> Thought:
        """A line she did not write stays as it was. The thought with all lines."""
        _, *old = self._held(chat_id) or (0, "", "", "")
        new = (thought.doing, thought.ahead, thought.waiting)
        doing, ahead, waiting = (
            before if now is None else now for before, now in zip(old, new, strict=True)
        )
        self._db.write(
            "INSERT OR REPLACE INTO mind (chat_id, doing, ahead, waiting, at) "
            "VALUES (?, ?, ?, ?, ?)",
            chat_id,
            doing,
            ahead,
            waiting,
            time.time(),
        )
        return replace(thought, doing=doing, ahead=ahead, waiting=waiting)

    def shown(self, chat_id: int) -> str:
        """For a talk in this chat."""
        at, held = self._said(chat_id)
        if not held:
            return ""
        lines = "\n".join(f"{_LINES[index][0]}: {what}" for index, what in held)
        return f'<in_your_mind since="{at}">\n{lines}\n</in_your_mind>'

    def lines(self, chat_id: int) -> list[str]:
        """For her free time."""
        at, held = self._said(chat_id)
        return [f"{_LINES[index][1]}: {what} (since {at})" for index, what in held]

    def _said(self, chat_id: int) -> tuple[str, list[tuple[int, str]]]:
        row = self._held(chat_id)
        if row is None:
            return "", []
        at, *held = row
        moment = f"{datetime.fromtimestamp(at, self._zone):%d.%m %H:%M}"
        shown = [(i, escape(what, quote=False)) for i, what in enumerate(held) if what]
        return moment, shown

    def _held(self, chat_id: int) -> tuple | None:
        rows = self._db.rows(
            "SELECT at, doing, ahead, waiting FROM mind WHERE chat_id = ? AND at > ?",
            chat_id,
            time.time() - _FADES,
        )
        return rows[0] if rows else None
