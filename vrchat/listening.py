"""What she hears goes to her mind while it is still spoken, and her body does by itself
what a body does: she turns to the voice, and stops talking when somebody cuts in."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable, Coroutine
from typing import Any

from hermes_plugin.spinal_cord.vrchat.packing import Packing
from vrchat.box import Box
from vrchat.line import Line
from vrchat.now import THINKS, Now

logger = logging.getLogger(__name__)


class Listening:
    """Called from the thread of her ears."""

    def __init__(
        self,
        line: Line,
        now: Now,
        box: Box,
        *,
        heed: Callable[[float], Coroutine[Any, Any, None]],
        hush: Callable[[], None],
        aside: Callable[[Coroutine[Any, Any, None]], None],
    ) -> None:
        """``heed``: she turns to that side. ``aside``: does a thing beside the others."""
        self._line = line
        self._now = now
        self._box = box
        self._heed = heed
        self._hush = hush
        self._aside = aside
        self._loop = asyncio.get_running_loop()
        # Each phrase begins anew.
        self._packing = Packing()
        # What she has heard, in its order: a thing at a time goes by the line.
        self._tells: asyncio.Queue[tuple[str, dict[str, Any]]] = asyncio.Queue()

    async def live(self) -> None:
        while True:
            op, more = await self._tells.get()
            await self._line.tell(op, **more)

    def voice(self, side: float) -> None:
        self._then(self._voice, side)

    def sound(self, samples: bytes) -> None:
        self._then(self._sound, samples)

    def insists(self) -> None:
        self._then(self._hush)

    def ended(self, seconds: float) -> None:
        self._then(self._ended, seconds)

    def _then(self, does: Callable[..., Any], *what: Any) -> None:
        self._loop.call_soon_threadsafe(does, *what)

    def _voice(self, side: float) -> None:
        self._now.listens = True
        self._packing = Packing()
        self._tells.put_nowait(("voice", {}))
        self._aside(self._heed(side))

    def _sound(self, samples: bytes) -> None:
        self._tells.put_nowait(("sound", self._packing.pack(samples)))

    def _ended(self, seconds: float) -> None:
        logger.info("heard %.1f s", seconds)
        self._now.heard()
        self._tells.put_nowait(("heard", {}))
        self._box.thinking(on=True)
        # Nothing may come of it.
        self._loop.call_later(THINKS, lambda: self._box.thinking(on=self._now.thinks))
