"""Her voice there: the phrase is made by Hermes' own speech and goes as it is made."""

from __future__ import annotations

import asyncio
import base64
import logging
import re
from collections.abc import Iterator
from typing import Any

from ...brain.temporal.own_voice import OwnVoice
from .company import Company
from .link import Link

logger = logging.getLogger(__name__)

_SEND = 10.0
# What the voice performs and does not say: [laughs].
_ACTED = re.compile(r"\s*\[[^\[\]\n]*\]")
_SAMPLE = 2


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
        told_of = 0
        for piece in _even(voice.stream(text)):
            sound = base64.b64encode(piece).decode("ascii")
            told = self._link.tell(op="sound", rate=voice.sample_rate, pcm=sound)
            if not asyncio.run_coroutine_threadsafe(told, loop).result(_SEND):
                break
            told_of += len(piece)
        return told_of / _SAMPLE / voice.sample_rate


def _streamer() -> Any:
    from speech.synthesis.streaming import resolve_streaming_provider
    from tools.tts_tool import _load_tts_config

    return resolve_streaming_provider(_load_tts_config())


def _even(pieces: Iterator[bytes]) -> Iterator[bytes]:
    """A sample is two bytes, and a piece may end in the middle of one."""
    left = b""
    for piece in pieces:
        sound = left + piece
        whole = len(sound) & ~1
        left = sound[whole:]
        if whole:
            yield sound[:whole]
