"""Her eyes: where they rest, how they blink and how heavy the lids are.

They live faster than her head. They stay on the face she looks at while her head turns,
jump from one point of it to another, and go aside while she thinks.
"""

from __future__ import annotations

import asyncio
from random import SystemRandom

from vrchat.head import Head
from vrchat.now import Now
from vrchat.osc import Osc
from vrchat.range import face
from vrchat.urge import Urge

_FRAME = 1 / 20
# Her eyes turn so far in her head.
_ASIDE, _UP = 25.0, 15.0
# On a face they rest so long on one point, and the points are so far apart.
_RESTS, _POINTS = 0.9, 1.6
# She looks away: how often while she listens, speaks or only stands, and for how long.
_AWAY = {"listens": 9.0, "speaks": 3.5, "stands": 5.0}
_GONE = (0.5, 1.6)
# Where to: while she thinks it is up and aside.
_THINKING, _WANDERING = (20.0, -12.0), (22.0, 5.0)
# A blink: how often, and how the lids go in it, frame by frame.
_BLINKS, _LIDS = 3.5, (0.6, 1.0, 0.5)
# Less awake than this the lids are heavy, at most so far.
_FRESH, _HEAVY = 0.6, 0.55
_CHANCE = SystemRandom()

type Point = tuple[float, float]


class Gaze:
    def __init__(self, osc: Osc, head: Head, now: Now) -> None:
        self._osc = osc
        self._head = head
        self._now = now
        self._rests, self._blinks = Urge(_RESTS), Urge(_BLINKS)
        self._away = {doing: Urge(every) for doing, every in _AWAY.items()}
        self._point: Point = (0.0, 0.0)
        self._aside: Point | None = None
        self._back = 0.0
        self._blink: list[float] = []

    async def live(self) -> None:
        time = asyncio.get_running_loop().time
        while True:
            side, down = self._where(time())
            self._osc.send("/tracking/eye/CenterPitchYaw", down, side)
            self._osc.send("/tracking/eye/EyesClosedAmount", self._lids())
            await asyncio.sleep(_FRAME)

    def _where(self, time: float) -> Point:
        """Degrees to the right and down."""
        if self._aside and time < self._back:
            return self._aside
        self._aside = None
        if self._now.thinks or self._away[self._doing()].comes():
            self._aside, self._back = self._other(), time + _CHANCE.uniform(*_GONE)
            return self._aside
        if self._rests.comes():
            self._point = _near(_POINTS), _near(_POINTS)
        return self._face()

    def _doing(self) -> str:
        if self._now.listens:
            return "listens"
        return "speaks" if self._now.speaks else "stands"

    def _other(self) -> Point:
        aside, down = _THINKING if self._now.thinks else _WANDERING
        return _CHANCE.choice((-aside, aside)) + _near(4.0), down + _near(3.0)

    def _face(self) -> Point:
        side, down = self._point
        if seen := self._head.before:
            side, down = side + seen.side, down + face(seen.metres) - seen.above
        return _within(side, _ASIDE), _within(down, _UP)

    def _lids(self) -> float:
        if self._now.asleep:
            return 1.0
        if not self._blink and self._blinks.comes():
            self._blink = list(_LIDS)
        awake = 1.0 if self._now.listens else self._now.awake
        heavy = max(0.0, _FRESH - awake) / _FRESH * _HEAVY
        return max(heavy, self._blink.pop(0) if self._blink else 0.0)


def _near(far: float) -> float:
    return _CHANCE.uniform(-far, far)


def _within(degrees: float, most: float) -> float:
    return max(-most, min(most, degrees))
