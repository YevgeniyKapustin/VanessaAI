"""Whoever wrote to her in private waits, and she has no feel of the time.

Her answer goes out only at the end of her work, and nobody sees her before it.
In a group her quick look may say a word at once, a private chat has no look.
So while she works there, the end of every request tells her who still waits.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from ..cerebellum.review import in_review
from ..core.messages import ContextMessage
from ..hippocampus.journal import Journal
from ..spinal_cord.platforms import TELEGRAM
from ..thalamus.turns import Turns

_QUOTE = 200


class Waiting:
    def __init__(self, turns: Turns, journal: Journal) -> None:
        self._turns = turns
        self._journal = journal

    def register(self, ctx: Any) -> None:
        ctx.register_middleware("llm_request", self.on_request)

    def on_request(
        self, request: dict[str, Any], platform: str = "", **_: Any
    ) -> dict[str, Any] | None:
        """``llm_request`` middleware: only a running turn of a private chat."""
        turn = None if platform != TELEGRAM or in_review() else self._turns.current()
        if turn is None or not turn.message.private:
            return None
        newest = self._journal.log(turn.message.chat_id, 1)
        line = waiting_line(newest[0]) if newest else ""
        if not line:
            return None
        return {"request": with_line(request, line), "source": "vanessa-waiting"}


def waiting_line(last: ContextMessage, now: datetime | None = None) -> str:
    """Empty when the last word of the chat is hers or has just come."""
    passed = (now or datetime.now(UTC)) - last.created_at
    minutes = int(passed.total_seconds() // 60)
    if last.role != "user" or minutes < 1:
        return ""
    text = " ".join((last.content or "").split())[:_QUOTE]
    return (
        f"[{minutes} min ago {last.sender_name} wrote: «{text}». "
        "The chat has seen no answer yet.]"
    )


def with_line(request: dict[str, Any], line: str) -> dict[str, Any]:
    """The line after the newest tool result; it does not stay in the history."""
    messages = request.get("messages") or []
    if not line or not messages or not _is_tool_result(messages[-1]):
        return request
    last = messages[-1]
    content = last.get("content") or ""
    if isinstance(content, str):
        content = f"{content}\n\n{line}"
    else:
        content = [*content, {"type": "text", "text": line}]
    return {**request, "messages": [*messages[:-1], {**last, "content": content}]}


def _is_tool_result(message: dict[str, Any]) -> bool:
    """The shape of chat messages or the one of Anthropic."""
    content = message.get("content")
    blocks = content if isinstance(content, list) else []
    return message.get("role") == "tool" or any(
        isinstance(block, dict) and block.get("type") == "tool_result"
        for block in blocks
    )
