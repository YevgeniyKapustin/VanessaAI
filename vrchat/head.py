"""Where her head is turned, and whom she has before her."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable
from dataclasses import dataclass, replace

from vrchat.legs import Legs
from vrchat.people import Person
from vrchat.range import face, level, metres

# Within so many degrees aside she looks at them; her eyes alone do not go further.
_FACING, _DRIFTED, _CORRECTIONS = 7.0, 12.0, 3
# So far up or down her head may be off their face, and the highest place of the name that
# is still well in sight.
_OFF, _HIGHEST = 6.0, 20.0
# Nobody in sight: round, step by step.
_STEP_ROUND, _STEPS_ROUND = 60.0, 6
# She sees so far to each side.
_SIGHT = 45.0
# After a turn the picture has to stand still.
SETTLES = 0.25
# They were so near a moment ago: now they may be too near for their name to be seen.
_JUST, _NEAR, _UP = 3.0, 2.5, 20.0
# Her head goes so far down and no further: from there she knows where level is.
_LOWEST = -78.0
# It hangs so far down in sleep.
_NODS_OFF = -25.0


@dataclass(frozen=True)
class Seen:
    # Degrees to the right of where she looks, and of their name above it.
    side: float
    above: float
    metres: float


class Head:
    def __init__(self, legs: Legs, see: Callable[[], Person | None]) -> None:
        self._legs = legs
        self._see = see
        # Up from level, as far as she knows: the game does not tell it.
        self._tilt = 0.0
        # Her own head has moved since she last looked.
        self._moved = False
        # When she last had somebody before her eyes, how they were then, and how far
        # round from where she stood at first.
        self._seen_at = 0.0
        self._last: Seen | None = None
        self._bearing = 0.0

    @property
    def heading(self) -> float:
        return self._legs.heading

    @property
    def seen(self) -> Seen | None:
        """Where they are from her now, if they have not moved since: she keeps it also
        with her back to them."""
        if self._last is None:
            return None
        return replace(self._last, side=around(self._bearing - self.heading))

    @property
    def before(self) -> Seen | None:
        """Who is there now, as far as she remembers a moment back."""
        return self.seen if time.monotonic() - self._seen_at < _JUST else None

    @property
    def sees(self) -> bool:
        """They are before her eyes, and it is not she who has turned away."""
        return bool(self.before and abs(self.before.side) < _SIGHT)

    def forget(self) -> None:
        """They are not there any more, or she has walked away."""
        self._last = None

    async def look(self) -> Seen | None:
        person = await asyncio.to_thread(self._see)
        if person is None:
            return None
        self._feel(person)
        self._seen_at, self._bearing = time.monotonic(), self.heading + person.side
        self._last = Seen(person.side, person.above, metres(person, self._tilt))
        return self._last

    def _feel(self, person: Person) -> None:
        """What her own move has come to: by how far they slid before her eyes."""
        if (up := level(person)) is not None:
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
        await self.tilt(2 * _LOWEST)
        self._tilt = _LOWEST
        await self.level()

    async def level(self) -> bool:
        """False when it is level already."""
        if abs(self._tilt) <= _OFF:
            return False
        await self.tilt(-self._tilt)
        return True

    async def hang(self) -> None:
        """Asleep."""
        if self._tilt > _NODS_OFF / 2:
            await self.tilt(_NODS_OFF - self._tilt)

    async def face(self) -> bool:
        """Turns to them; False when they are nowhere round her."""
        person = await self.find()
        for _ in range(_CORRECTIONS):
            if person is None or not await self._correct(person):
                break
            person = await self.look()
        return person is not None

    async def keep(self, person: Seen) -> bool:
        """After somebody who moves; False when there is no need."""
        return await self._correct(person, _DRIFTED)

    async def _correct(self, person: Seen, most: float = _FACING) -> bool:
        """False when they are right before her."""
        if aside := abs(person.side) > most:
            await self.turn(person.side)
        up = person.above - min(_HIGHEST, face(person.metres))
        if off := abs(up) > _OFF:
            await self.tilt(up)
        return aside or off

    async def find(self) -> Seen | None:
        person = await self.look() or await self.regain() or await self._remembered()
        if person:
            return person
        for _ in range(_STEPS_ROUND):
            await self.turn(_STEP_ROUND)
            if person := await self.look():
                return person
        return None

    async def _remembered(self) -> Seen | None:
        """Where she last had them."""
        if self.seen is None:
            return None
        await self.turn(self.seen.side)
        return await self.look() or await self._up_close(self.seen)

    async def regain(self) -> Seen | None:
        """They may have come close a moment ago."""
        return await self._up_close(self.before if self.sees else None)

    async def _up_close(self, seen: Seen | None) -> Seen | None:
        """Their name may be above her sight: up, then level again."""
        if seen and seen.metres < _NEAR:
            await self.tilt(_UP)
            # It is they who have moved.
            self._moved = False
            if person := await self.look():
                return person
        return await self.look() if await self.level() else None


def around(degrees: float) -> float:
    """The same direction, by the shorter way round."""
    return (degrees + 180.0) % 360.0 - 180.0
