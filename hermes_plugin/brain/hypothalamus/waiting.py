"""People wait while she works, and she has no feel of the time.

Her answer goes out only at the end of her work, and nobody sees her before it. So
while she works, the end of every request tells her what they have seen of her last,
how long ago, and who is left not knowing. To write a word meanwhile or not is hers.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from ...core.messages import ContextMessage
from ...spinal_cord.reach import is_heard
from ...spinal_cord.signal import Signal
from ..cerebellum.review import in_review
from ..hippocampus.journal import Journal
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
        """``llm_request`` middleware: only a running turn of a chat."""
        turn = None if in_review() else self._turns.of(platform)
        newest = self._newest(turn.message) if turn else None
        line = waiting_line(newest, turn.message.sender_name) if newest else ""
        if not line:
            return None
        return {"request": with_line(request, line), "source": "vanessa-waiting"}

    def _newest(self, message: Signal) -> ContextMessage | None:
        """What was last between her and the chat: in a group people also talk to
        each other. Where they hear her, her silence is felt another way."""
        chat_id = message.chat_id
        if message.private:
            return next(iter(self._journal.talk(chat_id, 1)), None)
        if is_heard(chat_id):
            return None
        asked = [turn.message.message_id or 0 for turn in self._turns.waiting()]
        return self._journal.heard_last(chat_id, asked)


def waiting_line(last: ContextMessage, who: str) -> str:
    """Empty when the last word has just come. ``who``: for whom she works."""
    passed = datetime.now(UTC) - last.created_at
    minutes = int(passed.total_seconds() // 60)
    if minutes < 1:
        return ""
    text = " ".join((last.content or "").split())[:_QUOTE]
    if last.role == "assistant":
        return (
            f"[{minutes} min ago you wrote: «{text}». "
            f"Since then {who} has seen nothing of you and does not know how it goes.]"
        )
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
