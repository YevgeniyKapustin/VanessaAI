"""How she goes up to somebody: fast or softly, and whether she still gets nearer."""

from __future__ import annotations

import math
import time

from vrchat.people import Person

# The plate of somebody a step before the distance of a talk.
_CLOSE = 0.045
# So many looks in a row without them: they are out of sight.
_BLIND = 3
# How long she may push on without coming nearer.
_STUCK, _NEARER = 1.5, 1.04
# The game takes no notice of the stick up to its half. Above it: for one degree aside.
_HALF, _TURN, _SLOWLY = 0.5, 0.006, 0.7
# She goes straight on within so many degrees, and turns on the spot above the others.
_STRAIGHT, _ASIDE = 3.0, 30.0


class Trail:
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


def sticks(person: Person) -> tuple[float, float]:
    """Forward and aside."""
    aside = abs(person.side)
    turn = math.copysign(min(1.0, _HALF + aside * _TURN), person.side)
    ahead = _SLOWLY if person.size > _CLOSE else 1.0
    return (ahead if aside < _ASIDE else 0.0), (turn if aside > _STRAIGHT else 0.0)
