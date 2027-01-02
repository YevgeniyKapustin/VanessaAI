"""Spots on the floor of her map: one for each small square, found at once."""

from __future__ import annotations

import math
from collections.abc import Iterable, Iterator

from ..cortex.bearings import Shift, Spot

type _Square = tuple[int, int]


class Ground:
    def __init__(self, side: float, most: int, spots: Iterable[Spot] = ()) -> None:
        """``side`` of a square in metres; the oldest spots go above ``most``."""
        self._side = side
        self._most = most
        self._spots: dict[_Square, Spot] = {}
        for spot in spots:
            self.add(spot)

    def __iter__(self) -> Iterator[Spot]:
        return iter(tuple(self._spots.values()))

    def __len__(self) -> int:
        return len(self._spots)

    def __contains__(self, spot: Spot) -> bool:
        """She knows this square."""
        return self._square(spot) in self._spots

    def add(self, spot: Spot) -> None:
        self._spots.setdefault(self._square(spot), spot)
        if len(self._spots) > self._most:
            del self._spots[next(iter(self._spots))]

    def drop(self, spot: Spot, within: float) -> None:
        """What lies so near to it is there no more."""
        right, ahead = self._square(spot)
        far = math.ceil(within / self._side)
        for x in range(right - far, right + far + 1):
            for y in range(ahead - far, ahead + far + 1):
                known = self._spots.get((x, y))
                if known and math.dist(known, spot) <= within:
                    del self._spots[x, y]

    def lay(self, shift: Shift) -> None:
        spots = [shift.spot(spot) for spot in self]
        self._spots.clear()
        for spot in spots:
            self.add(spot)

    def _square(self, spot: Spot) -> _Square:
        return round(spot[0] / self._side), round(spot[1] / self._side)
