"""One message of a chat as the model reads it."""

from __future__ import annotations

from datetime import datetime, tzinfo
from html import escape

from ..config.settings import settings
from ..core.messages import ContextMessage

_TEXT_LIMIT = 1500


def clean(text: str) -> str:
    clipped = text if len(text) <= _TEXT_LIMIT else f"{text[:_TEXT_LIMIT]}…"
    return escape(clipped, quote=False)


def who(name: str | None, sender_id: int | None, *, default: str) -> str:
    """Name and id: a name can be shared or changed, the id is the person."""
    shown = f'sender="{escape(name or default)}"'
    return f'{shown} sender_id="{sender_id}"' if sender_id else shown


def stamp(moment: datetime | None, zone: tzinfo) -> str:
    return f"{moment.astimezone(zone):%d.%m %H:%M}" if moment else ""


def quote(name: str | None, text: str | None, sender_id: int | None = None) -> str:
    if not text:
        return ""
    return (
        f"<reply_text {who(name, sender_id, default='you')}>{clean(text)}</reply_text>"
    )


def _sender_type(message: ContextMessage) -> str:
    if message.role == "assistant":
        return "self"
    # Her own reaction is stored without a sender: Telegram never reports it.
    own = message.sender_telegram_id is None and not message.sender_name
    if message.role == "reaction" and own:
        return "self"
    return "bot" if (message.sender_name or "").startswith("[bot ") else "human"


def line(message: ContextMessage, zone: tzinfo) -> str:
    sender = who(message.sender_name, message.sender_telegram_id, default=settings.name)
    replied = quote(
        message.reply_to_sender_name,
        message.reply_to_text,
        message.reply_to_sender_telegram_id,
    )
    body = clean(message.content)
    tag = "reaction" if message.role == "reaction" else "msg"
    return (
        f'<{tag} {sender} sender_type="{_sender_type(message)}" '
        f'time="{stamp(message.created_at, zone)}">{replied}{body}</{tag}>'
    )
