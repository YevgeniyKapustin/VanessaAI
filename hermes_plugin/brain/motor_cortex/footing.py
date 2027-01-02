"""What each step over her map would cost her: how sure she is of the floor there, how tight
it is, and whether a wall stands between one step and the next.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Iterator

from ..cortex.bearings import Spot
from ..hippocampus.floor import Floor

type Cell = tuple[int, int]

# The side of a cell in metres, and how far round the straight way she thinks.
_SIDE, _ROUND = 0.3, 8.0
# Nothing goes so near by what held her, and by what she feels, which is more exact; and so
# near it is tight.
_HELD, _BY_HELD = 0.35, 0.6
_FELT, _BY_FELT = 0.3, 0.45
# So near before the aim it is the aim itself.
_AIM, _AIM_FELT = 1.6, 0.9
# She knows the floor so far round a spot.
_KNOWN = 0.35
# Between two steps she minds a wall at so many spots to a metre, and so near to her.
_SPOTS, _BESIDE = 12, 0.12
# A metre where she has walked is as long as it is. Where she knows it to be free it is as
# long as so many; where she knows nothing, something may hold her; over something low; and
# where it is tight.
_TROD, _CLEAR, _UNKNOWN, _OVER, _TIGHT = 1.0, 1.2, 2.5, 4.0, 6.0


class Footing:
    def __init__(self, here: Spot, there: Spot, floor: Floor) -> None:
        self._here, self._there = here, there
        self._held = [spot for spot in floor.walls if math.dist(spot, there) > _AIM]
        self._felt, self._low = (
            [spot for spot in ground if math.dist(spot, there) > _AIM_FELT]
            for ground in (floor.solid, floor.low)
        )
        self._solid = floor.solid
        self.start, self.aim = _cell(here), _cell(there)
        self._steps = {_cell(spot): spot for spot in floor.trod}
        self._steps |= {self.start: here, self.aim: there}
        shut = _round(self._held, _HELD) | _round(self._felt, _FELT)
        self._shut = shut - self._steps.keys()
        self._costs = self._known(floor)
        far, ends = round(_ROUND / _SIDE), (self.start, self.aim)
        self._least = [min(pair) - far for pair in zip(*ends, strict=True)]
        self._most = [max(pair) + far for pair in zip(*ends, strict=True)]

    def _known(self, floor: Floor) -> dict[Cell, float]:
        """Each of these is surer than the one before it and takes its place."""
        tight = _round(self._held, _BY_HELD) | _round(self._felt, _BY_FELT)
        return (
            dict.fromkeys(_round(floor.clear, _KNOWN), _CLEAR)
            | dict.fromkeys(_round(floor.trod, _KNOWN), _TROD)
            | dict.fromkeys(_round(self._low, _BY_FELT), _OVER)
            | dict.fromkeys(tight, _TIGHT)
            | dict.fromkeys(self._steps, _TROD)
        )

    def is_free(self) -> bool:
        """Nothing is in her way if she goes straight."""
        near = ((self._held, _BY_HELD), (self._felt, _BY_FELT), (self._low, _BY_FELT))
        return not any(
            _off(spot, self._here, self._there) < far
            for spots, far in near
            for spot in spots
        )

    def cost(self, cell: Cell) -> float | None:
        """What a step into it costs; None: no way there."""
        sides = zip(self._least, cell, self._most, strict=True)
        if cell in self._shut or not all(low <= at <= high for low, at, high in sides):
            return None
        return self._costs.get(cell, _UNKNOWN)

    def spot(self, cell: Cell) -> Spot:
        """Where she has walked she steps into her own steps: in a doorway it matters."""
        return self._steps.get(cell) or _spot(cell)

    def steps(self, one: Cell, near: Cell) -> bool:
        """She can step to the next one. Only in her own steps is she so close to a wall
        that it may stand between them."""
        own = one in self._steps or near in self._steps
        return not own or self.joins(one, near)

    def joins(self, one: Cell, other: Cell) -> bool:
        """No wall stands between the two. At one she may stand close by already."""
        here, there = self.spot(one), self.spot(other)
        beside = 0.0 if self.start in (one, other) else _BESIDE
        steps = math.ceil(math.dist(here, there) * _SPOTS) or 1
        return not any(
            (right + x, ahead + y) in self._solid
            for step in range(1, steps)
            for right, ahead in (_part(here, there, step / steps),)
            for x in {-beside, 0.0, beside}
            for y in {-beside, 0.0, beside}
            if math.dist((right + x, ahead + y), self._there) > _AIM_FELT
        )


def line(one: Cell, other: Cell, steps: int) -> Iterator[Cell]:
    """The cells on the straight way between them."""
    for step in range(1, steps + 1):
        right, ahead = _part(one, other, step / steps)
        yield round(right), round(ahead)


def _part(one: Spot, other: Spot, share: float) -> Spot:
    return (
        one[0] + (other[0] - one[0]) * share,
        one[1] + (other[1] - one[1]) * share,
    )


def _round(spots: Iterable[Spot], far: float) -> set[Cell]:
    """The cells so near to any of them."""
    cells = math.ceil(far / _SIDE)
    return {
        (right + x, ahead + y)
        for spot in spots
        for right, ahead in (_cell(spot),)
        for x in range(-cells, cells + 1)
        for y in range(-cells, cells + 1)
        if math.dist(_spot((right + x, ahead + y)), spot) < far
    }


def _off(wall: Spot, here: Spot, there: Spot) -> float:
    """How far from the straight way it is."""
    right, ahead = there[0] - here[0], there[1] - here[1]
    length = right**2 + ahead**2 or 1.0
    along = ((wall[0] - here[0]) * right + (wall[1] - here[1]) * ahead) / length
    return math.dist(wall, _part(here, there, max(0.0, min(1.0, along))))


def _cell(spot: Spot) -> Cell:
    return round(spot[0] / _SIDE), round(spot[1] / _SIDE)


def _spot(cell: Cell) -> Spot:
    return cell[0] * _SIDE, cell[1] * _SIDE
