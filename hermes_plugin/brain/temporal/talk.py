"""The talk of the chat as her turn reads it: all of it since her last turn."""

from __future__ import annotations

from collections.abc import Collection
from datetime import tzinfo

from ...config.settings import settings
from ...core.messages import ContextMessage
from ...db import Database
from ..brainstem.tone import RESTED, Tone
from ..hippocampus.journal import Journal
from .lines import line

# After a long time away she reads the end of the talk, not all of it: this much
# rested, and hardly awake.
_MOST = (100, 30)
# Hermes cuts the middle out of a block that is too long, with no warning.
_ROOM = 30_000


class Talk:
    def __init__(self, db: Database, journal: Journal) -> None:
        self._db = db
        self._journal = journal

    def recent(self, chat_id: int, asked: Collection[int]) -> list[ContextMessage]:
        """The last few messages, for a short look."""
        return self._last(chat_id, asked, settings.session_window_size)

    def unread(
        self, chat_id: int, asked: Collection[int], tone: Tone = RESTED
    ) -> list[ContextMessage]:
        """The same and all she has not read; from now on it is read."""
        most = tone.room(*_MOST)
        count = min(self._take(chat_id), most)
        return self._last(chat_id, asked, max(settings.session_window_size, count))

    def _last(
        self, chat_id: int, asked: Collection[int], count: int
    ) -> list[ContextMessage]:
        log = self._journal.log(chat_id, count)
        return [item for item in log if not item.id or item.id not in asked]

    def _take(self, chat_id: int) -> int:
        mark = f"read:{chat_id}"
        new, newest = self._db.rows(
            "SELECT COUNT(*), MAX(id) FROM messages WHERE chat_id = ? AND id > ?",
            chat_id,
            self._db.mark(mark) or 0,
        )[0]
        if new:
            self._db.set_mark(mark, newest)
        return new


def shown(log: list[ContextMessage], zone: tzinfo) -> str:
    """The newest lines that fit."""
    lines: list[str] = []
    room = _ROOM
    for item in reversed(log):
        text = line(item, zone)
        room -= len(text) + 1
        if room < 0:
            break
        lines.append(text)
    return "\n".join(reversed(lines)) or "(empty)"
