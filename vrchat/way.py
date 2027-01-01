"""Her feet led by her eyes: to face a friend, to come up, to keep by their side.

She corrects herself on the way, as a person does, and does not count steps beforehand.
"""

from __future__ import annotations

import asyncio
import logging
import math
import time
from collections.abc import Callable, Coroutine
from typing import Any

from vrchat.legs import Legs
from vrchat.people import Person

logger = logging.getLogger(__name__)

# The plate of somebody at the distance of a talk, of one a step before it, and of one
# who has gone away again.
_NEAR, _CLOSE, _AWAY = 0.065, 0.045, 0.05
# Within so many degrees she looks at them.
_FACING, _CORRECTIONS = 7.0, 3
# So many looks in a row without them: they are out of sight. Then round, step by step.
_BLIND, _STEP_ROUND, _STEPS_ROUND = 3, 60.0, 6
# After a turn the picture has to stand still.
_SETTLES = 0.25
# The whole way, and how long she may push on without coming nearer.
_LONGEST, _STUCK, _NEARER = 15.0, 1.5, 1.04
# Something is in the way: steps aside, the other way the next time.
_ROUND_IT = (("right", 0.7), ("left", 1.4), ("right", 2.1))
# The game takes no notice of the stick up to its half. Above it: for one degree aside.
_HALF, _TURN, _SLOWLY = 0.5, 0.006, 0.7
# She goes straight on within so many degrees, and turns on the spot above the others.
_STRAIGHT, _ASIDE = 3.0, 30.0
# A voice from further aside than this turns her to it, all the way is so many degrees.
_FROM_ASIDE, _ALL_THE_WAY = 0.2, 90.0
# She may do these on the way; anything else she begins ends the way she was on.
_ON_THE_WAY = ("jump", "gesture")


class Way:
    def __init__(self, legs: Legs, see: Callable[[], Person | None]) -> None:
        self._legs = legs
        self._see = see
        self._going: asyncio.Task[bool] | None = None

    async def do(self, how: str, **more: Any) -> bool:
        """Any move of hers, led by her eyes or not."""
        if how in _ON_THE_WAY:
            return await self._legs.do(how, **more)
        self.stay()
        if how == "stay":
            return True
        if how == "follow":
            self._going = asyncio.create_task(self._follow())
            return True
        return await self._go(
            self.come() if how == "come" else self._legs.do(how, **more)
        )

    def stay(self) -> None:
        if self._going is not None:
            self._going.cancel()

    async def heed(self, side: float) -> None:
        """A reflex to a voice: she turns to whom she sees, else to where it is from."""
        if self._legs.busy or (self._going and not self._going.done()):
            return
        await self._go(self._turn_to(side))

    async def _turn_to(self, side: float) -> bool:
        if await self._look() is None and abs(side) > _FROM_ASIDE:
            await self._turn(side * _ALL_THE_WAY)
        return await self.face()

    async def _go(self, way: Coroutine[Any, Any, bool]) -> bool:
        """One way at a time; False when another one has ended it."""
        self._going = task = asyncio.create_task(way)
        await asyncio.wait({task})
        return not task.cancelled() and task.result()

    async def face(self) -> bool:
        """Turns to them; False when they are nowhere round her."""
        return await self._face(await self._find())

    async def come(self) -> bool:
        """Up to them; False when they are nowhere or something is in the way."""
        try:
            async with asyncio.timeout(_LONGEST):
                return await self._round()
        except TimeoutError:
            return False

    async def _face(self, person: Person | None) -> bool:
        for _ in range(_CORRECTIONS):
            if person is None or abs(person.side) <= _FACING:
                break
            await self._turn(person.side)
            person = await self._look()
        return person is not None

    async def _round(self) -> bool:
        """Straight on, and with a step aside where that does not do."""
        for way, seconds in _ROUND_IT:
            if await self._straight():
                return True
            await self._legs.do("go", way=way, seconds=seconds)
        return await self._straight()

    async def _follow(self) -> bool:
        """By their side, until she means something else or has lost them."""
        there = True
        while there:
            person = await self._look()
            if person is None or person.size < _AWAY:
                there = await self.come()
            await asyncio.sleep(_SETTLES)
        logger.info("she has lost them")
        return False

    async def _straight(self) -> bool:
        if not await self.face():
            return False
        async with self._legs.led() as lead:
            near = await self._walk(lead)
        await asyncio.sleep(_SETTLES)
        return near and await self.face()

    async def _walk(self, lead: Callable[[float, float], None]) -> bool:
        trail = _Trail()
        while trail.goes_on():
            person = await self._look()
            trail.add(person)
            if person is None:
                continue
            if person.size >= _NEAR:
                return True
            lead(*_sticks(person))
        logger.info("she does not get nearer")
        return False

    async def _find(self) -> Person | None:
        for _ in range(_STEPS_ROUND):
            if person := await self._look():
                return person
            await self._turn(_STEP_ROUND)
        return await self._look()

    async def _turn(self, degrees: float) -> None:
        await self._legs.do("turn", degrees=degrees)
        await asyncio.sleep(_SETTLES)

    async def _look(self) -> Person | None:
        return await asyncio.to_thread(self._see)


class _Trail:
    """Whether she still gets nearer."""

    def __init__(self) -> None:
        self._since = time.monotonic()
        self._best = 0.0
        self._blind = 0

    def goes_on(self) -> bool:
        return time.monotonic() - self._since < _STUCK and self._blind < _BLIND

    def add(self, person: Person | None) -> None:
        self._blind = 0 if person else self._blind + 1
        if person and person.size > self._best * _NEARER:
            self._best, self._since = person.size, time.monotonic()


def _sticks(person: Person) -> tuple[float, float]:
    """Forward and aside."""
    aside = abs(person.side)
    turn = math.copysign(min(1.0, _HALF + aside * _TURN), person.side)
    ahead = _SLOWLY if person.size > _CLOSE else 1.0
    return (ahead if aside < _ASIDE else 0.0), (turn if aside > _STRAIGHT else 0.0)
