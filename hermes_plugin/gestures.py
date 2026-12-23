"""What she does beside her words: an emoji on a message, a sticker."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from .humor.stickers import Stickers
from .inbound import Inbound
from .journal import Journal
from .reply import Reply
from .turns import Turn

logger = logging.getLogger(__name__)

_STICKER_DELAY = 1.5
_SAVED = "✍"


class Gestures:
    def __init__(self, journal: Journal, stickers: Stickers) -> None:
        self._journal = journal
        self._stickers = stickers

    async def react(self, event: Any, message: Inbound, emoji: str | None) -> None:
        """Her emoji on a message she chose not to answer in words."""
        if not emoji or not message.message_id:
            return
        try:
            await self._put_reaction(event.raw_message.get_bot(), message, emoji)
        except Exception:
            logger.warning("reaction was not sent", exc_info=True)

    def make(self, turn: Turn, reply: Reply) -> str:
        """Runs aside. Returns the mark of the sticker, for her own history."""
        tag = self._stickers.pick(reply.sticker)
        self._start(turn, reply.reaction, tag)
        return _mark(tag) if tag else ""

    def mark_saved(self, turn: Turn | None) -> None:
        """Her memory or skills changed: a reaction, never over her own one."""
        if turn is not None and not turn.reacted:
            self._start(turn, _SAVED, None)

    def _start(self, turn: Turn, emoji: str | None, tag: str | None) -> None:
        if emoji:
            turn.reacted = True
        if emoji or tag:
            asyncio.run_coroutine_threadsafe(self._send(turn, emoji, tag), turn.loop)

    async def _send(self, turn: Turn, emoji: str | None, tag: str | None) -> None:
        bot, message = turn.event.raw_message.get_bot(), turn.message
        try:
            if emoji and message.message_id:
                await self._put_reaction(bot, message, emoji)
            if tag:
                await asyncio.sleep(_STICKER_DELAY)
                await self._put_sticker(bot, message.chat_id, tag)
        except Exception:
            logger.warning("reaction or sticker was not sent", exc_info=True)

    async def _put_reaction(self, bot: Any, message: Inbound, emoji: str) -> None:
        await bot.set_message_reaction(
            chat_id=message.chat_id, message_id=message.message_id, reaction=emoji
        )
        if emoji != _SAVED:
            self._journal.add_own_reaction(message.chat_id, message.message_id, emoji)

    async def _put_sticker(self, bot: Any, chat_id: int, tag: str) -> None:
        message_id = await self._stickers.send(bot, chat_id, tag)
        if message_id is not None:
            self._journal.add_own(chat_id, _mark(tag), message_id)


def _mark(tag: str) -> str:
    """As she writes it herself."""
    return f"[sticker:{tag}]"
