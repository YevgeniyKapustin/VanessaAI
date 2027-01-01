"""What she said on her own, what she expected of it and what came.

Nothing here forbids anything: she reads it and decides for herself.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import datetime, timedelta, tzinfo
from html import escape

from ...db import Database

# How long people have to notice her message before it counts as unnoticed.
_NOTICE = timedelta(hours=2).total_seconds()
# An answer may still come the same day.
_HOPES = timedelta(days=1).total_seconds()
_LENGTH = 200


@dataclass(frozen=True, slots=True)
class Said:
    sent_at: float
    text: str
    # True: somebody answered or reacted; False: nobody; None: too early to say.
    landed: bool | None
    expected: str = ""
    # The first answer, with its author.
    came: str = ""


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
        rows = self._db.rows(
            "SELECT sent_at, expected FROM initiatives WHERE chat_id = ? "
            "AND sent_at > ? ORDER BY id DESC LIMIT 1",
            chat_id,
            time.time() - _HOPES,
        )
        if not rows or not rows[0][1]:
            return ""
        at = f"{datetime.fromtimestamp(rows[0][0], zone):%d.%m %H:%M}"
        expected = escape(rows[0][1], quote=False)
        return (
            f"<you_expected>You wrote here first at {at} and expected: {expected}"
            "</you_expected>"
        )

    def recent(self, chat_id: int, limit: int) -> list[Said]:
        """Her last messages of her own, oldest first."""
        self._settle(chat_id)
        rows = self._db.rows(
            "SELECT i.sent_at, COALESCE(m.text, ''), i.landed, i.expected, i.came "
            "FROM initiatives AS i "
            "LEFT JOIN messages AS m ON m.chat_id = i.chat_id "
            "AND m.message_id = i.message_id AND m.role = 'assistant' "
            "WHERE i.chat_id = ? ORDER BY i.id DESC LIMIT ?",
            chat_id,
            limit,
        )
        return [
            Said(at, text, None if landed is None else bool(landed), expected, came)
            for at, text, landed, expected, came in reversed(rows)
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
            came = self._came(chat_id, message_id, user_id, sent_at)
            self._db.write(
                "UPDATE initiatives SET landed = ?, came = ? WHERE id = ?",
                int(came is not None),
                came or "",
                row_id,
            )

    def _came(
        self, chat_id: int, message_id: int, user_id: int | None, sent_at: float
    ) -> str | None:
        """The first reply or reaction to it, or word from the one she wrote to.

        In a private chat that is its person: the chat id is their id. Her
        paragraphs go out as messages of their own, and ``message_id`` is the first.
        """
        rows = self._db.rows(
            "SELECT sender_name, text FROM messages "
            "WHERE chat_id = ? AND created_at BETWEEN ? AND ? "
            "AND role IN ('user', 'reaction') "
            "AND (sender_id IN (?, ?) OR reply_to_message_id IN ("
            "SELECT message_id FROM messages WHERE chat_id = ? "
            "AND role = 'assistant' AND message_id >= ? AND created_at <= ?)) "
            "ORDER BY id LIMIT 1",
            chat_id,
            sent_at,
            sent_at + _NOTICE,
            user_id,
            chat_id,
            chat_id,
            message_id,
            sent_at,
        )
        if not rows:
            return None
        name, text = rows[0]
        return f"{name or '?'}: {' '.join(text.split())}"[:_LENGTH]
