"""What she said on her own, and whether anybody cared.

A message nobody answered, replied to or reacted to has missed. Each miss in a
row makes her wait longer before she speaks first in that chat again.
"""

from __future__ import annotations

import time
from datetime import timedelta

from ..db import Database

# How long people have to notice her message.
_NOTICE = timedelta(hours=2).total_seconds()


class InitiativeLog:
    def __init__(self, db: Database) -> None:
        self._db = db

    def record(
        self, chat_id: int, kind: str, message_id: int, user_id: int | None = None
    ) -> None:
        self._db.write(
            "INSERT INTO initiatives (chat_id, kind, message_id, user_id, sent_at) "
            "VALUES (?, ?, ?, ?, ?)",
            chat_id,
            kind,
            message_id,
            user_id,
            time.time(),
        )

    def last_at(self, chat_id: int) -> float | None:
        rows = self._db.rows(
            "SELECT MAX(sent_at) FROM initiatives WHERE chat_id = ?", chat_id
        )
        return rows[0][0] if rows else None

    def count_since(self, chat_id: int, since: float) -> int:
        rows = self._db.rows(
            "SELECT COUNT(*) FROM initiatives WHERE chat_id = ? AND sent_at >= ?",
            chat_id,
            since,
        )
        return rows[0][0]

    def misses_in_row(self, chat_id: int) -> int:
        """Missed messages since the last one that landed."""
        self._settle(chat_id)
        rows = self._db.rows(
            "SELECT landed FROM initiatives WHERE chat_id = ? "
            "AND landed IS NOT NULL ORDER BY id DESC LIMIT 10",
            chat_id,
        )
        misses = 0
        for (landed,) in rows:
            if landed:
                break
            misses += 1
        return misses

    def _settle(self, chat_id: int) -> None:
        """Decide the fate of messages whose time to be noticed is over."""
        pending = self._db.rows(
            "SELECT id, message_id, user_id, sent_at FROM initiatives "
            "WHERE chat_id = ? AND landed IS NULL AND sent_at < ?",
            chat_id,
            time.time() - _NOTICE,
        )
        for row_id, message_id, user_id, sent_at in pending:
            landed = self._landed(chat_id, message_id, user_id, sent_at)
            self._db.write(
                "UPDATE initiatives SET landed = ? WHERE id = ?", int(landed), row_id
            )

    def _landed(
        self, chat_id: int, message_id: int, user_id: int | None, sent_at: float
    ) -> bool:
        """A reply or a reaction to it, or a word from the one she asked."""
        rows = self._db.rows(
            "SELECT 1 FROM messages WHERE chat_id = ? AND created_at BETWEEN ? AND ? "
            "AND role IN ('user', 'reaction') "
            "AND (reply_to_message_id = ? OR sender_id = ?) LIMIT 1",
            chat_id,
            sent_at,
            sent_at + _NOTICE,
            message_id,
            user_id if user_id is not None else 0,
        )
        return bool(rows)
