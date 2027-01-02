"""What is before her eyes where she has a body, and what she saw on her other sides.

A view is looked at as it comes, while the other still speaks. What stands where in it
goes to her map of the world; where her eyes told no place, the words of the view stay
with her after she has turned away or walked off.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from ...spinal_cord.body import Picture
from ..cortex.bearings import Spot, Stand, ago, around, side
from ..hippocampus.stems import stems
from ..hippocampus.worlds import Worlds
from .depth import FARTHEST, Point
from .finding import Describe, asked, find
from .things import Scene, Sighting, read

logger = logging.getLogger(__name__)

_RULES = Path(__file__).with_name("eyes.md").read_text(encoding="utf-8").strip()
# An answer waits for her eyes so long and no longer, where she has not looked yet.
_WAIT = 0.7
# A view is of the same side within so many degrees, and it is still the one before her
# within so many metres of her own steps.
_SAME, _STEPS = 30.0, 2.0
# What she saw stood so far from her, as far as she knows; nearer than this she is in the
# midst of it, and it is on no side of her.
_DEEP, _AMIDST = 5.0, 2.0
# What she saw there is no longer so, and before her eyes it is told how old it is.
_OLD, _NOT_NOW = 900.0, 15.0
# Of a view that is not before her.
_SHORT = 200
_KNOWN = (
    "From here they have seen before: {names}. Use the same names; for one of these that "
    "somebody or something hides write `<name>: hidden`, and for one that is not there "
    "any more `<name>: gone`."
)


_WALL = (
    "\nStraight before them, {metres:.1f} m off, stands a wall: what seems to be beyond it "
    "is in a mirror or in a picture."
)


@dataclass(frozen=True, slots=True)
class View:
    stand: Stand
    text: str
    at: float
    # What stands there is on her map.
    placed: bool

    @property
    def spot(self) -> Spot:
        return self.stand.ahead(_DEEP)


class Sight:
    def __init__(
        self, glance: Describe, keep: Callable[[bytes], Path], worlds: Worlds
    ) -> None:
        """``keep``: a photo of hers, and the file it is in then."""
        self._glance = glance
        self.keep = keep
        self._worlds = worlds
        # Called when something is not as she remembers it.
        self.startles: Callable[[str], None] = lambda _news: None
        # Where she stands now and how she is turned.
        self.stand = Stand()
        self._views: list[View] = []
        self._looking: asyncio.Task[None] | None = None
        # Another place than the one a view still on its way was seen in.
        self._place = 0

    def forget(self) -> None:
        """She is somewhere else now."""
        self._views, self._place = [], self._place + 1

    def look(self, picture: Picture, whom: str) -> None:
        """Begins to take a new view in. One at a time: what she misses comes again."""
        self.stand = picture.stand
        if self._looking is None or self._looking.done():
            self._looking = asyncio.create_task(self._take_in(picture, whom))

    async def ready(self) -> None:
        """Where she has not looked yet, waits a little for what she sees."""
        if not self._before():
            await self.anew(_WAIT)

    async def anew(self, wait: float) -> str:
        """The view she is taking in now, if it comes in time. Her body may have turned
        on meanwhile: she has seen it all the same."""
        if self._looking is not None:
            await asyncio.wait({self._looking}, timeout=wait)
        view = self._before() or next(reversed(self._views), None)
        return view.text if view else ""

    async def find(
        self, picture: bytes, what: str, *, by_name: bool
    ) -> Point | str | None:
        """``by_name``: also what she remembers under another name, and then that one."""
        known = self._worlds.named_otherwise(what) if by_name else ()
        return await find(self._glance, picture, what, known)

    def remembered(self, what: str) -> Sighting | None:
        """Where she has a thing in mind."""
        if thing := self._worlds.now.find(what, self.stand):
            return Sighting(thing.name, thing.spot, thing.rough)
        named, before = stems(what), self._before()
        views = (view for view in self._around(time.time()) if view is not before)
        found = (view for view in views if named & stems(view.text))
        view = next(found, None)
        return Sighting(what, view.spot, _DEEP) if view else None

    def told(self, now: float) -> str:
        """What she sees, and what she saw on the other sides of her."""
        before, lines = self._before(), []
        if before:
            old = now - before.at
            when = f" ({ago(old)})" if old > _NOT_NOW else ""
            lines.append(f"Before your eyes{when}: {before.text}")
        lines += [
            f"{side(self.stand.to(view.spot)[0]).capitalize()}, as you saw it "
            f"{ago(now - view.at)}: {view.text[:_SHORT]}"
            for view in self._around(now)
            if view is not before and not view.placed
        ]
        return "\n".join(filter(None, (*lines, self._worlds.told(self.stand, now))))

    def _around(self, now: float) -> list[View]:
        """The newest first."""
        return [
            view
            for view in reversed(self._views)
            if now - view.at < _OLD and self.stand.to(view.spot)[1] > _AMIDST
        ]

    def _before(self) -> View | None:
        here = (view for view in reversed(self._views) if self._is_before(view))
        return next(here, None)

    def _is_before(self, view: View) -> bool:
        """She has not turned or walked away from it."""
        turned = around(view.stand.heading - self.stand.heading)
        return abs(turned) <= _SAME and self.stand.to(view.stand.place)[1] <= _STEPS

    async def _take_in(self, picture: Picture, whom: str) -> None:
        place, stand = self._place, picture.stand
        names = ", ".join(self._worlds.expected(stand))
        question = (
            _RULES.replace("{whom}", whom)
            .replace("{known}", _KNOWN.replace("{names}", names) if names else "")
            .replace("{wall}", self._wall(stand))
        )
        try:
            scene = read(await asked(self._glance, picture.jpeg, question))
        except Exception:
            logger.warning("she did not make out what she sees", exc_info=True)
            return
        if place == self._place:
            self._know(picture, scene)

    def _wall(self, stand: Stand) -> str:
        """She feels one where she looks: her eyes alone take a mirror for a room."""
        metres = self._worlds.now.floor.wall(stand.place, stand.ahead(FARTHEST))
        return _WALL.format(metres=metres) if metres else ""

    def _know(self, picture: Picture, scene: Scene) -> None:
        stand, floor = picture.stand, self._worlds.now.floor
        placed = scene.placed(picture)
        seen = [one for one in placed if not floor.hides(stand.place, one.spot)]
        others = [v for v in self._views if abs(stand.to(v.spot)[0]) > _SAME]
        view = View(stand, scene.phrase, time.time(), placed=bool(seen))
        self._views = [*others, view]
        logger.info(
            "she sees %d things, %d in their places", len(scene.points), len(seen)
        )
        if news := self._worlds.take(stand, scene, seen):
            self.startles(news)
