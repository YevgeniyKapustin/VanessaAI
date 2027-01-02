"""People before her, also those with no name above them in sight: by what a person looks
like. Who it is this does not tell, and one on a poster or in a mirror is a figure too."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, replace

import numpy as np
from PIL import Image

from vrchat.model import opened

_SIZE = (960, 544)
# So sure the model has to be, and two boxes that share so much are one person.
_SURE, _SAME = 0.32, 0.6
# The face is so far down the figure, and its middle is between these parts of it.
_FACE, _MIDDLE, _ACROSS = 0.08, (0.2, 0.6), (0.35, 0.65)
# So near to the upper edge of the picture the head is cut off.
_EDGE = 0.01
# Looking closer she leaves so much of that part over the spot.
_ABOVE = 0.15


@dataclass(frozen=True)
class Figure:
    """A box round somebody, in parts of the width and of the height of the picture."""

    left: float
    top: float
    right: float
    bottom: float

    @property
    def middle(self) -> float:
        return (self.left + self.right) / 2

    @property
    def face(self) -> float:
        """How far from the top of the picture; above it when the head is cut off."""
        down = self.top + _FACE * (self.bottom - self.top)
        return down if self.top > _EDGE else -_FACE

    def body(self, high: int, wide: int) -> tuple[slice, slice]:
        """The rows and columns where there is nothing but them."""
        rows = self._part(self.top, self.bottom, _MIDDLE, high)
        return rows, self._part(self.left, self.right, _ACROSS, wide)

    @staticmethod
    def _part(
        first: float, last: float, part: tuple[float, float], whole: int
    ) -> slice:
        begins, ends = (int((first + (last - first) * at) * whole) for at in part)
        return slice(begins, max(begins + 1, ends))

    def shares(self, other: Figure) -> float:
        wide = min(self.right, other.right) - max(self.left, other.left)
        high = min(self.bottom, other.bottom) - max(self.top, other.top)
        both = max(0.0, wide) * max(0.0, high)
        return both / (self._area() + other._area() - both)

    def _area(self) -> float:
        return (self.right - self.left) * (self.bottom - self.top)


class Figures:
    def __init__(self) -> None:
        self._model = opened("people", _SIZE)

    def see(self, picture: Image.Image) -> list[Figure]:
        """The surest first."""
        if self._model is None:
            return []
        boxes = self._model.see(picture)[0].T
        boxes = boxes[boxes[:, 4] > _SURE]
        return list(_apart(boxes[np.argsort(-boxes[:, 4])]))

    def closer(self, picture: Image.Image, middle: float, top: float) -> list[Figure]:
        """Only what is round there and below, at its full size: somebody far off is too
        small in the whole picture. Parts of its width and of its height."""
        (wide, high), (across, down) = picture.size, _SIZE
        left = max(0, min(wide - across, int(middle * wide - across / 2)))
        over = max(0, min(high - down, int(top * high - down * _ABOVE)))
        part = picture.crop((left, over, left + across, over + down))
        return [
            replace(
                one,
                left=(left + one.left * across) / wide,
                right=(left + one.right * across) / wide,
                top=(over + one.top * down) / high,
                bottom=(over + one.bottom * down) / high,
            )
            for one in self.see(part)
        ]


def _apart(boxes: np.ndarray) -> Iterator[Figure]:
    known: list[Figure] = []
    wide, high = _SIZE
    for x, y, width, height in boxes[:, :4]:
        sides = np.array((x - width / 2, y - height / 2, x + width / 2, y + height / 2))
        edges = np.clip(sides / (wide, high, wide, high), 0.0, 1.0)
        one = Figure(*(float(edge) for edge in edges))
        if all(one.shares(other) < _SAME for other in known):
            known.append(one)
            yield one
