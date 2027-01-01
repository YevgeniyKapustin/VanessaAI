"""Hearing and first sight: what a message says or shows comes before what she feels.

The nerve gives a voice message a way to be heard. A person plays it only when it has
caught them, so the gate says when.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Coroutine
from dataclasses import replace
from typing import Any

from ...spinal_cord.signal import Signal

logger = logging.getLogger(__name__)

# Her look waits so long and no longer.
_TIMEOUT = 20.0
VOICE, PHOTO = "[voice message]", "[photo]"
# What still runs after she stopped waiting.
_late: set[asyncio.Future] = set()


async def heard(message: Signal) -> Signal:
    """The voice message with what was said; as it came when it was not heard."""
    if message.hear is None:
        return message
    return with_said(message, VOICE, await within(message.hear()))


def with_said(message: Signal, mark: str, said: str | None) -> Signal:
    """``written`` keeps the text without it: her turn gets the rest from Hermes."""
    if not said:
        return message
    caption = message.text.removeprefix(mark).strip()
    text = "\n".join(filter(None, (f"{mark} {said.strip()}", caption)))
    return replace(message, text=text, written=f"{mark} {caption}".strip())


async def within(coming: Coroutine[Any, Any, str | None]) -> str | None:
    """Not cancelled when late: it is paid for, and of use afterwards."""
    task = asyncio.ensure_future(coming)
    _late.add(task)
    task.add_done_callback(_done)
    done, _ = await asyncio.wait({task}, timeout=_TIMEOUT)
    return task.result() if done and not task.exception() else None


def _done(task: asyncio.Future) -> None:
    _late.discard(task)
    if not task.cancelled() and task.exception():
        logger.warning("it was not taken in", exc_info=task.exception())
