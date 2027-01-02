"""The room her body is in: who speaks there and what she can do.

Only closed rooms for now, where she is alone with her owner. The game tells nobody
whose voice it is, so among strangers she could not know who speaks.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Mapping
from dataclasses import replace
from typing import Any

from ...brain.brainstem.alarm import VOICE, Alarm
from ...config.settings import settings
from ...shared import Shared
from ..body import Place
from .place import PLACE, ROOM, TITLE

# However sleepy she is, somebody beside her keeps her from nodding off.
_ROUSED = 0.3
_LONGEST = 40
# So many phrases tell in which language they talk.
_LAST = 12


class Room:
    def __init__(self, shared: Shared, start: Callable[[], None]) -> None:
        self._start = start
        self._journal = shared.journal
        self._archive = shared.archive
        self._outbox = shared.outbox
        self._tiredness = shared.inside.tiredness
        self.space = shared.inside.space
        self.face = shared.inside.feelings.face
        self.place: Place = PLACE
        owner = min(settings.owner_ids, default=0)
        self._alarm = Alarm(shared.outbox.post, owner, VOICE)

    def enter(self, adapter: Any) -> None:
        """The channel is on: she can speak there first."""
        self._outbox.connect(adapter, ROOM)
        self._start()

    def open(self) -> None:
        """Her body is there: the room is one of her chats from now on."""
        self._journal.enable_group(ROOM, TITLE)
        self.space.enter(ROOM, TITLE, self.speaker()[1])

    def talk(self) -> str:
        """What was said here last."""
        said = self._journal.log(ROOM, _LAST)
        return " ".join(one.content for one in said)

    def says(self, words: str) -> None:
        self.space.aloud.says(words)

    def said(self, words: str, left: str) -> None:
        """Only what has been heard is a part of the talk."""
        self.space.aloud.over(words, left, time.time())
        if words:
            self._journal.add_own(ROOM, f"{words}—" if left else words)

    async def sounded(self, error: Exception | None, *, mute: bool) -> None:
        """Whether her voice has come. Of a service that gives none her owner has to
        know: she says it there above her head, where nobody may be looking."""
        self.space.aloud.mute = mute
        if error:
            await self._alarm.failed(error)
        elif not mute:
            self._alarm.worked()

    def able(self, told: Mapping[str, Any]) -> None:
        """What she can show in the avatar she wears, and how she looks in it now. The
        names are of strangers who made it: one short line each."""
        things: Mapping[str, bool] = told.get("things", {})
        self.place = replace(
            PLACE,
            gestures=tuple(told.get("gestures", ())) or PLACE.gestures,
            poses=tuple(told.get("poses", ())),
            faces=tuple(told.get("faces", ())),
            things=tuple(map(_name, things)),
            avatars=tuple(map(_name, told.get("avatars", ()))),
        )
        parts = {_name(name): on for name, on in things.items()}
        self.space.others.looks(float(told.get("size", 1.0)), parts)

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


def _name(name: str) -> str:
    return " ".join(name.split())[:_LONGEST]
