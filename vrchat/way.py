"""Her feet led by her eyes: to face a friend, to come up, to keep by their side.

She corrects herself on the way, as a person does, and does not count steps beforehand.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable, Coroutine
from typing import Any

from vrchat.balance import Place
from vrchat.gait import GAITS, WALK
from vrchat.head import SETTLES, Head
from vrchat.legs import Legs
from vrchat.pace import Trail, sticks
from vrchat.stride import Stride

logger = logging.getLogger(__name__)

# So many metres are the distance of a talk, and somebody has gone away again.
_NEAR, _AWAY = 2.2, 3.5
_LONGEST = 15.0
# They may go on themselves: so many seconds without coming nearer are nothing yet.
_PATIENCE = 1.2
# Something is in the way: steps aside, the other way the next time.
_ROUND_IT = (("right", 0.7), ("left", 1.4), ("right", 2.1))
# A voice from further aside than this turns her to it, all the way is so many degrees.
_FROM_ASIDE, _ALL_THE_WAY = 0.2, 90.0
# She may do these on the way; anything else she begins ends the way she was on.
_ON_THE_WAY = ("jump", "gesture")


class Way:
    def __init__(self, legs: Legs, head: Head, stride: Stride) -> None:
        self._legs = legs
        self._head = head
        self._stride = stride
        self._going: asyncio.Task[bool] | None = None
        self._idling: asyncio.Task[bool] | None = None
        self._follows = False

    @property
    def busy(self) -> bool:
        return bool(self._going and not self._going.done())

    @property
    def follows(self) -> bool:
        return self._follows and self.busy

    async def do(self, how: str, manner: str = "", **more: Any) -> bool:
        """Any move of hers, led by her eyes or not."""
        if how in _ON_THE_WAY:
            return await self._beside(how, **more)
        self._begins(manner)
        self._follows = how == "follow"
        if how == "stay":
            return True
        if how == "follow":
            self._going = asyncio.create_task(self._follow())
            return True
        ways = {
            "come": self.come,
            "face": self._head.face,
            "turn": self._turn,
            "go": self._walks,
            "leap": self._leaps,
            "pose": self._poses,
        }
        return how in ways and await self._go(ways[how](**more))

    async def _turn(self, degrees: float) -> bool:
        await self._head.turn(degrees)
        return True

    async def reach(
        self, way: list[Place], manner: str, *, near: float, walk: bool
    ) -> bool:
        """Over these spots, or only a turn to the last. False when something else has
        ended it."""
        self._begins(manner)
        self._follows = False
        stride = self._stride
        return await self._go(
            stride.make(way, near) if walk else stride.turn_to(way[-1])
        )

    def left(self, there: Place, near: float) -> float:
        return self._stride.left(there, near)

    async def _walks(self, way: str, seconds: float) -> bool:
        await self.step(way, seconds)
        await self._head.look()
        return True

    async def _poses(self, name: str) -> bool:
        return await self._legs.take(name)

    async def _leaps(self, way: str) -> bool:
        await self._legs.do("leap", way=way)
        await self._head.look()
        return True

    async def _beside(self, how: str, **more: Any) -> bool:
        """On a way she cannot tell her own head from the steps by her eyes."""
        if how == "jump":
            await self._legs.jump()
            return True
        if how == "gesture" and not self.busy:
            return await self._head.show(**more)
        return await self._legs.do(how, **more)

    def _begins(self, manner: str) -> None:
        self.stay()
        self._legs.gait = GAITS.get(manner, WALK)

    def stay(self) -> None:
        for task in (self._going, self._idling):
            if task is not None:
                task.cancel()

    async def idle(self, small: Coroutine[Any, Any, bool]) -> None:
        """Something she means nothing by: any move of hers and a voice end it."""
        self._legs.gait = WALK
        self._idling = task = asyncio.create_task(small)
        await _ended(task)

    async def heed(self, side: float) -> None:
        """A reflex to a voice: she turns to whom she sees, else to where it is from."""
        if self._idling is not None:
            self._idling.cancel()
            await asyncio.wait({self._idling})
        if not (self._legs.busy or self.busy):
            await self._go(self._turn_to(side))

    async def step(self, way: str, seconds: float) -> None:
        await self._legs.do("go", way=way, seconds=seconds)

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
        if await self._head.look() is None and abs(side) > _FROM_ASIDE:
            await self._head.turn(side * _ALL_THE_WAY)
        return await self._head.face()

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
            person = await self._head.look()
            if person is None or person.metres > _AWAY:
                there = await self.come()
            await asyncio.sleep(SETTLES)
        logger.info("she has lost them")
        return False

    async def _straight(self) -> bool:
        if not await self._head.face():
            return False
        if self._head.beside:
            return True
        async with self._legs.led() as lead:
            near = await self._walk(lead)
        if not near and self._head.sees:
            await self._stride.feels(self._head.stand)
        await asyncio.sleep(SETTLES)
        return near and await self._head.face()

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


async def _ended(task: asyncio.Task[bool]) -> bool:
    """False when something else has ended it."""
    await asyncio.wait({task})
    return not task.cancelled() and task.result()
