"""Who is before her: VRChat hangs a plate with a name above every head.

The name of a friend is yellow on it, and the ground is dark and all of one colour. Which
yellow and which dark is another thing in every world: fog, evening and the filters of its
maker lie on the plate too. So she goes by what it is like and not by the colours
themselves, and finds a friend with no model: where to turn and how far to go.
"""

from __future__ import annotations

import math
from collections.abc import Iterator
from dataclasses import dataclass

import numpy as np
from PIL import Image

# Yellow: so bright a red at least, so much green of it, and no more blue of it than this.
_RED, _GREEN, _BLUE = 95, (0.66, 1.06), 0.42
# The ground: no part of it brighter, and of one plate no dot farther off its colour.
_DARK, _GROUND_OFF = 70, 6
# A dot of a letter has the ground so far to its left and to its right, by the size.
_BESIDE = (1, 2, 4, 8, 14)
# Fewer yellow dots than this on the ground are no name.
_LEAST = 12
# A name has no gap wider than this, of the height of the picture: what is further is a
# lamp or a letter of something else. Places as large are looked through, the fullest first.
_GAP, _PLACES = 1 / 20, 12
# The plate is measured where no letter is in the way, also so far past the last one.
_PAST = 14
# It is so many times higher than the letters: what is lower is no plate, what is higher a
# board with writing. And so much between the letters is the ground.
_HIGHER, _BETWEEN = (1.5, 5.0), 0.18
# And it is so many times wider than high at least: over or under the letters some rows are
# nearly all ground. So is no small picture with yellow in it.
_WIDER, _ROWS, _NEARLY = 1.8, 3, 0.88
# Those rows are no farther from the middle of the letters than so much of its height.
_INSIDE = 0.7
# The height of the picture is so many degrees of her sight.
SIGHT = 60.0


@dataclass(frozen=True)
class Person:
    # Degrees to the right of where she looks.
    side: float
    # The height of the plate, of the height of the picture: the nearer, the larger.
    size: float
    # Degrees the plate is above where she looks.
    above: float
    # As far as her eyes tell it by themselves; None: only the plate does.
    metres: float | None = None


@dataclass(frozen=True)
class _Plate:
    row: int
    # Of the name.
    first: int
    last: int
    size: int


def named(picture: Image.Image) -> list[Person]:
    """Every friend before her, the nearest first. Something yellow on a dark poster may be
    among them."""
    dots = np.asarray(picture.convert("RGB"))
    high, wide = dots.shape[:2]
    letters = _yellow(dots) & _beside(dots.max(2) < _DARK)
    found = (_plate(dots, *name) for name in _names(letters, high * _GAP))
    plates = sorted(filter(None, found), key=lambda one: -one.size)
    return [_person(plate, high, wide) for plate in plates]


def _person(plate: _Plate, high: int, wide: int) -> Person:
    return Person(
        side=_angle((plate.first + plate.last) / 2 - wide / 2, high),
        size=plate.size / high,
        above=_angle(high / 2 - plate.row, high),
    )


def _yellow(dots: np.ndarray) -> np.ndarray:
    red, green, blue = (dots[..., part].astype(np.float32) for part in range(3))
    least, most = _GREEN
    alike = (green > red * least) & (green < red * most) & (blue < red * _BLUE)
    return alike & (red > _RED)


def _names(letters: np.ndarray, gap: float) -> Iterator[tuple[np.ndarray, np.ndarray]]:
    """The dots of each thing that may be a name, their rows and their columns."""
    rows, columns = np.nonzero(letters)
    for _ in range(_PLACES):
        if len(rows) < _LEAST:
            return
        places, which, dots = np.unique(
            (rows // gap) * len(letters[0]) + columns // gap,
            return_inverse=True,
            return_counts=True,
        )
        fullest = which == np.argmax(dots) if len(places) else which
        row = np.median(rows[fullest])
        line = np.abs(rows - row) < gap
        first, last = _name(columns[line], np.median(columns[fullest]), gap)
        here = line & (columns >= first) & (columns <= last)
        if np.count_nonzero(here) >= _LEAST:
            yield rows[here], columns[here]
        rows, columns = rows[~here], columns[~here]


def _plate(dots: np.ndarray, rows: np.ndarray, columns: np.ndarray) -> _Plate | None:
    """None when it is yellow on the dark, but no plate."""
    row, first, last = int(np.median(rows)), int(columns.min()), int(columns.max())
    top, bottom = (int(one) for one in np.percentile(rows, (3, 97)))
    inside = dots[top : bottom + 1, first : last + 1].reshape(-1, 3)
    dark = inside[inside.max(1) < _DARK]
    colour = np.median(dark, 0) if len(dark) else np.zeros(3)
    between = np.count_nonzero(_near(inside, colour)) / len(inside)
    ground = _near(dots[:, first : last + _PAST], colour)
    size = max(_run(line, row) for line in ground.T)
    least, most = _HIGHER
    high = size / (bottom - top + 1)
    if between < _BETWEEN or not least < high < most:
        return None
    plate = _Plate(row, first, last, size)
    return plate if _is_wide(dots, plate, colour) else None


def _is_wide(dots: np.ndarray, plate: _Plate, colour: np.ndarray) -> bool:
    middle, half = (plate.first + plate.last) // 2, int(plate.size * _WIDER / 2)
    high = int(plate.size * _INSIDE)
    rows = slice(max(0, plate.row - high), plate.row + high)
    part = dots[rows, max(0, middle - half) : middle + half]
    filled = np.sort(_near(part, colour).mean(1))
    return bool(filled[-_ROWS:].mean() > _NEARLY)


def _near(dots: np.ndarray, colour: np.ndarray) -> np.ndarray:
    return (np.abs(dots - colour) <= _GROUND_OFF).all(-1)


def _beside(ground: np.ndarray) -> np.ndarray:
    """Dots with the ground of a plate on both sides of them."""
    left, right = np.zeros_like(ground), np.zeros_like(ground)
    for step in _BESIDE:
        left[:, step:] |= ground[:, :-step]
        right[:, :-step] |= ground[:, step:]
    return left & right


def _name(columns: np.ndarray, middle: float, gap: float) -> tuple[int, int]:
    """Its first and its last column: of all groups the one that is at ``middle``."""
    ordered = np.sort(columns)
    groups = np.split(ordered, np.flatnonzero(np.diff(ordered) > gap) + 1)
    name = min(groups, key=lambda one: np.abs(one - middle).min())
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
    far = height / 2 / math.tan(math.radians(SIGHT / 2))
    return math.degrees(math.atan(off / far))
