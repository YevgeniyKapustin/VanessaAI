"""Her feet led by her eyes: to face a friend, to come up, to keep by their side.

She corrects herself on the way, as a person does, and does not count steps beforehand.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable, Coroutine
from typing import Any

from vrchat.legs import Legs
from vrchat.pace import Trail, sticks
from vrchat.people import Person

logger = logging.getLogger(__name__)

# The plate of somebody at the distance of a talk, and of one who has gone away again.
_NEAR, _AWAY = 0.065, 0.05
# Within so many degrees she looks at them.
_FACING, _CORRECTIONS = 7.0, 3
# Nobody in sight: round, step by step.
_STEP_ROUND, _STEPS_ROUND = 60.0, 6
# After a turn the picture has to stand still.
_SETTLES = 0.25
_LONGEST = 15.0
# Something is in the way: steps aside, the other way the next time.
_ROUND_IT = (("right", 0.7), ("left", 1.4), ("right", 2.1))
# A voice from further aside than this turns her to it, all the way is so many degrees.
_FROM_ASIDE, _ALL_THE_WAY = 0.2, 90.0
# She may do these on the way; anything else she begins ends the way she was on.
_ON_THE_WAY = ("jump", "gesture")


class Way:
    def __init__(self, legs: Legs, see: Callable[[], Person | None]) -> None:
        self._legs = legs
        self._see = see
        self._going: asyncio.Task[bool] | None = None
        self._idling: asyncio.Task[bool] | None = None
        self._follows = False
        # When she last had somebody before her eyes, and whom.
        self.seen_at = 0.0
        self.seen: Person | None = None

    @property
    def busy(self) -> bool:
        return bool(self._going and not self._going.done())

    @property
    def follows(self) -> bool:
        return self._follows and self.busy

    async def do(self, how: str, **more: Any) -> bool:
        """Any move of hers, led by her eyes or not."""
        if how in _ON_THE_WAY:
            return await self._legs.do(how, **more)
        self.stay()
        self._follows = how == "follow"
        if how == "stay":
            return True
        if how == "follow":
            self._going = asyncio.create_task(self._follow())
            return True
        return await self._go(
            self.come() if how == "come" else self._legs.do(how, **more)
        )

    def stay(self) -> None:
        for task in (self._going, self._idling):
            if task is not None:
                task.cancel()

    async def idle(self, small: Coroutine[Any, Any, bool]) -> None:
        """Something she means nothing by: any move of hers and a voice end it."""
        self._idling = task = asyncio.create_task(small)
        await _ended(task)

    async def heed(self, side: float) -> None:
        """A reflex to a voice: she turns to whom she sees, else to where it is from."""
        if self._idling is not None:
            self._idling.cancel()
            await asyncio.wait({self._idling})
        if not (self._legs.busy or self.busy):
            await self._go(self._turn_to(side))

    async def look(self) -> Person | None:
        person = await asyncio.to_thread(self._see)
        if person is not None:
            self.seen_at, self.seen = time.monotonic(), person
        return person

    async def turn(self, degrees: float) -> None:
        await self._legs.do("turn", degrees=degrees)
        await asyncio.sleep(_SETTLES)

    async def step(self, way: str, seconds: float) -> None:
        await self._legs.do("go", way=way, seconds=seconds)

    async def face(self) -> bool:
        """Turns to them; False when they are nowhere round her."""
        person = await self._find()
        for _ in range(_CORRECTIONS):
            if person is None or abs(person.side) <= _FACING:
                break
            await self.turn(person.side)
            person = await self.look()
        return person is not None

    async def come(self) -> bool:
        """Up to them; False when they are nowhere or something is in the way."""
        try:
            async with asyncio.timeout(_LONGEST):
                return await self._round()
        except TimeoutError:
            return False

    async def _go(self, way: Coroutine[Any, Any, bool]) -> bool:
        """One way at a time; False when another one has ended it."""
        self._going = task = asyncio.create_task(way)
        return await _ended(task)

    async def _turn_to(self, side: float) -> bool:
        if await self.look() is None and abs(side) > _FROM_ASIDE:
            await self.turn(side * _ALL_THE_WAY)
        return await self.face()

    async def _round(self) -> bool:
        """Straight on, and with a step aside where that does not do."""
        for way, seconds in _ROUND_IT:
            if await self._straight():
                return True
            await self.step(way, seconds)
        return await self._straight()

    async def _follow(self) -> bool:
        """By their side, until she means something else or has lost them."""
        there = True
        while there:
            person = await self.look()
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
        trail = Trail()
        while trail.goes_on():
            person = await self.look()
            trail.add(person)
            if person is None:
                continue
            if person.size >= _NEAR:
                return True
            lead(*sticks(person))
        logger.info("she does not get nearer")
        return False

    async def _find(self) -> Person | None:
        for _ in range(_STEPS_ROUND):
            if person := await self.look():
                return person
            await self.turn(_STEP_ROUND)
        return await self.look()


async def _ended(task: asyncio.Task[bool]) -> bool:
    """False when something else has ended it."""
    await asyncio.wait({task})
    return not task.cancelled() and task.result()
