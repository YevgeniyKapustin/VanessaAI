"""She is in a world she has been in before: which way it lies round her now.

Her steps begin anew each time, so the map she has kept is turned no one knows how. A few
things that stand to each other as she remembers it tell her, as they do a person. It is a
short thought after each look: the whole gateway waits for it.
"""

from __future__ import annotations

import math
from collections.abc import Iterator
from itertools import combinations, islice, permutations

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
# Only what she saw last speaks for a way: by her own steps the rest stands askew by now. And
# so many ways she tries at most, by what there is least of first.
_LAST, _TRIES = 14, 600

# Where on the map the things of each kind stand.
type _Places = dict[str, list[Spot]]


def recognised(known: World, now: World) -> Shift | None:
    """How to lay the map she has kept; None: she does not know it yet."""
    here, places = (now.stand or Stand()).place, _places(known.things)
    seen = sorted(now.things, key=lambda thing: -thing.at)
    seen = [thing for thing in seen if thing.kind in places][:_LAST]
    guesses = ((way, _GUESSED) for way in _guesses(known, now))
    pairs = ((way, 0) for way in islice(_by_pairs(places, seen), _TRIES))
    ways = [
        (_votes(places, seen, _back(way)) + more, way)
        for way, more in (*guesses, *pairs)
    ]
    most, best = max(ways, key=lambda way: way[0])
    if most < max(_ENOUGH, _OF_ALL * len(seen)):
        return None
    back = _back(best)
    # Another way fits as well: she would only be guessing.
    for votes, way in ways:
        if votes == most and math.dist(way.spot(back.spot(here)), here) > _THE_SAME:
            return None
    return best


def _places(things: list[Thing]) -> _Places:
    places: _Places = {}
    for thing in things:
        places.setdefault(thing.kind, []).append(thing.spot)
    return places


def _guesses(known: World, now: World) -> Iterator[Shift]:
    """She has come in by the same door, has not left at all, or only lost her body."""
    yield Shift()
    for one, other in ((known.entry, now.entry), (known.stand, now.entry)):
        if one and other:
            yield Shift.between(one, other)


def _by_pairs(places: _Places, seen: list[Thing]) -> Iterator[Shift]:
    """Each two things she sees, laid on each two of the same kinds on the map."""
    rare = sorted(seen, key=lambda thing: len(places[thing.kind]))
    for one, other in combinations(rare, 2):
        length = math.dist(one.spot, other.spot)
        if length >= _APART:
            to = _line(one.spot, other.spot)
            for first, second in _alike(places, one.kind, other.kind, length):
                yield Shift.between(_line(first, second), to)


def _alike(
    places: _Places, one: str, other: str, length: float
) -> Iterator[tuple[Spot, Spot]]:
    if one == other:
        both = permutations(places[one], 2)
    else:
        both = ((first, second) for first in places[one] for second in places[other])
    for first, second in both:
        if 1 / _ALIKE < math.dist(first, second) / length < _ALIKE:
            yield first, second


def _line(one: Spot, other: Spot) -> Stand:
    """Between two spots, turned from the first to the second."""
    middle = ((one[0] + other[0]) / 2, (one[1] + other[1]) / 2)
    heading = math.degrees(math.atan2(other[0] - one[0], other[1] - one[1]))
    return Stand(heading, middle)


def _votes(places: _Places, seen: list[Thing], back: Shift) -> int:
    """How many things stand where the map has them then, each of its things counted once.
    ``back``: from her own steps to the map."""
    taken: set[Spot] = set()
    for thing in seen:
        spot = back.spot(thing.spot)
        fits = (
            one
            for one in places[thing.kind]
            if math.dist(one, spot) < _FITS and one not in taken
        )
        if one := next(fits, None):
            taken.add(one)
    return len(taken)


def _back(shift: Shift) -> Shift:
    return Shift(-shift.degrees, shift.goes_to, shift.about)
