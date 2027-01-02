"""She is in a world she has been in before: which way it lies round her now.

Her steps begin anew each time, so the map she has kept is turned no one knows how. A few
things that stand to each other as she remembers it tell her, as they do a person.
"""

from __future__ import annotations

import math
from collections.abc import Iterator
from itertools import permutations

from ..cortex.bearings import Shift, Spot, Stand
from .landmark import Thing
from .world import World

# A thing is where the map has it within so many metres.
_FITS = 1.5
# Two things tell a direction if they are so far apart, and as far as on the map: so many
# times, more or less.
_APART, _ALIKE = 2.0, 1.35
# So much speaks for a way the map may lie: a thing is one, and so is where she came in.
_ENOUGH, _GUESSED = 3, 1
# And so many of the things she sees that are on the map must stand where it has them.
_OF_ALL = 0.7
# Two ways that put her so near to each other are the same one.
_THE_SAME = 2.0


def recognised(known: World, now: World) -> Shift | None:
    """How to lay the map she has kept; None: she does not know it yet."""
    here = (now.stand or Stand()).place
    ways = sorted(_ways(known, now), key=lambda way: -way[0])
    most, best = ways[0]
    kinds = {thing.kind for thing in known.things}
    both = sum(thing.kind in kinds for thing in now.things)
    if most < max(_ENOUGH, _OF_ALL * both):
        return None
    back = _back(best)
    # Another way fits as well: she would only be guessing.
    for votes, way in ways:
        if votes == most and math.dist(way.spot(back.spot(here)), here) > _THE_SAME:
            return None
    return best


def _ways(known: World, now: World) -> Iterator[tuple[int, Shift]]:
    for shift in _guesses(known, now):
        yield _votes(known, now, shift) + _GUESSED, shift
    for shift in _by_pairs(known.things, now.things):
        yield _votes(known, now, shift), shift


def _guesses(known: World, now: World) -> Iterator[Shift]:
    """She has come in by the same door, has not left at all, or only lost her body."""
    yield Shift()
    for one, other in ((known.entry, now.entry), (known.stand, now.entry)):
        if one and other:
            yield Shift.between(one, other)


def _by_pairs(known: list[Thing], now: list[Thing]) -> Iterator[Shift]:
    """Each two things she sees, laid on each two of the same kinds on the map."""
    for one, other in permutations(now, 2):
        length = math.dist(one.spot, other.spot)
        if length >= _APART and one.kind <= other.kind:
            to = _line(one.spot, other.spot)
            for first, second in _alike(known, one.kind, other.kind, length):
                yield Shift.between(_line(first, second), to)


def _alike(
    things: list[Thing], one: str, other: str, length: float
) -> Iterator[tuple[Spot, Spot]]:
    for first, second in permutations(things, 2):
        far = math.dist(first.spot, second.spot)
        kinds = (first.kind, second.kind) == (one, other)
        if kinds and 1 / _ALIKE < far / length < _ALIKE:
            yield first.spot, second.spot


def _line(one: Spot, other: Spot) -> Stand:
    """Between two spots, turned from the first to the second."""
    middle = ((one[0] + other[0]) / 2, (one[1] + other[1]) / 2)
    heading = math.degrees(math.atan2(other[0] - one[0], other[1] - one[1]))
    return Stand(heading, middle)


def _votes(known: World, now: World, shift: Shift) -> int:
    """How many things stand where the map has them then, each counted once."""
    laid = [(thing.kind, shift.spot(thing.spot)) for thing in known.things]
    votes = 0
    for thing in now.things:
        fits = (
            one
            for one in laid
            if one[0] == thing.kind and math.dist(one[1], thing.spot) < _FITS
        )
        if one := next(fits, None):
            laid.remove(one)
            votes += 1
    return votes


def _back(shift: Shift) -> Shift:
    return Shift(-shift.degrees, shift.goes_to, shift.about)
