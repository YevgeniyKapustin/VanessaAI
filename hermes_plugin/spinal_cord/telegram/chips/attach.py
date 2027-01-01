"""Her follow-ups go under the answer Hermes sent.

Hermes sends the answer itself, so her history and the quote index keep her
words. Hermes has no buttons for it and does not say which message it sent,
so the plugin finds the answer among the messages Hermes indexed and adds the
buttons. Not found in time, the answer stays without them.
"""

from __future__ import annotations

import asyncio
import contextvars
import logging
import re
import threading
import time
from typing import Any

from ....brain.broca.files import has_file
from ...body import Known
from .keyboard import keyboard

logger = logging.getLogger(__name__)

_POLL_SECONDS = 0.5
_GIVE_UP_SECONDS = 30.0
_EDIT_TIMEOUT = 15.0
# Ids past the newest message she knows of that may be her answer.
_AHEAD = 3
_SAMPLE = 20
# A shorter sample matches too much; a shorter answer is matched whole.
_SHORTEST = 8
_LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")


def attach(
    event: Any,
    loop: asyncio.AbstractEventLoop,
    text: str,
    chips: tuple[str, ...],
    known: Known,
) -> None:
    """Runs on the agent's thread before Hermes sends; the search runs aside.

    The thread gets the turn's context: the index belongs to its profile.
    Hermes sends a file in a message of its own: no buttons there.
    """
    if not chips or has_file(text):
        return
    run = contextvars.copy_context().run
    threading.Thread(
        target=run,
        args=(_attach, event, loop, _plain(_LINK.sub(r"\1", text)), chips, known),
        name="vanessa-chips",
        daemon=True,
    ).start()


def _attach(
    event: Any,
    loop: asyncio.AbstractEventLoop,
    text: str,
    chips: tuple[str, ...],
    known: Known,
) -> None:
    chat, asked = str(event.source.chat_id), int(event.message_id)
    message_id = _find(chat, asked, text, known)
    if message_id is None:
        logger.info("chips: her answer was not found, it stays without buttons")
        return
    coro = _add(event, message_id, chips)
    future = asyncio.run_coroutine_threadsafe(coro, loop)
    try:
        future.result(_EDIT_TIMEOUT)
    except Exception:
        future.cancel()
        logger.warning("chips: buttons were not added", exc_info=True)


def _find(chat: str, after: int, text: str, known: Known) -> int | None:
    """Her answer: a message Hermes indexed after the question, with her words.

    A long answer goes out in parts; the buttons go under the last one.
    """
    from gateway import rich_sent_store

    deadline = time.monotonic() + _GIVE_UP_SECONDS
    while time.monotonic() < deadline:
        time.sleep(_POLL_SECONDS)
        others = known(after)
        top = max(others, default=after) + _AHEAD
        found = [
            message_id
            for message_id in range(after + 1, top + 1)
            if message_id not in others
            and _is_part(rich_sent_store.lookup(chat, message_id), text)
        ]
        if found:
            return found[-1]
    return None


def _is_part(sent: str | None, text: str) -> bool:
    """The middle of a sent message is in her answer: its edges may be marks."""
    plain = _plain(sent or "")
    middle = max(0, len(plain) - _SAMPLE) // 2
    sample = plain[middle : middle + _SAMPLE]
    return len(sample) >= min(_SHORTEST, len(text)) and sample in text


def _plain(text: str) -> str:
    return "".join(ch for ch in text.lower() if ch.isalnum())


async def _add(event: Any, message_id: int, chips: tuple[str, ...]) -> None:
    bot = event.raw_message.get_bot()
    await bot.edit_message_reply_markup(
        chat_id=int(event.source.chat_id),
        message_id=message_id,
        reply_markup=keyboard(chips),
    )
