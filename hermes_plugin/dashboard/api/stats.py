"""How much she works: turns, tokens, tools and money by day."""

from __future__ import annotations

import time
from typing import Any

from .sources import state_rows

_DAY = 86400
_DAYS = """
SELECT date(started_at, 'unixepoch', 'localtime') AS day, COUNT(*) AS sessions,
       SUM(api_call_count) AS calls, SUM(tool_call_count) AS tools,
       SUM(input_tokens + cache_read_tokens) AS tokens_in,
       SUM(output_tokens) AS tokens_out, SUM(reasoning_tokens) AS tokens_thought,
       SUM(COALESCE(actual_cost_usd, estimated_cost_usd, 0)) AS cost
FROM sessions WHERE started_at >= ? GROUP BY day ORDER BY day
"""
_SOURCES = """
SELECT source, COUNT(*) AS sessions, SUM(api_call_count) AS calls,
       SUM(COALESCE(actual_cost_usd, estimated_cost_usd, 0)) AS cost
FROM sessions WHERE started_at >= ? GROUP BY source ORDER BY calls DESC
"""
_TOOLS = """
SELECT tool_name AS tool, COUNT(*) AS count FROM messages
WHERE role = 'tool' AND tool_name IS NOT NULL AND timestamp >= ?
GROUP BY tool_name ORDER BY count DESC LIMIT 15
"""
_NOW = """
SELECT source, title, last_activity_at AS at, last_activity_description AS doing
FROM sessions WHERE ended_at IS NULL AND last_activity_at >= ?
ORDER BY last_activity_at DESC LIMIT 10
"""
_AWAKE = 600


def stats(days: int) -> dict[str, Any]:
    now = time.time()
    since = now - days * _DAY
    return {
        "days": state_rows(_DAYS, since),
        "sources": state_rows(_SOURCES, since),
        "tools": state_rows(_TOOLS, since),
        "now": state_rows(_NOW, now - _AWAKE),
    }
