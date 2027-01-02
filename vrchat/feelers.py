"""What she feels round her without touching it, where the avatar she wears has rays.

Each ray is a parameter of the avatar that the game tells of whenever it changes: how many
metres it goes before something stops it. ``Ray_High_45_Distance`` goes from the height of
her chest, 45 degrees to her right; a low one goes over the floor.
"""

from __future__ import annotations

import asyncio
import math
import re
from collections.abc import Awaitable, Callable
from dataclasses import asdict

from vrchat.balance import Stand

_NAME = re.compile(r"Ray_(High|Low)_(\d+)_Distance")
# A ray goes so far and no farther.
_REACH = {"High": 6.0, "Low": 3.0}
_SHORT = 0.05
_BEAT = 0.25
_AHEAD, _CLOSE = (330, 0, 30), 0.6
# Of her own movement: so many metres or degrees are news, and above so many degrees from
# beat to beat the rays are behind her turn.
_GONE, _TURNED, _TURNS = 0.4, 12.0, 4.0

Tell = Callable[..., Awaitable[None]]


class Feelers:
    def __init__(self) -> None:
        self._rays: dict[tuple[str, int], float] = {}

    def take(self, name: str, value: float) -> None:
        """One parameter of the avatar. Another avatar has rays of its own or none."""
        if name == "change":
            self._rays.clear()
        elif found := _NAME.fullmatch(name):
            self._rays[found[1], int(found[2])] = value

    def shut(self) -> bool:
        """A wall is close before her, and not only to one side: along that she goes on."""
        ahead = (self._rays.get(("High", side), math.inf) for side in _AHEAD)
        return max(ahead) < _CLOSE

    async def live(self, stands: Callable[[], Stand], tell: Tell) -> None:
        told = before = Stand(math.inf, (0.0, 0.0))
        felt = False
        while True:
            await asyncio.sleep(_BEAT)
            stand = stands()
            turns = abs(stand.heading - before.heading) > _TURNS
            before = stand
            if (self._rays or felt) and not turns and _is_news(stand, told):
                told, felt = stand, bool(self._rays)
                await tell("feels", rays=self._told(), **asdict(stand))

    def _told(self) -> list[tuple[int, float, bool, bool]]:
        """Degrees to her right, metres, whether it meets something, whether it is low."""
        return [
            (side, round(far, 2), far < _REACH[height] - _SHORT, height == "Low")
            for (height, side), far in self._rays.items()
        ]


def _is_news(stand: Stand, told: Stand) -> bool:
    turned = abs(stand.heading - told.heading) > _TURNED
    return turned or math.dist(stand.place, told.place) > _GONE
