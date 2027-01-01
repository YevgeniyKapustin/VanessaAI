"""The room her body is in: who speaks there and what is around her.

Only closed rooms for now, where she is alone with her owner. The game tells nobody
whose voice it is, so among strangers she could not know who speaks.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from ...brain.occipital.sight import Sight
from ...config.settings import settings
from ...shared import Shared
from .place import ROOM, TITLE

_AROUND = (
    "You are in VRChat, in a body of your own, in a closed room, alone with {name}. "
    "You hear each other's voices."
)
_SEEN = " Before your eyes: {view}"


class Room:
    def __init__(self, shared: Shared, start: Callable[[], None]) -> None:
        self._start = start
        self._journal = shared.journal
        self._archive = shared.archive
        self._outbox = shared.outbox
        self.sight = Sight(shared.writer.describe)

    def enter(self, adapter: Any) -> None:
        """The channel is on: she can speak there first."""
        self._outbox.connect(adapter, ROOM)
        self._start()

    def open(self) -> None:
        """Her body is there: the room is one of her chats from now on."""
        self._journal.enable_group(ROOM, TITLE)

    def speaker(self) -> tuple[int, str]:
        owner = min(settings.owner_ids, default=0)
        known = self._archive.person(owner)
        name = known.name if known else next(iter(settings.owner_names), "your owner")
        return owner, name

    async def around(self) -> str:
        """Where she is, and what she sees at this moment."""
        around = _AROUND.format(name=self.speaker()[1])
        view = await self.sight.seen()
        return around + _SEEN.format(view=view) if view else around
