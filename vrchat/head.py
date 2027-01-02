"""Where her head is turned, and whom she has before her."""

from __future__ import annotations

import asyncio
import math
import time
from collections.abc import Awaitable, Callable
from dataclasses import replace

from vrchat.balance import Balance, Place, Stand
from vrchat.legs import Legs
from vrchat.people import Person
from vrchat.range import Seen, level, metres
from vrchat.sight import View

# It is level within so many degrees.
_OFF = 6.0
# She sees so far to each side.
_SIGHT = 45.0
# After a turn the picture has to stand still.
SETTLES = 0.25
# They were so near a moment ago: now they may be too near for their name to be seen.
_JUST, _NEAR, _UP = 3.0, 2.5, 20.0
# So near and so lately: they are still there, though their name is out of her sight.
_CLOSE, _LATELY = 1.6, 20.0
# Her head goes so far down and no further: from there she knows where level is. So far down
# she sees the floor, and it tells within so many degrees whether her head has obeyed: a game
# that still loads does not. So often she tries, after a wait.
_LOWEST, _DOWN, _ABOUT, _TRIES, _WAIT = -78.0, -30.0, 15.0, 4, 2.0
# So long with neither the floor nor anybody before her eyes: does she hold her head right?
_LOST = 45.0
# Nobody but her moves her head, so what tells more degrees than that from how she holds it
# is no floor: a bush or a bank of sand looks like one.
_AGREES = 12.0


class Head:
    def __init__(
        self,
        legs: Legs,
        balance: Balance,
        see: Callable[[], Awaitable[View]],
        eyes: Callable[[], float],
    ) -> None:
        """``see``: a new view; ``eyes``: how high above the floor they are now."""
        self._legs = legs
        self._balance = balance
        self._see = see
        self._eyes = eyes
        # Up from level: the game does not tell it, the floor before her does.
        self._tilt = 0.0
        # Nobody is in the room with her: whom she sees is a picture or her own reflection.
        self.alone = False
        # Somebody is there whose name is above her sight.
        self.unsure: Person | None = None
        # Her own head has moved since she last looked.
        self._moved = False
        # When she last knew for sure how her head is held.
        self._sure_at = time.monotonic()
        # When she last had somebody before her eyes, how they were then, and where.
        self._seen_at = 0.0
        self._last: Seen | None = None
        self._there: Place = (0.0, 0.0)

    @property
    def stand(self) -> Stand:
        return self._balance.stand

    @property
    def up(self) -> float:
        """How far up her head is, in degrees, below zero for down."""
        return self._tilt

    @property
    def seen(self) -> Seen | None:
        """Where they are from her now, if they have not moved since: she keeps it also
        with her back to them and when she has walked off."""
        if self._last is None:
            return None
        side, metres = self.stand.to(self._there)
        return replace(self._last, side=side, metres=metres)

    @property
    def before(self) -> Seen | None:
        """Who is there now, as far as she remembers a moment back."""
        return self.seen if time.monotonic() - self._seen_at < _JUST else None

    @property
    def sees(self) -> bool:
        """They are before her eyes, and it is not she who has turned away."""
        return bool(self.before and abs(self.before.side) < _SIGHT)

    @property
    def beside(self) -> bool:
        """They are close before her, and she knows it also without their name."""
        there, lately = self.seen, time.monotonic() - self._seen_at < _LATELY
        near = there and there.metres < _CLOSE and abs(there.side) < _SIGHT
        return bool(near and lately)

    def forget(self) -> None:
        """They are not there any more."""
        self._last = None

    async def look(self) -> Seen | None:
        return self.notice(await self._see())

    def notice(self, view: View) -> Seen | None:
        """Where the other is in it."""
        person = None if self.alone else self._other(view)
        self._feel(view.up, person)
        self.unsure = view.unsure
        if person is None:
            return None
        far = person.metres or metres(person, self._tilt, self._eyes())
        self._last = Seen(person.side, person.above, far)
        self._seen_at = time.monotonic()
        self._there = view.stand.off(person.side, far)
        return self.seen

    def _other(self, view: View) -> Person | None:
        if view.friend or not self.before:
            return view.friend or view.maybe
        return view.nearest(self.before)

    def _feel(self, up: float | None, person: Person | None) -> None:
        """How her head is held. With no floor in sight: by how far they slid."""
        if up is not None and abs(up - self._tilt) < _AGREES:
            self._tilt, self._moved = up, False
            self._sure_at = time.monotonic()
        elif person is not None and person.size:
            self._slid(person)

    def _slid(self, person: Person) -> None:
        if (up := level(person, self._eyes())) is not None:
            self._tilt = up
        elif self._moved and self.before:
            self._tilt += self.before.above - person.above
        self._moved = False

    async def show(self, name: str) -> bool:
        shown = await self._legs.do("gesture", name=name)
        self._moved = True
        await asyncio.sleep(SETTLES)
        return shown

    async def turn(self, degrees: float) -> None:
        await self._legs.do("turn", degrees=degrees)
        await asyncio.sleep(SETTLES)

    async def tilt(self, degrees: float) -> None:
        await self._legs.do("tilt", degrees=degrees)
        self._tilt, self._moved = self._tilt + degrees, True
        if self._last:
            self._last = replace(self._last, above=self._last.above - degrees)
        await asyncio.sleep(SETTLES)

    async def begin(self) -> None:
        """She looks down at herself and up again."""
        for _ in range(_TRIES):
            await self.tilt(2 * _LOWEST)
            self._tilt = _LOWEST
            await self.tilt(_DOWN - _LOWEST)
            up = (await self._see()).up
            if up is not None and abs(up - _DOWN) < _ABOUT:
                self._tilt = up
                break
            await asyncio.sleep(_WAIT)
        self._sure_at = time.monotonic()
        await self.level()

    def comes_in(self) -> None:
        """Somewhere else, and the game may hold her head another way there."""
        self._sure_at = self._seen_at = -math.inf

    @property
    def lost(self) -> bool:
        """She may stare at the ceiling and not know it."""
        return time.monotonic() - max(self._sure_at, self._seen_at) > _LOST

    async def level(self) -> bool:
        """False when it is level already."""
        if abs(self._tilt) <= _OFF:
            return False
        await self.tilt(-self._tilt)
        return True

    async def regain(self) -> Seen | None:
        """They may have come close a moment ago."""
        return await self.up_close(self.before if self.sees else None)

    async def up_close(self, seen: Seen | Person | None) -> Seen | None:
        """Their name may be above her sight: up, then level again."""
        if seen and seen.metres < _NEAR:
            await self.tilt(_UP - self._tilt)
            # It is they who have moved.
            self._moved = False
            if person := await self.look():
                return person
        return await self.look() if await self.level() else None
