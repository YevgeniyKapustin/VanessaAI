"""Did facts come back to her before this answer?

Hermes wraps what the memory provider recalled in a ``<memory-context>``
block on the user message, and tells the chat with a status line
(«🧠 Holographic — recalled 3 memories»). That line is off for chats: the
brain goes on the message as a reaction instead.
"""

from __future__ import annotations

from typing import Any

_BLOCK = "<memory-context>"
_NOTE = "[System note: The following is recalled memory context"


def recalled(request: dict[str, Any]) -> bool:
    """True when the turn's own user message carries the core's recall block."""
    message = _last_user(request.get("messages"))
    if message is None:
        return False
    return _carries_note(message.get("content"))


def _last_user(messages: Any) -> dict[str, Any] | None:
    if not isinstance(messages, list):
        return None
    for message in reversed(messages):
        if isinstance(message, dict) and message.get("role") == "user":
            return message
    return None


def _carries_note(content: Any) -> bool:
    if isinstance(content, str):
        return _is_note(content)
    if not isinstance(content, list):
        return False
    return any(
        _is_note(part.get("text")) for part in content if isinstance(part, dict)
    )


def _is_note(text: Any) -> bool:
    return isinstance(text, str) and _BLOCK in text and _NOTE in text
