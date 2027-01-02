"""Who is before her: VRChat hangs a plate with a name above every head.

The plate has the same colours in any light, and the name of a friend is yellow on it. So
her eyes find a friend by themselves, with no model: where to turn and how far to go.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from PIL import Image

# The ground of the plate and the letters of a friend's name, and how far off they may be.
_GROUND, _GROUND_OFF = (15, 15, 25), 6
_LETTERS, _LETTERS_OFF = (235, 185, 10), 45
# A dot of a letter has the ground so far to its left and to its right, by the size.
_BESIDE = (1, 2, 4, 8, 14)
# Fewer yellow dots than this on the ground are no name.
_LEAST = 12
# A name has no gap wider than this, of the height of the picture: what is further is a
# lamp or a letter of something else.
_GAP = 1 / 20
# The plate is measured where no letter is in the way, also so far past the last one.
_PAST = 14
# The height of the picture is so many degrees of her sight.
_SIGHT = 60.0


@dataclass(frozen=True)
class Person:
    # Degrees to the right of where she looks.
    side: float
    # The height of the plate, of the height of the picture: the nearer, the larger.
    size: float
    # Degrees the plate is above where she looks.
    above: float


def friend(picture: Image.Image) -> Person | None:
    """The nearest one; None when no friend is before her."""
    dots = np.asarray(picture.convert("RGB"))
    yellow = _like(dots, _LETTERS, _LETTERS_OFF)
    if np.count_nonzero(yellow) < _LEAST:
        return None
    ground = _like(dots, _GROUND, _GROUND_OFF)
    rows, columns = np.nonzero(yellow & _beside(ground))
    if len(rows) < _LEAST:
        return None
    row, gap = int(np.median(rows)), len(dots) * _GAP
    first, last = _name(columns[np.abs(rows - row) < gap], gap)
    size = max(_run(line, row) for line in ground[:, first : last + _PAST].T)
    if not size:
        return None
    high, wide = dots.shape[:2]
    return Person(
        side=_angle((first + last) / 2 - wide / 2, high),
        size=size / high,
        above=_angle(high / 2 - row, high),
    )


def _like(dots: np.ndarray, colour: tuple[int, ...], off: int) -> np.ndarray:
    alike = np.ones(dots.shape[:2], bool)
    for part, usual in enumerate(colour):
        least, most = max(0, usual - off), min(255, usual + off)
        alike &= (dots[..., part] >= least) & (dots[..., part] <= most)
    return alike


def _beside(ground: np.ndarray) -> np.ndarray:
    """Dots with the ground of a plate on both sides of them."""
    left, right = np.zeros_like(ground), np.zeros_like(ground)
    for step in _BESIDE:
        left[:, step:] |= ground[:, :-step]
        right[:, :-step] |= ground[:, step:]
    return left & right


def _name(columns: np.ndarray, gap: float) -> tuple[int, int]:
    """Its first and its last column: of all groups the one with the most dots."""
    ordered = np.sort(columns)
    groups = np.split(ordered, np.flatnonzero(np.diff(ordered) > gap) + 1)
    name = max(groups, key=len)
    return int(name[0]), int(name[-1])


def _run(line: np.ndarray, middle: int) -> int:
    """How long the ground goes on, up and down from the middle."""
    gaps = np.flatnonzero(~line)
    above, below = gaps[gaps <= middle], gaps[gaps >= middle]
    top = above[-1] if len(above) else -1
    bottom = below[0] if len(below) else len(line)
    return int(max(0, bottom - top - 1))


def _angle(off: float, height: int) -> float:
    """Of a dot so far off the middle of the picture."""
    far = height / 2 / math.tan(math.radians(_SIGHT / 2))
    return math.degrees(math.atan(off / far))
