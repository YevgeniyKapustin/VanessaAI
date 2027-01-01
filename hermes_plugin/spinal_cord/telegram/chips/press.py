"""A press on one of her follow-ups: the person asks it, as in a reply to her.

The press reaches the gateway as a message of the presser, so the gate, her
quick look and the turn see it like any other message.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any

from ...platforms import TELEGRAM
from .keyboard import ASKED, PREFIX, keyboard

logger = logging.getLogger(__name__)

PATTERN = rf"^{PREFIX}"
# What she reads: a press, not words the person typed.
PRESSED = "[pressed your button]"


class _Press:
    """Her message seen as the presser's reply to it, with the chip as text."""

    def __init__(self, message: Any, user: Any, text: str) -> None:
        self._message = message
        self.from_user = user
        self.text = text
        self.caption = None
        self.reply_to_message = message
        self.entities = ()
        self.caption_entities = ()
        self.edit_date = None

    def parse_entities(self, _types: Any = None) -> dict[Any, str]:
        return {}

    def __getattr__(self, name: str) -> Any:
        return getattr(self._message, name)


def register(ctx: Any) -> None:
    ctx.register_platform_handler(TELEGRAM, _on_connect)


def _on_connect(application: Any, adapter: Any) -> None:
    """Plugin handlers come before the core catch-all of button presses."""
    from telegram.ext import CallbackQueryHandler

    async def pressed(update: Any, _context: Any) -> None:
        await _pressed(adapter, update.callback_query)

    application.add_handler(CallbackQueryHandler(pressed, pattern=PATTERN))


def _label(query: Any) -> str | None:
    if query.data == ASKED or query.message is None:
        return None
    markup = query.message.reply_markup
    rows = markup.inline_keyboard if markup else ()
    found = [b.text for row in rows for b in row if b.callback_data == query.data]
    return found[0] if found else None


async def _pressed(adapter: Any, query: Any) -> None:
    label = _label(query)
    try:
        await query.answer()
        if label is None:
            return
        # Everybody sees who asked which follow-up, and nobody asks it twice.
        asked = f"{query.from_user.first_name}: {label}"
        await query.edit_message_reply_markup(keyboard([asked], asked=True))
    except Exception:  # a stale or double press
        logger.info("chips: press was not acknowledged", exc_info=True)
        if label is None:
            return
    await adapter.handle_message(_event(adapter, query, label))


def _event(adapter: Any, query: Any, label: str) -> Any:
    from gateway.platforms.event import MessageEvent, MessageType

    message, user = query.message, query.from_user
    chat = message.chat
    private = chat.type == "private"
    source = adapter.build_source(
        chat_id=str(chat.id),
        chat_name=chat.title or getattr(chat, "full_name", None),
        chat_type="dm" if private else "group",
        user_id=str(user.id),
        user_name=user.full_name,
        thread_id=_thread(message),
        message_id=str(message.message_id),
        is_bot=bool(user.is_bot),
    )
    return MessageEvent(
        text=f"{PRESSED} {label}",
        message_type=MessageType.TEXT,
        source=source,
        raw_message=_Press(message, user, label),
        message_id=str(message.message_id),
        user_id=source.user_id,
        user_name=source.user_name,
        reply_to_message_id=str(message.message_id),
        reply_to_text=message.text or message.caption,
        reply_to_is_own_message=True,
        timestamp=datetime.now(UTC),
    )


def _thread(message: Any) -> str | None:
    if not getattr(message, "is_topic_message", False):
        return None
    return str(message.message_thread_id)
