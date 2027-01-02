"""Nobody stands still: what her body does while she means nothing by it.

She keeps the one beside her in sight, looks away for a moment, shifts from foot to foot,
steps back when they come too close, nods while they speak and moves her head with her own
words. Asleep she hangs her head. A voice or a move of hers ends it at once.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from random import SystemRandom

from vrchat.head import Head, Seen
from vrchat.now import Now
from vrchat.urge import Urge
from vrchat.way import Way

# How often she looks where they are, and how often with nobody there.
_BEAT, _ALONE = 0.5, 2.0
# On the average so many seconds go between two of these.
_LOOKS_AWAY, _SHIFTS, _LOOKS_ROUND, _NODS, _MOVES = 11.0, 10.0, 15.0, 4.5, 1.1
# Where to her head turns away, in degrees, and for how long; her eyes do the rest.
_ASIDE, _HELD = (20.0, 45.0), (0.6, 2.2)
_FOOT = (0.08, 0.16)
# So many metres are too close, and a step back.
_TOO_CLOSE, _BACK = 0.9, 0.2
# Somebody stands before her, and no longer does.
_NEAR, _OFF = 3.5, 5.0
# Seconds out of sight: they are somewhere behind her, and they are gone.
_LOST, _GONE = 5.0, 45.0
_CHANCE = SystemRandom()


class Standing:
    def __init__(
        self,
        way: Way,
        head: Head,
        now: Now,
        tell: Callable[[str, bool], Awaitable[None]],
    ) -> None:
        """``tell``: where the one beside her is, empty for nobody, and whether she
        walks after them; each time it changes."""
        self._way = way
        self._head = head
        self._now = now
        self._tell = tell
        self._where = ("", False)
        self._foot = 1
        self._looks_away, self._shifts = Urge(_LOOKS_AWAY), Urge(_SHIFTS)
        self._looks_round = Urge(_LOOKS_ROUND)
        self._nods, self._moves = Urge(_NODS), Urge(_MOVES)

    async def live(self) -> None:
        await self._way.idle(self._begin())
        while True:
            await asyncio.sleep(_BEAT if self._where[0] else _ALONE)
            if not self._way.busy:
                await self._way.idle(self._moment())
            where = (self._person(), self._way.follows)
            if where != self._where:
                self._where = where
                await self._tell(*where)

    async def _begin(self) -> bool:
        await self._head.begin()
        return True

    def _person(self) -> str:
        if self._now.asleep:
            return self._where[0]
        unseen = time.monotonic() - self._head.seen_at
        if self._head.seen is None or unseen > _GONE:
            return ""
        if unseen > _LOST:
            return "unseen"
        near = _OFF if self._where[0] == "near" else _NEAR
        return "near" if self._head.seen.metres < near else "off"

    async def _moment(self) -> bool:
        person = await self._head.look()
        if self._now.asleep:
            await self._head.hang()
        elif person is None:
            await self._search()
        else:
            await self._beside(person)
        return True

    async def _beside(self, person: Seen) -> None:
        if person.metres < _TOO_CLOSE:
            await self._way.step("back", _BACK)
        elif not await self._head.keep(person):
            await self._small(person)

    async def _search(self) -> None:
        if await self._head.regain() is None and self._looks_round.comes():
            await self._head.turn(_either(60.0))

    async def _small(self, person: Seen) -> None:
        """In a talk her head says something, otherwise she only stands."""
        if self._now.listens:
            await self._gesture("nod", self._nods)
        elif self._now.speaks:
            await self._gesture("beat", self._moves)
        elif not self._now.thinks:
            await self._fidget(person)

    async def _gesture(self, name: str, urge: Urge) -> None:
        if urge.comes():
            await self._head.show(name)

    async def _fidget(self, person: Seen) -> None:
        if self._shifts.comes():
            self._foot = -self._foot
            way = "left" if self._foot > 0 else "right"
            await self._way.step(way, _CHANCE.uniform(*_FOOT))
        elif self._looks_away.comes():
            aside = _either(_CHANCE.uniform(*_ASIDE))
            await self._head.turn(aside)
            await asyncio.sleep(_CHANCE.uniform(*_HELD))
            await self._head.turn(person.side - aside)


def _either(degrees: float) -> float:
    return _CHANCE.choice((-degrees, degrees))
