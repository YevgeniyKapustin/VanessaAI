"""How she goes up to somebody: fast or softly, and whether she still gets nearer."""

from __future__ import annotations

import math
import time

from vrchat.head import Seen
from vrchat.legs import Legs

# So many metres before them she goes softly.
_SOFT = 4.5
# So many looks in a row without them: they are out of sight.
_BLIND = 3
# So many metres nearer and she gets on.
_NEARER = 0.2
# A jump to get over what holds her takes so long, with what comes of it.
_JUMP = 1.0
# The game takes no notice of the stick up to its half. Above it: for one degree aside.
_HALF, _TURN, _SLOWLY = 0.5, 0.006, 0.7
# She goes straight on within so many degrees, and turns on the spot above the others.
_STRAIGHT, _ASIDE = 3.0, 30.0


class Trail:
    """Whether she gets on. What holds her she first jumps over, if it is low."""

    def __init__(self, legs: Legs, patience: float) -> None:
        """``patience``: seconds she pushes on without coming nearer."""
        self._legs = legs
        self._patience = patience
        self._since = time.monotonic()
        self._best = math.inf
        self._blind = 0
        self._jumped = False

    async def goes_on(self, metres: float | None) -> bool:
        """``metres``: still to go; None: she does not see where to."""
        if metres is None:
            self._blind += 1
            return self._blind < _BLIND
        self._blind = 0
        if metres < self._best - _NEARER:
            self._best, self._since = metres, time.monotonic()
        held = time.monotonic() - self._since > self._patience
        return not held or await self._jumps()

    async def _jumps(self) -> bool:
        """Once on a way."""
        if self._jumped:
            return False
        self._jumped = True
        await self._legs.jump()
        self._since = time.monotonic() + _JUMP - self._patience
        return True


def sticks(person: Seen) -> tuple[float, float]:
    """Forward and aside."""
    aside = abs(person.side)
    turn = math.copysign(min(1.0, _HALF + aside * _TURN), person.side)
    ahead = _SLOWLY if person.metres < _SOFT else 1.0
    return (ahead if aside < _ASIDE else 0.0), (turn if aside > _STRAIGHT else 0.0)
