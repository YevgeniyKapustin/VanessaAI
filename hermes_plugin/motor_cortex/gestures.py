"""What she does beside her words: an emoji on a message, a sticker."""

from __future__ import annotations

import asyncio
import logging

from ..broca.reply import Reply
from ..hippocampus.journal import Journal
from ..spinal_cord.body import Body
from ..spinal_cord.signal import Signal
from ..thalamus.turns import Turn
from .stickers import Stickers

logger = logging.getLogger(__name__)

_STICKER_DELAY = 1.5


class Gestures:
    def __init__(self, journal: Journal, stickers: Stickers) -> None:
        self._journal = journal
        self._stickers = stickers

    async def react(self, body: Body, message: Signal, emoji: str | None) -> None:
        """Her emoji on a message she chose not to answer in words."""
        if not emoji or not message.message_id:
            return
        try:
            await self._put_reaction(body, message, emoji)
        except Exception:
            logger.warning("reaction was not sent", exc_info=True)

    def make(self, turn: Turn, reply: Reply) -> str:
        """Runs aside. Returns the mark of the sticker, for her own history."""
        place = turn.message.place
        tag = self._stickers.pick(reply.sticker) if place.stickers else None
        emoji = reply.reaction if reply.reaction in place.reactions else None
        self._start(turn, emoji, tag)
        return _mark(tag) if tag else ""

    def _start(self, turn: Turn, emoji: str | None, tag: str | None) -> None:
        if emoji or tag:
            asyncio.run_coroutine_threadsafe(self._send(turn, emoji, tag), turn.loop)

    async def _send(self, turn: Turn, emoji: str | None, tag: str | None) -> None:
        message = turn.message
        try:
            if emoji and message.message_id:
                await self._put_reaction(turn.body, message, emoji)
            if tag:
                await asyncio.sleep(_STICKER_DELAY)
                await self._put_sticker(turn.body, message.chat_id, tag)
        except Exception:
            logger.warning("reaction or sticker was not sent", exc_info=True)

    async def _put_reaction(self, body: Body, message: Signal, emoji: str) -> None:
        await body.react(emoji)
        self._journal.add_own_reaction(message.chat_id, message.message_id, emoji)

    async def _put_sticker(self, body: Body, chat_id: int, tag: str) -> None:
        message_id = await body.sticker(tag)
        if message_id is not None:
            self._journal.add_own(chat_id, _mark(tag), message_id)


def _mark(tag: str) -> str:
    """As she writes it herself."""
    return f"[sticker:{tag}]"
