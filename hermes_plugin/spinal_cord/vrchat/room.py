"""The room her body is in: who speaks there and what is around her.

Only closed rooms for now, where she is alone with her owner. The game tells nobody
whose voice it is, so among strangers she could not know who speaks.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace
from typing import Any

from ...brain.cortex.space import Space
from ...brain.occipital.sight import Sight
from ...config.settings import settings
from ...shared import Shared
from ..body import Place
from .place import PLACE, ROOM, TITLE

_AROUND = (
    "You are in VRChat, in a body of your own, in a closed room, alone with {name}. "
    "You hear each other's voices. {where}"
)
_SEEN = " Before your eyes: {view}"
# However sleepy she is, somebody beside her keeps her from nodding off.
_ROUSED = 0.3


@dataclass(frozen=True)
class Scene:
    """What goes with every word there."""

    place: Place
    around: str


class Room:
    def __init__(self, shared: Shared, start: Callable[[], None]) -> None:
        self._start = start
        self._journal = shared.journal
        self._archive = shared.archive
        self._outbox = shared.outbox
        self._tiredness = shared.inside.tiredness
        self.sight = Sight(shared.writer.describe)
        self.space = Space()
        self._place = PLACE

    def enter(self, adapter: Any) -> None:
        """The channel is on: she can speak there first."""
        self._outbox.connect(adapter, ROOM)
        self._start()

    def open(self, gestures: Iterable[str]) -> None:
        """Her body is there: the room is one of her chats from now on. ``gestures``:
        what she can show in the avatar she wears."""
        self._place = replace(PLACE, gestures=tuple(gestures) or PLACE.gestures)
        self._journal.enable_group(ROOM, TITLE)

    def speaker(self) -> tuple[int, str]:
        owner = min(settings.owner_ids, default=0)
        known = self._archive.person(owner)
        name = known.name if known else next(iter(settings.owner_names), "your owner")
        return owner, name

    def alertness(self) -> float:
        """Asleep she speaks to nobody, till somebody has woken her."""
        now, rhythm = time.time(), self._tiredness.rhythm
        state = rhythm.state(now)
        if state.asleep and not rhythm.up(state, now):
            return 0.0
        return max(_ROUSED, self._tiredness.alertness(now))

    async def scene(self) -> Scene:
        """Where she is, and what she sees at this moment."""
        return Scene(self._place, await self._around())

    async def _around(self) -> str:
        name = self.speaker()[1]
        around = _AROUND.format(name=name, where=self.space.told(name))
        view = await self.sight.seen()
        return around + _SEEN.format(view=view) if view else around
