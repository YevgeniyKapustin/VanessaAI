"""What she said on her own, what she expected of it and what came.

What somebody asked her to write at a set time (`planned`) is not of her own.
Nothing here forbids anything: she reads it and decides for herself.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import datetime, timedelta, tzinfo
from html import escape

from ...db import Database

# What she expected is before her eyes for a day.
_HOPES = timedelta(days=1).total_seconds()
# The answer to it is felt against it for so long, or till her own next word.
_FELT = timedelta(hours=1).total_seconds()
_LENGTH = 200


@dataclass(frozen=True, slots=True)
class Said:
    sent_at: float
    text: str
    expected: str = ""
    # The first answer, with its author; empty while there is none.
    came: str = ""
    # Seconds it took to come.
    took: float | None = None


class InitiativeLog:
    def __init__(self, db: Database) -> None:
        self._db = db

    def record(
        self,
        chat_id: int,
        kind: str,
        message_id: int,
        user_id: int | None = None,
        expected: str = "",
    ) -> None:
        self._db.write(
            "INSERT INTO initiatives "
            "(chat_id, kind, message_id, user_id, sent_at, expected) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            chat_id,
            kind,
            message_id,
            user_id,
            time.time(),
            expected[:_LENGTH],
        )

    def hoped(self, chat_id: int, zone: tzinfo) -> str:
        """For a talk in this chat: an answer is read against what she expected."""
        self._settle(chat_id, 1)
        rows = self._db.rows(
            "SELECT sent_at, expected, took FROM initiatives WHERE chat_id = ? "
            "AND kind != 'planned' AND sent_at > ? ORDER BY id DESC LIMIT 1",
            chat_id,
            time.time() - _HOPES,
        )
        if not rows or not rows[0][1] or self._is_over(chat_id, *rows[0][::2]):
            return ""
        at = f"{datetime.fromtimestamp(rows[0][0], zone):%d.%m %H:%M}"
        expected = escape(rows[0][1], quote=False)
        return (
            f"<you_expected>You wrote here first at {at} and expected: {expected}"
            "</you_expected>"
        )

    def _is_over(self, chat_id: int, sent_at: float, took: float | None) -> bool:
        """The answer has come and she has taken it in."""
        if took is None:
            return False
        came = sent_at + took
        spoke = self._db.rows(
            "SELECT 1 FROM messages WHERE chat_id = ? AND role = 'assistant' "
            "AND created_at > ? LIMIT 1",
            chat_id,
            came,
        )
        return bool(spoke) or time.time() - came > _FELT

    def recent(self, chat_id: int, limit: int) -> list[Said]:
        """Her last messages of her own, oldest first."""
        self._settle(chat_id, limit)
        rows = self._db.rows(
            "SELECT i.sent_at, COALESCE(m.text, ''), i.expected, i.came, i.took "
            "FROM initiatives AS i "
            "LEFT JOIN messages AS m ON m.chat_id = i.chat_id "
            "AND m.message_id = i.message_id AND m.role = 'assistant' "
            "WHERE i.chat_id = ? AND i.kind != 'planned' "
            "ORDER BY i.id DESC LIMIT ?",
            chat_id,
            limit,
        )
        return [Said(*row) for row in reversed(rows)]

    def _settle(self, chat_id: int, limit: int) -> None:
        """Keeps the answers that have come, whenever they did."""
        pending = self._db.rows(
            "SELECT id, message_id, user_id, sent_at FROM (SELECT * FROM initiatives "
            "WHERE chat_id = ? AND kind != 'planned' ORDER BY id DESC LIMIT ?) "
            "WHERE came = ''",
            chat_id,
            limit,
        )
        for row_id, message_id, user_id, sent_at in pending:
            came = self._came(chat_id, message_id, user_id, sent_at)
            if came is None:
                continue
            self._db.write(
                "UPDATE initiatives SET came = ?, took = ? WHERE id = ?",
                came[0],
                came[1] - sent_at,
                row_id,
            )

    def _came(
        self, chat_id: int, message_id: int, user_id: int | None, sent_at: float
    ) -> tuple[str, float] | None:
        """The first reply or reaction to it, or word from the one she wrote to.

        With the moment it came. In a private chat that is its person: the chat id
        is their id. Her paragraphs go out as messages of their own, and
        ``message_id`` is the first.
        """
        rows = self._db.rows(
            "SELECT sender_name, text, created_at FROM messages "
            "WHERE chat_id = ? AND created_at >= ? "
            "AND role IN ('user', 'reaction') "
            "AND (sender_id IN (?, ?) OR reply_to_message_id = ? "
            "OR reply_to_message_id IN ("
            "SELECT message_id FROM messages WHERE chat_id = ? "
            "AND role = 'assistant' AND message_id >= ? AND created_at <= ?)) "
            "ORDER BY id LIMIT 1",
            chat_id,
            sent_at,
            user_id,
            chat_id,
            message_id,
            chat_id,
            message_id,
            sent_at,
        )
        if not rows:
            return None
        name, text, at = rows[0]
        return f"{name or '?'}: {' '.join(text.split())}"[:_LENGTH], at
