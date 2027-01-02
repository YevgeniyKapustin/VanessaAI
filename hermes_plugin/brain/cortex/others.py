"""Who is with her in the place where her body is, and who has just come or gone."""

from __future__ import annotations

import time
from collections.abc import Iterable, Mapping

from ..hippocampus.stems import stems
from .bearings import ago

# So long it is news that somebody came.
_FRESH = 180.0
_ONE = 1
# Nobody sees a smaller difference in her size.
_USUAL = (0.9, 1.1)
_THEM = ("him", "her", "them", "me", "you", "него", "нему", "ней", "нее", "тебе", "ним")
# Names and avatars are chosen by people: nobody needs them longer.
_LONGEST = 40


class Others:
    def __init__(self, name: str = "") -> None:
        """``name``: whom she talks with there, as she knows them."""
        self.name = name
        self._world = self._avatar = ""
        # How many times larger than usual she is, and what she has switched.
        self._size, self._switched = 1.0, ""
        # None: nobody has told her yet.
        self._people: dict[str, str] | None = None
        self._came = self._left = 0.0

    @property
    def there(self) -> bool:
        return bool(self._people)

    @property
    def hand(self) -> str:
        """Whose hand it is that touches her: with several there nobody tells her."""
        return self.name if len(self._people or ()) == _ONE else "Somebody"

    def is_one(self, called: str) -> bool:
        """It is somebody who is with her, not a thing."""
        names = stems(" ".join((self.name, *(self._people or ()))))
        return called in _THEM or bool(names & stems(called))

    def is_elsewhere(self, world: str) -> bool:
        """It is another world than the one she was in."""
        return bool(self._world) and world[:_LONGEST] != self._world

    def take(self, world: str, avatar: str, people: Mapping[str, str]) -> bool:
        """The room as it is now. True when somebody has come in."""
        before, now = self._people, time.time()
        self._world, self._avatar = world[:_LONGEST], avatar[:_LONGEST]
        self._people = {
            name[:_LONGEST]: worn[:_LONGEST] for name, worn in people.items()
        }
        if before is None:
            return False
        came = bool(self._people.keys() - before.keys())
        self._came = now if came else self._came
        self._left = now if before.keys() - self._people.keys() else self._left
        return came

    def looks(self, size: float, switched: Iterable[str]) -> None:
        """How she herself looks there."""
        self._size, self._switched = size, ", ".join(switched)

    def told(self, now: float) -> str:
        """In words for her."""
        world = f'It is the world "{self._world}".' if self._world else ""
        avatar = f'You wear the avatar "{self._avatar}".' if self._avatar else ""
        return " ".join(filter(None, (world, avatar, self._own(), self._who(now))))

    def _own(self) -> str:
        switched = f"Switched in it: {self._switched}." if self._switched else ""
        if _USUAL[0] < self._size < _USUAL[1]:
            return switched
        return f"You are {self._size:.1f} times your usual size. {switched}".strip()

    def for_eyes(self) -> str:
        """Whom her eyes may meet, for the one that puts the picture in words."""
        there = [_one(*person) for person in (self._people or {}).items()]
        others = f"With them there: {', '.join(there)}. " if there else ""
        own = f'They themselves wear the avatar "{self._avatar}".'
        return others + own if self._avatar else others.strip()

    def _who(self, now: float) -> str:
        if self._people is None:
            return ""
        if not self._people:
            left = f" {self.name} left {ago(now - self._left)}." if self._left else ""
            return f"Nobody else is there.{left}"
        fresh = now - self._came < _FRESH
        came = f", came {ago(now - self._came)}" if fresh else ""
        names = ", ".join(_one(*person) for person in self._people.items())
        if len(self._people) == _ONE:
            return (
                f"{self.name} is there with you, nobody else: {names}{came}. "
                "You hear each other's voices."
            )
        return f"There with you, and all hear your voice: {names}{came}."


def _one(name: str, avatar: str) -> str:
    worn = f' in the avatar "{avatar}"' if avatar else ""
    return f'"{name}"{worn}'
