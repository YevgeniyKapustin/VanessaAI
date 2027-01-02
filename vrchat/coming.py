"""Her feet led by her eyes: to come up to somebody, to keep by their side.

She corrects herself on the way, as a person does, and does not count steps beforehand.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable

from vrchat.head import SETTLES, Head
from vrchat.legs import Legs
from vrchat.pace import Trail, sticks
from vrchat.search import Search
from vrchat.stride import Stride

logger = logging.getLogger(__name__)

# So many metres are the distance of a talk, and somebody has gone away again.
_NEAR, _AWAY = 2.2, 3.5
_LONGEST = 15.0
# They may go on themselves: so many seconds without coming nearer are nothing yet.
_PATIENCE = 1.2
# Something is in the way: steps aside, the other way the next time.
_ROUND_IT = (("right", 0.7), ("left", 1.4), ("right", 2.1))


class Coming:
    def __init__(self, legs: Legs, head: Head, stride: Stride, search: Search) -> None:
        self._legs = legs
        self._head = head
        self._stride = stride
        self._search = search

    async def come(self) -> bool:
        """Up to them; False when they are nowhere or something is in the way."""
        try:
            async with asyncio.timeout(_LONGEST):
                return await self._round()
        except TimeoutError:
            return False

    async def _round(self) -> bool:
        """Straight on, and with a step aside where that does not do."""
        for way, seconds in _ROUND_IT:
            if not await self._search.face():
                return False
            if await self._straight():
                return True
            await self._legs.do("go", way=way, seconds=seconds)
        return await self._search.face() and await self._straight()

    async def follow(self) -> bool:
        """By their side, until she means something else or has lost them."""
        there = True
        while there:
            person = await self._head.look()
            if person is None or person.metres > _AWAY:
                there = await self.come()
            await asyncio.sleep(SETTLES)
        logger.info("she has lost them")
        return False

    async def _straight(self) -> bool:
        if self._head.beside:
            return True
        async with self._legs.led() as lead:
            near = await self._walk(lead)
        if not near and self._head.sees:
            await self._stride.feels(self._head.stand)
        await asyncio.sleep(SETTLES)
        return near and await self._search.face()

    async def _walk(self, lead: Callable[[float, float], None]) -> bool:
        trail, person = Trail(self._legs, _PATIENCE), await self._head.look()
        while await trail.goes_on(person.metres if person else None):
            if person and person.metres <= _NEAR:
                return True
            if person:
                lead(*sticks(person))
            person = await self._head.look()
        logger.info("she does not get nearer")
        return False
