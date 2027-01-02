"""Small things a body does by itself: an urge gathers with time."""

from __future__ import annotations

import time
from random import SystemRandom

# How uneven the time between two of them is.
_UNEVEN = (0.4, 1.6)
_CHANCE = SystemRandom()


class Urge:
    """Never twice at once and never none for long."""

    def __init__(self, every: float) -> None:
        """``every``: so many seconds on the average."""
        self._every = every
        self._ripe = 0.0
        self._gather()

    def comes(self) -> bool:
        if time.monotonic() < self._ripe:
            return False
        self._gather()
        return True

    def _gather(self) -> None:
        self._ripe = time.monotonic() + self._every * _CHANCE.uniform(*_UNEVEN)
