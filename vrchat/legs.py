"""Her legs and her hands, by OSC.

An axis keeps its last value, so every move ends with a zero, also one that was broken
off: otherwise she would walk into a wall for ever.
"""

from __future__ import annotations

import asyncio
import logging
import math
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from typing import Any

from vrchat.gait import WALK
from vrchat.osc import Osc
from vrchat.shows import Shows

logger = logging.getLogger(__name__)

# What her head says in any avatar: an axis, how fast, and for how long.
HEAD = {
    "nod": (("LookVertical", -0.5, 0.12), ("LookVertical", 0.5, 0.12)) * 2,
    "shake": (
        ("LookHorizontal", -1.0, 0.07),
        ("LookHorizontal", 1.0, 0.14),
        ("LookHorizontal", -1.0, 0.14),
        ("LookHorizontal", 1.0, 0.07),
    ),
    # Nobody means this one: a voice moves the head.
    "beat": (("LookVertical", -0.3, 0.1), ("LookVertical", 0.3, 0.1)),
}
_WAYS = {
    "forward": ("Vertical", 1.0),
    "back": ("Vertical", -1.0),
    "left": ("Horizontal", -1.0),
    "right": ("Horizontal", 1.0),
}
_AXES = ("Vertical", "Horizontal", "LookHorizontal", "LookVertical")
# Degrees a second of a full turn of the stick: a circle took 1.8 s in the game.
_TURNING = 200.0
# Up and down, at the half of the stick.
_TILTING, _SOFTLY = 92.0, 0.5
_PRESS = 0.15
# A leap: the run before it, and the time in the air.
_RUN, _AIR = 0.25, 0.85


class Legs:
    def __init__(self, osc: Osc) -> None:
        self._osc = osc
        self._one = asyncio.Lock()
        self.gait = WALK
        self._shows = Shows(osc)

    @property
    def busy(self) -> bool:
        return self._one.locked()

    @property
    def pose(self) -> str:
        """Empty: she stands."""
        return self._shows.pose

    def forget(self) -> None:
        """A new avatar and a new world find her standing."""
        self._shows.pose = ""

    def feels(self, feeling: str, strength: int) -> None:
        """A face needs no legs: it comes also while she walks."""
        self._shows.feels(feeling, strength)

    async def take(self, pose: str) -> bool:
        async with self._one:
            return await self._shows.take(pose)

    async def do(self, how: str, **more: Any) -> bool:
        """One move after another. False for one this body does not know."""
        move = getattr(self, f"_{how}", None) if how in _KNOWN else None
        if move is None:
            return False
        async with self._one:
            await move(**more)
        return True

    async def jump(self) -> None:
        """Also in the middle of a walk: it goes on meanwhile."""
        await self._shows.rise()
        self._osc.send("/input/Jump", 1)
        try:
            await asyncio.sleep(_PRESS)
        finally:
            self._osc.send("/input/Jump", 0)

    def stand(self) -> None:
        for axis in _AXES:
            self._osc.send(f"/input/{axis}", 0.0)

    async def _go(self, way: str, seconds: float) -> None:
        await self._shows.rise()
        axis, value = _WAYS[way]
        kept = self.gait.kept(self._osc, self.jump)
        async with kept, self._held(axis, self.gait.forward(value)):
            await asyncio.sleep(seconds)

    async def _turn(self, degrees: float) -> None:
        async with self._held("LookHorizontal", math.copysign(1.0, degrees)):
            await asyncio.sleep(abs(degrees) / _TURNING)

    async def _tilt(self, degrees: float) -> None:
        async with self._held("LookVertical", math.copysign(_SOFTLY, degrees)):
            await asyncio.sleep(abs(degrees) / _TILTING)

    async def _leap(self, way: str) -> None:
        """Over something or onto it."""
        await self._shows.rise()
        axis, value = _WAYS[way]
        async with self._held(axis, value):
            await asyncio.sleep(_RUN)
            await self.jump()
            await asyncio.sleep(_AIR - _PRESS)

    async def _gesture(self, name: str) -> None:
        for axis, value, seconds in HEAD.get(name, ()):
            async with self._held(axis, value):
                await asyncio.sleep(seconds)
        await self._shows.show(name)

    @asynccontextmanager
    async def led(self) -> AsyncIterator[Callable[[float, float], None]]:
        """Her eyes lead her feet for a while: how fast forward, how fast round."""

        def lead(forward: float, aside: float) -> None:
            self._osc.send("/input/Vertical", self.gait.forward(forward))
            self._osc.send("/input/LookHorizontal", aside)

        async with self._one:
            await self._shows.rise()
            async with self.gait.kept(self._osc, self.jump):
                try:
                    yield lead
                finally:
                    self.stand()

    @asynccontextmanager
    async def _held(self, axis: str, value: float) -> AsyncIterator[None]:
        self._osc.send(f"/input/{axis}", value)
        try:
            yield
        finally:
            self._osc.send(f"/input/{axis}", 0.0)


_KNOWN = ("go", "turn", "tilt", "leap", "gesture")
