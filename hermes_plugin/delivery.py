"""Turn the model's final text into chat messages.

Hermes sends the text this module returns. Everything before the last block
goes out here first, so the order in the chat is right.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Coroutine
from functools import partial
from typing import Any

from . import chips
from .answers import Answers
from .files import for_guest, without_paths
from .humor.stickers import Stickers
from .inbound import Inbound
from .journal import Journal
from .photos import Album
from .policy import full_access
from .reply import SILENT, parse
from .text_format import polish
from .turns import Turn

logger = logging.getLogger(__name__)

# Hermes gives a hook 30 s: after this many no new block is begun, the rest goes
# as one message.
_SENDING_SECONDS = 20.0
_SEND_TIMEOUT = 6.0
_PHOTO_TIMEOUT = 12.0
_PAUSE_SECONDS = 0.9
_STICKER_DELAY = 1.5
_SAVED = "✍"
_NO_PHOTO = "The picture did not go through."


async def react(
    event: Any, message: Inbound, emoji: str | None, journal: Journal
) -> None:
    """Her emoji on a message she chose not to answer in words."""
    if not emoji or not message.message_id:
        return
    try:
        await event.raw_message.get_bot().set_message_reaction(
            chat_id=message.chat_id, message_id=message.message_id, reaction=emoji
        )
    except Exception:
        logger.warning("reaction was not sent", exc_info=True)
        return
    journal.add_own_reaction(message.chat_id, message.message_id, emoji)


def _busy_text(message: Inbound, line: str | None) -> str:
    if not line:
        return ""
    if not full_access(message.sender_id):
        line = for_guest(line)
    return polish(line, None if message.private else message.sender_name)


def _quote(turn: Turn) -> None:
    """Hermes sends the answer to a late message as one to the first message."""
    if turn.opener is not None and not turn.event.source.thread_id:
        turn.opener.reply_anchor_override = str(turn.message.message_id)


class Delivery:
    def __init__(
        self, journal: Journal, stickers: Stickers, album: Album, answers: Answers
    ) -> None:
        self._journal = journal
        self._answers = answers
        self._album = album
        self._stickers = stickers

    def deliver(self, turn: Turn | None, raw: str, session_id: str) -> str:
        """Runs on the agent's thread; the sends run on the gateway loop."""
        reply = parse(raw)
        if turn is None:
            return reply.text or raw
        _quote(turn)
        chat_id = turn.message.chat_id
        index = self._stickers.pick(reply.sticker)
        emoji = reply.reaction
        self._side_effects(turn, emoji, index)
        if reply.photo is not None and not self._send_photo(turn, reply.photo):
            return _NO_PHOTO
        if not reply.blocks:
            return SILENT
        name = None if turn.message.private else turn.message.sender_name
        blocks = [polish(block, name) for block in reply.blocks]
        whole = "\n\n".join(blocks)
        self._journal.add_own(chat_id, without_paths(whole))
        last = self._send_blocks(turn, blocks)
        self._answers.add(session_id, last, whole)
        known = partial(self._journal.ids_after, chat_id)
        chips.attach(turn, last, reply.chips, known)
        return last

    async def say(
        self, adapter: Any, event: Any, message: Inbound, line: str | None
    ) -> str | None:
        """A short line from her quick look while her long turn goes on."""
        text = _busy_text(message, line)
        if not text:
            return None
        try:
            result = await adapter.send(
                str(message.chat_id), text, reply_to=event.message_id
            )
        except Exception:
            logger.warning("busy line was not sent", exc_info=True)
            return None
        if not result.success:
            return None
        self._journal.add_own(message.chat_id, without_paths(text))
        return text

    def mark_saved(self, turn: Turn | None) -> None:
        """Her memory or skills changed: a reaction, never over her own one."""
        if turn is not None and not turn.reacted:
            self._side_effects(turn, _SAVED, None)

    def _send_photo(self, turn: Turn, number: int) -> bool:
        """Before the text, so that "here it is" is never said about nothing."""
        chat_id = turn.message.chat_id
        path = self._album.file(chat_id, number)
        if path is None:
            return False
        sent = self._wait(turn, self._upload(turn, str(path)), _PHOTO_TIMEOUT)
        if sent:
            self._journal.add_own(chat_id, f"[photo {number}]")
        return sent

    async def _upload(self, turn: Turn, path: str) -> bool:
        result = await turn.adapter.send_image_file(str(turn.message.chat_id), path)
        return bool(result.success)

    def _send_blocks(self, turn: Turn, blocks: list[str]) -> str:
        """Send all but the last block. What was not sent joins the last one."""
        anchor = turn.event.message_id
        until = time.monotonic() + _SENDING_SECONDS
        while len(blocks) > 1 and time.monotonic() < until:
            if not self._wait(turn, self._send(turn, blocks[0], anchor)):
                break
            blocks.pop(0)
            anchor = None
            # The first block already quotes the question.
            (turn.opener or turn.event).reply_anchor_override = ""
        return "\n\n".join(blocks)

    async def _send(self, turn: Turn, text: str, anchor: str | None) -> bool:
        result = await turn.adapter.send(
            str(turn.message.chat_id), text, reply_to=anchor
        )
        await asyncio.sleep(_PAUSE_SECONDS)
        return bool(result.success)

    def _wait(
        self,
        turn: Turn,
        coro: Coroutine[Any, Any, bool],
        timeout: float = _SEND_TIMEOUT,
    ) -> bool:
        future = asyncio.run_coroutine_threadsafe(coro, turn.loop)
        try:
            return future.result(timeout)
        except Exception:
            # A block may still be on its way: cancel it and keep its text.
            future.cancel()
            logger.warning("chat block was not sent", exc_info=True)
            return False

    def _side_effects(self, turn: Turn, emoji: str | None, index: int | None) -> None:
        if emoji:
            turn.reacted = True
        if emoji or index is not None:
            asyncio.run_coroutine_threadsafe(self._react(turn, emoji, index), turn.loop)

    async def _react(self, turn: Turn, emoji: str | None, index: int | None) -> None:
        bot, message = turn.event.raw_message.get_bot(), turn.message
        try:
            if emoji and message.message_id:
                await self._put_reaction(bot, message, emoji)
            if index is not None:
                await asyncio.sleep(_STICKER_DELAY)
                await self._stickers.send(bot, message.chat_id, index)
        except Exception:
            logger.warning("reaction or sticker was not sent", exc_info=True)

    async def _put_reaction(self, bot: Any, message: Inbound, emoji: str) -> None:
        await bot.set_message_reaction(
            chat_id=message.chat_id, message_id=message.message_id, reaction=emoji
        )
        if emoji != _SAVED:
            self._journal.add_own_reaction(message.chat_id, message.message_id, emoji)
