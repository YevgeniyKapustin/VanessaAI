"""Who may use which Hermes tool in her chats.

Hermes runs commands on its host. In a group anybody can talk to Vanessa, so
the sender decides, not the prompt: the owner gets every tool, the rest get
``guest_tools``; ``*`` there opens everything to everybody. Sessions that no
message began keep the normal Hermes rules.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Iterable
from fnmatch import fnmatchcase
from typing import Any

from ..brain.thalamus.turns import Turns
from ..config.owners import is_owner
from ..config.settings import DEFAULT_GUEST_TOOLS, OWN_GUEST_TOOLS, settings
from .proxy import is_proxy_question

logger = logging.getLogger(__name__)

_REFUSAL = (
    "Refused: this sender is not the owner, so this tool is off for them. "
    "Do not retry and do not look for another way. Answer without it."
)
_UNREADABLE = (
    "Nothing ran: `calls` is not a valid JSON array of {name, arguments}. This is "
    "no refusal. Send the same call again at once with valid JSON."
)
# Hermes hides rarely used tools behind these two: they only list names.
_CATALOG = frozenset({"tool_search", "tool_describe"})
# ...and runs them through this one, so the names inside are what counts.
_ENVELOPE = "tool_call"


def full_access(sender: int | None) -> bool:
    """Every tool of the host is open to this sender."""
    return sender is not None and (is_owner(sender) or "*" in settings.guest_tools)


def _parsed(calls: Any) -> Any:
    try:
        return json.loads(calls, strict=False) if isinstance(calls, str) else calls
    except ValueError:
        return None


def called_names(tool_name: str, args: Any) -> list[str]:
    """The tool, or the tools in its envelope; empty when that is not readable."""
    if tool_name != _ENVELOPE:
        return [tool_name]
    calls = _parsed(args.get("calls", args) if isinstance(args, dict) else None)
    entries = calls if isinstance(calls, list) else [calls]
    if not all(isinstance(entry, dict) for entry in entries):
        return []
    return [str(entry.get("name") or "").strip() for entry in entries]


def _allowed_patterns(turns: Turns) -> frozenset[str]:
    turn = turns.current()
    if turn is not None and is_proxy_question(turn.message):
        return settings.guest_tools | settings.proxy_tools
    return settings.guest_tools


def _guest_may(turns: Turns, tool_name: str, args: Any) -> bool:
    if tool_name in _CATALOG:
        return True
    names = called_names(tool_name, args)
    patterns = _allowed_patterns(turns)
    return bool(names) and all(_matches(name, patterns) for name in names)


def _matches(name: str, patterns: Iterable[str]) -> bool:
    return any(fnmatchcase(name, pattern) for pattern in patterns)


def check_tool(turns: Turns, tool_name: str, session_id: str, args: Any) -> dict | None:
    sender = turns.sender(session_id)
    if sender is None or full_access(sender) or _guest_may(turns, tool_name, args):
        return None
    if not all(called_names(tool_name, args) or [""]):
        logger.info("tool call is not readable: tool=%s sender=%s", tool_name, sender)
        return {"action": "block", "message": _UNREADABLE}
    logger.info("tool refused: tool=%s sender=%s", tool_name, sender)
    return {"action": "block", "message": _REFUSAL}


def _tool_name(tool: Any) -> str:
    return str((tool.get("function") or tool).get("name") or "")


def hide_tools(
    turns: Turns, session_id: str, request: dict[str, Any]
) -> dict[str, Any]:
    """Drop the tools this sender may not use: the model would only lose time."""
    sender, tools = turns.sender(session_id), request.get("tools")
    if not tools or sender is None or full_access(sender):
        return request
    patterns = _allowed_patterns(turns)
    names = {_tool_name(tool) for tool in tools}
    shown = {name for name in names if _matches(name, patterns)} | {_ENVELOPE}
    # The catalog is worth a look only when something allowed is listed there.
    listed = patterns - OWN_GUEST_TOOLS - set(DEFAULT_GUEST_TOOLS) - names
    if listed:
        shown |= _CATALOG
    kept = [tool for tool in tools if _tool_name(tool) in shown]
    if kept:
        return {**request, "tools": kept}
    return {key: value for key, value in request.items() if key != "tools"}
