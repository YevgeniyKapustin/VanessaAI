"""What she is at right now in her other turns.

Every chat is a session of its own, and what she does by herself runs in a process
of its own. Without this note one side takes the work of another for somebody else's, or
begins the same work a second time. Hermes keeps every running turn in its session
store, so all sides can look there.
"""

from __future__ import annotations

import json
import logging
import sqlite3
import time
from contextlib import closing
from datetime import datetime, tzinfo
from html import escape
from pathlib import Path
from typing import Any

from hermes_constants import get_hermes_home

from ...config.settings import settings
from .work import step_line

logger = logging.getLogger(__name__)

# A turn is kept under the first session of its chat, while a long chat goes on in
# a newer one: the last step is looked for in all sessions of the chat.
_RUNNING = """
SELECT s.source, s.chat_id, s.chat_type, s.display_name, l.acquired_at,
       (SELECT m.tool_calls FROM messages m JOIN sessions t ON t.id = m.session_id
        WHERE (t.id = s.id OR s.source <> 'cron' AND t.source = s.source
               AND t.chat_id = s.chat_id)
        AND m.timestamp >= l.acquired_at AND m.tool_calls IS NOT NULL
        ORDER BY m.id DESC LIMIT 1)
FROM session_turn_leases l JOIN sessions s ON s.id = l.conversation_id
WHERE l.expires_at > ? ORDER BY l.acquired_at
"""
_CHATS = "SELECT id FROM sessions WHERE source NOT IN ('cron', 'subagent')"


def besides(chat_id: int, zone: tzinfo) -> str:
    """For a chat: her turns in other chats, by herself, her sleep or a task."""
    lines = [
        f"- {place} since {_note(since, calls, zone)}"
        for source, chat, kind, name, since, calls in _rows(_RUNNING, time.time())
        if str(chat) != str(chat_id) or source == "cron"
        if (place := _place(source, kind, name))
    ]
    if not lines:
        return ""
    return (
        "<you_right_now>\nBesides this talk you are busy right now. That is you "
        "too, not somebody else, and that work is already in your hands.\n"
        "{}\n</you_right_now>".format("\n".join(lines))
    )


def _place(source: str, kind: str | None, name: str | None) -> str:
    if source == "cron":
        return "on your own (after a thought, your sleep or a task)"
    # Of an app's chat Hermes keeps neither the kind nor the name.
    if not kind or not settings.other_chats:
        return ""
    if kind == "dm":
        return f"in the private chat with {escape(name or '?')}"
    return f'in the group "{escape(name or "untitled")}"'


def in_chat(chat_id: int, zone: tzinfo) -> str:
    """For a turn by herself: her turn that goes on in this chat."""
    lines = [
        _note(since, calls, zone)
        for source, chat, _, _, since, calls in _rows(_RUNNING, time.time())
        if source != "cron" and str(chat) == str(chat_id)
    ]
    return f"you are answering there since {lines[0]}" if lines else ""


def still_running() -> str:
    """Commands she started in her chats that have not ended; gateway only."""
    from hermes_cli.goals import gather_background_processes

    chats = {row[0] for row in _rows(_CHATS)}
    lines = [
        f"- {process['command']} ({process['uptime_seconds'] // 60} min)"
        for process in gather_background_processes()
        if process.get("owner_task_id") in chats
    ]
    if not lines:
        return ""
    return "<still_running_for_your_chats>\n{}\n</still_running_for_your_chats>".format(
        "\n".join(lines)
    )


def running_here(session_id: str) -> str:
    """For her turn in a chat: helpers and commands she has started there."""
    from hermes_cli.goals import count_active_delegations, gather_background_processes

    helpers = count_active_delegations(session_id)
    lines = [f"- helpers: {helpers}"] if helpers else []
    lines += [
        f"- {process['command']}"
        for process in gather_background_processes(owner_task_id=session_id)
        if process.get("notify_on_complete")
    ]
    if not lines:
        return ""
    return (
        "<still_running>\nIts end starts your turn by itself.\n{}\n"
        "</still_running>".format("\n".join(lines))
    )


def _note(since: float, calls: str | None, zone: tzinfo) -> str:
    moment = f"{datetime.fromtimestamp(since, zone):%H:%M}"
    step = _last_step(calls)
    return f"{moment}, last step: {step}" if step else moment


def _last_step(calls: str | None) -> str:
    try:
        function = json.loads(calls or "[]")[-1]["function"]
        return step_line(function["name"], json.loads(function["arguments"]))
    except (ValueError, LookupError, TypeError):
        return ""


def _rows(sql: str, *params: Any) -> list[tuple]:
    path = Path(get_hermes_home()) / "state.db"
    try:
        with closing(sqlite3.connect(f"file:{path}?mode=ro", uri=True)) as store:
            return store.execute(sql, params).fetchall()
    except sqlite3.Error:
        logger.warning("session store not read", exc_info=True)
        return []
