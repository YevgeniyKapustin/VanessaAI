"""What is before her eyes where she has a body, and what is around her by memory.

A view is looked at as it comes, while the other still speaks. It stays with her after
she has turned away: she knows what is behind her back till she walks off.
"""

from __future__ import annotations

import asyncio
import logging
import tempfile
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path

from ..cortex.bearings import ago, side

logger = logging.getLogger(__name__)

_RULES = Path(__file__).with_name("eyes.md").read_text(encoding="utf-8").strip()
# An answer waits for her eyes so long and no longer, where she has not looked yet.
_WAIT = 0.7
# A view is of the same side within so many degrees.
_SAME = 30.0
# What she saw there is no longer so, and before her eyes it is told how old it is.
_OLD, _NOT_NOW = 900.0, 15.0
# Of a view that is not before her.
_SHORT = 200


@dataclass(frozen=True, slots=True)
class View:
    heading: float
    text: str
    at: float


class Sight:
    def __init__(self, describe: Callable[[Path, str], Awaitable[str]]) -> None:
        self._describe = describe
        # How far round she stands turned, in degrees to the right.
        self.heading = 0.0
        self._views: list[View] = []
        self._looking: asyncio.Task[None] | None = None
        # Another place than the one a view still on its way was seen in.
        self._place = 0

    def forget(self) -> None:
        """She is somewhere else now."""
        self._views, self._place = [], self._place + 1

    def look(self, picture: bytes, heading: float, whom: str) -> None:
        """Begins to take a new view in. One at a time: what she misses comes again."""
        self.heading = heading
        if self._looking is None or self._looking.done():
            self._looking = asyncio.create_task(self._take_in(picture, heading, whom))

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

    def told(self, now: float) -> str:
        """What she sees, and what she saw on the other sides of her."""
        before, lines = self._before(), []
        if before:
            old = now - before.at
            when = f" ({ago(old)})" if old > _NOT_NOW else ""
            lines.append(f"Before your eyes{when}: {before.text}")
        lines += [
            f"{side(view.heading - self.heading).capitalize()}, as you saw it "
            f"{ago(now - view.at)}: {view.text[:_SHORT]}"
            for view in reversed(self._views)
            if view is not before and now - view.at < _OLD
        ]
        return "\n".join(lines)

    def _before(self) -> View | None:
        near = (v for v in reversed(self._views) if _same(v.heading, self.heading))
        return next(near, None)

    async def _take_in(self, picture: bytes, heading: float, whom: str) -> None:
        place = self._place
        path = await asyncio.to_thread(_kept, picture)
        try:
            text = await self._describe(path, _RULES.replace("{whom}", whom))
        except Exception:
            logger.warning("she did not make out what she sees", exc_info=True)
            return
        finally:
            await asyncio.to_thread(path.unlink, missing_ok=True)
        if place == self._place:
            others = [v for v in self._views if not _same(v.heading, heading)]
            view = View(heading, " ".join(text.split()), time.time())
            self._views = [*others, view]


def _same(one: float, other: float) -> bool:
    """Side of her."""
    return abs((one - other + 180.0) % 360.0 - 180.0) <= _SAME


def _kept(picture: bytes) -> Path:
    with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as file:
        file.write(picture)
    return Path(file.name)
