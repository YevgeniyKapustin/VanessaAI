"""Another's hand on her, where the avatar she wears can feel it.

Each place is a parameter of the avatar that the game tells of whenever it changes: how
near its middle the hand is, from 0 to 1. ``Touch_LeftShoulder`` is her left shoulder.
"""

from __future__ import annotations

import asyncio
import logging
import re
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

logger = logging.getLogger(__name__)

_NAME = re.compile(r"Touch_([A-Za-z]{1,24})")
_WORD = re.compile(r"(?<=[a-z])(?=[A-Z])")
_BEAT = 0.25
# The edge of a place flickers: a hand is off it only after so many seconds.
_FELT, _OFF = 0.05, 0.6
# A hand that has moved so much in one place strokes her.
_STROKES = 0.6

Tell = Callable[..., Awaitable[None]]


@dataclass
class Hand:
    near: float = 0.0
    moved: float = 0.0
    last: float = 0.0


class Touch:
    def __init__(self) -> None:
        self._hands: dict[str, Hand] = {}

    def take(self, name: str, value: float) -> None:
        """One parameter of the avatar. Another avatar feels in places of its own or none."""
        if name == "change":
            self._hands.clear()
        elif found := _NAME.fullmatch(name):
            self._feel(_WORD.sub(" ", found[1]).lower(), float(value))

    def _feel(self, place: str, near: float) -> None:
        hand = self._hands.setdefault(place, Hand())
        now = time.monotonic()
        if max(near, hand.near) > _FELT:
            hand.last = now
        hand.moved += abs(near - hand.near) if min(near, hand.near) > _FELT else 0.0
        hand.near = near

    def _felt(self) -> dict[str, bool]:
        """The places where a hand is now, and whether it strokes her there."""
        now, felt = time.monotonic(), {}
        for place, hand in self._hands.items():
            if hand.near > _FELT or (hand.last and now - hand.last < _OFF):
                felt[place] = hand.moved > _STROKES
            else:
                hand.moved = 0.0
        return felt

    async def live(self, tell: Tell) -> None:
        told: dict[str, bool] = {}
        while True:
            await asyncio.sleep(_BEAT)
            if (felt := self._felt()) != told:
                told = felt
                logger.info("touched: %s", felt)
                await tell("touch", places=felt)
