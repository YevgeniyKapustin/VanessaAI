"""One small screen for a phone: diary, what she is doing, memory.

Who is not an owner does not see what was said in private chats.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from .memory import memory_texts, notebook
from .plans import plans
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
WHERE m.role = 'assistant' AND (? OR m.chat_id < 0) ORDER BY m.id DESC LIMIT 1
"""
_COUNTS = """
SELECT COALESCE(SUM(role = 'user'), 0) AS heard,
       COALESCE(SUM(role = 'assistant'), 0) AS said
FROM messages WHERE created_at >= ?
"""


def app(home: str, day: str, *, owner: bool) -> dict[str, Any]:
    with at_home(home):
        ahead = plans()
        last = data_rows(_LAST, owner)
        counts = data_rows(_COUNTS, time.time() - _DAY)
        return {
            "name": _name(),
            "owner": owner,
            "busy": state_rows(_BUSY, time.time()),
            "last": last[0] if last else None,
            "day": counts[0] if counts else {},
            "plans": ahead["plans"],
            "posts": ahead["posts"] if owner else [],
            "marks": ahead["marks"],
            "jobs": [job["name"] for job in ahead["jobs"]],
            "thoughts": thoughts(_THOUGHTS, None, "", private=owner)["items"],
            "diary": _diary(day),
            "memory": memory_texts(),
        }


def _name() -> str:
    from hermes_cli.config import load_config_readonly

    entries = (load_config_readonly().get("plugins") or {}).get("entries") or {}
    own = (entries.get("vanessa") or {}).get("settings") or {}
    return str(own.get("name") or "Vanessa")


def _diary(day: str) -> dict[str, Any]:
    vault = notebook()
    pages = _pages(vault / "Diary") if vault else {}
    chosen = day if day in pages else next(iter(pages), "")
    text = pages[chosen].read_text(encoding="utf-8", errors="replace") if chosen else ""
    return {"days": list(pages), "day": chosen, "text": text}


def _pages(folder: Path) -> dict[str, Path]:
    """Her pages by their day, the newest first."""
    found = sorted(folder.glob("????-??-??.md"), reverse=True)
    return {path.stem: path for path in found}
