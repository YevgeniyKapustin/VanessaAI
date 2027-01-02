"""Her moves, one at a time: what she means ends what she was at, and a voice what she did
for no reason."""

from __future__ import annotations

import asyncio
from collections.abc import Coroutine
from typing import Any

from vrchat.balance import Place
from vrchat.coming import Coming
from vrchat.gait import GAITS, WALK
from vrchat.head import Head
from vrchat.legs import Legs
from vrchat.search import Search
from vrchat.stride import Stride

# She may do these on the way; anything else she begins ends the way she was on.
_ON_THE_WAY = ("jump", "gesture")


class Way:
    def __init__(self, legs: Legs, head: Head, stride: Stride) -> None:
        self._legs = legs
        self._head = head
        self._stride = stride
        self._search = search = Search(head)
        self._coming = Coming(legs, head, stride, search)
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
            self._going = asyncio.create_task(self._coming.follow())
            return True
        ways = {
            "come": self._coming.come,
            "face": self._search.face,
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
        """A reflex to a voice."""
        if self._idling is not None:
            self._idling.cancel()
            await asyncio.wait({self._idling})
        if not (self._legs.busy or self.busy):
            await self._go(self._search.heed(side))

    async def step(self, way: str, seconds: float) -> None:
        await self._legs.do("go", way=way, seconds=seconds)

    async def _go(self, way: Coroutine[Any, Any, bool]) -> bool:
        """One way at a time; False when another one has ended it."""
        self._going = task = asyncio.create_task(way)
        return await _ended(task)


async def _ended(task: asyncio.Task[bool]) -> bool:
    """False when something else has ended it."""
    await asyncio.wait({task})
    return not task.cancelled() and task.result()
