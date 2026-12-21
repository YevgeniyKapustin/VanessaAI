"""Her follow-ups as buttons under the last block of an answer.

Hermes sends a final answer without buttons, so a block that carries them
goes out here, through the bot of the turn.
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)

PREFIX = "vchip:"
# The button of a follow-up somebody already asked: it only shows which one.
ASKED = f"{PREFIX}-"
_GENERAL = "1"


def keyboard(labels: tuple[str, ...] | list[str], *, asked: bool = False) -> Any:
    """One follow-up per row; the label is read back from the pressed button."""
    from telegram import InlineKeyboardButton, InlineKeyboardMarkup

    rows = [
        [InlineKeyboardButton(label, callback_data=ASKED if asked else f"{PREFIX}{i}")]
        for i, label in enumerate(labels)
    ]
    return InlineKeyboardMarkup(rows)


async def send(
    turn: Any, text: str, chips: tuple[str, ...], anchor: str | None
) -> bool:
    """The block in Hermes' own formatting; plain text when Telegram refuses it."""
    bot = turn.event.raw_message.get_bot()
    base: dict[str, Any] = {
        "chat_id": turn.message.chat_id,
        "reply_markup": keyboard(chips),
        **_thread(turn.event),
    }
    if anchor:
        base["reply_to_message_id"] = int(anchor)
        base["allow_sending_without_reply"] = True
    try:
        await bot.send_message(
            text=turn.adapter.format_message(text), parse_mode="MarkdownV2", **base
        )
    except Exception:  # noqa: BLE001 - a formatting refusal, try the plain text
        logger.info("chips: formatted block refused, sending plain text")
        await bot.send_message(text=text, **base)
    return True


def _thread(event: Any) -> dict[str, Any]:
    """Telegram refuses the General topic's id "1" in a send."""
    thread_id = str(getattr(event.source, "thread_id", None) or "")
    if thread_id in {"", _GENERAL} or event.source.chat_type == "dm":
        return {}
    return {"message_thread_id": int(thread_id)}
