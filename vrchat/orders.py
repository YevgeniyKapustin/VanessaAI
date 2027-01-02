"""What her mind wants of her body, done."""

from __future__ import annotations

import asyncio
import base64
import logging
from collections.abc import Callable, Coroutine
from dataclasses import asdict
from typing import Any

from vrchat.eyes import Eyes
from vrchat.head import Head
from vrchat.legs import Legs
from vrchat.line import Line
from vrchat.mouth import Mouth
from vrchat.now import Now
from vrchat.stride import Look, spot
from vrchat.way import Way
from vrchat.where import Whereabouts

logger = logging.getLogger(__name__)

# A sample of a voice, in bytes.
_SAMPLE = 2
# So many of her last looks she may still be sent to a place of.
_LOOKS = 4


class Orders:
    def __init__(
        self,
        line: Line,
        *,
        height: float,
        now: Now,
        mouth: Mouth,
        eyes: Eyes,
        legs: Legs,
        head: Head,
        way: Way,
        where: Whereabouts,
        aside: Callable[[Coroutine[Any, Any, None]], None],
    ) -> None:
        """``height``: of her eyes; ``aside``: does a thing beside the others."""
        self._line = line
        self._height = height
        self._now = now
        self._mouth = mouth
        self._eyes = eyes
        self._legs = legs
        self._head = head
        self._way = way
        self._where = where
        self._aside = aside
        self._looks: dict[int, Look] = {}

    async def obey(self) -> None:
        """Till the line ends."""
        known = {
            "say": self._say,
            "sound": self._sound,
            "move": lambda order: self._aside(self._move(order)),
            "reach": lambda order: self._aside(self._reach(order)),
            "look": lambda order: self._aside(self._look(order["id"])),
            "awake": self._wakes,
        }
        async for order in self._line.orders():
            if does := known.get(order["op"]):
                does(order)

    async def glance(self) -> None:
        """What is before her eyes now, if it is something else than before."""
        stand = self._head.stand
        if seen := await asyncio.to_thread(self._eyes.glance):
            await self._line.tell("seen", jpeg=seen, **asdict(stand))

    def _say(self, order: dict[str, Any]) -> None:
        logger.info("says: %s", order["text"])
        self._now.has_thought()
        self._legs.thinking(on=False)
        self._legs.caption(order["text"])

    def _sound(self, order: dict[str, Any]) -> None:
        pcm = base64.b64decode(order["pcm"])
        if not self._now.speaks:
            logger.info("her voice begins")
        self._now.says(len(pcm) / _SAMPLE / order["rate"])
        self._mouth.say(order["rate"], pcm)

    def _wakes(self, order: dict[str, Any]) -> None:
        logger.info("awake: %.1f", order["level"])
        self._now.awake = order["level"]

    async def _move(self, order: dict[str, Any]) -> None:
        more = {k: v for k, v in order.items() if k not in ("op", "id")}
        logger.info("moves: %s", more)
        done = await self._way.do(**more)
        # Her mind has to know where the move has left her before it goes on.
        await self._where.tell()
        await self._line.tell("did", id=order["id"], done=done)
        await self.glance()

    async def _look(self, number: int) -> None:
        stand, up = self._head.stand, self._head.up
        seen = await asyncio.to_thread(self._eyes.look)
        self._looks[number] = Look(stand, up, self._eyes.wide)
        for old in sorted(self._looks)[:-_LOOKS]:
            del self._looks[old]
        await self._line.tell("did", id=number, jpeg=seen or "", **asdict(stand))

    async def _reach(self, order: dict[str, Any]) -> None:
        """To a spot on the floor in a picture of hers: one stride."""
        left = None
        if look := self._looks.get(order["look"]):
            there = spot(look, order["x"], order["y"], self._height)
            logger.info("goes to a spot, still %.1f m", self._head.stand.to(there)[1])
            walk, manner = order["walk"], order["manner"]
            if await self._way.reach(there, manner, walk=walk):
                left = round(self._way.left(there), 1)
            logger.info("still to go: %s", left)
        await self._where.tell()
        await self._line.tell("did", id=order["id"], left=left)
