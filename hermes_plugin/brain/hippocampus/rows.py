"""A row of the journal: how it is read and written."""

from __future__ import annotations

import time
from datetime import UTC, datetime

from ...core.messages import ContextMessage
from ...db import Database

COLUMNS = (
    "message_id, role, text, sender_id, sender_name, created_at, "
    "reply_to_message_id, reply_to_text, reply_to_sender_id, reply_to_sender_name"
)
_KEEP_PER_CHAT = 2000


def insert(db: Database, chat_id: int, *values: object) -> None:
    """``values``: message id, role, sender, text and what it answers."""
    db.write(
        "INSERT INTO messages (chat_id, message_id, role, sender_id, "
        "sender_name, text, reply_to_message_id, reply_to_sender_id, "
        "reply_to_sender_name, reply_to_text, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        chat_id,
        *values,
        time.time(),
    )
    db.write(
        "DELETE FROM messages WHERE chat_id = ? AND id <= ("
        "SELECT id FROM messages WHERE chat_id = ? "
        "ORDER BY id DESC LIMIT 1 OFFSET ?)",
        chat_id,
        chat_id,
        _KEEP_PER_CHAT,
    )


def to_context(row: tuple) -> ContextMessage:
    return ContextMessage(
        id=row[0] or 0,
        role=row[1],
        content=row[2],
        sender_id=row[3],
        sender_name=row[4],
        created_at=datetime.fromtimestamp(row[5], UTC),
        reply_to_message_id=row[6],
        reply_to_text=row[7],
        reply_to_sender_id=row[8],
        reply_to_sender_name=row[9],
    )
