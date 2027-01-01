"""When a thought comes by itself: never two at once and never none for long.

The chance grows with the time since the last one, as the drive of a bored person
does, and falls with how tired she is. No model is asked for it.
"""

from __future__ import annotations

import math
import random

# About how long the mind of a person at rest goes before something comes to it.
_TAU = 2 * 3600.0
# With nothing done she is more bored by one step in this time, up to three in all.
_GROWS, _MOST = 4 * 3600.0, 3.0


def level(idle: float) -> float:
    """How bored she is, 1 to 3, ``idle`` seconds after she last did something."""
    return min(_MOST, 1 + idle / _GROWS)


def comes(since: float, idle: float, alertness: float, beat: float) -> bool:
    """``since``: seconds after her last thought, turn or word; ``idle``: after she
    last did or said something; ``beat``: the seconds this chance is for."""
    hazard = 2 * since * level(idle) ** 2 / _TAU**2
    return random.random() < alertness * (1 - math.exp(-hazard * beat))  # noqa: S311


def at_it(since: float, alertness: float, beat: float) -> bool:
    """What she is at comes back to her as strongly as the worst boredom."""
    return comes(since, _MOST * _GROWS, alertness, beat)
