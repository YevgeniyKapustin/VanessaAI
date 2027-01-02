"""One thing on the map in her head."""

from __future__ import annotations

import math
import re
from collections.abc import Iterable
from dataclasses import dataclass, field

from ..cortex.bearings import Shift, Spot, Stand, around
from ..occipital.things import Sighting
from .fading import held
from .forgetting import comes
from .stems import stem, words

# No thing is known better than to so many metres: it may be moved.
_SURE = 0.25
# The same thing is not farther from where she has it: always, and by how unsure she is.
_SAME, _UNSURE = 1.2, 2.0
# She sees from about the same spot as before: metres and degrees.
_HERE, _THERE = 1.5, 30.0
_VIEWS = 4
# What she has had only a glimpse of she keeps for hours, not for weeks: it may have been
# nothing.
_GLIMPSE = 0.02
# The word for what a thing is like, not for what it is; but «здание» is a thing.
_LIKE = re.compile("(?:[ыио]й|[ая]я|[ое]е|[ыи]е)$")
_STILL_THING = re.compile("[аеи]ние$")


@dataclass(slots=True)
class Thing:
    name: str
    spot: Spot
    rough: float
    at: float
    seen: int = 1
    missed: int = 0
    # How she stood when she saw it.
    views: list[Stand] = field(default_factory=list)

    @property
    def kind(self) -> str:
        return kind(self.name)

    def held(self, now: float) -> float:
        return held(now - self.at, self.seen if self.seen > 1 else _GLIMPSE)

    def comes(self, now: float) -> bool:
        """She has it in mind without seeing it."""
        return comes(self.held(now))

    def again(self, seen: Sighting, stand: Stand, now: float) -> None:
        """The surer of the two weighs more."""
        share = self.rough**2 / (self.rough**2 + seen.rough**2)
        self.spot = (
            self.spot[0] + share * (seen.spot[0] - self.spot[0]),
            self.spot[1] + share * (seen.spot[1] - self.spot[1]),
        )
        self.rough = max(_SURE, self.rough * math.sqrt(1 - share))
        self.at, self.seen, self.missed = now, self.seen + 1, 0
        self.views = [*self.views, stand][-_VIEWS:]

    def joins(self, other: Thing) -> None:
        """The other one was this one too."""
        seen = self.seen + other.seen
        views, at = [*other.views, *self.views], max(self.at, other.at)
        self.again(Sighting(other.name, other.spot, other.rough), views[-1], at)
        self.seen, self.views = seen, views[-_VIEWS:]

    def lay(self, shift: Shift) -> None:
        self.spot = shift.spot(self.spot)
        self.views = [shift.stand(view) for view in self.views]

    def is_seen_from(self, stand: Stand) -> bool:
        """She saw it from about here."""
        return any(_is_here(view, stand) for view in self.views)


def kind(name: str) -> str:
    """Its noun: the rest of a name comes now so and now otherwise."""
    said = words(name)
    nouns = (w for w in said if _STILL_THING.search(w) or not _LIKE.search(w))
    return stem(next(nouns, next(iter(said), "")))


def without_doubles(things: list[Thing]) -> list[Thing]:
    """A thing that has come on her map twice is one again. Two that she has seen at one
    look are two."""
    left: list[Thing] = []
    for thing in sorted(things, key=lambda thing: -thing.seen):
        one = next((one for one in left if _is_double(one, thing)), None)
        if one is None:
            left.append(thing)
        else:
            one.joins(thing)
    return left


def _is_double(one: Thing, other: Thing) -> bool:
    near = math.dist(one.spot, other.spot) < _SAME + one.rough + other.rough
    return near and one.kind == other.kind and not set(one.views) & set(other.views)


def known_again(
    things: list[Thing], seen: Iterable[Sighting], unsure: float
) -> list[tuple[Thing, Sighting]]:
    """Each sighting with the nearest thing of its kind that no other was taken for.
    ``unsure``: by how many metres she may be wrong about herself."""
    left, pairs = list(things), []
    for one in seen:
        same = [thing for thing in left if _is_same(thing, one, unsure)]
        if same:
            nearest = min(same, key=lambda thing: math.dist(thing.spot, one.spot))
            left = [thing for thing in left if thing is not nearest]
            pairs.append((nearest, one))
    return pairs


def _is_same(thing: Thing, one: Sighting, unsure: float) -> bool:
    off = _SAME + _UNSURE * (thing.rough + one.rough + unsure)
    return thing.kind == kind(one.name) and math.dist(thing.spot, one.spot) < off


def _is_here(view: Stand, stand: Stand) -> bool:
    turned = abs(around(view.heading - stand.heading))
    return turned < _THERE and math.dist(view.place, stand.place) < _HERE
