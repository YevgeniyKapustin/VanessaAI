"""The chat as Vanessa heard it: every group message, answered or not.

Hermes keeps only the turns it answered. The gate and the reply prompt both
need the talk in between.
"""

from __future__ import annotations

import time
from datetime import UTC, datetime

from ..core.messages import ContextMessage
from ..db import Database
from ..spinal_cord.inbound import Inbound

_COLUMNS = (
    "message_id, role, text, sender_id, sender_name, created_at, "
    "reply_to_message_id, reply_to_text, reply_to_sender_id, reply_to_sender_name"
)
_KEEP_PER_CHAT = 2000
# Roles the gate reads as talk; a reaction is shown to the model only.
_TALK = ("user", "assistant")


class Journal:
    def __init__(self, db: Database) -> None:
        self._db = db
        self._configured: set[int] = set()

    def add_user(self, message: Inbound) -> None:
        self._insert(
            message.chat_id,
            message.message_id,
            "user",
            message.sender_id,
            message.sender_name,
            message.text,
            message.reply_to_message_id,
            message.reply_to_sender_id,
            message.reply_to_sender_name,
            message.reply_to_text,
        )

    def add_own(self, chat_id: int, text: str, message_id: int | None = None) -> None:
        self._insert(
            chat_id, message_id, "assistant", None, None, text, None, None, None, None
        )

    def add_reaction(
        self, chat_id: int, message_id: int, user: tuple[int | None, str], emoji: str
    ) -> None:
        """Somebody's reaction, with the text it belongs to when it is known."""
        text, name = self._message(chat_id, message_id)
        self._insert(
            chat_id, None, "reaction", *user, emoji, message_id, None, name, text
        )

    def add_own_reaction(self, chat_id: int, message_id: int, emoji: str) -> None:
        """Telegram never tells a bot about its own reactions."""
        self.add_reaction(chat_id, message_id, (None, None), emoji)

    def text_of(self, chat_id: int, message_id: int) -> str | None:
        return self._message(chat_id, message_id)[0]

    def edit(self, message: Inbound) -> None:
        self._db.write(
            "UPDATE messages SET text = ? WHERE chat_id = ? AND message_id = ?",
            message.text,
            message.chat_id,
            message.message_id,
        )

    def judged(self, message: Inbound, *, replied: bool, reason: str) -> None:
        """The gate verdict on a heard message, for her owner to look at."""
        self._db.write(
            "UPDATE messages SET replied = ?, reason = ? "
            "WHERE chat_id = ? AND message_id = ? AND role = ?",
            int(replied),
            reason,
            message.chat_id,
            message.message_id,
            "user",
        )

    def talk(self, chat_id: int, limit: int) -> list[ContextMessage]:
        """The last messages, for the gate."""
        return self._select(chat_id, limit, _TALK)

    def log(self, chat_id: int, limit: int) -> list[ContextMessage]:
        """The last messages and reactions, for the reply prompt."""
        return self._select(chat_id, limit, (*_TALK, "reaction"))

    def active_chats(self, since: float, besides: int) -> list[int]:
        """Chats with talk after ``since``, the liveliest first."""
        rows = self._db.rows(
            "SELECT chat_id FROM messages WHERE chat_id != ? AND created_at >= ? "
            "AND role IN (?, ?) GROUP BY chat_id ORDER BY MAX(id) DESC",
            besides,
            since,
            *_TALK,
        )
        return [int(row[0]) for row in rows]

    def since(self, chat_id: int, row_id: int) -> tuple[int, list[ContextMessage]]:
        """Talk newer than a row, and the newest row id."""
        rows = self._db.rows(
            f"SELECT id, {_COLUMNS} FROM messages WHERE chat_id = ? AND id > ? "  # noqa: S608 - constants only
            "AND role IN (?, ?) ORDER BY id",
            chat_id,
            row_id,
            *_TALK,
        )
        newest = rows[-1][0] if rows else row_id
        return newest, [_to_context(row[1:]) for row in rows]

    def ids_after(self, chat_id: int, message_id: int) -> set[int]:
        """Ids of the chat's messages newer than one: none is an answer in words."""
        rows = self._db.rows(
            "SELECT message_id FROM messages WHERE chat_id = ? AND message_id > ?",
            chat_id,
            message_id,
        )
        return {int(row[0]) for row in rows}

    def enable_group(self, chat_id: int, title: str) -> None:
        self._db.write("INSERT OR REPLACE INTO groups VALUES (?, ?)", chat_id, title)

    def enabled_groups(self) -> dict[int, str]:
        """On since the owner's first word there."""
        return dict(self._db.rows("SELECT chat_id, title FROM groups"))

    def set_configured_groups(self, chat_ids: set[int]) -> None:
        """Opened in the Hermes config. Not stored: closed there is closed here."""
        self._configured = chat_ids

    def groups(self) -> dict[int, str]:
        return dict.fromkeys(self._configured, "") | self.enabled_groups()

    def _message(self, chat_id: int, message_id: int) -> tuple[str | None, str | None]:
        """Text and sender, when the message is known."""
        rows = self._db.rows(
            "SELECT text, sender_name FROM messages "
            "WHERE chat_id = ? AND message_id = ?",
            chat_id,
            message_id,
        )
        return rows[0] if rows else (None, None)

    def _select(
        self, chat_id: int, limit: int, roles: tuple[str, ...]
    ) -> list[ContextMessage]:
        marks = ", ".join("?" for _ in roles)
        rows = self._db.rows(
            f"SELECT {_COLUMNS} FROM messages WHERE chat_id = ? "  # noqa: S608 - constants only
            f"AND role IN ({marks}) ORDER BY id DESC LIMIT ?",
            chat_id,
            *roles,
            limit,
        )
        return [_to_context(row) for row in reversed(rows)]

    def _insert(self, chat_id: int, *values: object) -> None:
        self._db.write(
            "INSERT INTO messages (chat_id, message_id, role, sender_id, "
            "sender_name, text, reply_to_message_id, reply_to_sender_id, "
            "reply_to_sender_name, reply_to_text, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            chat_id,
            *values,
            time.time(),
        )
        self._db.write(
            "DELETE FROM messages WHERE chat_id = ? AND id <= ("
            "SELECT id FROM messages WHERE chat_id = ? "
            "ORDER BY id DESC LIMIT 1 OFFSET ?)",
            chat_id,
            chat_id,
            _KEEP_PER_CHAT,
        )


def _to_context(row: tuple) -> ContextMessage:
    return ContextMessage(
        id=row[0] or 0,
        role=row[1],
        content=row[2],
        sender_telegram_id=row[3],
        sender_name=row[4],
        created_at=datetime.fromtimestamp(row[5], UTC),
        reply_to_message_id=row[6],
        reply_to_text=row[7],
        reply_to_sender_telegram_id=row[8],
        reply_to_sender_name=row[9],
    )
