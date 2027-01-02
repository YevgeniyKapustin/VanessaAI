"""How others see her: the avatar, what of it is on, how large she is.

The avatar may be changed also by hand, so the game is asked again and again, and her mind
is told what has changed.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import Any

from vrchat import avatar, wardrobe
from vrchat.avatar import Avatar
from vrchat.osc import Osc

logger = logging.getLogger(__name__)

# What it does here, as her mind calls it.
GUISES = ("dress", "size", "wear")
_BEAT = 5.0
# The game needs so long to tell what it has just been told.
_TAKES = 0.7
# A new avatar has to be fetched first.
_FETCHED, _LOOKS = 15.0, 0.5
# So many times larger or smaller at once, and no further in all.
_SIZES = {"grow": 1.5, "shrink": 1 / 1.5}
_LEAST, _MOST = 0.3, 4.0

type Tell = Callable[[dict[str, Any]], Awaitable[None]]


class Guise:
    def __init__(self, osc: Osc, pid: int) -> None:
        self._osc = osc
        self._pid = pid
        self._port: int | None = None
        self._has: dict[str, str] = {}
        self._told: dict[str, Any] | None = None
        self.now = Avatar()

    @property
    def height(self) -> float:
        """Of her eyes above the floor."""
        return self.now.height

    def told(self) -> dict[str, Any]:
        """For her mind."""
        now = self.now
        return {
            "gestures": list(now.gestures),
            "poses": list(now.poses),
            "faces": list(now.faces),
            "things": now.things,
            "avatars": [name for name, one in self._has.items() if one != now.number],
            "size": round(now.size, 2),
        }

    async def learn(self) -> None:
        await asyncio.to_thread(self._ask)

    async def live(self, tell: Tell) -> None:
        """Tells it each time it has changed."""
        while True:
            await self.learn()
            await self.tell(tell)
            await asyncio.sleep(_BEAT)

    async def tell(self, tell: Tell) -> None:
        if (told := self.told()) != self._told:
            self._told = told
            logger.info("how she looks: %s", told)
            await tell(told)

    async def do(self, how: str, **more: Any) -> bool:
        ways = {"dress": self._dress, "size": self._size, "wear": self._wear}
        return await ways[how](**more)

    async def _dress(self, names: list[str], *, on: bool) -> bool:
        """All of them on, or all off."""
        if not all(name in self.now.called for name in names):
            return False
        for name in names:
            self._osc.send(f"/avatar/parameters/{self.now.called[name]}", on)
        so = dict.fromkeys(names, on)
        return await self._till(lambda: so.items() <= self.now.things.items(), _TAKES)

    async def _size(self, way: str) -> bool:
        """``usual``: as the avatar is made."""
        made = self.now.height / self.now.size
        size = self.now.size * _SIZES[way] if way in _SIZES else 1.0
        size = max(_LEAST, min(_MOST, size))
        self._osc.send("/avatar/eyeheight", made * size)
        return await self._till(lambda: abs(self.now.size - size) < 0.1, _TAKES)  # noqa: PLR2004

    async def _wear(self, name: str) -> bool:
        number = self._has.get(name)
        if number is None:
            return False
        self._osc.send("/avatar/change", number)
        return await self._till(lambda: self.now.number == number, _FETCHED)

    async def _till(self, it_is_so: Callable[[], bool], longest: float) -> bool:
        """The game does it in its own time, and not in every world."""
        till = asyncio.get_running_loop().time() + longest
        while not it_is_so():
            if asyncio.get_running_loop().time() > till:
                return False
            await asyncio.sleep(_LOOKS)
            await self.learn()
        return True

    def _ask(self) -> None:
        self._port = self._port or avatar.port(self._pid)
        now = avatar.worn(self._port) if self._port else None
        if now is None:
            self._port = None
            return
        if now.number != self.now.number or not self._has:
            self._has = wardrobe.avatars()
        self.now = now
