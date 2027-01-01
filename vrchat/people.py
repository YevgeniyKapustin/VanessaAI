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
_GROUND, _GROUND_OFF = np.array((15, 15, 25)), 6
_LETTERS, _LETTERS_OFF = np.array((235, 185, 10)), 45
# A dot of a letter has the ground so far to its left and to its right, by the size.
_BESIDE = (1, 2, 4, 8, 14)
# Fewer yellow dots than this on the ground are no name.
_LEAST = 12
# The plate is measured beside its last letter, at the best of so many columns.
_ENDS = range(2, 14)
# The height of the picture is so many degrees of her sight.
_SIGHT = 60.0


@dataclass(frozen=True)
class Person:
    # Degrees to the right of where she looks.
    side: float
    # The height of the plate, of the height of the picture: the nearer, the larger.
    size: float


def friend(picture: Image.Image) -> Person | None:
    """The nearest one; None when no friend is before her."""
    dots = np.asarray(picture.convert("RGB"), np.int16)
    ground = _like(dots, _GROUND, _GROUND_OFF)
    letters = _like(dots, _LETTERS, _LETTERS_OFF) & _beside(ground)
    rows, columns = np.nonzero(letters)
    if len(rows) < _LEAST:
        return None
    row, column = int(np.median(rows)), int(np.median(columns))
    near = np.abs(rows - row) < len(dots) / 20
    last, edge = int(columns[near].max()), ground.shape[1] - 1
    size = max(_run(ground[:, min(last + more, edge)], row) for more in _ENDS)
    return Person(_angle(column, dots.shape[1], dots.shape[0]), size / len(dots))


def _like(dots: np.ndarray, colour: np.ndarray, off: int) -> np.ndarray:
    return (np.abs(dots - colour) <= off).all(axis=2)


def _beside(ground: np.ndarray) -> np.ndarray:
    """Dots with the ground of a plate on both sides of them."""
    left, right = np.zeros_like(ground), np.zeros_like(ground)
    for step in _BESIDE:
        left[:, step:] |= ground[:, :-step]
        right[:, :-step] |= ground[:, step:]
    return left & right


def _run(line: np.ndarray, middle: int) -> int:
    """How long the ground goes on, up and down from the middle."""
    gaps = np.flatnonzero(~line)
    above, below = gaps[gaps <= middle], gaps[gaps >= middle]
    top = above[-1] if len(above) else -1
    bottom = below[0] if len(below) else len(line)
    return int(max(0, bottom - top - 1))


def _angle(column: int, width: int, height: int) -> float:
    far = height / 2 / math.tan(math.radians(_SIGHT / 2))
    return math.degrees(math.atan((column - width / 2) / far))
