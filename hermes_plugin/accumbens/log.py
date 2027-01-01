"""What she said on her own, and whether anybody cared.

Nothing here forbids anything: she reads it and decides for herself.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import timedelta

from ..db import Database

# How long people have to notice her message before it counts as unnoticed.
_NOTICE = timedelta(hours=2).total_seconds()


@dataclass(frozen=True, slots=True)
class Said:
    sent_at: float
    text: str
    # True: somebody answered or reacted; False: nobody; None: too early to say.
    landed: bool | None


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

    def recent(self, chat_id: int, limit: int) -> list[Said]:
        """Her last messages of her own, oldest first."""
        self._settle(chat_id)
        rows = self._db.rows(
            "SELECT i.sent_at, COALESCE(m.text, ''), i.landed FROM initiatives AS i "
            "LEFT JOIN messages AS m ON m.chat_id = i.chat_id "
            "AND m.message_id = i.message_id AND m.role = 'assistant' "
            "WHERE i.chat_id = ? ORDER BY i.id DESC LIMIT ?",
            chat_id,
            limit,
        )
        return [
            Said(sent_at, text, None if landed is None else bool(landed))
            for sent_at, text, landed in reversed(rows)
        ]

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
        """A reply or a reaction to it, or a word from the one she wrote to.

        In a private chat that is its person: the chat id is their id. Her
        paragraphs go out as messages of their own, and ``message_id`` is the first.
        """
        rows = self._db.rows(
            "SELECT 1 FROM messages WHERE chat_id = ? AND created_at BETWEEN ? AND ? "
            "AND role IN ('user', 'reaction') "
            "AND (sender_id IN (?, ?) OR reply_to_message_id IN ("
            "SELECT message_id FROM messages WHERE chat_id = ? "
            "AND role = 'assistant' AND message_id >= ? AND created_at <= ?)) LIMIT 1",
            chat_id,
            sent_at,
            sent_at + _NOTICE,
            user_id,
            chat_id,
            chat_id,
            message_id,
            sent_at,
        )
        return bool(rows)
