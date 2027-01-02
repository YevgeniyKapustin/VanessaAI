"""The whole body: what comes from the game goes to her mind, what she wants is done."""

from __future__ import annotations

import asyncio
import base64
import logging
import threading
from collections.abc import Coroutine
from typing import Any

from vrchat import game
from vrchat.ears import Ears
from vrchat.eyes import Eyes, taken
from vrchat.legs import Legs
from vrchat.line import Line, open_line
from vrchat.mouth import Mouth
from vrchat.osc import Osc
from vrchat.people import Person, friend
from vrchat.standing import Standing
from vrchat.way import Way

logger = logging.getLogger(__name__)

_LOOKS_FOR_GAME, _AGAIN = 3.0, 10.0
# She has heard it and thinks: the dots above her head, no longer than this.
_THINKS = 8.0


class Body:
    """One life of it, as long as the game and the line are there."""

    def __init__(self, line: Line, pid: int, mouth: Mouth) -> None:
        self._line = line
        self._pid = pid
        self._mouth = mouth
        self._eyes = Eyes()
        self._legs = Legs(Osc())
        self._way = Way(self._legs, self._friend)
        self._standing = Standing(self._way, self._where)
        self._loop = asyncio.get_running_loop()
        self._doing: set[asyncio.Task[Any]] = set()
        self._dots: asyncio.TimerHandle | None = None
        self._silent = True

    async def live(self) -> None:
        stop = threading.Event()
        ears = Ears(self._from_ears(self._voice), self._from_ears(self._phrase))
        hearing = asyncio.create_task(asyncio.to_thread(ears.listen, self._pid, stop))
        game_over = asyncio.create_task(self._till_the_game_ends())
        orders = asyncio.create_task(self._obey())
        standing = asyncio.create_task(self._standing.live())
        try:
            await self._line.tell("here")
            logger.info("she is here")
            lives = (hearing, game_over, orders, standing)
            done, _ = await asyncio.wait(lives, return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                task.result()
        finally:
            stop.set()
            for task in (game_over, orders, standing, *self._doing):
                task.cancel()
            self._way.stay()
            self._legs.stand()
            await asyncio.wait({hearing})

    def _from_ears(self, heard: Any) -> Any:
        """The ears have a thread of their own."""
        return lambda what: self._loop.call_soon_threadsafe(heard, what)

    def _voice(self, side: float) -> None:
        """Somebody begins to speak: she turns to them and looks."""
        self._standing.listens = True
        self._do(self._line.tell("voice"))
        self._do(self._heed(side))

    def _phrase(self, clip: bytes) -> None:
        logger.info("heard %.1f s", len(clip) / 32000)
        self._standing.listens = False
        self._thinks(on=True)
        self._do(self._line.tell("heard", wav=clip))

    async def _heed(self, side: float) -> None:
        await self._way.heed(side)
        window = game.window(self._pid)
        seen = await asyncio.to_thread(self._eyes.glance, window) if window else None
        if seen:
            await self._line.tell("seen", jpeg=seen)

    async def _obey(self) -> None:
        known = {
            "say": self._say,
            "sound": self._sound,
            "move": lambda order: self._do(self._move(order)),
            "look": lambda order: self._do(self._look(order["id"])),
        }
        async for order in self._line.orders():
            if does := known.get(order["op"]):
                does(order)

    def _say(self, order: dict[str, Any]) -> None:
        logger.info("says: %s", order["text"])
        self._silent = True
        self._thinks(on=False)
        self._legs.caption(order["text"])

    def _sound(self, order: dict[str, Any]) -> None:
        if self._silent:
            self._silent = False
            logger.info("her voice begins")
        self._mouth.say(order["rate"], base64.b64decode(order["pcm"]))

    async def _move(self, order: dict[str, Any]) -> None:
        more = {k: v for k, v in order.items() if k not in ("op", "id")}
        logger.info("moves: %s", more)
        await self._line.tell("did", id=order["id"], done=await self._way.do(**more))

    async def _where(self, person: str, walks: bool) -> None:
        logger.info("beside her: %s", person or "nobody")
        await self._line.tell("where", person=person, walks=walks)

    def _friend(self) -> Person | None:
        window = game.window(self._pid)
        picture = taken(window) if window else None
        return friend(picture) if picture else None

    async def _look(self, number: int) -> None:
        window = game.window(self._pid)
        seen = await asyncio.to_thread(self._eyes.look, window) if window else None
        await self._line.tell("did", id=number, jpeg=seen or "")

    def _thinks(self, *, on: bool) -> None:
        if self._dots is not None:
            self._dots.cancel()
        self._legs.thinking(on=on)
        later = self._loop.call_later
        self._dots = later(_THINKS, lambda: self._thinks(on=False)) if on else None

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
