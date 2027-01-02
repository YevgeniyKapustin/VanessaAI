"""Dots that hang together, as one patch each."""

from __future__ import annotations

import numpy as np


def patches(dots: np.ndarray) -> list[np.ndarray]:
    """A box round each: left, top, right, bottom."""
    found = _Patches()
    for row in np.flatnonzero(dots.any(1)):
        line = np.concatenate(([0], dots[row].astype(np.int8), [0]))
        edges = np.flatnonzero(np.diff(line))
        found.add(int(row), [(int(a), int(b)) for a, b in edges.reshape(-1, 2)])
    return [np.array(box, np.float32) for box in found.boxes.values()]


class _Patches:
    def __init__(self) -> None:
        self.boxes: dict[int, tuple[int, int, int, int]] = {}
        # The stretches of the last row, each with the patch it is of.
        self._above: list[tuple[int, int, int]] = []
        self._row, self._count = -1, 0

    def add(self, row: int, stretches: list[tuple[int, int]]) -> None:
        if row != self._row + 1:
            self._above = []
        self._row = row
        here: list[tuple[int, int, int]] = []
        for left, right in stretches:
            touched = {one for a, b, one in self._above if a < right and left < b}
            here.append((left, right, self._join(touched, (left, row, right, row + 1))))
            self._above = [
                (a, b, here[-1][2] if one in touched else one)
                for a, b, one in self._above
            ]
            here = [
                (a, b, here[-1][2] if one in touched else one) for a, b, one in here
            ]
        self._above = here

    def _join(self, touched: set[int], box: tuple[int, int, int, int]) -> int:
        """Of all it touches one patch is made; its number."""
        lefts, tops, rights, bottoms = zip(
            box, *(self.boxes.pop(one) for one in touched), strict=True
        )
        self._count += 1
        self.boxes[self._count] = (min(lefts), min(tops), max(rights), max(bottoms))
        return self._count
