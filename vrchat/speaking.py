"""What she is saying aloud now: how far she has come, and how she breaks off.

Her mind has the words ready long before they have sounded, so her body tells it when they
have, or after how many seconds somebody has made her stop.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable, Coroutine
from typing import Any

from hermes_plugin.spinal_cord.vrchat.packing import unpacked
from vrchat.echo import Echo
from vrchat.line import Line
from vrchat.mouth import Mouth
from vrchat.now import Now

logger = logging.getLogger(__name__)

# A sample of a voice, in bytes.
_SAMPLE = 2
_LOOKS = 0.05


class Speaking:
    def __init__(
        self,
        line: Line,
        mouth: Mouth,
        now: Now,
        echo: Echo,
        aside: Callable[[Coroutine[Any, Any, None]], None],
    ) -> None:
        """``aside``: does a thing beside the others."""
        self._line = line
        self._mouth = mouth
        self._now = now
        self._echo = echo
        self._aside = aside
        # What she says has a number, each time a larger one, and so many seconds of it
        # have come. 0: nothing. What is over is over, whatever still comes of it.
        self._number, self._got = 0, 0.0
        self._last = 0

    def say(self, order: dict[str, Any]) -> None:
        if order["number"] <= self._last:
            return
        logger.info("says: %s", order["text"])
        if order["number"] != self._number:
            self._number, self._got = order["number"], 0.0

    def sound(self, order: dict[str, Any]) -> None:
        # The next piece waits for it: so nothing piles up on a thin line.
        self._aside(self._line.tell("did", id=order["id"]))
        if order["number"] != self._number:
            return
        pcm = unpacked(order["packed"], order["last"], order["size"])
        if not self._now.speaks:
            logger.info("her voice begins, %.1f s after theirs", self._now.since)
        seconds = len(pcm) / _SAMPLE / order["rate"]
        self._got += seconds
        self._now.says(seconds)
        self._echo.says(order["rate"], pcm)
        self._mouth.say(order["rate"], pcm)

    def said(self, order: dict[str, Any]) -> None:
        """All of it has come."""
        self._aside(self._to_the_end(order["number"]))

    def hush(self) -> None:
        """A reflex: somebody else wants the word, or she has something else to say."""
        if not self._number:
            return
        played = max(0.0, self._got - self._now.left)
        logger.info("breaks off after %.1f s", played)
        self._mouth.hush()
        self._echo.hushed()
        self._now.hushed()
        self._over(played, cut=True)

    async def _to_the_end(self, number: int) -> None:
        while number == self._number and self._now.speaks:  # noqa: ASYNC110 - a clock
            await asyncio.sleep(_LOOKS)
        if number == self._number:
            self._over(self._got, cut=False)

    def _over(self, played: float, *, cut: bool) -> None:
        self._last, self._number = self._number, 0
        told = {"number": self._last, "played": round(played, 2), "cut": cut}
        self._aside(self._line.tell("over", **told))
