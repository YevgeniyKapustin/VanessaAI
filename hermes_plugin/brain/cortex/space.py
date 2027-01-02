"""Where she is, who is there and where, what she sees and what her body has just done.

A person has it all the time and without a thought, as one picture, and every region works
from it: her quick look and her cortex, her feelings and her words, her own thoughts.
Nothing here says what to do about it, that is hers.
"""

from __future__ import annotations

import time
from collections import deque
from collections.abc import Mapping
from dataclasses import dataclass
from html import escape

from ..occipital.sight import Sight
from .bearings import Stand, ago, side
from .others import Others

# Her own moves stay with her so long, and so many of them.
_RECENT, _MOVES, _SHORT = 600.0, 6, 80
# Nearer or farther by so many times catches her eye.
_CAUGHT = 2.0
# Within so many degrees she has not turned away herself.
_STILL = 15.0
_WALKS = "You walk after them."


@dataclass(frozen=True, slots=True)
class Where:
    """The one beside her, as her eyes had them last."""

    # Degrees to her right; None: she does not know where they are.
    side: float | None
    metres: float | None
    seen: bool
    walks: bool

    def told(self, name: str, unseen: float) -> str:
        """``unseen``: for how long she has not seen them."""
        if self.side is None or self.metres is None:
            return f"You do not know where {name} is."
        place = f"{side(self.side)}, about {max(1, round(self.metres))} m away"
        if self.seen:
            return f"{name} is {place}."
        return f"You do not see {name}: {ago(unseen)} they were {place}."


_NOWHERE = Where(None, None, seen=False, walks=False)


@dataclass(frozen=True, slots=True)
class Move:
    at: float
    what: str
    # What has come in the way; empty when it is done.
    failed: str

    def told(self, now: float) -> str:
        failed = f", but {self.failed}" if self.failed else ""
        return f"`{self.what}` {ago(now - self.at)}{failed}"


class Space:
    def __init__(self, sight: Sight) -> None:
        self.sight = sight
        self.others = Others()
        # The chat of that place; 0: her body is nowhere.
        self._chat = 0
        self._place = ""
        self._where = _NOWHERE
        self._seen_at = 0.0
        self._noticed: float | None = None
        self._moves: deque[Move] = deque(maxlen=_MOVES)
        # She is in the middle of a move.
        self._moving = False
        # How many ways she has begun: a new one ends the one before.
        self.ways = 0

    def enter(self, chat_id: int, place: str, name: str) -> None:
        """Her body is in a place, and talks there with ``name``."""
        self.leave()
        self._chat, self._place = chat_id, place
        self.others = Others(name)

    def leave(self) -> None:
        self._chat, self._where, self._noticed = 0, _NOWHERE, None
        self._moves.clear()
        self.sight.forget()

    @property
    def together(self) -> bool:
        """Somebody is with her."""
        return bool(self._chat) and self.others.there

    def room(self, world: str, avatar: str, people: Mapping[str, str]) -> bool:
        """Who is in the room. True when somebody has come in."""
        if self.others.is_elsewhere(world):
            self.sight.forget()
        return self.others.take(world, avatar, people)

    def take(self, where: Where, stand: Stand) -> bool:
        """What her body tells. True when they have come nearer, gone off or out of her
        sight, and it is not she who has moved."""
        turned = stand.heading - self.sight.stand.heading
        lost = self._where.seen and not where.seen
        if where.seen or lost:
            self._seen_at = time.time()
        self._where = where
        self.sight.stand = stand
        if lost:
            return not self._moving and abs(turned) < _STILL
        return self._catches(where.metres) if where.seen else False

    def _catches(self, metres: float | None) -> bool:
        """It is they who have come or gone, not she."""
        before = self._noticed
        if self._moving or self._where.walks or not (before and metres):
            self._noticed = metres
            return False
        if 1 / _CAUGHT < metres / before < _CAUGHT:
            return False
        self._noticed = metres
        return True

    def begins(self, *, way: bool) -> None:
        """A move of her own. ``way``: it leads her somewhere."""
        self._moving = True
        self.ways += way

    def did(self, what: str, *, walked: bool, failed: str) -> None:
        """And the end of it."""
        self._moving = False
        self._moves.append(Move(time.time(), what[:_SHORT], failed))
        if walked:
            self._noticed = None

    def look(self, picture: bytes, stand: Stand) -> None:
        self.sight.look(picture, stand, self.others.for_eyes())

    def is_in(self, chat_id: int) -> bool:
        return bool(self._chat) and chat_id == self._chat

    def shown(self) -> str:
        """The whole of it; empty when her body is nowhere."""
        if not self._chat:
            return ""
        now, name = time.time(), self.others.name
        parts = [
            f"You are in {self._place}, in a body of your own.",
            self.others.told(now),
            self._where.told(name, now - self._seen_at) if self.together else "",
            _WALKS if self._where.walks else "",
            self._done(now),
            self.sight.told(now),
        ]
        return _block("\n".join(filter(None, parts)))

    def in_short(self) -> str:
        """For a talk somewhere else."""
        if not self._chat:
            return ""
        beside = f", with {self.others.name}" if self.together else ""
        return _block(f"Your body is meanwhile in {self._place}{beside}.")

    def _done(self, now: float) -> str:
        fresh = [move.told(now) for move in self._moves if now - move.at < _RECENT]
        return f"Your body did: {'; '.join(fresh)}." if fresh else ""


def _block(text: str) -> str:
    return f"<around_you>\n{escape(text, quote=False)}\n</around_you>"
