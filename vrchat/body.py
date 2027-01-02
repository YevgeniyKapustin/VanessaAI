"""The whole body: what comes from the game goes to her mind, what she wants is done."""

from __future__ import annotations

import asyncio
import base64
import logging
import threading
from collections.abc import Coroutine
from typing import Any

from vrchat import avatar, game, room
from vrchat.ears import Ears
from vrchat.eyes import Eyes, taken
from vrchat.gaze import Gaze
from vrchat.head import Head
from vrchat.legs import Legs
from vrchat.line import Line, open_line
from vrchat.mouth import Mouth
from vrchat.now import THINKS, Now
from vrchat.osc import Osc
from vrchat.people import Person, friend
from vrchat.standing import Standing
from vrchat.way import Way
from vrchat.where import Whereabouts

logger = logging.getLogger(__name__)

_LOOKS_FOR_GAME, _AGAIN = 3.0, 10.0
# A sample of a voice, in bytes.
_SAMPLE = 2


class Body:
    """One life of it, as long as the game and the line are there."""

    def __init__(self, line: Line, pid: int, mouth: Mouth) -> None:
        self._line = line
        self._pid = pid
        self._mouth = mouth
        self._eyes = Eyes()
        self._now = Now()
        osc = Osc()
        self._legs = Legs(osc)
        self._head = head = Head(self._legs, self._friend)
        self._gaze = Gaze(osc, head, self._now)
        self._way = way = Way(self._legs, head)
        self._where = Whereabouts(
            head, lambda: way.follows, lambda where: line.tell("where", **where)
        )
        self._standing = Standing(way, head, self._now, self._where)
        self._loop = asyncio.get_running_loop()
        self._doing: set[asyncio.Task[Any]] = set()

    async def live(self) -> None:
        shows = await asyncio.to_thread(avatar.gestures, self._pid)
        # Before anything else: her mind waits for it.
        await self._line.tell("here", gestures=shows)
        logger.info("she is here, and can show %s", ", ".join(shows))
        stop = threading.Event()
        ears = Ears(self._from_ears(self._voice), self._from_ears(self._phrase))
        hearing = asyncio.create_task(asyncio.to_thread(ears.listen, self._pid, stop))
        game_over = asyncio.create_task(self._till_the_game_ends())
        orders = asyncio.create_task(self._obey())
        standing = asyncio.create_task(self._standing.live())
        gaze = asyncio.create_task(self._gaze.live())
        others = asyncio.create_task(room.watch(self._with))
        try:
            lives = (hearing, game_over, orders, standing, gaze, others)
            done, _ = await asyncio.wait(lives, return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                task.result()
        finally:
            stop.set()
            for task in (*lives[1:], *self._doing):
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
        self._legs.thinking(on=True)
        # Nothing may come of it.
        self._loop.call_later(THINKS, lambda: self._legs.thinking(on=self._now.thinks))
        self._do(self._line.tell("heard", wav=clip))

    async def _heed(self, side: float) -> None:
        await self._way.heed(side)
        await self._glance()

    async def _glance(self) -> None:
        """What is before her eyes now, if it is something else than before."""
        window = game.window(self._pid)
        seen = await asyncio.to_thread(self._eyes.glance, window) if window else None
        if seen:
            await self._line.tell("seen", jpeg=seen, heading=self._head.heading)

    async def _obey(self) -> None:
        known = {
            "say": self._say,
            "sound": self._sound,
            "move": lambda order: self._do(self._move(order)),
            "look": lambda order: self._do(self._look(order["id"])),
            "awake": self._wakes,
        }
        async for order in self._line.orders():
            if does := known.get(order["op"]):
                does(order)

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
        await self._glance()

    async def _with(self, there: dict[str, Any]) -> None:
        """Who is in the room now."""
        if not there["people"]:
            self._head.forget()
        await self._line.tell("room", **there)

    def _friend(self) -> Person | None:
        window = game.window(self._pid)
        picture = taken(window) if window else None
        return friend(picture) if picture else None

    async def _look(self, number: int) -> None:
        window = game.window(self._pid)
        seen = await asyncio.to_thread(self._eyes.look, window) if window else None
        heading = self._head.heading
        await self._line.tell("did", id=number, jpeg=seen or "", heading=heading)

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
