"""One message of a chat as the model reads it."""

from __future__ import annotations

from datetime import tzinfo
from html import escape

from ..core.messages import ContextMessage

_TEXT_LIMIT = 1500


def clean(text: str) -> str:
    clipped = text if len(text) <= _TEXT_LIMIT else f"{text[:_TEXT_LIMIT]}…"
    return escape(clipped, quote=False)


def quote(name: str | None, text: str | None) -> str:
    if not text:
        return ""
    return f'<reply_text sender="{escape(name or "you")}">{clean(text)}</reply_text>'


def _sender_type(message: ContextMessage) -> str:
    if message.role == "assistant":
        return "self"
    return "bot" if (message.sender_name or "").startswith("[бот ") else "human"


def line(message: ContextMessage, zone: tzinfo) -> str:
    when = (
        f"{message.created_at.astimezone(zone):%d.%m %H:%M}"
        if message.created_at
        else ""
    )
    sender = escape(message.sender_name or "Ванесса")
    replied = quote(message.reply_to_sender_name, message.reply_to_text)
    body = clean(message.content)
    if message.role == "reaction":
        return f'<reaction sender="{sender}" time="{when}">{replied}{body}</reaction>'
    return (
        f'<msg sender="{sender}" sender_type="{_sender_type(message)}" '
        f'time="{when}">{replied}{body}</msg>'
    )
