"""What a moment leaves in her for a while: about whom, what and when.

The regions that make a trace say what it means: `amygdala/feelings.py` a feeling,
`accumbens/outcomes.py` how something came out. It fades by itself in some hours,
and in the night she sees those of the day.
"""

from __future__ import annotations

import time
from datetime import datetime, timedelta, tzinfo
from html import escape

from ...config.settings import settings
from ...db import Database
from ...spinal_cord.signal import Signal, is_group

_LASTS = timedelta(hours=6).total_seconds()
_KEPT = timedelta(days=7).total_seconds()
_SHOWN, _OF_DAY = 5, 40


class Traces:
    def __init__(self, db: Database, zone: tzinfo, kind: str) -> None:
        self._db = db
        self._zone = zone
        self._kind = kind

    def leave(self, message: Signal, what: str) -> None:
        if not what:
            return
        now = time.time()
        self._db.write(
            "INSERT INTO traces (kind, chat_id, user_id, name, what, at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            self._kind,
            message.chat_id,
            message.sender_id,
            message.sender_name,
            what,
            now,
        )
        self._db.write("DELETE FROM traces WHERE at < ?", now - _KEPT)

    def fresh(self, chat_id: int) -> str:
        """For a talk in this chat, the newest about each person; 0: for her alone."""
        rows = self._db.rows(
            # SQLite takes the other columns from the row with MAX(id).
            "SELECT chat_id, name, what, at, MAX(id) FROM traces WHERE kind = ? "
            "AND at > ? AND (? OR chat_id = ?) GROUP BY chat_id, user_id "
            "ORDER BY MAX(id) DESC LIMIT ?",
            self._kind,
            time.time() - _LASTS,
            int(settings.other_chats or not chat_id),
            chat_id,
            _SHOWN,
        )
        return "\n".join(self._line(row, chat_id) for row in reversed(rows))

    def since(self, moment: float) -> str:
        rows = self._db.rows(
            "SELECT chat_id, name, what, at FROM traces WHERE kind = ? AND at > ? "
            "ORDER BY id DESC LIMIT ?",
            self._kind,
            moment,
            _OF_DAY,
        )
        return "\n".join(self._line(row, 0) for row in reversed(rows))

    def _line(self, row: tuple, here: int) -> str:
        chat_id, name, what, at = row[:4]
        where = "" if chat_id == here else _place(chat_id)
        moment = f"{datetime.fromtimestamp(at, self._zone):%H:%M}"
        who, text = escape(name, quote=False), escape(what, quote=False)
        return f"- {moment}, {who}{where}: {text}"


def _place(chat_id: int) -> str:
    return " (in a group)" if is_group(chat_id) else " (in private)"


def block(name: str, opening: str, lines: str) -> str:
    """A part of her prompt; nothing when there is nothing to show."""
    if not lines:
        return ""
    return "\n".join(filter(None, (f"<{name}>", opening, lines, f"</{name}>")))
