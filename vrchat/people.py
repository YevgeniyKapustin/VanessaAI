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
# The ground: no part of it brighter, and of one plate no dot farther off its colour; close
# to the letters they shine on it a little.
_DARK, _GROUND_OFF, _SHINE = 70, 6, 10
# A dot of a letter has the ground so far over it and under it, by the size. It is flat
# there: the next dot is no farther off than this, as on no leaf and no shadow.
_BEYOND, _FLAT = (3, 5, 8, 12, 17, 23), 4
# Fewer yellow dots than this on the ground are no name.
_LEAST = 12
# A name has no gap wider than this, of the height of the picture: what is further is a
# lamp or a letter of something else. Places as large are looked through, the fullest first.
_GAP, _PLACES = 1 / 20, 20
# The plate is measured where no letter is in the way, also so far past the last one.
_PAST = 14
# It is so many times higher than the letters: what is lower is no plate, what is higher a
# board with writing.
_HIGHER = (1.5, 5.0)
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
class _Dots:
    """Yellow ones with the ground of a plate over and under them, and its colour."""

    rows: np.ndarray
    columns: np.ndarray
    ground: np.ndarray

    def only(self, which: np.ndarray) -> _Dots:
        return _Dots(self.rows[which], self.columns[which], self.ground[which])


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
    found = (_plate(dots, name) for name in _names(_letters(dots), high * _GAP))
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


def _letters(dots: np.ndarray) -> _Dots:
    rows, columns = np.nonzero(_yellow(dots))
    over, under = (_ground(dots, rows, columns, way) for way in (-1, 1))
    # Nowhere ground is NaN, and that is like nothing.
    alike = (np.abs(over - under) <= _GROUND_OFF).all(1)
    return _Dots(rows, columns, over).only(alike)


def _ground(
    dots: np.ndarray, rows: np.ndarray, columns: np.ndarray, way: int
) -> np.ndarray:
    """The colour of the nearest ground on that side of each dot."""
    found = np.full((len(rows), 3), np.nan, np.float32)
    last = len(dots) - 1
    for step in reversed(_BEYOND):
        here = dots[np.clip(rows + way * step, 0, last), columns].astype(np.int16)
        beyond = dots[np.clip(rows + way * (step + 1), 0, last), columns]
        flat = (here.max(1) < _DARK) & (np.abs(here - beyond) <= _FLAT).all(1)
        found[flat] = here[flat]
    return found


def _names(letters: _Dots, gap: float) -> Iterator[_Dots]:
    """The dots of each thing that may be a name."""
    for _ in range(_PLACES):
        if len(letters.rows) < _LEAST:
            return
        here = _fullest(letters, gap)
        if np.count_nonzero(here) >= _LEAST:
            yield letters.only(here)
        letters = letters.only(~here)


def _fullest(letters: _Dots, gap: float) -> np.ndarray:
    """Where the most of them are, all on one line and on one ground."""
    rows, columns = letters.rows, letters.columns
    cells = (rows // gap) * 1e4 + columns // gap
    _, which, count = np.unique(cells, return_inverse=True, return_counts=True)
    fullest = which == np.argmax(count)
    colour = np.median(letters.ground[fullest], 0)
    one = (np.abs(letters.ground - colour) <= _GROUND_OFF).all(1)
    if not (one & fullest).any():
        return fullest
    line = one & (np.abs(rows - np.median(rows[one & fullest])) < gap)
    first, last = _name(columns[line], np.median(columns[one & fullest]), gap)
    return line & (columns >= first) & (columns <= last)


def _plate(dots: np.ndarray, name: _Dots) -> _Plate | None:
    """None when it is yellow on the dark, but no plate."""
    colour = np.median(name.ground, 0)
    off = np.abs(dots - colour).max(2)
    # What is right behind the plate may be nearly of its colour, so first the strict way.
    grounds = (_bounded(off <= most, name) for most in (_GROUND_OFF, _SHINE))
    return next(filter(None, grounds), None)


def _bounded(ground: np.ndarray, name: _Dots) -> _Plate | None:
    """The plate round the name, if that ground has its height and its width."""
    first, last = int(name.columns.min()), int(name.columns.max())
    row = int(np.median(name.rows))
    top, bottom = (int(one) for one in np.percentile(name.rows, (3, 97)))
    size = max(_run(line, row) for line in ground[:, first : last + _PAST].T)
    least, most = _HIGHER
    plate = _Plate(row, first, last, size)
    fits = least < size / (bottom - top + 1) < most and _is_wide(ground, plate)
    return plate if fits else None


def _is_wide(ground: np.ndarray, plate: _Plate) -> bool:
    middle, half = (plate.first + plate.last) // 2, int(plate.size * _WIDER / 2)
    high = int(plate.size * _INSIDE)
    rows = slice(max(0, plate.row - high), plate.row + high)
    filled = np.sort(ground[rows, max(0, middle - half) : middle + half].mean(1))
    return bool(filled[-_ROWS:].mean() > _NEARLY)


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
