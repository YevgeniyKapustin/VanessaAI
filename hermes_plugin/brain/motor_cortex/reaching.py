"""To a thing she sees: her eyes find it, her feet go a stride, and she looks again.

From afar nobody tells rightly how far a thing is, so each look corrects the last one.
What is not before her she looks for, first where she remembers it.
"""

from __future__ import annotations

from ...spinal_cord.body import Picture, Walking
from ..cortex.space import Space
from ..occipital.finding import Point
from .move_words import Move

_STRIDES = 5
# So many metres from where she stops before a thing she is there.
_THERE = 0.5
# One side of her after another, in degrees.
_ROUND = (90.0, 90.0, 90.0)
_BLIND = "your eyes show nothing"
_NOT_SEEN = "you do not see it anywhere round you"
_HELD = "something is in the way"
_ENDED = "you did something else meanwhile"


async def up_to(body: Walking, space: Space, move: Move) -> str:
    """What has come in the way; empty when she stands before it."""
    failed = await _Reaching(body, space, move).go()
    if not failed and move.how == "leap":
        await body.move("leap", way="forward")
    # What is before her now.
    await body.look()
    return failed


async def around(body: Walking) -> str:
    """All the way round: what is on each side of her."""
    for degrees in (*_ROUND, _ROUND[0]):
        await body.move("turn", degrees=degrees)
        if not await body.look():
            return _BLIND
    return ""


class _Reaching:
    def __init__(self, body: Walking, space: Space, move: Move) -> None:
        self._body = body
        self._space = space
        self._move = move
        self._way = space.ways
        side = space.sight.side_of(move.to)
        self._sides = [*_ROUND] if side is None else [side, *_ROUND]

    async def go(self) -> str:
        for _ in range(_STRIDES + len(self._sides)):
            came = await self._look()
            if came is not None:
                return came
        return _HELD

    async def _look(self) -> str | None:
        """One look, and a stride or a turn. None: not yet there."""
        picture = await self._body.picture()
        if picture is None:
            return _BLIND
        point = await self._space.sight.find(picture.jpeg, self._move.to)
        if self._space.ways != self._way:
            return _ENDED
        return await (self._stride(picture, point) if point else self._turn())

    async def _stride(self, picture: Picture, point: Point) -> str | None:
        walk = self._move.how != "face"
        left = await self._body.reach(
            picture, *point, manner=self._move.manner, walk=walk
        )
        if left is None:
            return _ENDED
        return None if walk and left > _THERE else ""

    async def _turn(self) -> str | None:
        """To another side: it is not before her."""
        if not self._sides:
            return _NOT_SEEN
        await self._body.move("turn", degrees=self._sides.pop(0))
        return None
