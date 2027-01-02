"""The worlds she has been in: the map of each stays with her, and the one she is in now.

She comes back and remembers what there is, and where it lies round her as soon as she
knows a few things again. What she has long not seen does not come to her by itself, but
she knows it when she sees it.
"""

from __future__ import annotations

import logging
import math
import time
from collections import deque
from collections.abc import Mapping

from ...db import Database
from ..cortex.bearings import Spot, Stand, ago, around, side
from ..occipital.things import Scene, Sighting
from .recognition import recognised
from .stems import stems
from .world import World
from .world_text import read, written

logger = logging.getLogger(__name__)

# Written down so often at most.
_EVERY = 60.0
# She has in mind what is within so many metres, and so many things at once.
_NEAR, _MOST = 15.0, 8
# So near a thing one is by it.
_BY = 1.6
# What is no longer there stays with her so long.
_MISSED = 900.0
# Just known again she may still be so wrong: metres, and degrees.
_OFF, _TURNED = 1.5, 15.0
# Of her four sides, and a ray that goes so much aside of one tells of it.
_SIDES, _ASIDE = (0, 90, 180, 270), 16.0


class Worlds:
    def __init__(self, db: Database) -> None:
        self._db = db
        self.now = World()
        # The same world as she has kept it, till she knows where she is in it.
        self._kept: World | None = None
        self._written = 0.0
        self._missed: deque[tuple[float, str, Spot]] = deque(maxlen=3)

    def enter(self, name: str, stand: Stand | None) -> None:
        """``stand``: None when her body has only just come."""
        if name == self.now.name:
            return
        self.leave()
        self.now = World(name, entry=stand, stand=stand)
        self._kept = self._read(name)

    def leave(self) -> None:
        self._write()
        self.now, self._kept = World(), None
        self._missed.clear()

    def take(self, stand: Stand, scene: Scene, seen: list[Sighting]) -> str:
        """One look. What is not as she remembers it, in words; empty: nothing."""
        self.now.take(stand, seen)
        if self._kept:
            self._recognise(stand, self._kept)
        now, gone = time.time(), self.now.miss(stand, scene)
        self._missed += [(now, thing.name, thing.spot) for thing in gone]
        if now - self._written > _EVERY:
            self._write()
        return " ".join(
            f"Something has changed: {thing.name} stood {_where(stand, thing.spot)}, "
            "and is not there any more."
            for thing in gone
        )

    def expected(self, stand: Stand) -> list[str]:
        """What she has seen from about here."""
        return [thing.name for thing in self.now.seen_from(stand)][:_MOST]

    def named_otherwise(self, what: str) -> list[str]:
        """The names of all she has in mind there but those with these words."""
        now, named = time.time(), stems(what)
        names = (thing.name for thing in self.now.things if thing.comes(now))
        return [name for name in dict.fromkeys(names) if not named & stems(name)]

    def told(self, stand: Stand, now: float) -> str:
        near = sorted(
            (stand.to(thing.spot)[1], thing.name, thing.spot)
            for thing in self.now.things
            if thing.comes(now)
        )
        there = [
            f"{name} {_where(stand, spot)}"
            for metres, name, spot in near[:_MOST]
            if metres < _NEAR
        ]
        parts = (
            self._old(now),
            _listed(there),
            self._new(now),
            _free(self.now.round, stand),
        )
        return "\n".join(filter(None, parts))

    def by(self, spot: Spot | None, now: float) -> str:
        """The thing that stands right there."""
        if spot is None:
            return ""
        things = (thing for thing in self.now.things if thing.comes(now))
        near = [(Stand(place=spot).to(t.spot)[1], t.name) for t in things]
        metres, name = min(near, default=(_BY, ""))
        return name if metres < _BY else ""

    def _old(self, now: float) -> str:
        if self._kept is None:
            return ""
        names = [thing.name for thing in self._kept.things if thing.comes(now)]
        if not names:
            return "You have been in this world before."
        return f"You have been in this world before and remember: {', '.join(names)}."

    def _new(self, now: float) -> str:
        return " ".join(
            f"{name} is gone: {ago(now - at)} you saw that it is not there any more."
            for at, name, _ in self._missed
            if now - at < _MISSED
        )

    def _recognise(self, stand: Stand, kept: World) -> None:
        shift = recognised(kept, self.now)
        if shift is None:
            return
        now, self._kept = self.now, None
        kept.lay(shift)
        kept.off, kept.turned, kept.stand = _OFF, _TURNED, now.stand
        kept.take(stand, [Sighting(t.name, t.spot, t.rough) for t in now.things])
        kept.entry = now.entry
        kept.floor.join(now.floor)
        kept.round = now.round
        self.now = kept
        logger.info("she knows the place again: %d things", len(kept.things))

    def _write(self) -> None:
        """Nothing is written over a fuller map of a world she does not know again yet."""
        now, self._written = self.now, time.time()
        fuller = len(self._kept.things) if self._kept else 0
        if now.name and len(now.things) > fuller:
            self._db.write(
                "INSERT OR REPLACE INTO worlds VALUES (?, ?, ?)",
                now.name,
                written(now),
                self._written,
            )

    def _read(self, name: str) -> World | None:
        rows = self._db.rows("SELECT map FROM worlds WHERE name = ?", name)
        return read(name, rows[0][0]) if rows else None


def _listed(there: list[str]) -> str:
    return (
        f"What stands where, as you remember it: {'; '.join(there)}." if there else ""
    )


def _free(round_her: Mapping[float, float], stand: Stand) -> str:
    """What she feels of the walls on her four sides, where her body has rays."""
    sides = []
    for degrees in _SIDES:
        aside = {abs(around(way - stand.heading - degrees)): way for way in round_her}
        if aside and min(aside) < _ASIDE:
            sides.append(f"{side(degrees)} {_far(round_her[aside[min(aside)]])}")
    return f"The walls, as you feel them: {', '.join(sides)}." if sides else ""


def _far(metres: float) -> str:
    return "none near" if math.isinf(metres) else f"{metres:.1f} m"


def _where(stand: Stand, spot: Spot) -> str:
    degrees, metres = stand.to(spot)
    return f"{side(degrees)}, {max(1, round(metres))} m away"
