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
from vrchat.stride import Look, spot
from vrchat.unpacking import unpacked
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
        self._looks: dict[int, Look] = {}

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
        stand = self._head.stand
        if seen := await asyncio.to_thread(self._eyes.glance):
            await self._line.tell("seen", jpeg=seen, **asdict(stand))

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
            there = spot(look, order["x"], order["y"], self._guise.height)
            logger.info("goes to a spot, still %.1f m", self._head.stand.to(there)[1])
            walk, manner = order["walk"], order["manner"]
            if await self._way.reach(there, manner, walk=walk):
                left = round(self._way.left(there), 1)
            logger.info("still to go: %s", left)
        await self._where.tell()
        await self._line.tell("did", id=order["id"], left=left)
