"""A gateway event as she hears it: with the stickers Telegram gives no text for."""

from __future__ import annotations

from dataclasses import replace
from functools import partial
from pathlib import PurePosixPath
from typing import Any

from ...brain.hippocampus.journal import Journal
from ...brain.occipital.seen import Drawn, see
from ..signal import Signal
from .inbound import BotIdentity, from_event


async def heard(event: Any, journal: Journal) -> Signal | None:
    """None when the event has no chat or no sender (service updates)."""
    await _see_animated(event)
    bot = event.raw_message.get_bot()
    message = from_event(event, BotIdentity(bot.id, bot.username or ""))
    return message and _with_quoted_sticker(message, event, journal)


async def _see_animated(event: Any) -> None:
    """Hermes looks at a still sticker by itself. Of an animated or a video one it
    takes the emoji only, but Telegram gives each of them a still picture."""
    sticker = getattr(event.raw_message, "sticker", None)
    if sticker is None or not (sticker.is_animated or sticker.is_video):
        return
    still = sticker.thumbnail and partial(_download, sticker.thumbnail)
    drawn = Drawn(
        sticker.file_unique_id, sticker.emoji or "", sticker.set_name or "", still
    )
    event.text = await see(drawn) or event.text


async def _download(picture: Any) -> tuple[bytes, str]:
    file = await picture.get_file()
    content = bytes(await file.download_as_bytearray())
    return content, PurePosixPath(file.file_path or "").suffix or ".webp"


def _with_quoted_sticker(message: Signal, event: Any, journal: Journal) -> Signal:
    """An answer to a sticker quotes nothing; the journal knows what it was."""
    quoted = getattr(event.raw_message, "reply_to_message", None)
    if message.reply_to_text or getattr(quoted, "sticker", None) is None:
        return message
    text = journal.text_of(message.chat_id, quoted.message_id)
    return replace(message, reply_to_text=text)
