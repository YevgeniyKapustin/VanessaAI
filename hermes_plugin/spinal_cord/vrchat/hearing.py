"""Her ears there: clips become words, and what is said on belongs together.

Words are made of a clip while the next one is still spoken: a pause inside a thought
does not cut it in two.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable

from ...brain.temporal.own_voice import OwnVoice
from . import ears
from .company import Company

logger = logging.getLogger(__name__)


class Hearing:
    def __init__(
        self, company: Company, take: Callable[[str], Awaitable[None]]
    ) -> None:
        self._company = company
        self._take = take
        self.own_voice = OwnVoice()
        # She has heard something and has not made up her mind yet.
        self.busy = False
        self._clips: asyncio.Queue[bytes] = asyncio.Queue()
        self._words: asyncio.Queue[str] = asyncio.Queue()

    def clip(self, sound: bytes) -> None:
        self._clips.put_nowait(sound)

    async def listen(self) -> None:
        """One after another: words keep their order."""
        while True:
            clip = await self._clips.get()
            begun = time.monotonic()
            said = await ears.words(clip)
            logger.info(
                "heard: %d KB of sound became words in %.1f s, %d more wait",
                len(clip) // 1024,
                time.monotonic() - begun,
                self._clips.qsize(),
            )
            if self.own_voice.hears(said):
                logger.info("her own voice came back to her")
                said = ""
            if said:
                self._words.put_nowait(said)
            self._company.words(said)

    async def pass_on(self) -> None:
        while True:
            self.busy = False
            said = [await self._words.get()]
            self.busy = True
            await self._company.free()
            while not self._words.empty():
                said.append(self._words.get_nowait())
            try:
                await self._take(" ".join(said))
            except Exception:
                logger.warning("what was said did not reach her", exc_info=True)
