"""What is before her eyes where she has a body, and what is around her by memory.

A view is looked at as it comes, while the other still speaks. It stays with her after
she has turned away or walked off: she knows what is behind her back.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from ..cortex.bearings import Spot, Stand, ago, around, side
from ..hippocampus.stems import stems
from .finding import Describe, Point, asked, find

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


@dataclass(frozen=True, slots=True)
class View:
    stand: Stand
    text: str
    at: float

    @property
    def spot(self) -> Spot:
        return self.stand.ahead(_DEEP)


class Sight:
    def __init__(
        self, describe: Describe, glance: Describe, keep: Callable[[bytes], Path]
    ) -> None:
        """``keep``: a photo of hers, and the file it is in then."""
        self._describe, self._glance = describe, glance
        self.keep = keep
        # Where she stands now and how she is turned.
        self.stand = Stand()
        self._views: list[View] = []
        self._looking: asyncio.Task[None] | None = None
        # Another place than the one a view still on its way was seen in.
        self._place = 0

    def forget(self) -> None:
        """She is somewhere else now."""
        self._views, self._place = [], self._place + 1

    def look(self, picture: bytes, stand: Stand, whom: str) -> None:
        """Begins to take a new view in. One at a time: what she misses comes again."""
        self.stand = stand
        if self._looking is None or self._looking.done():
            self._looking = asyncio.create_task(self._take_in(picture, stand, whom))

    async def ready(self) -> None:
        """Where she has not looked yet, waits a little for what she sees."""
        if not self._before():
            await self.anew(_WAIT)

    async def anew(self, wait: float) -> str:
        """The view she is taking in now, if it comes in time."""
        if self._looking is not None:
            await asyncio.wait({self._looking}, timeout=wait)
        view = self._before()
        return view.text if view else ""

    async def find(self, picture: bytes, what: str) -> Point | None:
        return await find(self._glance, picture, what)

    def side_of(self, what: str) -> float | None:
        """Where she remembers to have seen a thing, in degrees to her right."""
        named, before = stems(what), self._before()
        views = (view for view in self._around(time.time()) if view is not before)
        found = (view for view in views if named & stems(view.text))
        view = next(found, None)
        return self.stand.to(view.spot)[0] if view else None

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
            if view is not before
        ]
        return "\n".join(lines)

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

    async def _take_in(self, picture: bytes, stand: Stand, whom: str) -> None:
        place = self._place
        try:
            question = _RULES.replace("{whom}", whom)
            text = await asked(self._describe, picture, question)
        except Exception:
            logger.warning("she did not make out what she sees", exc_info=True)
            return
        if place == self._place:
            others = [v for v in self._views if abs(stand.to(v.spot)[0]) > _SAME]
            self._views = [*others, View(stand, " ".join(text.split()), time.time())]
