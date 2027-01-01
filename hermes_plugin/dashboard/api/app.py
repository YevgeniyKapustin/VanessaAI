"""One small screen for the owner's phone: what she is doing, memory."""

from __future__ import annotations

import time
from typing import Any

from .ahead import ahead
from .memory import memory_texts
from .sources import at_home, data_rows, state_rows
from .thoughts import thoughts

_DAY = 86400
_THOUGHTS = 8
_BUSY = """
SELECT s.source, s.title, l.acquired_at AS since,
       (SELECT m.tool_name FROM messages m WHERE m.session_id = s.id
        AND m.tool_name IS NOT NULL ORDER BY m.id DESC LIMIT 1) AS tool
FROM session_turn_leases l JOIN sessions s ON s.id = l.conversation_id
WHERE l.expires_at > ? ORDER BY l.acquired_at
"""
_LAST = """
SELECT m.created_at AS at, m.text,
       COALESCE(NULLIF(g.title, ''), '') AS chat
FROM messages m LEFT JOIN groups g ON g.chat_id = m.chat_id
WHERE m.role = 'assistant' ORDER BY m.id DESC LIMIT 1
"""
_COUNTS = """
SELECT COALESCE(SUM(role = 'user'), 0) AS heard,
       COALESCE(SUM(role = 'assistant'), 0) AS said
FROM messages WHERE created_at >= ?
"""


def app(home: str) -> dict[str, Any]:
    with at_home(home):
        coming = ahead()
        last = data_rows(_LAST)
        counts = data_rows(_COUNTS, time.time() - _DAY)
        return {
            "name": _name(),
            "busy": state_rows(_BUSY, time.time()),
            "last": last[0] if last else None,
            "day": counts[0] if counts else {},
            "today": coming["today"],
            "posts": coming["posts"],
            "meant": coming["meant"],
            "marks": coming["marks"],
            "jobs": [job["name"] for job in coming["jobs"]],
            "thoughts": thoughts(_THOUGHTS, None, "")["items"],
            "memory": memory_texts(),
        }


def _name() -> str:
    from hermes_cli.config import load_config_readonly

    entries = (load_config_readonly().get("plugins") or {}).get("entries") or {}
    own = (entries.get("vanessa") or {}).get("settings") or {}
    return str(own.get("name") or "Vanessa")
