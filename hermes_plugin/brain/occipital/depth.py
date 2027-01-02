"""How far a thing is that she sees.

How low it stands before her eyes tells it, as it does for a person who knows their own
height. The nearer, the surer.
"""

from __future__ import annotations

import math

from ...spinal_cord.body import Picture
from ..cortex.bearings import Stand

# Of the width and the height of a picture, from 0 to 1, from the left and the top.
type Point = tuple[float, float]

# Nothing on the floor is farther for her, and less than so low it is as far as that.
FARTHEST, _LEVEL = 12.0, 0.05
# So low in the picture it is at her feet: she sees no floor nearer, only that it is about
# so far, give or take.
_AT_HER_FEET, _CLOSE, _GIVE = 0.97, 1.0, 0.7
# How far off her eyes are: always so much, and so much for each metre, squared.
_ALWAYS, _GROWS = 0.2, 0.02


def depth(picture: Picture, point: Point) -> tuple[Stand, float]:
    """Which way it is, as if she stood turned to it, and metres to it."""
    x, y = point
    far = 0.5 / math.tan(math.radians(picture.sight / 2))
    right, down, up = (x - 0.5) * picture.wide, y - 0.5, math.radians(picture.up)
    ahead = far * math.cos(up) + down * math.sin(up)
    below = down * math.cos(up) - far * math.sin(up)
    side, stand = math.degrees(math.atan2(right, ahead)), picture.stand
    to = Stand(stand.heading + side, stand.place)
    if y > _AT_HER_FEET:
        return to, _CLOSE
    along = picture.height * math.hypot(ahead, right)
    return to, min(FARTHEST, along / below if below > _LEVEL else FARTHEST)


def rough(metres: float, point: Point) -> float:
    """By how many metres she may be wrong about it."""
    return _GIVE if point[1] > _AT_HER_FEET else _ALWAYS + _GROWS * metres**2
