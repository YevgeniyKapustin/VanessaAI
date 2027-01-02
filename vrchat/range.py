"""How far somebody is, by the plate above their head.

Near by only its height above her eyes tells: the game keeps its size about the same, and
what shines through the plate spoils the measure. Far away the size does.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from vrchat.people import Person

# The size of the plate a metre away, were it a real thing, and below which it is far.
_PLATE, _FAR = 0.22, 0.033
# It hangs so many metres above the floor, over somebody of a usual height. No farther than
# so from her own eyes it tells nothing by its height.
_HANGS, _LEVEL = 2.0, 0.2
# And so many above their own eyes.
_FACE = 0.64
# Lower than this by its height, and not small: somewhere on the way.
_LOWEST, _SOMEWHERE = 4.5, 6.5


@dataclass(frozen=True)
class Seen:
    # Degrees to the right of where she looks, and of their name above it.
    side: float
    above: float
    metres: float


def metres(person: Person, tilt: float, eyes: float) -> float:
    """``tilt``: how far up her head is, in degrees; ``eyes``: how high hers are."""
    above = _HANGS - eyes
    if person.size < _FAR or abs(above) < _LEVEL:
        return _PLATE / person.size
    high = math.copysign(1.0, above) * (person.above + tilt)
    if high < _LOWEST:
        return _SOMEWHERE
    return abs(above) / math.tan(math.radians(high))


def face(metres: float) -> float:
    """So many degrees below the name their face is."""
    return math.degrees(math.atan(_FACE / metres))


def level(person: Person, eyes: float) -> float | None:
    """How far up her head must be for the plate to be there; only a far one tells."""
    if person.size >= _FAR:
        return None
    return (
        math.degrees(math.atan((_HANGS - eyes) * person.size / _PLATE)) - person.above
    )
