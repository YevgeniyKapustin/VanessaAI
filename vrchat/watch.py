"""Her eyes are open all the time: every quarter of a second she sees anew who is before
her, how far they are and how her own head is held, also while she does something else."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from contextlib import suppress

from PIL import Image

from vrchat.balance import Stand, around
from vrchat.sight import Sight, View

logger = logging.getLogger(__name__)

_BEAT = 0.25
# Turned by more than so many degrees while the picture was taken: it is of no side.
_STEADY = 4.0


class Watch:
    def __init__(
        self,
        sight: Sight,
        picture: Callable[[], Image.Image | None],
        stands: Callable[[], Stand],
        height: Callable[[], float | None],
    ) -> None:
        """``height``: of her eyes above the floor; None: she sits or lies."""
        self._sight = sight
        self._picture = picture
        self._stands = stands
        self._height = height
        self._asked = asyncio.Event()
        self._waiting: list[asyncio.Future[View]] = []

    async def live(self, takes: Callable[[View], object]) -> None:
        """``takes``: a view nobody has asked for."""
        while True:
            await self._once(takes)
            with suppress(TimeoutError):
                await asyncio.wait_for(self._asked.wait(), _BEAT)

    async def _once(self, takes: Callable[[View], object]) -> None:
        waiting, self._waiting = self._waiting, []
        self._asked.clear()
        view = await asyncio.to_thread(self._look)
        for one in waiting:
            if not one.done():
                one.set_result(view)
        if not waiting and view.steady:
            takes(view)

    async def fresh(self) -> View:
        """What is before her from now on, not a moment ago."""
        view = asyncio.get_running_loop().create_future()
        self._waiting.append(view)
        self._asked.set()
        return await view

    def _look(self) -> View:
        before = self._stands()
        picture = self._picture()
        view = View(
            before, abs(around(self._stands().heading - before.heading)) < _STEADY
        )
        if picture is None:
            return view
        try:
            return self._sight.see(picture, self._height(), view)
        except Exception:
            logger.warning("she did not make out what is before her", exc_info=True)
            return view
