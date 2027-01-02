"""Her voice there: the phrase is made by Hermes' own speech and goes as it is made."""

from __future__ import annotations

import asyncio
import logging
import re
import time
from collections import deque
from collections.abc import Iterator
from concurrent.futures import Future
from typing import Any

from ...brain.temporal.own_voice import OwnVoice
from .company import Company
from .link import Link, Told
from .packing import Packing

logger = logging.getLogger(__name__)

# A piece of her voice is there by then, and so many seconds of it may be on the way.
_SEND, _AHEAD = 10.0, 2.0
# What the voice performs and does not say: [laughs].
_ACTED = re.compile(r"\s*\[[^\[\]\n]*\]")
_SAMPLE, _PAIR = 2, 4


class Mouth:
    def __init__(self, link: Link, company: Company, own_voice: OwnVoice) -> None:
        self._link = link
        self._own_voice = own_voice
        self._company = company
        self._phrases: asyncio.Queue[str] = asyncio.Queue()

    def say(self, text: str) -> bool:
        """One phrase after another. False when there is nobody to say it with."""
        if not self._link.up:
            return False
        self._phrases.put_nowait(text)
        return True

    async def run(self) -> None:
        while True:
            text = await self._phrases.get()
            await self._company.free()
            words = _ACTED.sub("", text).strip()
            self._own_voice.says(words)
            await self._link.tell(op="say", text=words)
            loop, lasts = asyncio.get_running_loop(), 0.0
            try:
                lasts = await asyncio.to_thread(self._voice, text, loop)
            except Exception:
                logger.warning("no voice came", exc_info=True)
            if not lasts:
                # A phrase is not lost with the voice: it stands above her head.
                await self._link.tell(op="write", text=words)
            self._company.speaks(lasts)
            await self._link.tell(op="said")

    def _voice(self, text: str, loop: asyncio.AbstractEventLoop) -> float:
        """Runs aside: the sound comes in pieces while it is still being made.

        How many seconds it lasts.
        """
        voice = _streamer()
        if voice is None:
            logger.warning("no voice that streams is set in Hermes, only words go")
            return 0.0
        begun, first, lasts = time.monotonic(), 0.0, 0.0
        packing, on_way = Packing(), deque[tuple[Future[Told | None], float]]()
        for piece in _even(voice.stream(text)):
            sound = {"rate": voice.sample_rate, **packing.pack(piece)}
            told = self._link.ask(_SEND, op="sound", **sound)
            seconds = len(piece) / _SAMPLE / voice.sample_rate
            on_way.append((asyncio.run_coroutine_threadsafe(told, loop), seconds))
            first = first or time.monotonic() - begun
            if not _arrived(on_way, _AHEAD):
                logger.warning("the line is too thin for her voice")
                break
            lasts += seconds
        _arrived(on_way, 0.0)
        logger.info(
            "said: %.1f s of voice, its first sound after %.1f s, all there in %.1f s",
            lasts,
            first,
            time.monotonic() - begun,
        )
        return lasts


def _arrived(on_way: deque[tuple[Future[Told | None], float]], most: float) -> bool:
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
