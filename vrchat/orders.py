"""What her mind wants of her body, done."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable, Coroutine
from dataclasses import asdict
from typing import Any

from vrchat.box import Box
from vrchat.eyes import Eyes
from vrchat.guise import GUISES, Guise
from vrchat.head import Head
from vrchat.line import Line
from vrchat.mouth import Mouth
from vrchat.now import Now
from vrchat.people import SIGHT
from vrchat.unpacking import unpacked
from vrchat.way import Way
from vrchat.where import Whereabouts

logger = logging.getLogger(__name__)

# A sample of a voice, in bytes.
_SAMPLE = 2


class Orders:
    def __init__(
        self,
        line: Line,
        *,
        guise: Guise,
        now: Now,
        mouth: Mouth,
        eyes: Eyes,
        box: Box,
        head: Head,
        way: Way,
        where: Whereabouts,
        aside: Callable[[Coroutine[Any, Any, None]], None],
    ) -> None:
        """``aside``: does a thing beside the others."""
        self._line = line
        self._guise = guise
        self._now = now
        self._mouth = mouth
        self._eyes = eyes
        self._box = box
        self._head = head
        self._way = way
        self._where = where
        self._aside = aside

    async def obey(self) -> None:
        """Till the line ends."""
        known = {
            "say": self._say,
            "sound": self._sound,
            "move": lambda order: self._aside(self._move(order)),
            "reach": lambda order: self._aside(self._reach(order)),
            "look": lambda order: self._aside(self._look(order["id"])),
            "photo": lambda order: self._aside(self._photo(order["id"])),
            "write": lambda order: self._box.write(order["text"]),
            "awake": self._wakes,
        }
        async for order in self._line.orders():
            if does := known.get(order["op"]):
                does(order)

    async def glance(self) -> None:
        """What is before her eyes now, if it is something else than before."""
        how = self._stands()
        if seen := await asyncio.to_thread(self._eyes.glance):
            await self._line.tell("seen", jpeg=seen, wide=self._eyes.wide, **how)

    def _say(self, order: dict[str, Any]) -> None:
        logger.info("says: %s", order["text"])
        self._now.has_thought()
        self._box.thinking(on=False)

    def _sound(self, order: dict[str, Any]) -> None:
        pcm = unpacked(order["packed"], order["last"], order["size"])
        if not self._now.speaks:
            logger.info("her voice begins")
        self._now.says(len(pcm) / _SAMPLE / order["rate"])
        self._mouth.say(order["rate"], pcm)
        # The next piece waits for it: so nothing piles up on a thin line.
        self._aside(self._line.tell("did", id=order["id"]))

    def _wakes(self, order: dict[str, Any]) -> None:
        logger.info("awake: %.1f", order["level"])
        self._now.awake = order["level"]

    async def _move(self, order: dict[str, Any]) -> None:
        more = {k: v for k, v in order.items() if k not in ("op", "id")}
        logger.info("moves: %s", more)
        done = await self._does(**more)
        # Her mind has to know where the move has left her before it goes on.
        await self._where.tell()
        await self._line.tell("did", id=order["id"], done=done)
        await self.glance()

    async def _does(self, how: str, manner: str = "", **more: Any) -> bool:
        if how == "write":
            self._box.write(**more)
            return True
        if how not in GUISES:
            return await self._way.do(how, manner, **more)
        done = await self._guise.do(how, **more)
        await self._guise.tell(self.looks)
        return done

    async def looks(self, told: dict[str, Any]) -> None:
        """Her mind has to know what she can show now."""
        await self._line.tell("able", **told)

    async def _photo(self, number: int) -> None:
        taken = await asyncio.to_thread(self._eyes.photo)
        await self._line.tell("did", id=number, jpeg=taken or "")

    async def _look(self, number: int) -> None:
        how = self._stands()
        seen = await asyncio.to_thread(self._eyes.look) or ""
        await self._line.tell("did", id=number, jpeg=seen, wide=self._eyes.wide, **how)

    def _stands(self) -> dict[str, Any]:
        """Her mind tells by it how far a thing is that she sees."""
        up, height = self._head.up, self._guise.height
        return {**asdict(self._head.stand), "up": up, "height": height, "sight": SIGHT}

    async def _reach(self, order: dict[str, Any]) -> None:
        """Over spots on the map her mind has."""
        way = [(float(right), float(ahead)) for right, ahead in order["way"]]
        near, walk, left = order["near"], order["walk"], None
        logger.info("goes over %d spots to %s", len(way), way[-1])
        if await self._way.reach(way, order["manner"], near=near, walk=walk):
            left = round(self._way.left(way[-1], near), 1)
        logger.info("still to go: %s", left)
        await self._where.tell()
        await self._line.tell("did", id=order["id"], left=left)
