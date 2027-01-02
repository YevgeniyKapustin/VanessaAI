"""How far up she holds her head. The game does not tell it: she knows it by her own
moves, and the floor before her tells whether these have added up."""

from __future__ import annotations

import asyncio
import math
import time
from collections.abc import Awaitable, Callable

from vrchat.balance import Stand, around
from vrchat.legs import Legs
from vrchat.sight import View

# After a turn the picture has to stand still.
SETTLES = 0.25
# It is level within so many degrees.
_OFF = 6.0
# Her head goes so far down and no further: from there she knows where level is. So far down
# she sees the floor, and it tells within so many degrees whether her head has obeyed: a game
# that still loads does not. So often she tries, after a wait.
_LOWEST, _DOWN, _ABOUT, _TRIES, _WAIT = -78.0, -30.0, 15.0, 4, 2.0
# So long with no floor that tells it: does she hold her head right? Each nod leaves it a
# little off.
_LOST = 45.0
# A bush or a bank of sand looks like a floor too. One that says more degrees than that is
# believed when it says the same, within so many, after she has turned or gone so far.
_AGREES, _SAME, _TURNED, _GONE = 12.0, 6.0, 25.0, 1.0


class Neck:
    def __init__(self, legs: Legs, see: Callable[[], Awaitable[View]]) -> None:
        self._legs = legs
        self._see = see
        self._one = asyncio.Lock()
        # Degrees up from level.
        self.up = 0.0
        # Her own head has moved since she last looked.
        self.moved = False
        self._sure_at = time.monotonic()
        # By how much a floor has said otherwise, and where she stood then.
        self._doubt: tuple[float, Stand] | None = None

    @property
    def lost(self) -> bool:
        """She may stare at the ceiling and not know it."""
        return time.monotonic() - self._sure_at > _LOST

    def comes_in(self) -> None:
        """Somewhere else, and the game may hold her head another way there."""
        self._sure_at = -math.inf

    async def tilt(self, degrees: float) -> None:
        await self._legs.do("tilt", degrees=degrees)
        self.up, self.moved = self.up + degrees, True
        await asyncio.sleep(SETTLES)

    async def level(self) -> bool:
        """False when it is level already."""
        if abs(self.up) <= _OFF:
            return False
        await self.tilt(-self.up)
        return True

    async def begin(self, tries: int = _TRIES) -> None:
        """She looks down at herself and up again."""
        async with self._one:
            for more in reversed(range(tries)):
                if await self._obeys():
                    break
                await asyncio.sleep(_WAIT if more else 0.0)
            self._sure_at, self._doubt = time.monotonic(), None
            await self.level()

    async def _obeys(self) -> bool:
        await self.tilt(2 * _LOWEST)
        self.up = _LOWEST
        await self.tilt(_DOWN - _LOWEST)
        up = (await self._see()).up
        if up is None or abs(up - _DOWN) > _ABOUT:
            return False
        self.up = up
        return True

    def feel(self, up: float, stand: Stand) -> bool:
        """What looks like the floor says so. False: it is not believed."""
        off = up - self.up
        if abs(off) > _AGREES and not self._again(off, stand):
            return False
        self.know(up)
        return True

    def know(self, up: float) -> None:
        self.up, self.moved = up, False
        self._sure_at, self._doubt = time.monotonic(), None

    def _again(self, off: float, stand: Stand) -> bool:
        if self._doubt is None or abs(off - self._doubt[0]) > _SAME:
            self._doubt = (off, stand)
            return False
        there = self._doubt[1]
        turned = abs(around(stand.heading - there.heading))
        return turned > _TURNED or math.dist(stand.place, there.place) > _GONE
