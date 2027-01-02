"""What she knows of the floor of a world: where she has walked, what has held her, and what
she feels round her without touching it, where her body has rays for that.
"""

from __future__ import annotations

import math
from collections.abc import Iterator
from dataclasses import dataclass, field

from ..cortex.bearings import Shift, Spot, Stand
from .ground import Ground

# The spots she has walked over lie so far apart, and nothing stands so near to them.
# Farther than so many metres at once she has not walked: the game has moved her.
_APART, _WIDE, _AT_ONCE = 0.5, 0.2, 4.0
# What holds her is so far before her, and so far to each side it goes on as a rule.
_BEFORE_HER, _GOES_ON = 0.5, 0.6
# A wall that she touches is so far from the middle of her.
_TOUCHES = 0.25
# What she feels is told more exactly than what held her: so near to it nothing stands. She
# goes along a wall at an arm's length, and does not wipe it off her map.
_CLOSE = 0.12
# A ray is free on each so much of a metre, but for the last of it. What stood there is
# there no more, if it is so near: farther off a small turn is already a step aside.
_ALONG, _LAST, _SURELY = 0.2, 0.3, 3.0
# A wall goes on without a gap: its spots lie so far apart.
_WALL = 0.12
# Two rays that end so near to each other have met one wall, and so has one ray from one
# moment to the next: no door is so narrow.
_ONE_WALL = 0.7
# Nobody sees the floor behind a wall: one so near to her she feels for sure, and it is looked
# for at each so many metres, but for the last of them, where the thing itself stands.
_SEES, _EACH, _ITSELF = 3.5, 0.1, 1.0
# Three rays side by side that end on a straight line, but for so many metres, have met one
# wall, though a way may be between them: enough for a mirror, not for her feet.
_ABREAST, _STRAIGHT = 60, 0.2
# The side of a square in metres, and how many of them she keeps.
_TROD, _WALLS, _SOLID, _CLEAR = (0.4, 1000), (0.25, 1000), (0.12, 6000), (0.4, 4000)
_SHEER = (0.25, 2000)


_GROUNDS = ("trod", "walls", "solid", "low", "sheer", "clear")


@dataclass(frozen=True, slots=True)
class Ray:
    """How far it is free to one side: degrees to her right, and metres."""

    side: int
    metres: float
    # Something stands there; else it is only as far as she feels.
    hits: bool
    # Not as high as her chest: what it meets may be climbed or jumped over.
    low: bool


