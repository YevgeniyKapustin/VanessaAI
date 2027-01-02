"""Where she stands, and from there: directions, and how long ago, in words."""

from __future__ import annotations

import math
from dataclasses import dataclass

_MINUTE, _HOUR = 60, 3600
# Up to so many seconds it is "a moment ago", and up to so many they are counted.
_JUST, _SECONDS = 5, 90
# Up to so many degrees aside.
_BEFORE, _HALF, _BESIDE, _BEHIND = 25.0, 65.0, 115.0, 155.0

# Metres from where her body stood at first: to the right of it and ahead.
type Spot = tuple[float, float]


@dataclass(frozen=True, slots=True)
class Stand:
    """How far round her body is turned, in degrees to the right, and where it is."""

    heading: float = 0.0
    place: Spot = (0.0, 0.0)

    def ahead(self, metres: float) -> Spot:
        to = math.radians(self.heading)
        right, ahead = self.place
        return right + metres * math.sin(to), ahead + metres * math.cos(to)

    def to(self, spot: Spot) -> tuple[float, float]:
        """Degrees to her right, and metres."""
        right, ahead = spot[0] - self.place[0], spot[1] - self.place[1]
        to = math.degrees(math.atan2(right, ahead)) - self.heading
        return around(to), math.hypot(right, ahead)


@dataclass(frozen=True, slots=True)
class Shift:
    """A map laid another way: turned to the right about a spot, which goes to another."""

    degrees: float = 0.0
    about: Spot = (0.0, 0.0)
    goes_to: Spot = (0.0, 0.0)

    @classmethod
    def between(cls, one: Stand, other: Stand) -> Shift:
        """The one that brings her from the first to the second."""
        return cls(other.heading - one.heading, one.place, other.place)

    def spot(self, spot: Spot) -> Spot:
        by = math.radians(self.degrees)
        right, ahead = spot[0] - self.about[0], spot[1] - self.about[1]
        return (
            self.goes_to[0] + right * math.cos(by) + ahead * math.sin(by),
            self.goes_to[1] - right * math.sin(by) + ahead * math.cos(by),
        )

    def stand(self, stand: Stand) -> Stand:
        return Stand(stand.heading + self.degrees, self.spot(stand.place))


def around(degrees: float) -> float:
    """The same direction, by the shorter way round."""
    return (degrees + 180.0) % 360.0 - 180.0


def side(degrees: float) -> str:
    """``degrees``: to her right, below zero to her left."""
    degrees = around(degrees)
    far, hand = abs(degrees), "right" if degrees > 0 else "left"
    if far <= _BEFORE:
        return "right before you"
    if far <= _HALF:
        return f"before you, to the {hand}"
    if far <= _BESIDE:
        return f"to your {hand}"
    return f"behind you, to the {hand}" if far <= _BEHIND else "behind you"


def ago(seconds: float) -> str:
    if seconds < _JUST:
        return "a moment ago"
    if seconds < _SECONDS:
        return f"{seconds:.0f} seconds ago"
    if seconds < _SECONDS * _MINUTE:
        return f"{seconds / _MINUTE:.0f} minutes ago"
    return f"{seconds / _HOUR:.0f} hours ago"
