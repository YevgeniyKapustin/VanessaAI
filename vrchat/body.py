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
from vrchat.echo import Echo
from vrchat.eyes import Eyes
from vrchat.feelers import Feelers
from vrchat.gaze import Gaze
from vrchat.guise import Guise
from vrchat.head import Head
from vrchat.legs import Legs
from vrchat.line import Line, open_line
from vrchat.listening import Listening
from vrchat.mouth import Mouth
from vrchat.now import Now
from vrchat.orders import Orders
from vrchat.osc import Osc
from vrchat.speaking import Speaking
from vrchat.standing import Standing
from vrchat.stride import Stride
from vrchat.touch import Touch
from vrchat.watch import Sight, Watch
from vrchat.way import Way
from vrchat.where import Whereabouts

logger = logging.getLogger(__name__)

_LOOKS_FOR_GAME, _AGAIN = 3.0, 10.0


class Body:
    """One life of it, as long as the game and the line are there."""

    def __init__(self, line: Line, pid: int, mouth: Mouth, sight: Sight) -> None:
        self._line = line
        self._pid = pid
        self._sight = sight
        self._eyes = eyes = Eyes(pid)
        now = Now()
        osc = Osc()
        self._legs = legs = Legs(osc)
        box = Box(osc)
        self._guise = guise = Guise(osc, pid)
        self._feelers = feelers = Feelers()
        self._touch = touch = Touch()
        self._balance = balance = Balance(feelers.take, touch.take)
        self._watch = watch = Watch(
            sight,
            eyes.picture,
            lambda: balance.stand,
            lambda: None if legs.pose else guise.height,
        )
        self._head = head = Head(legs, balance, watch.fresh, lambda: guise.height)
        self._gaze = Gaze(osc, head, now)
        self._way = way = Way(legs, head, Stride(legs, head, self._held, feelers.shut))
        where = Whereabouts(
            head,
            lambda: way.follows,
            lambda: legs.pose,
            lambda told: line.tell("where", **told),
        )
        self._standing = Standing(way, head, now, where, lambda: legs.pose)
        self._echo = echo = Echo()
        speaking = Speaking(line, mouth, now, echo, self._do)
        self._orders = Orders(
            line,
            guise=guise,
            now=now,
            speaking=speaking,
            eyes=eyes,
            box=box,
            head=head,
            way=way,
            where=where,
            feels=legs.feels,
            aside=self._do,
        )
        self._listening = Listening(
            line, now, box, heed=self._heed, hush=speaking.hush, aside=self._do
        )
        self._doing: set[asyncio.Task[Any]] = set()
        # How many times she has come in somewhere, and the avatar.
        self._here = (0, "")

    async def live(self) -> None:
        await self._guise.learn()
        shows = self._guise.told()
        # Before anything else: her mind waits for it.
        await self._line.tell("here", **shows)
        logger.info("she is here")
        stop = threading.Event()
        ears = Ears(self._listening, self._echo)
        hearing = asyncio.create_task(asyncio.to_thread(ears.listen, self._pid, stop))
        does = (
            self._till_the_game_ends(),
            self._orders.obey(),
            self._listening.live(),
            self._balance.live(),
            self._watch.live(self._head.notice),
            self._feelers.live(lambda: self._balance.stand, self._line.tell),
            self._touch.live(self._line.tell),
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

    async def _heed(self, side: float) -> None:
        await self._way.heed(side)
        await self._orders.glance()

    async def _with(self, there: dict[str, Any]) -> None:
        """Who is in the room now."""
        here = (there["entered"], there["avatar"])
        if here != self._here:
            self._here = here
            self._legs.forget()
            self._head.comes_in()
        self._head.alone = not there["people"]
        self._sight.known = tuple(there["people"])
        if self._head.alone:
            self._head.forget()
        await self._line.tell("room", **there)

    async def _held(self, stand: Stand) -> None:
        """Her mind keeps it on its map."""
        await self._line.tell("held", **asdict(stand))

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
    mouth, sight = Mouth(), await asyncio.to_thread(Sight)
    while True:
        pid = await _her_client()
        try:
            async with open_line(host, port) as line:
                await Body(line, pid, mouth, sight).live()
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
