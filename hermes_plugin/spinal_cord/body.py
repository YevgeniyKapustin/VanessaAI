"""Her body where a signal came from: what it can do there, and the doing itself.

The brain decides to say, to show or to react and never asks which channel it is.
How that is done in a channel is known to the nerve of that channel alone.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Protocol

from ..brain.cortex.bearings import Spot, Stand
from .marks import VOICE

# Ids of other people's messages in the talk newer than the given one.
Known = Callable[[int], set[int]]


@dataclass(frozen=True, slots=True)
class Place:
    """What her body can do in a place. She is told of nothing else."""

    # The emoji this place lets her put on a message.
    reactions: tuple[str, ...] = ()
    stickers: bool = False
    pictures: bool = False
    buttons: bool = False
    voice: bool = False
    # The gestures of a body that walks there, seen and heard; none: no such body.
    gestures: tuple[str, ...] = ()
    # The feelings its face shows by itself.
    faces: tuple[str, ...] = ()
    # How she can sit and lie there.
    poses: tuple[str, ...] = ()
    # What it has on and can switch, and the other avatars it can wear.
    things: tuple[str, ...] = ()
    avatars: tuple[str, ...] = ()


NOWHERE = Place()


@dataclass(slots=True)
class VoiceNote:
    """A recorded one: its file and its words."""

    file: str
    words: str = ""
    # It is in a chat already.
    gone: bool = False

    @property
    def text(self) -> str:
        """How she finds it later in the talk."""
        return f"{VOICE} {self.words}".strip()


@dataclass(frozen=True, slots=True)
class Picture:
    """What is before her eyes, and how she stood when she looked."""

    jpeg: bytes
    stand: Stand
    # Degrees her head was up, and how many of them her eyes take in from top to bottom.
    up: float
    sight: float
    # How many times wider than high it is, and how high above the floor her eyes were.
    wide: float
    height: float


class Body(Protocol):
    """Bound to the message she answers; what is ``async`` runs on the gateway loop."""

    @property
    def address(self) -> dict[str, Any]:
        """How Hermes names this talk, to begin a turn in it."""

    def follow(self, first: Any) -> None:
        """This message came while she answered ``first``: one answer for both."""

    def quote(self, *, on: bool) -> None:
        """Whether the part of her answer that Hermes sends quotes the message."""

    async def say(self, text: str, *, quote: bool = False) -> bool: ...

    async def show(self, path: str) -> bool:
        """A picture."""

    async def play(self, path: str) -> int | None:
        """A voice note: its id, 0 when that is not known, None when it did not go."""

    async def react(self, emoji: str) -> None:
        """One emoji on the message; a new one takes the place of the old."""

    async def sticker(self, tag: str) -> int | None:
        """The id of the sent message; None when there is no such sticker."""

    def offer(self, answer: str, questions: tuple[str, ...], known: Known) -> None:
        """Questions to ask next, under the answer Hermes is about to send."""


class Voice(Protocol):
    """Her answer said aloud while she is still writing it."""

    async def say(self, sentence: str) -> bool:
        """False: somebody else has the word, no more of it is heard."""

    def done(self) -> None:
        """All of it is there."""


class Walking(Body, Protocol):
    """Of a place with ``gestures``, where people hear each other."""

    def voice(self) -> Voice: ...

    async def move(self, how: str, **more: Any) -> bool:
        """One move of ``motor_cortex/moves.py``, done to the end."""

    async def picture(self) -> Picture | None: ...

    async def photo(self) -> bytes | None:
        """A JPEG of what is before her eyes, as large as she sees it."""

    async def reach(
        self, way: list[Spot], *, near: float, manner: str, walk: bool
    ) -> float | None:
        """Over these spots, or only a turn to the last one: metres still to go to so
        near before it. None when something else has ended it."""

    async def free(self) -> bool:
        """Waits till nobody speaks. False when they have gone on meanwhile."""

    async def look(self) -> str:
        """What is before her eyes, in words; empty when they show nothing."""
