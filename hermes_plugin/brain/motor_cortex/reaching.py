"""To a thing: by memory as far as she knows where it stands, then by her eyes.

From afar nobody tells rightly how far a thing is, so each look corrects the last one.
What she does not remember and does not see before her she looks for on each side, and then
farther on.
"""

from __future__ import annotations

import math

from ...spinal_cord.body import Picture, Walking
from ..cortex.bearings import Spot, Stand
from ..cortex.space import Space
from ..occipital.depth import Point, depth
from ..occipital.things import Sighting
from .move import Move
from .onward import onward
from .route import route

# So many goes, each round one more thing that holds her.
_STRIDES = 7
# She stops so far before it, and is there so many metres from that.
_BEFORE, _THERE = 1.0, 0.5
# Farther than this she goes so much of what she sees: a nearer look tells better.
_AT_ONCE, _PART = 4.0, 0.6
# She remembers it no better than to so many metres: she stops before that and looks.
_ROUGHLY = 0.6
# One side of her after another, in degrees.
_ROUND = (90.0, 90.0, 90.0)
# It is nowhere round her: so many times she goes on and looks round there.
_FARTHER = 2
_BLIND = "your eyes show nothing"
_NOT_SEEN = "you have looked on every side and do not see it"
_HELD = "something is in the way"
ENDED = "you did something else meanwhile"
# How far it has come.
_FROM_MEMORY = "you go to where you remember it"
_SEES = "you see it and go there"
_LOOKS = "you do not see it yet and look round for it"
_LOOKS_ON = "it is nowhere near, you look for it farther on"


async def up_to(body: Walking, space: Space, move: Move) -> str:
    """What has come in the way; empty when she stands before it."""
    failed = await _Reaching(body, space, move).go()
    if not failed and move.how == "leap":
        await body.move("leap", way="forward")
    # What is before her now.
    await body.look()
    return failed


async def around(body: Walking, space: Space) -> str:
    """All the way round: what is on each side of her. Whoever looks for somebody stops
    when they have them."""
    looks_for, way, seen = space.misses, space.ways, False
    for degrees in (*_ROUND, _ROUND[0]):
        await body.move("turn", degrees=degrees)
        seen = bool(await body.look()) or seen
        if space.ways != way:
            return ENDED
        if looks_for and not space.misses:
            break
    return "" if seen else _BLIND


class _Reaching:
    def __init__(self, body: Walking, space: Space, move: Move) -> None:
        self._body = body
        self._space = space
        self._move = move
        self._way = space.ways
        self._walks = move.how != "face"
        self._sides, self._farther = [*_ROUND], _FARTHER * self._walks
        # What she has seen only behind a wall: in a mirror, or over a fence.
        self._beyond: Spot | None = None
        # She may have it in mind by another name.
        self._by_name = True

    async def go(self) -> str:
        known = self._space.sight.remembered(self._move.to)
        came = await self._remembers(known) if known else None
        return came or await self._by_eyes()

    async def _remembers(self, thing: Sighting) -> str | None:
        """Where she has it in mind: she goes there without a look. What holds her close
        to a thing she remembers only roughly may be the thing itself."""
        self._space.at_it(_FROM_MEMORY)
        unsure = thing.rough if thing.rough > _ROUGHLY else 0.0
        for _ in range(_STRIDES):
            left = await self._go(thing.spot, _BEFORE + unsure)
            if left is None:
                return ENDED
            if not self._walks or left <= max(_THERE, unsure):
                return None
        return _HELD

    async def _by_eyes(self) -> str:
        for _ in range(_STRIDES + (1 + len(_ROUND)) * (1 + _FARTHER)):
            came = await self._look()
            if came is not None:
                return came
        return _HELD

    async def _look(self) -> str | None:
        """One look, and a stride or a turn. None: not yet there."""
        picture = await self._body.picture()
        if picture is None:
            return _BLIND
        found = await self._space.sight.find(
            picture.jpeg, self._move.to, by_name=self._by_name
        )
        if self._space.ways != self._way:
            return ENDED
        if isinstance(found, str):
            return await self._known_as(found)
        return await (self._to(picture, found) if found else self._turn())

    async def _known_as(self, name: str) -> str | None:
        """What she was told to go to she has seen and called otherwise."""
        self._by_name = False
        known = self._space.sight.remembered(name)
        return await (self._remembers(known) if known else self._turn())

    async def _to(self, picture: Picture, point: Point) -> str | None:
        to, metres = depth(picture, point)
        there = to.ahead(metres)
        if self._sides and self._space.worlds.now.floor.hides(to.place, there):
            self._beyond = self._beyond or there
            return await self._turn()
        self._space.at_it(_SEES)
        return await self._stride(there, metres)

    async def _stride(self, there: Spot, metres: float) -> str | None:
        """All the way, or a part of it and another look."""
        far = self._walks and metres > _AT_ONCE
        near = _BEFORE + (metres - _BEFORE) * (1 - _PART) if far else _BEFORE
        left = await self._go(there, near)
        if left is None:
            return ENDED
        return None if far or (self._walks and left > _THERE) else ""

    async def _go(self, there: Spot, near: float) -> float | None:
        floor, here = self._space.worlds.now.floor, self._space.sight.stand.place
        way = route(here, there, floor) if self._walks else [there]
        return await self._body.reach(
            way, near=near, manner=self._move.manner, walk=self._walks
        )

    async def _turn(self) -> str | None:
        """To another side: it is not before her, or only behind a wall."""
        if self._sides:
            self._space.at_it(_LOOKS)
            await self._body.move("turn", degrees=self._sides.pop(0))
            return None
        there, self._beyond = self._beyond, None
        if there is None:
            return await self._onward()
        return await self._stride(
            there, math.dist(self._space.sight.stand.place, there)
        )

    async def _onward(self) -> str | None:
        """Nowhere round her: a few steps on she may see it."""
        if not self._farther:
            return _NOT_SEEN
        self._space.at_it(_LOOKS_ON)
        self._sides, self._farther = [*_ROUND], self._farther - 1
        here = self._space.sight.stand
        # The way she looked first is as good as any.
        first = Stand(here.heading - sum(_ROUND), here.place)
        there = onward(first, self._space.worlds.now.floor)
        return ENDED if await self._go(there, 0.0) is None else None
