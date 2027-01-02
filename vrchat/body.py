"""The whole body: what comes from the game goes to her mind, what she wants is done."""

from __future__ import annotations

import asyncio
import logging
import threading
from collections.abc import Coroutine
from dataclasses import asdict
from typing import Any

from vrchat import game, room
from vrchat.balance import Balance, Stand
from vrchat.box import Box
from vrchat.ears import Ears
from vrchat.eyes import Eyes
from vrchat.feelers import Feelers
from vrchat.gaze import Gaze
from vrchat.guise import Guise
from vrchat.head import Head
from vrchat.legs import Legs
from vrchat.line import Line, open_line
from vrchat.mouth import Mouth
from vrchat.now import THINKS, Now
from vrchat.orders import Orders
from vrchat.osc import Osc
from vrchat.people import Person, friend
from vrchat.standing import Standing
from vrchat.stride import Stride
from vrchat.way import Way
from vrchat.where import Whereabouts

logger = logging.getLogger(__name__)

_LOOKS_FOR_GAME, _AGAIN = 3.0, 10.0


class Body:
    """One life of it, as long as the game and the line are there."""

    def __init__(self, line: Line, pid: int, mouth: Mouth) -> None:
        self._line = line
        self._pid = pid
        self._eyes = eyes = Eyes(pid)
        self._now = now = Now()
        osc = Osc()
        self._legs = legs = Legs(osc)
        self._box = box = Box(osc)
        self._guise = guise = Guise(osc, pid)
        self._feelers = feelers = Feelers()
        self._balance = balance = Balance(feelers.take)
        self._head = head = Head(legs, balance, self._friend, lambda: guise.height)
        self._gaze = Gaze(osc, head, now)
        self._way = way = Way(legs, head, Stride(legs, head, self._held, feelers.shut))
        where = Whereabouts(
            head, lambda: way.follows, lambda told: line.tell("where", **told)
        )
        self._standing = Standing(way, head, now, where)
        self._orders = Orders(
            line,
            guise=guise,
            now=now,
            mouth=mouth,
            eyes=eyes,
            box=box,
            head=head,
            way=way,
            where=where,
            aside=self._do,
        )
        self._loop = asyncio.get_running_loop()
        self._doing: set[asyncio.Task[Any]] = set()

    async def live(self) -> None:
        await self._guise.learn()
        shows = self._guise.told()
        # Before anything else: her mind waits for it.
        await self._line.tell("here", **shows)
        logger.info("she is here")
        stop = threading.Event()
        ears = Ears(self._from_ears(self._voice), self._from_ears(self._phrase))
        hearing = asyncio.create_task(asyncio.to_thread(ears.listen, self._pid, stop))
        does = (
            self._till_the_game_ends(),
            self._orders.obey(),
            self._balance.live(),
            self._feelers.live(lambda: self._balance.stand, self._line.tell),
            self._standing.live(),
            self._gaze.live(),
            self._guise.live(self._orders.looks),
            room.watch(self._with),
        )
        lives = [asyncio.create_task(one) for one in does]
        try:
            done, _ = await asyncio.wait(
                (hearing, *lives), return_when=asyncio.FIRST_COMPLETED
            )
            for task in done:
                task.result()
        finally:
            stop.set()
            for task in (*lives, *self._doing):
                task.cancel()
            self._way.stay()
            self._legs.stand()
            await asyncio.wait({hearing})

    def _from_ears(self, heard: Any) -> Any:
        """The ears have a thread of their own."""
        return lambda what: self._loop.call_soon_threadsafe(heard, what)

    def _voice(self, side: float) -> None:
        """Somebody begins to speak: she turns to them and looks."""
        self._now.listens = True
        self._do(self._line.tell("voice"))
        self._do(self._heed(side))

    def _phrase(self, clip: bytes) -> None:
        logger.info("heard %.1f s", len(clip) / 32000)
        self._now.heard()
        self._box.thinking(on=True)
        # Nothing may come of it.
        self._loop.call_later(THINKS, lambda: self._box.thinking(on=self._now.thinks))
        self._do(self._line.tell("heard", wav=clip))

    async def _heed(self, side: float) -> None:
        await self._way.heed(side)
        await self._orders.glance()

    async def _with(self, there: dict[str, Any]) -> None:
        """Who is in the room now."""
        if not there["people"]:
            self._head.forget()
        await self._line.tell("room", **there)

    async def _held(self, stand: Stand) -> None:
        """Her mind keeps it on its map."""
        await self._line.tell("held", **asdict(stand))

    def _friend(self) -> Person | None:
        picture = self._eyes.picture()
        return friend(picture) if picture else None

    async def _till_the_game_ends(self) -> None:
        while game.process() == self._pid:  # noqa: ASYNC110 - only Windows knows
            await asyncio.sleep(_LOOKS_FOR_GAME)
        logger.info("the game is closed")

    def _do(self, work: Coroutine[Any, Any, None]) -> None:
        task = asyncio.create_task(work)
        self._doing.add(task)
        task.add_done_callback(self._done)

    def _done(self, task: asyncio.Task[Any]) -> None:
        self._doing.discard(task)
        if not task.cancelled() and (error := task.exception()):
            logger.warning("her body failed in one thing: %r", error)


async def run(host: str, port: int) -> None:
    """For ever: she is there whenever her client is."""
    mouth = Mouth()
    while True:
        pid = await _her_client()
        try:
            async with open_line(host, port) as line:
                await Body(line, pid, mouth).live()
        except (OSError, TimeoutError) as error:
            logger.warning("%s", error)
        logger.info("the line is closed")
        await asyncio.sleep(_AGAIN)


async def _her_client() -> int:
    if game.process() is None:
        logger.info("waiting for her client of VRChat")
    while (pid := game.process()) is None:  # noqa: ASYNC110 - only Windows knows
        await asyncio.sleep(_LOOKS_FOR_GAME)
    return pid
