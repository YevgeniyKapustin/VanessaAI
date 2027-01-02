"""Nobody stands still: what her body does while she means nothing by it.

It is only what a body does by itself: her eyes stay on the one before her, she shifts
from foot to foot, looks away for a moment, nods while they speak and moves her head with
her own words. Asleep she hangs her head. A voice or a move of hers ends it at once.
Where to go, whom to face and what to look for is her mind's: it is told where they are.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from random import SystemRandom

from vrchat.facing import keep
from vrchat.head import Head, Seen
from vrchat.now import Now
from vrchat.urge import Urge
from vrchat.way import Way
from vrchat.where import Whereabouts

_BEAT = 0.5
# On the average so many seconds go between two of these.
_LOOKS_AWAY, _SHIFTS, _NODS, _MOVES = 11.0, 10.0, 4.5, 1.1
# Where to her head turns away, in degrees, and for how long; her eyes do the rest.
_ASIDE, _HELD = (20.0, 45.0), (0.6, 2.2)
_FOOT = (0.08, 0.16)
_CHANCE = SystemRandom()
# Her head hangs so far down in sleep.
_NODS_OFF = -25.0


class Standing:
    def __init__(
        self,
        way: Way,
        head: Head,
        now: Now,
        where: Whereabouts,
        pose: Callable[[], str],
    ) -> None:
        """``pose``: empty while she stands."""
        self._way = way
        self._head = head
        self._now = now
        self._where = where
        self._pose = pose
        self._foot = 1
        self._looks_away, self._shifts = Urge(_LOOKS_AWAY), Urge(_SHIFTS)
        self._nods, self._moves = Urge(_NODS), Urge(_MOVES)

    async def live(self) -> None:
        await self._way.idle(self._begin())
        while True:
            await asyncio.sleep(_BEAT)
            if not self._way.busy:
                await self._way.idle(self._moment())
            await self._where.tell()

    async def _begin(self) -> bool:
        await self._head.begin()
        return True

    async def _moment(self) -> bool:
        person = await self._head.look()
        if self._now.asleep:
            await self._hang()
        elif person is None:
            await self._seek()
        elif not await keep(self._head, person):
            await self._small(person)
        return True

    async def _hang(self) -> None:
        if self._head.up > _NODS_OFF / 2:
            await self._head.tilt(_NODS_OFF - self._head.up)

    async def _seek(self) -> None:
        if self._head.lost:
            await self._head.begin()
        else:
            await self._head.regain()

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
        if self._shifts.comes() and not self._pose():
            self._foot = -self._foot
            way = "left" if self._foot > 0 else "right"
            await self._way.step(way, _CHANCE.uniform(*_FOOT))
        elif self._looks_away.comes():
            aside = _CHANCE.choice((-1, 1)) * _CHANCE.uniform(*_ASIDE)
            await self._head.turn(aside)
            await asyncio.sleep(_CHANCE.uniform(*_HELD))
            await self._head.turn(person.side - aside)
