"""Her voice there: the phrase is made by Hermes' own speech and goes as it is made."""

from __future__ import annotations

import asyncio
import base64
import logging
import re
from collections.abc import Iterator
from typing import Any

from .link import Link

logger = logging.getLogger(__name__)

_SEND = 10.0
# What the voice performs and does not say: [laughs].
_ACTED = re.compile(r"\s*\[[^\[\]\n]*\]")


class Mouth:
    def __init__(self, link: Link) -> None:
        self._link = link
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
            # People see the words too: a phrase is not lost with the voice.
            await self._link.tell(op="say", text=_ACTED.sub("", text).strip())
            try:
                await asyncio.to_thread(self._voice, text, asyncio.get_running_loop())
            except Exception:
                logger.warning("the phrase was only shown", exc_info=True)
            await self._link.tell(op="said")

    def _voice(self, text: str, loop: asyncio.AbstractEventLoop) -> None:
        """Runs aside: the sound comes in pieces while it is still being made."""
        voice = _streamer()
        if voice is None:
            logger.warning("no voice that streams is set in Hermes, only words go")
            return
        for piece in _even(voice.stream(text)):
            sound = base64.b64encode(piece).decode("ascii")
            told = self._link.tell(op="sound", rate=voice.sample_rate, pcm=sound)
            if not asyncio.run_coroutine_threadsafe(told, loop).result(_SEND):
                return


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
