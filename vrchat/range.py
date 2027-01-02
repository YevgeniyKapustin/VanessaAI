"""How far somebody is, by the plate above their head.

Near by only its height above her eyes tells: the game keeps its size about the same, and
what shines through the plate spoils the measure. Far away the size does.
"""

from __future__ import annotations

import math

from vrchat.people import Person

# The size of the plate a metre away, were it a real thing, and below which it is far.
_PLATE, _FAR = 0.22, 0.033
# It hangs so many metres above her own eyes, when they are about as tall as she is.
_ABOVE = 0.54
# And so many above their own eyes.
_FACE = 0.64
# Lower than this by its height, and not small: somewhere on the way.
_LOWEST, _SOMEWHERE = 4.5, 6.5


def metres(person: Person, tilt: float) -> float:
    """``tilt``: how far up her head is, in degrees."""
    if person.size < _FAR:
        return _PLATE / person.size
    high = person.above + tilt
    if high < _LOWEST:
        return _SOMEWHERE
    return _ABOVE / math.tan(math.radians(high))


def face(metres: float) -> float:
    """So many degrees below the name their face is."""
    return math.degrees(math.atan(_FACE / metres))


def level(person: Person) -> float | None:
    """How far up her head must be for the plate to be there; only a far one tells."""
    if person.size >= _FAR:
        return None
    return math.degrees(math.atan(_ABOVE * person.size / _PLATE)) - person.above
