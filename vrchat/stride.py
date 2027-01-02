"""Over the spots her mind has on its map, up to the last of them.

On the way she feels how she moves, and whether something holds her.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable

from vrchat.balance import Place, Stand
from vrchat.head import Head, Seen
from vrchat.legs import Legs
from vrchat.pace import Trail, sticks

logger = logging.getLogger(__name__)

_BEAT = 0.1
# So many seconds without coming nearer: something holds her.
_PATIENCE = 0.6
# She turns to the next spot so near to this one, or when she has gone by: it is so near
# and so far aside. In a doorway a corner cut short is a wall.
_PASSED, _BY, _ASIDE = 0.15, 0.5, 60.0
# Turned to it within so many degrees, and it is so many metres farther than the wall
# before her: there is no way on.
_TURNED, _BEYOND = 20.0, 0.7

# Her mind has to know where something has held her.
Feels = Callable[[Stand], Awaitable[None]]


class Stride:
    def __init__(
        self, legs: Legs, head: Head, feels: Feels, shut: Callable[[], bool]
    ) -> None:
        """``shut``: she feels a wall close before her."""
        self._legs = legs
        self._head = head
        self.feels = feels
        self._shut = shut

    def left(self, there: Place, near: float) -> float:
        """Metres still to go to so near before it."""
        return max(0.0, self._head.stand.to(there)[1] - near)

    async def make(self, way: list[Place], near: float) -> bool:
        """Up to the last spot, and she looks at it. What holds her ends the way."""
        *past, there = way
        for spot in past:
            if not await self._on(spot, _PASSED):
                break
        else:
            await self._on(there, near)
        return await self.turn_to(there)

    async def turn_to(self, there: Place) -> bool:
        await self._head.turn(self._head.stand.to(there)[0])
        return True

    async def _on(self, spot: Place, near: float) -> bool:
        if not self.left(spot, near):
            return True
        await self.turn_to(spot)
        if await self._walk(spot, near):
            return True
        logger.info("something holds her")
        await self.feels(self._head.stand)
        return False

    async def _walk(self, there: Place, near: float) -> bool:
        """False when something holds her."""
        trail = Trail(self._legs, _PATIENCE)
        async with self._legs.led() as lead:
            while left := self.left(there, near):
                side, metres = self._head.stand.to(there)
                if metres < _BY and abs(side) > _ASIDE:
                    return True
                if self._is_shut(side, left) or not await trail.goes_on(left):
                    return False
                lead(*sticks(Seen(side, 0.0, metres)))
                await asyncio.sleep(_BEAT)
        return True

    def _is_shut(self, side: float, left: float) -> bool:
        """She is turned to it, and a wall is nearer than it."""
        return abs(side) < _TURNED and left > _BEYOND and self._shut()
