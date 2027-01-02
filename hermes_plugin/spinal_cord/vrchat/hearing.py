"""Her ears there: a phrase becomes words while it is spoken, and what is said on belongs
together: a pause inside a thought does not cut it in two.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable

from ...brain.temporal.own_voice import OwnVoice
from ...brain.temporal.tongue import tongue
from . import ears
from .company import Company

logger = logging.getLogger(__name__)


class Hearing:
    def __init__(
        self,
        company: Company,
        take: Callable[[str], Awaitable[None]],
        talk: Callable[[], str],
    ) -> None:
        """``talk``: what was said last, for the language they talk in."""
        self._company = company
        self._take = take
        self._talk = talk
        self.own_voice = OwnVoice()
        # She has heard something and has not made up her mind yet.
        self.busy = False
        self._phrases: asyncio.Queue[ears.Phrase] = asyncio.Queue()
        # The one that is spoken now.
        self._now: ears.Phrase | None = None
        self._ended = 0.0
        self._words: asyncio.Queue[str] = asyncio.Queue()

    def begins(self) -> None:
        """Somebody has begun to speak."""
        self._company.voice()
        self._now = ears.Phrase(over_hers=self.own_voice.sounds)
        self._phrases.put_nowait(self._now)

    def sound(self, piece: bytes) -> None:
        if self._now is not None:
            self._now.add(piece)

    def ends(self) -> None:
        if self._now is not None:
            self._now.end()
        self._now, self._ended = None, time.monotonic()

    async def listen(self) -> None:
        """One after another: words keep their order."""
        while True:
            phrase = await self._phrases.get()
            said = await self._in_words(phrase)
            logger.info(
                "heard: %d KB of sound, its words %.1f s after the end, %d more wait",
                len(phrase.sound) // 1024,
                time.monotonic() - self._ended,
                self._phrases.qsize(),
            )
            if self.own_voice.hears(said, over_hers=phrase.over_hers):
                logger.info("her own voice came back to her")
                said = ""
            if said:
                self._words.put_nowait(said)
            self._company.words(said)

    async def _in_words(self, phrase: ears.Phrase) -> str:
        try:
            return await ears.words(phrase, tongue(self._talk()))
        except Exception:
            logger.warning("what was said was not heard", exc_info=True)
            return ""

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
