"""Whose word it is in the room, and how long nobody has spoken."""

from __future__ import annotations

import asyncio
import time
from contextlib import suppress

from ...brain.hypothalamus import company

# No phrase is longer: a body that went away in the middle of one.
_LONGEST = 30.0
# What has just changed moves her sooner than a silence does: as if it had lasted so long.
_CAUGHT = 8.0


class Company:
    def __init__(self) -> None:
        self._silent = asyncio.Event()
        self.alone()

    def alone(self) -> None:
        """Her body has just come or gone: nobody is in the middle of a word."""
        self._silent.set()
        self._speaking = 0
        self._phrases = self._begun = 0
        self._since = time.time()
        self._moved, self._caught = False, 0.0

    def moved(self) -> None:
        """Somebody has come or gone aside: it catches her eye."""
        self._begun, self._moved, self._caught = 0, True, _CAUGHT

    def stirred(self) -> None:
        """She has moved herself: there is something else before her eyes."""
        self._caught = _CAUGHT

    def voice(self) -> None:
        """Somebody begins to speak."""
        self._speaking += 1
        self._silent.clear()

    def words(self, said: str) -> None:
        """What a voice has come to; empty: it was only a noise."""
        self._speaking = max(0, self._speaking - 1)
        if said:
            self._phrases += 1
            self._begun, self._moved = 0, False
            self._since = time.time()
        if not self._speaking:
            self._silent.set()

    def speaks(self, seconds: float) -> None:
        """Her own voice takes so long."""
        self._since = max(self._since, time.time()) + seconds

    async def free(self) -> bool:
        """Once nobody speaks. False when they have gone on meanwhile."""
        before = self._phrases
        with suppress(TimeoutError):
            async with asyncio.timeout(_LONGEST):
                await self._silent.wait()
        return self._phrases == before

    def presses(self, alertness: float, beat: float) -> str:
        """What makes her speak or move by herself now; empty: nothing yet."""
        quiet = time.time() - self._since
        if self._speaking or quiet <= 0:
            return ""
        lasts = max(quiet, self._caught)
        if not company.presses(lasts, self._begun, alertness, beat):
            return ""
        why = f"Nobody has spoken for {quiet:.0f} seconds."
        if self._moved:
            why = "Where they are has just changed."
        self._begun, self._moved, self._caught = self._begun + 1, False, 0.0
        self._since = time.time()
        return why
