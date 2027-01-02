"""Where she goes on to look for a thing that is nowhere round her: to where she has not
been yet and where nothing she feels is in the way."""

from __future__ import annotations

import math

from ..cortex.bearings import Spot, Stand
from ..hippocampus.floor import Floor

# So far at once, and one way for each so many degrees.
_LEG, _EACH = 7.0, 30


def onward(here: Stand, floor: Floor) -> Spot:
    """Straight on, when one way is as good as another."""
    ways = [
        Stand(here.heading + side, here.place).ahead(_LEG)
        for side in range(0, 360, _EACH)
    ]
    free = [spot for spot in ways if not floor.hides(here.place, spot)]
    return max(free or ways, key=lambda spot: _new(spot, floor))


def _new(spot: Spot, floor: Floor) -> float:
    """How far it is from all she has walked over: there she has looked already."""
    return round(min((math.dist(spot, old) for old in floor.trod), default=0.0))
