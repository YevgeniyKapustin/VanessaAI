"""Messages that did not catch her: sooner or later a person picks up the phone."""

from __future__ import annotations

import random
from dataclasses import replace
from datetime import datetime, tzinfo
from html import escape

from ...db import Database
from ..hippocampus.journal import Journal
from ..temporal.lines import line
from .chats import your_chats
from .piece import Piece

# Older ones have scrolled away.
_LATELY = 3 * 86400
# A chat pulls so hard with one message, and with many up to so hard.
_ONE, _MOST, _EACH = 1.0, 3.0, 0.1
# How much of it she reads when she picks it up.
_LINES, _LENGTH = 12, 200
# Not caught by, and neither looked past nor answered since.
_UNREAD = r"""
SELECT m.chat_id, COUNT(*), MIN(m.created_at) FROM messages m
LEFT JOIN (
    SELECT chat_id, MAX(id) AS id FROM messages
    WHERE created_at > ?1 AND (role = 'assistant' OR reason LIKE 'look%')
    GROUP BY chat_id
) seen ON seen.chat_id = m.chat_id
WHERE m.role = 'user' AND m.reason = 'unnoticed' AND m.created_at > ?1
AND m.id > COALESCE(seen.id, 0) AND m.id > COALESCE(
    (SELECT value FROM marks WHERE name = 'read:' || m.chat_id), 0)
GROUP BY m.chat_id
"""


def unread(db: Database, journal: Journal, zone: tzinfo, now: float) -> Piece | None:
    """One chat with messages she has not read, with the last of them."""
    rows = db.rows(_UNREAD, now - _LATELY)
    if not rows:
        return None
    weights = [min(_MOST, _ONE + _EACH * (count - 1)) for _, count, _ in rows]
    number = random.choices(range(len(rows)), weights)[0]  # noqa: S311
    chat_id, count, since = rows[number]
    about = your_chats(db, journal).get(chat_id, "a chat")
    head = (
        f"{escape(about, quote=False)}: {count} messages you have not read, "
        f"since {datetime.fromtimestamp(since, zone):%d.%m %H:%M}"
    )
    lines = (
        line(replace(one, content=one.content[:_LENGTH], reply_to_text=None), zone)
        for one in journal.log(chat_id, min(count, _LINES))
    )
    return Piece(weights[number], "\n".join((head, *lines)), chat=chat_id)


def mark_read(db: Database, chat_id: int) -> None:
    """The lines are before her eyes: all of the chat counts as read."""
    newest = db.rows("SELECT MAX(id) FROM messages WHERE chat_id = ?", chat_id)
    db.set_mark(f"read:{chat_id}", newest[0][0] or 0)
