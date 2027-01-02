"""The chat as Vanessa heard it: every group message, answered or not.

Hermes keeps only the turns it answered. The gate and the reply prompt both
need the talk in between.
"""

from __future__ import annotations

from collections.abc import Collection

from ...core.messages import ContextMessage
from ...db import Database
from ...spinal_cord.signal import Signal
from . import reactions
from .rows import COLUMNS, insert, to_context

# Roles the gate reads as talk; a reaction is shown to the model only.
_TALK = ("user", "assistant")


class Journal:
    def __init__(self, db: Database) -> None:
        self._db = db
        self._configured: set[int] = set()

    def add_user(self, message: Signal) -> None:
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
        self,
        chat_id: int,
        message_id: int,
        user: tuple[int | None, str | None],
        emoji: str,
        sent: str | None = None,
    ) -> None:
        """Somebody's reaction, with the text it belongs to when it is known."""
        reactions.record(self._db, chat_id, message_id, user, emoji, sent)

    def take_back(self, chat_id: int, message_id: int, user_id: int) -> None:
        reactions.take_back(self._db, chat_id, message_id, user_id)

    def add_own_reaction(self, chat_id: int, message_id: int, emoji: str) -> None:
        """Nobody reports it back to her, so it is written down here."""
        self.add_reaction(chat_id, message_id, (None, None), emoji)

    def text_of(self, chat_id: int, message_id: int) -> str | None:
        rows = self._db.rows(
            "SELECT text FROM messages WHERE chat_id = ? AND message_id = ?",
            chat_id,
            message_id,
        )
        return rows[0][0] if rows else None

    def edit(self, message: Signal) -> None:
        self._db.write(
            "UPDATE messages SET text = ? WHERE chat_id = ? AND message_id = ?",
            message.text,
            message.chat_id,
            message.message_id,
        )

    def judged(
        self, message: Signal, *, replied: bool, reason: str, called: bool
    ) -> None:
        """The gate verdict on a heard message, for her owner to look at."""
        self._db.write(
            "UPDATE messages SET replied = ?, reason = ?, called = ? "
            "WHERE chat_id = ? AND message_id = ? AND role = ?",
            int(replied),
            reason,
            int(called),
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

    def heard_last(self, chat_id: int, asked: Collection[int]) -> ContextMessage | None:
        """The newest of her own words there and of these messages to her."""
        marks = ", ".join("?" for _ in asked)
        rows = self._db.rows(
            f"SELECT {COLUMNS} FROM messages WHERE chat_id = ? "  # noqa: S608 - constants only
            f"AND (role = 'assistant' OR role = 'user' AND message_id IN ({marks})) "
            "ORDER BY id DESC LIMIT 1",
            chat_id,
            *asked,
        )
        return to_context(rows[0]) if rows else None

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
            f"SELECT id, {COLUMNS} FROM messages WHERE chat_id = ? AND id > ? "  # noqa: S608 - constants only
            "AND role IN (?, ?) ORDER BY id",
            chat_id,
            row_id,
            *_TALK,
        )
        newest = rows[-1][0] if rows else row_id
        return newest, [to_context(row[1:]) for row in rows]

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

    def _select(
        self, chat_id: int, limit: int, roles: tuple[str, ...]
    ) -> list[ContextMessage]:
        marks = ", ".join("?" for _ in roles)
        rows = self._db.rows(
            f"SELECT {COLUMNS} FROM messages WHERE chat_id = ? "  # noqa: S608 - constants only
            f"AND role IN ({marks}) ORDER BY id DESC LIMIT ?",
            chat_id,
            *roles,
            limit,
        )
        return [to_context(row) for row in reversed(rows)]

    def _insert(self, chat_id: int, *values: object) -> None:
        insert(self._db, chat_id, *values)
