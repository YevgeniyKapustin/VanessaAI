"""What a source of initiative proposes to say, and the talk it reads."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from html import escape

from ..core.messages import ContextMessage
from ..reply import parse

Ask = Callable[..., Awaitable[str]]
_LINE_LIMIT = 600


def _nothing() -> None:
    return None


@dataclass(frozen=True, slots=True)
class Offer:
    text: str
    kind: str
    user_id: int | None = None
    # Runs once the message is out: the source forgets what it said.
    done: Callable[[], None] = field(default=_nothing)


def transcript(talk: list[ContextMessage]) -> str:
    lines = []
    for message in talk:
        name = "[you]" if message.role == "assistant" else message.sender_name
        text = (message.content or "")[:_LINE_LIMIT]
        lines.append(f"{escape(name or '?')}: {escape(text, quote=False)}")
    return "\n".join(lines)


def words(raw: str) -> str:
    """Her text, or empty when she chose silence."""
    return parse(raw).text.strip()
