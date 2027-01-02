"""The world around her as she has it in her head: what stands where, where she has walked
and where something has held her.

It is kept in the metres of her own steps. Steps are counted a little wrong, as by any
person with their eyes shut, so every thing she knows again puts right both where it stands
and where she is herself: the whole map is laid anew to fit what she sees.
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass, field

from ..cortex.bearings import Shift, Spot, Stand, around
from ..occipital.things import Scene, Sighting
from .landmark import Thing, kind, known_again
from .stems import stems

# Her steps are off by so much of the way, and her turns by so much of the turn.
_OF_WAY, _OF_TURN = 0.06, 0.04
# Her eyes tell a side within so many degrees; of a thing nearer than this, not at all.
_ASIDE, _NEAR = 4.0, 1.5
# So many looks running have told her that it is not there any more.
_GONE = 2
# The spots she has walked over lie so far apart, and nothing holds her so near to them.
# Farther than so many metres at once she has not walked: the game has moved her.
_APART, _WIDE, _AT_ONCE = 0.5, 0.2, 4.0
# What holds her is so far before her, and so far to each side it goes on as a rule.
_BEFORE_HER, _GOES_ON = 0.5, 0.6
_THINGS, _SPOTS = 60, 600

type Pairs = list[tuple[Thing, Sighting]]


@dataclass(slots=True)
class World:
    name: str = ""
    things: list[Thing] = field(default_factory=list)
    trod: list[Spot] = field(default_factory=list)
    walls: list[Spot] = field(default_factory=list)
    # How she stood when she came, and how she stands now; None: not told yet.
    entry: Stand | None = None
    stand: Stand | None = None
    # By how much she may be wrong about herself: metres, and degrees.
    off: float = 0.0
    turned: float = 0.0

    def walked(self, stand: Stand) -> None:
        before, self.stand = self.stand or stand, stand
        self.entry = self.entry or stand
        gone = math.dist(before.place, stand.place)
        self.off += _OF_WAY * gone
        self.turned += _OF_TURN * abs(stand.heading - before.heading)
        if 0 < gone < _AT_ONCE:
            steps = math.ceil(gone / _APART)
            way = Stand(before.to(stand.place)[0] + before.heading, before.place)
            for step in range(steps + 1):
                self._tread(way.ahead(gone * step / steps))

    def _tread(self, spot: Spot) -> None:
        self.walls = [wall for wall in self.walls if math.dist(wall, spot) > _WIDE]
        if all(math.dist(other, spot) > _APART / 2 for other in self.trod):
            self.trod = [*self.trod, spot][-_SPOTS:]

    def held(self, stand: Stand) -> None:
        """Something has held her there, and she could not jump over it."""
        middle = stand.ahead(_BEFORE_HER)
        across = Stand(stand.heading + 90.0, middle)
        ends = (across.ahead(-_GOES_ON), across.ahead(_GOES_ON))
        self.walls = [*self.walls, middle, *ends][-_SPOTS:]
        # Also where she once came through: a door may be shut now.
        self.trod = [s for s in self.trod if math.dist(s, middle) > _GOES_ON]

    def take(self, stand: Stand, seen: list[Sighting]) -> None:
        """What one look has shown of it."""
        now, known = time.time(), known_again(self.things, seen, self.off)
        self._fit(stand, known)
        for thing, one in known:
            thing.again(one, stand, now)
        taken = [id(one) for _, one in known]
        self.things += [
            Thing(one.name, one.spot, one.rough, now, views=[stand])
            for one in seen
            if id(one) not in taken
        ]
        self.things.sort(key=lambda thing: -thing.held(now))
        del self.things[_THINGS:]

    def miss(self, stand: Stand, scene: Scene) -> list[Thing]:
        """What stood in sight of here, and is there no more."""
        seen = {kind(name) for name, _ in scene.points}
        kinds, gone = {kind(name) for name in scene.gone} - seen, []
        for thing in self.seen_from(stand):
            if thing.kind in kinds:
                thing.missed += 1
                gone += [thing] if thing.missed >= _GONE else []
        lost = [id(thing) for thing in gone]
        self.things = [thing for thing in self.things if id(thing) not in lost]
        return gone

    def seen_from(self, stand: Stand) -> list[Thing]:
        return [thing for thing in self.things if thing.is_seen_from(stand)]

    def find(self, what: str, stand: Stand) -> Thing | None:
        """The one she means: by its words, then the nearest."""
        named = stems(what)
        found = [t for t in self.things if named & stems(t.name)]
        return min(
            found,
            key=lambda t: (-len(named & stems(t.name)), math.dist(t.spot, stand.place)),
            default=None,
        )

    def lay(self, shift: Shift) -> None:
        """The whole of it another way: it is she who was wrong about herself."""
        for thing in self.things:
            thing.lay(shift)
        self.trod = [shift.spot(spot) for spot in self.trod]
        self.walls = [shift.spot(spot) for spot in self.walls]
        self.entry = shift.stand(self.entry) if self.entry else None

    def _fit(self, stand: Stand, known: Pairs) -> None:
        if known:
            self._turn(stand, known)
            self._move(known)

    def _turn(self, stand: Stand, known: Pairs) -> None:
        """How she is turned, as far as she is unsure of it."""
        sides = [
            around(stand.to(one.spot)[0] - stand.to(thing.spot)[0])
            for thing, one in known
            if stand.to(one.spot)[1] > _NEAR
        ]
        if sides:
            share = _share(self.turned, _ASIDE / math.sqrt(len(sides)))
            degrees = share * sum(sides) / len(sides)
            self.lay(Shift(degrees, stand.place, stand.place))
            self.turned *= math.sqrt(1 - share)

    def _move(self, known: Pairs) -> None:
        """Where she stands: the surer things weigh more."""
        weights = [1 / (thing.rough**2 + one.rough**2) for thing, one in known]
        whole = sum(weights)
        share = _share(self.off, 1 / math.sqrt(whole))
        by = [
            sum(
                weight * (one.spot[axis] - thing.spot[axis])
                for weight, (thing, one) in zip(weights, known, strict=True)
            )
            for axis in (0, 1)
        ]
        self.lay(Shift(goes_to=(share * by[0] / whole, share * by[1] / whole)))
        self.off *= math.sqrt(1 - share)


def _share(unsure: float, rough: float) -> float:
    """How much of what her eyes say she takes, against her own steps."""
    return unsure**2 / (unsure**2 + rough**2) if unsure else 0.0
