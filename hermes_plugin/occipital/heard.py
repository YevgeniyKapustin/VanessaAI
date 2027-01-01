"""A gateway event as she hears it: with the stickers Telegram gives no text for."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from ..hippocampus.journal import Journal
from ..spinal_cord.inbound import BotIdentity, Inbound, from_event
from .seen import see_animated


async def heard(event: Any, journal: Journal) -> Inbound | None:
    """None when the event has no chat or no sender (service updates)."""
    await see_animated(event)
    bot = event.raw_message.get_bot()
    message = from_event(event, BotIdentity(bot.id, bot.username or ""))
    return message and _with_quoted_sticker(message, event, journal)


def _with_quoted_sticker(message: Inbound, event: Any, journal: Journal) -> Inbound:
    """An answer to a sticker quotes nothing; the journal knows what it was."""
    quoted = getattr(event.raw_message, "reply_to_message", None)
    if message.reply_to_text or getattr(quoted, "sticker", None) is None:
        return message
    text = journal.text_of(message.chat_id, quoted.message_id)
    return replace(message, reply_to_text=text)
