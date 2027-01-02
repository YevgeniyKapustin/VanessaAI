"""Nobody stands still: what her body does while she means nothing by it.

She keeps the one beside her in sight, looks away for a moment, shifts from foot to
foot and steps back when they come too close. A voice or a move of hers ends it at once.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from random import SystemRandom

from vrchat.people import Person
from vrchat.way import Way

# How often she looks where they are, and how often with nobody there.
_BEAT, _ALONE = 0.5, 2.0
# On the average so many seconds go between two of these, and how uneven that is.
_LOOKS_AWAY, _SHIFTS, _LOOKS_ROUND = 7.0, 10.0, 15.0
_UNEVEN = (0.4, 1.6)
# Where to she looks away, in degrees, and for how long.
_ASIDE, _HELD = (12.0, 40.0), (0.6, 2.2)
_FOOT = (0.08, 0.16)
# They moved so far aside that her head alone does not do.
_DRIFTED = 12.0
# The plate of one who stands too close, and a step back.
_TOO_CLOSE, _BACK = 0.15, 0.2
# The plate of one who stands before her, and of one who no longer does.
_NEAR, _OFF = 0.055, 0.045
# Seconds out of sight: they are somewhere behind her, and they are gone.
_LOST, _GONE = 5.0, 45.0
_CHANCE = SystemRandom()


class _Urge:
    """It gathers with time: never twice at once and never none for long."""

    def __init__(self, every: float) -> None:
        self._every = every
        self._ripe = time.monotonic()
        self.comes()

    def comes(self) -> bool:
        if (now := time.monotonic()) < self._ripe:
            return False
        self._ripe = now + self._every * _CHANCE.uniform(*_UNEVEN)
        return True


class Standing:
    def __init__(self, way: Way, tell: Callable[[str, bool], Awaitable[None]]) -> None:
        """``tell``: where the one beside her is, empty for nobody, and whether she
        walks after them; each time it changes."""
        self._way = way
        self._tell = tell
        self._where = ("", False)
        self._foot = 1
        self._looks_away, self._shifts = _Urge(_LOOKS_AWAY), _Urge(_SHIFTS)
        self._looks_round = _Urge(_LOOKS_ROUND)
        # She is spoken to, and does not look away.
        self.listens = False

    async def live(self) -> None:
        while True:
            await asyncio.sleep(_BEAT if self._where[0] else _ALONE)
            if not self._way.busy:
                await self._way.idle(self._moment())
            where = (self._person(), self._way.follows)
            if where != self._where:
                self._where = where
                await self._tell(*where)

    def _person(self) -> str:
        unseen = time.monotonic() - self._way.seen_at
        if self._way.seen is None or unseen > _GONE:
            return ""
        if unseen > _LOST:
            return "unseen"
        near = _OFF if self._where[0] == "near" else _NEAR
        return "near" if self._way.seen.size > near else "off"

    async def _moment(self) -> bool:
        person = await self._way.look()
        if person is None:
            if self._looks_round.comes():
                await self._way.turn(_either(60.0))
        elif not await self._keep(person) and not self.listens:
            await self._fidget(person)
        return True

    async def _keep(self, person: Person) -> bool:
        """Them before her eyes, and not too near."""
        if person.size > _TOO_CLOSE:
            await self._way.step("back", _BACK)
            return True
        if abs(person.side) > _DRIFTED:
            await self._way.turn(person.side)
            return True
        return False

    async def _fidget(self, person: Person) -> None:
        if self._shifts.comes():
            self._foot = -self._foot
            way = "left" if self._foot > 0 else "right"
            await self._way.step(way, _CHANCE.uniform(*_FOOT))
        elif self._looks_away.comes():
            aside = _either(_CHANCE.uniform(*_ASIDE))
            await self._way.turn(aside)
            await asyncio.sleep(_CHANCE.uniform(*_HELD))
            await self._way.turn(person.side - aside)


def _either(degrees: float) -> float:
    return _CHANCE.choice((-degrees, degrees))
