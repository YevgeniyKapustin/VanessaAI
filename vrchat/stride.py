"""Up to a spot on the floor that she sees.

How low it lies before her eyes tells how far it is, as it does for a person who knows
their own height. On the way she feels how she moves, and whether something holds her.
"""

from __future__ import annotations

import asyncio
import logging
import math
from dataclasses import dataclass

from vrchat.balance import Place, Stand
from vrchat.head import Head, Seen
from vrchat.legs import Legs
from vrchat.pace import Trail, sticks
from vrchat.people import SIGHT

logger = logging.getLogger(__name__)

# Nothing on the floor is farther for her, and less than so low it is as far as that.
_FARTHEST, _LEVEL = 12.0, 0.05
# She stops so far before it.
_BEFORE = 1.0
# From farther than this she goes a part of the way: a nearer look tells better.
_AT_ONCE, _PART = 4.0, 0.6
# So low in the picture it is at her feet: she sees no floor nearer.
_AT_HER_FEET = 0.97
_BEAT = 0.1
# So many seconds without coming nearer: something holds her.
_PATIENCE = 0.6
# Where that was, within so many metres, she first steps aside.
_THE_SAME = 0.7
_ASIDE = 0.6


@dataclass(frozen=True)
class Look:
    """How she stood when she looked."""

    stand: Stand
    # Degrees her head was up.
    up: float
    # The picture: so many times wider than high.
    wide: float


def spot(look: Look, x: float, y: float, height: float) -> Place:
    """``x``, ``y``: where it is in the picture, from 0 to 1 of its width and height, from
    the left and from the top; ``height``: of her eyes above the floor."""
    far = 0.5 / math.tan(math.radians(SIGHT / 2))
    right, down, up = (x - 0.5) * look.wide, y - 0.5, math.radians(look.up)
    ahead = far * math.cos(up) + down * math.sin(up)
    below = down * math.cos(up) - far * math.sin(up)
    along = math.hypot(ahead, right)
    metres = height * along / below if below > _LEVEL else _FARTHEST
    side = math.degrees(math.atan2(right, ahead))
    if y > _AT_HER_FEET:
        return look.stand.off(side, _BEFORE)
    return look.stand.off(side, min(metres, _FARTHEST))


class Stride:
    def __init__(self, legs: Legs, head: Head) -> None:
        self._legs = legs
        self._head = head
        # Where something held her, and the hand to step aside to next.
        self._held: Place | None = None
        self._hand = "left"

    def left(self, there: Place) -> float:
        """Metres still to go; nothing when she stands before it."""
        return max(0.0, self._head.stand.to(there)[1] - _BEFORE)

    async def make(self, there: Place) -> bool:
        """One stride, and she looks at it."""
        if self._is_held():
            await self._step_aside()
        await self.turn_to(there)
        left = self.left(there)
        if await self._walk(there, 0.0 if left < _AT_ONCE else left * (1 - _PART)):
            self._held = None
        else:
            self._held = self._head.stand.place
            logger.info("something holds her")
        await self.turn_to(there)
        return True

    async def turn_to(self, there: Place) -> bool:
        await self._head.turn(self._head.stand.to(there)[0])
        return True

    async def _walk(self, there: Place, till: float) -> bool:
        """False when something holds her."""
        trail = Trail(self._legs, _PATIENCE)
        async with self._legs.led() as lead:
            while (left := self.left(there)) > till:
                if not await trail.goes_on(left):
                    return False
                side, metres = self._head.stand.to(there)
                lead(*sticks(Seen(side, 0.0, metres)))
                await asyncio.sleep(_BEAT)
        return True

    def _is_held(self) -> bool:
        here = self._head.stand.place
        return bool(self._held) and math.dist(self._held, here) < _THE_SAME

    async def _step_aside(self) -> None:
        self._hand = "left" if self._hand == "right" else "right"
        await self._legs.do("go", way=self._hand, seconds=_ASIDE)
