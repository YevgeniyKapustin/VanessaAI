"""Her legs, her hands and the words above her head, by OSC.

An axis keeps its last value, so every move ends with a zero, also one that was broken
off: otherwise she would walk into a wall for ever.
"""

from __future__ import annotations

import asyncio
import logging
import math
import time
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from typing import Any

from vrchat.osc import Osc

logger = logging.getLogger(__name__)

# The emotes an avatar of VRChat usually has in its first menu, by their numbers.
EMOTES = {
    "wave": 1,
    "clap": 2,
    "point": 3,
    "cheer": 4,
    "dance": 5,
    "backflip": 6,
    "sadness": 7,
    "die": 8,
}
# What her head says in any avatar: an axis, how fast, and for how long.
HEAD = {
    "nod": (("LookVertical", -0.5, 0.12), ("LookVertical", 0.5, 0.12)) * 2,
    "shake": (
        ("LookHorizontal", -1.0, 0.07),
        ("LookHorizontal", 1.0, 0.14),
        ("LookHorizontal", -1.0, 0.14),
        ("LookHorizontal", 1.0, 0.07),
    ),
    # Nobody means this one: a voice moves the head.
    "beat": (("LookVertical", -0.3, 0.1), ("LookVertical", 0.3, 0.1)),
}
_WAYS = {
    "forward": ("Vertical", 1.0),
    "back": ("Vertical", -1.0),
    "left": ("Horizontal", -1.0),
    "right": ("Horizontal", 1.0),
}
_AXES = ("Vertical", "Horizontal", "LookHorizontal", "LookVertical")
# Degrees a second of a full turn of the stick: a circle took 1.8 s in the game.
TURNING = 200.0
# Up and down, at the half of the stick.
_TILTING, _SOFTLY = 92.0, 0.5
_PRESS, _GESTURE = 0.15, 1.0
# The box above her: at most so many letters, and a new one not too often.
_BOX, _READING = 144, 3.5


class Legs:
    def __init__(self, osc: Osc) -> None:
        self._osc = osc
        self._one = asyncio.Lock()
        self._caption: asyncio.Task[None] | None = None
        # How far round she has turned, and the turn she is in: how fast, since when.
        self._turned = 0.0
        self._turning: tuple[float, float] | None = None

    @property
    def busy(self) -> bool:
        return self._one.locked()

    @property
    def heading(self) -> float:
        """Degrees to the right from where she stood at first, also in the middle of a
        turn. On a way to somebody her eyes lead her, and it is not counted."""
        speed, since = self._turning or (0.0, 0.0)
        return self._turned + speed * (time.monotonic() - since)

    async def do(self, how: str, **more: Any) -> bool:
        """One move after another. False for one this body does not know."""
        move = getattr(self, f"_{how}", None) if how in _KNOWN else None
        if move is None:
            return False
        async with self._one:
            await move(**more)
        return True

    def stand(self) -> None:
        for axis in _AXES:
            self._osc.send(f"/input/{axis}", 0.0)

    def caption(self, text: str) -> None:
        """Her words above her head, a long phrase by parts."""
        if self._caption is not None:
            self._caption.cancel()
        self._caption = asyncio.create_task(self._show(parts(text)))

    def thinking(self, *, on: bool) -> None:
        self._osc.send("/chatbox/typing", on)

    async def _go(self, way: str, seconds: float) -> None:
        axis, value = _WAYS[way]
        async with self._held(axis, value):
            await asyncio.sleep(seconds)

    async def _turn(self, degrees: float) -> None:
        aside = math.copysign(1.0, degrees)
        async with self._held("LookHorizontal", aside):
            self._turning = (aside * TURNING, time.monotonic())
            try:
                await asyncio.sleep(abs(degrees) / TURNING)
            finally:
                # One broken off has turned her too.
                self._turned, self._turning = self.heading, None

    async def _tilt(self, degrees: float) -> None:
        async with self._held("LookVertical", math.copysign(_SOFTLY, degrees)):
            await asyncio.sleep(abs(degrees) / _TILTING)

    async def _jump(self) -> None:
        self._osc.send("/input/Jump", 1)
        await asyncio.sleep(_PRESS)
        self._osc.send("/input/Jump", 0)

    async def _gesture(self, name: str) -> None:
        for axis, value, seconds in HEAD.get(name, ()):
            async with self._held(axis, value):
                await asyncio.sleep(seconds)
        if name in EMOTES:
            await self._emote(EMOTES[name])

    async def _emote(self, number: int) -> None:
        self._osc.send("/avatar/parameters/VRCEmote", number)
        await asyncio.sleep(_GESTURE)
        self._osc.send("/avatar/parameters/VRCEmote", 0)

    @asynccontextmanager
    async def led(self) -> AsyncIterator[Callable[[float, float], None]]:
        """Her eyes lead her feet for a while: how fast forward, how fast round."""

        def lead(forward: float, aside: float) -> None:
            self._osc.send("/input/Vertical", forward)
            self._osc.send("/input/LookHorizontal", aside)

        async with self._one:
            try:
                yield lead
            finally:
                self.stand()

    @asynccontextmanager
    async def _held(self, axis: str, value: float) -> AsyncIterator[None]:
        self._osc.send(f"/input/{axis}", value)
        try:
            yield
        finally:
            self._osc.send(f"/input/{axis}", 0.0)

    async def _show(self, texts: list[str]) -> None:
        for text in texts:
            # At once, without the keyboard and without the sound of it.
            self._osc.send("/chatbox/input", text, True, False)
            await asyncio.sleep(_READING)


_KNOWN = ("go", "turn", "tilt", "jump", "gesture")


def parts(text: str) -> list[str]:
    """Cut between words, each part fits the box."""
    found = [""]
    for word in text.split():
        line = f"{found[-1]} {word}".strip()
        if len(line) <= _BOX:
            found[-1] = line
        else:
            found.append(word[:_BOX])
    return [part for part in found if part]
