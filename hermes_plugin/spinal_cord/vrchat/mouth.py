"""What she says there: one thing after another, and each only till she is cut short."""

from __future__ import annotations

import asyncio
import logging
import re
from contextlib import suppress
from itertools import count
from typing import Protocol

from ...brain.temporal.own_voice import OwnVoice
from .company import Company
from .link import Link, Told
from .utterance import Part, Utterance
from .voice import sound

logger = logging.getLogger(__name__)

# What the voice performs and does not say: [laughs].
_ACTED = re.compile(r"\s*\[[^\[\]\n]*\]")
# A body that does not tell when it has said all: so much longer nobody waits for it.
_LATE = 5.0


class Mind(Protocol):
    """Of her own voice she has to know how far it has come."""

    def says(self, words: str) -> None: ...

    def said(self, words: str, left: str) -> None: ...

    async def sounded(self, error: Exception | None, *, mute: bool) -> None: ...


class Mouth:
    def __init__(
        self, link: Link, company: Company, own_voice: OwnVoice, mind: Mind
    ) -> None:
        self._link = link
        self._own_voice = own_voice
        self._company = company
        self._mind = mind
        self._numbers = count(1)
        self._waiting: asyncio.Queue[Utterance] = asyncio.Queue()
        self._now: Utterance | None = None

    @property
    def busy(self) -> bool:
        return self._now is not None or not self._waiting.empty()

    def say(self, text: str) -> bool:
        """After all she is saying already. False: there is nobody to say it with."""
        if not self._link.up:
            return False
        one = self._next()
        one.add(text)
        one.end()
        return True

    async def instead(self) -> Utterance:
        """Something else came to her: what she was saying is dropped."""
        if self._now is not None:
            self._stop(self._now)
            await self._link.tell(op="hush")
        return self._next()

    def over(self, told: Told) -> None:
        """Her body has said it all, or somebody made it stop."""
        one = self._now
        if one is None or told["number"] != one.number:
            return
        if told["cut"] and not one.cut:
            self._stop(one)
        one.over(float(told["played"]))

    def gone(self) -> None:
        """There is no body any more to say it."""
        if self._now is not None:
            self._stop(self._now)
            self._now.over(0.0)

    async def run(self) -> None:
        while True:
            one = self._now = await self._waiting.get()
            await self._company.free()
            try:
                await self._speak(one)
            except Exception:
                logger.warning("she could not say it", exc_info=True)
            self._now = None
            self._own_voice.over()
            self._company.spoke()

    def _next(self) -> Utterance:
        one = Utterance(next(self._numbers))
        self._waiting.put_nowait(one)
        return one

    def _stop(self, one: Utterance) -> None:
        """With all that was to come behind it."""
        one.stop()
        with suppress(asyncio.QueueEmpty):
            while True:
                one.drop(self._waiting.get_nowait())

    async def _speak(self, one: Utterance) -> None:
        while (part := await one.next()) is not None:
            await self._voice(one, part)
        lasts = sum(part.seconds for part in one.parts)
        if one.begun:
            await self._link.tell(op="said", number=one.number)
            with suppress(TimeoutError):
                await asyncio.wait_for(asyncio.shield(one.played), lasts + _LATE)
        one.over(lasts)
        self._mind.said(*one.heard())

    async def _voice(self, one: Utterance, part: Part) -> None:
        words = _ACTED.sub("", part.text).strip()
        self._own_voice.says(words)
        self._mind.says(part.text)
        one.begun = True
        await self._link.tell(op="say", number=one.number, text=words)
        loop, failed = asyncio.get_running_loop(), None
        try:
            await asyncio.to_thread(sound, self._link, one, loop)
        except Exception as error:
            logger.warning("no voice came", exc_info=True)
            failed = error
        part.whole = not one.cut
        if not part.whole:
            return
        if mute := not part.seconds:
            # A phrase is not lost with the voice: it stands above her head.
            await self._link.tell(op="write", text=words)
        await self._mind.sounded(failed, mute=mute)
