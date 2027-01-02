"""The sound of her words: made by Hermes' own speech, it goes to her body as it is made."""

from __future__ import annotations

import asyncio
import logging
import time
from collections import deque
from collections.abc import Iterator
from concurrent.futures import Future
from itertools import takewhile
from typing import Any

from .link import Link, Told
from .packing import Packing
from .utterance import Utterance

logger = logging.getLogger(__name__)

# A piece of her voice is there by then, and so many seconds of it may be on the way.
_SEND, _AHEAD = 10.0, 2.0
_SAMPLE, _PAIR = 2, 4

# Each piece of it, and how many seconds it lasts.
_OnWay = deque[tuple[Future[Told | None], float]]


def sound(link: Link, one: Utterance, loop: asyncio.AbstractEventLoop) -> None:
    """Of its last part. Runs aside: the sound comes in pieces while it is being made."""
    voice, part = _streamer(), one.parts[-1]
    if voice is None:
        logger.warning("no voice that streams is set in Hermes, only words go")
        return
    begun, first = time.monotonic(), 0.0
    packing, on_way = Packing(), _OnWay()
    for piece in takewhile(lambda _: not one.cut, _even(voice.stream(part.text))):
        made = {"rate": voice.sample_rate, **packing.pack(piece)}
        told = link.ask(_SEND, op="sound", number=one.number, **made)
        seconds = len(piece) / _SAMPLE / voice.sample_rate
        on_way.append((asyncio.run_coroutine_threadsafe(told, loop), seconds))
        first = first or time.monotonic() - begun
        if not _arrived(on_way, _AHEAD):
            logger.warning("the line is too thin for her voice")
            break
        part.seconds += seconds
    _arrived(on_way, 0.0)
    logger.info(
        "said: %.1f s of voice, its first sound after %.1f s, all there in %.1f s",
        part.seconds,
        first,
        time.monotonic() - begun,
    )


def _arrived(on_way: _OnWay, most: float) -> bool:
    """Waits till no more than ``most`` seconds of her voice are on the way: what she
    means her body to do goes by the same line, and must not stand behind it. False:
    a piece has not come there in time."""
    while on_way and sum(seconds for _, seconds in on_way) > most:
        if on_way.popleft()[0].result() is None:
            return False
    return True


def _streamer() -> Any:
    from speech.synthesis.streaming import resolve_streaming_provider
    from tools.tts_tool import _load_tts_config

    return resolve_streaming_provider(_load_tts_config())


def _even(pieces: Iterator[bytes]) -> Iterator[bytes]:
    """Samples go by pairs, and a piece may end in the middle of one."""
    left = b""
    for piece in pieces:
        sound = left + piece
        whole = len(sound) // _PAIR * _PAIR
        left = sound[whole:]
        if whole:
            yield sound[:whole]