@dataclass(slots=True)
class Floor:
    trod: Ground = field(default_factory=lambda: Ground(*_TROD))
    # Something has held her there.
    walls: Ground = field(default_factory=lambda: Ground(*_WALLS))
    # Her rays have met something there, as high as she is or low.
    solid: Ground = field(default_factory=lambda: Ground(*_SOLID))
    low: Ground = field(default_factory=lambda: Ground(*_SOLID))
    # What she cannot see through, as far as she can tell.
    sheer: Ground = field(default_factory=lambda: Ground(*_SHEER))
    # And there nothing.
    clear: Ground = field(default_factory=lambda: Ground(*_CLEAR))
    # Where each ray ended a moment ago.
    ends: dict[tuple[bool, int], Spot] = field(default_factory=dict)

    def grounds(self) -> Iterator[tuple[str, Ground]]:
        return ((name, getattr(self, name)) for name in _GROUNDS)

    def walked(self, before: Stand, stand: Stand) -> None:
        gone = math.dist(before.place, stand.place)
        if 0 < gone < _AT_ONCE:
            steps = math.ceil(gone / _APART)
            way = _towards(before.place, stand.place)
            for step in range(steps + 1):
                self._tread(way.ahead(gone * step / steps))

    def _tread(self, spot: Spot) -> None:
        self.walls.drop(spot, _WIDE)
        for ground in (self.solid, self.low, self.sheer):
            ground.drop(spot, _CLOSE)
        self.trod.add(spot)

    def held(self, stand: Stand) -> None:
        """Something has held her there, and she could not jump over it."""
        middle = stand.ahead(_BEFORE_HER)
        if any(math.dist(spot, middle) < _GOES_ON for spot in self.solid):
            # She feels it, and it goes on a little farther than she felt.
            self.solid.add(stand.ahead(_TOUCHES))
            return
        across = Stand(stand.heading + 90.0, middle)
        self.walls.add(middle)
        for end in (across.ahead(-_GOES_ON), across.ahead(_GOES_ON)):
            if end not in self.clear:
                self.walls.add(end)
        # Also where she once came through: a door may be shut now.
        self.trod.drop(middle, _GOES_ON)

    def wall(self, here: Spot, there: Spot) -> float | None:
        """Metres to a wall that stands between; None: she feels none."""
        to = _towards(here, there)
        far = min(_SEES, math.dist(here, there) - _ITSELF)
        way = [step * _EACH for step in range(3, int(far / _EACH) + 1)]
        met = (m for m in way for g in (self.solid, self.sheer) if to.ahead(m) in g)
        return next(met, None)

    def hides(self, here: Spot, there: Spot) -> bool:
        """What she sees there is in a mirror or in a picture."""
        return self.wall(here, there) is not None

    def felt(self, stand: Stand, rays: list[Ray]) -> None:
        before, self.ends = self.ends, {}
        for ray in rays:
            to = Stand(stand.heading + ray.side, stand.place)
            self._pass(to, ray)
            if ray.hits:
                self.ends[ray.low, ray.side] = to.ahead(ray.metres)
        self._meet(before)
        self._stretch(stand.place)

    def _meet(self, before: dict[tuple[bool, int], Spot]) -> None:
        """Walls where the rays end, and between two ends that are of one wall."""
        rays = sorted(self.ends)
        beside = dict(zip(rays, [*rays[1:], *rays[:1]], strict=True))
        for ray, end in self.ends.items():
            met = self.low if ray[0] else self.solid
            for other in (self.ends[beside[ray]], before.get(ray, end)):
                for spot in _between(end, other):
                    met.add(spot)
                    self.trod.drop(spot, _CLOSE)

    def _stretch(self, here: Spot) -> None:
        """What she cannot see through."""
        sides = sorted(side for low, side in self.ends if not low)
        for at, side in enumerate(sides):
            three = [sides[(at + more) % len(sides)] for more in range(3)]
            if 0 < (three[2] - side) % 360 <= _ABREAST:
                self._one_wall(here, *(self.ends[False, each] for each in three))

    def _one_wall(self, here: Spot, one: Spot, middle: Spot, other: Spot) -> None:
        aside, metres = _towards(one, other).to(middle)
        off = metres * abs(math.sin(math.radians(aside)))
        if off < _STRAIGHT and math.dist(here, middle) < _SEES:
            for spot in (*_line(one, middle), *_line(middle, other), other):
                self.sheer.add(spot)

    def _pass(self, to: Stand, ray: Ray) -> None:
        """Nothing stands along it."""
        met = self.low if ray.low else self.solid
        for step in range(1, int((ray.metres - _LAST) / _ALONG) + 1):
            spot = to.ahead(step * _ALONG)
            if not ray.low:
                self.clear.add(spot)
                self.sheer.drop(spot, _WIDE)
            if step * _ALONG < _SURELY:
                met.drop(spot, _CLOSE)

    def lay(self, shift: Shift) -> None:
        for _, ground in self.grounds():
            ground.lay(shift)
        self.ends = {ray: shift.spot(spot) for ray, spot in self.ends.items()}

    def join(self, other: Floor) -> None:
        """What she has learned of the same floor meanwhile."""
        for name, ground in other.grounds():
            for spot in ground:
                getattr(self, name).add(spot)


def _between(one: Spot, other: Spot) -> Iterator[Spot]:
    """The first of them, and the wall up to the other if it is the same one."""
    yield one
    if math.dist(one, other) < _ONE_WALL:
        yield from _line(one, other)


def _line(one: Spot, other: Spot) -> Iterator[Spot]:
    far, to = math.dist(one, other), _towards(one, other)
    steps = math.ceil(far / _WALL)
    return (to.ahead(far * step / steps) for step in range(steps))


def _towards(one: Spot, other: Spot) -> Stand:
    return Stand(Stand(0.0, one).to(other)[0], one)
