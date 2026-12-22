"""Her reasoning, turn by turn, with what started it and what she did."""

from __future__ import annotations

import json
from typing import Any

from .sources import state_rows

_THOUGHTS = """
SELECT m.id, m.timestamp AS at, s.source, s.title, s.chat_type,
       COALESCE(NULLIF(m.reasoning, ''), m.reasoning_content) AS thought,
       m.content AS said, m.tool_calls,
       (SELECT u.content FROM messages u
         WHERE u.session_id = m.session_id AND u.role = 'user' AND u.id < m.id
         ORDER BY u.id DESC LIMIT 1) AS heard
FROM messages m JOIN sessions s ON s.id = m.session_id
WHERE m.role = 'assistant' AND m.id < ? AND (? = '' OR s.source = ?)
  AND (? OR COALESCE(s.chat_type, '') != 'dm')
  AND COALESCE(NULLIF(m.reasoning, ''), m.reasoning_content, '') != ''
ORDER BY m.id DESC LIMIT ?
"""
_NEWEST = 2**62
_SHOWN = 4000


def thoughts(
    limit: int, before: int | None, source: str, *, private: bool = True
) -> dict[str, Any]:
    """The newest thoughts first; ``before`` pages back by message id."""
    start = before or _NEWEST
    rows = state_rows(_THOUGHTS, start, source, source, private, limit)
    items = [_thought(row) for row in rows]
    return {"items": items, "next": items[-1]["id"] if len(items) == limit else None}


def sources() -> list[dict[str, Any]]:
    return state_rows(
        "SELECT source, COUNT(*) AS sessions FROM sessions "
        "GROUP BY source ORDER BY sessions DESC"
    )


def _thought(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row["id"],
        "at": row["at"],
        "source": row["source"],
        "title": row["title"] or "",
        "thought": _clip(row["thought"]),
        "heard": _clip(_text(row["heard"])),
        "said": _clip(_text(row["said"])),
        "tools": _tool_names(row["tool_calls"]),
    }


def _text(content: str | None) -> str:
    """Content is plain text or a JSON list of parts."""
    if not content or not content.startswith("["):
        return content or ""
    try:
        parts = json.loads(content)
    except ValueError:
        return content
    return " ".join(part.get("text", "") for part in parts if isinstance(part, dict))


def _tool_names(calls: str | None) -> list[str]:
    try:
        parsed = json.loads(calls or "[]")
    except ValueError:
        return []
    return [_tool_name(call) for call in parsed if isinstance(call, dict)]


def _tool_name(call: dict[str, Any]) -> str:
    function = call.get("function") or {}
    return str(function.get("name") or call.get("name") or "?")


def _clip(text: str | None) -> str:
    text = (text or "").strip()
    return text if len(text) <= _SHOWN else text[:_SHOWN] + " …"
