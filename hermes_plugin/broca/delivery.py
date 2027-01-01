"""Turn what she says in the model's final text into chat messages.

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

from ..access.policy import full_access
from ..hippocampus.answers import Answers
from ..hippocampus.journal import Journal
from ..motor_cortex.gestures import Gestures
from ..occipital.photos import Album
from ..prefrontal.thought import Thought
from ..spinal_cord.body import Body
from ..spinal_cord.signal import Signal
from ..thalamus.turns import Turn
from .files import for_guest, without_paths
from .reply import SILENT, parse
from .text_format import polish

logger = logging.getLogger(__name__)

# Hermes gives a hook 30 s: after this many no new block is begun, the rest goes
# as one message.
_SENDING_SECONDS = 20.0
_SEND_TIMEOUT = 6.0
_PHOTO_TIMEOUT = 12.0
_PAUSE_SECONDS = 0.9
_NO_PHOTO = "The picture did not go through."


def _busy_text(message: Signal, line: str | None) -> str:
    if not line:
        return ""
    if not full_access(message.sender_id):
        line = for_guest(line)
    return polish(line, None if message.private else message.sender_name)


class Delivery:
    def __init__(
        self, journal: Journal, gestures: Gestures, album: Album, answers: Answers
    ) -> None:
        self._journal = journal
        self._answers = answers
        self._album = album
        self._gestures = gestures

    def deliver(self, turn: Turn, thought: Thought, session_id: str) -> str:
        """Runs on the agent's thread; the sends run on the gateway loop."""
        reply = parse(thought.speech)
        turn.body.quote(on=True)
        chat_id = turn.message.chat_id
        sticker = self._gestures.make(turn, reply)
        if reply.photo is not None and not self._send_photo(turn, reply.photo):
            return _NO_PHOTO
        if not reply.blocks:
            # A sticker alone is not silence, and her history must tell them apart.
            whole = thought.written(sticker or SILENT)
            self._answers.add(session_id, SILENT, whole)
            return SILENT
        name = None if turn.message.private else turn.message.sender_name
        blocks = [polish(block, name) for block in reply.blocks]
        whole = "\n\n".join(blocks)
        self._journal.add_own(chat_id, without_paths(whole))
        last = self._send_blocks(turn, blocks)
        said = f"{whole}\n{sticker}".strip()
        self._answers.add(session_id, last, thought.written(said))
        known = partial(self._journal.ids_after, chat_id)
        turn.body.offer(last, reply.chips, known)
        return last

    async def say(self, body: Body, message: Signal, line: str | None) -> str | None:
        """A short line from her quick look while her long turn goes on."""
        text = _busy_text(message, line)
        if not text:
            return None
        try:
            sent = await body.say(text, quote=True)
        except Exception:
            logger.warning("busy line was not sent", exc_info=True)
            return None
        if not sent:
            return None
        self._journal.add_own(message.chat_id, without_paths(text))
        return text

    def _send_photo(self, turn: Turn, number: int) -> bool:
        """Before the text, so that "here it is" is never said about nothing."""
        chat_id = turn.message.chat_id
        path = self._album.file(chat_id, number)
        if path is None:
            return False
        sent = self._wait(turn, turn.body.show(str(path)), _PHOTO_TIMEOUT)
        if sent:
            self._journal.add_own(chat_id, f"[photo {number}]")
        return sent

    def _send_blocks(self, turn: Turn, blocks: list[str]) -> str:
        """Send all but the last block. What was not sent joins the last one."""
        first = True
        until = time.monotonic() + _SENDING_SECONDS
        while len(blocks) > 1 and time.monotonic() < until:
            if not self._wait(turn, self._send(turn, blocks[0], quote=first)):
                break
            blocks.pop(0)
            first = False
            # The first block already quotes the question.
            turn.body.quote(on=False)
        return "\n\n".join(blocks)

    async def _send(self, turn: Turn, text: str, *, quote: bool) -> bool:
        sent = await turn.body.say(text, quote=quote)
        await asyncio.sleep(_PAUSE_SECONDS)
        return sent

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
