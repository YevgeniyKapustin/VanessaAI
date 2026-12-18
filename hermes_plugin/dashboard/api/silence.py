"""When she spoke and when she kept quiet, and why."""

from __future__ import annotations

import time
from typing import Any

from .sources import data_rows

_DAY = 86400
_DAYS = """
SELECT date(created_at, 'unixepoch', 'localtime') AS day,
       SUM(role = 'user') AS heard, SUM(role = 'assistant') AS said,
       SUM(role = 'user' AND replied = 1) AS answered
FROM messages WHERE created_at >= ? GROUP BY day ORDER BY day
"""
_CHATS = """
SELECT COALESCE(NULLIF(g.title, ''), MAX(m.sender_name)) AS title,
       SUM(m.role = 'user') AS heard, SUM(m.role = 'assistant') AS said,
       MAX(m.created_at) AS last
FROM messages m LEFT JOIN groups g ON g.chat_id = m.chat_id
WHERE m.created_at >= ? GROUP BY m.chat_id ORDER BY heard + said DESC
"""
_REASONS = """
SELECT replied, reason, COUNT(*) AS count FROM messages
WHERE role = 'user' AND reason IS NOT NULL AND created_at >= ?
GROUP BY replied, reason ORDER BY count DESC
"""
_RECENT = """
SELECT m.created_at AS at, m.sender_name AS who, m.text, m.replied, m.reason,
       COALESCE(NULLIF(g.title, ''), 'private chat') AS chat
FROM messages m LEFT JOIN groups g ON g.chat_id = m.chat_id
WHERE m.role = 'user' AND m.reason IS NOT NULL
ORDER BY m.id DESC LIMIT ?
"""
_TEXT = 300


def silence(days: int, recent: int) -> dict[str, Any]:
    since = time.time() - days * _DAY
    return {
        "days": data_rows(_DAYS, since),
        "chats": data_rows(_CHATS, since),
        "reasons": data_rows(_REASONS, since),
        "recent": [_short(row) for row in data_rows(_RECENT, recent)],
    }


def _short(row: dict[str, Any]) -> dict[str, Any]:
    text = row["text"] or ""
    return row | {"text": text if len(text) <= _TEXT else text[:_TEXT] + " …"}
