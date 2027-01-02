"""Where she is, who is there and where, what she sees and what her body has just done.

A person has it all the time and without a thought, as one picture, and every region works
from it: her quick look and her cortex, her feelings and her words, her own thoughts.
Nothing here says what to do about it, that is hers.
"""

from __future__ import annotations

import time
from collections import deque
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from html import escape

from ...spinal_cord.body import Picture
from ..hippocampus.floor import Ray
from ..hippocampus.worlds import Worlds
from ..occipital.sight import Sight
from .aloud import Aloud
from .bearings import Stand, ago
from .beside import Beside, Where
from .others import Others
from .skin import Skin

# Her own moves stay with her so long, and so many of them.
_RECENT, _MOVES, _SHORT = 600.0, 6, 80
_WALKS = "You walk after them."
_POSE = "Your body is still as you meant it: `{pose}`."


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
    def __init__(self, sight: Sight, worlds: Worlds) -> None:
        self.sight = sight
        self.aloud = Aloud()
        self.worlds = worlds
        # Her body has told how it stands.
        self._stands = False
        self.others = Others()
        # The chat of that place; 0: her body is nowhere.
        self._chat = 0
        self._place = ""
        self._beside = Beside()
        self._skin = Skin()
        self._moves: deque[Move] = deque(maxlen=_MOVES)
        # What her body is in the middle of, and since when.
        self._doing: list[tuple[str, float]] = []
        # How far the last of these has come; empty: it is not known.
        self._at_it = ""
        # How many times she has come into a world.
        self._entered = 0
        # Called when a move she meant has not come off.
        self.fails: Callable[[str], None] = lambda _news: None
        # How many ways she has begun: a new one ends the one before.
        self.ways = 0

    def enter(self, chat_id: int, place: str, name: str) -> None:
        """Her body is in a place, and talks there with ``name``."""
        self.leave()
        self._chat, self._place = chat_id, place
        self.others = Others(name)

    def leave(self) -> None:
        self._chat, self._beside, self._stands = 0, Beside(), False
        self._skin = Skin()
        self._moves.clear()
        self._doing.clear()
        self.aloud.forget()
        self.sight.forget()
        self.worlds.leave()

    @property
    def together(self) -> bool:
        """Somebody is with her."""
        return bool(self._chat) and self.others.there

    @property
    def misses(self) -> bool:
        """Somebody is with her, and she does not see them."""
        return self.together and not self._beside.where.seen

    def room(
        self, world: str, avatar: str, people: Mapping[str, str], entered: int
    ) -> str:
        """Who is in the room. What is news of it; empty: nothing. ``entered``: how many
        times she has come in somewhere, it may be the same world again."""
        if entered != self._entered:
            self._entered = entered
            self.sight.forget()
            self.worlds.leave()
        self.worlds.enter(world, self.sight.stand if self._stands else None)
        came = self.others.take(world, avatar, people)
        return f"{self.others.name} has come." if came else ""

    def take(self, where: Where, stand: Stand) -> str:
        """What her body tells. What has changed of the other, if it is not she who has
        moved; empty: nothing."""
        before, self.sight.stand = self.sight.stand, stand
        self._stands = True
        self.worlds.now.walked(stand)
        news = self._beside.take(where, before, stand, moving=bool(self._doing))
        return news.format(name=self.others.name)

    def begins(self, what: str, *, way: bool) -> None:
        """A move of her own. ``way``: it leads her somewhere."""
        self._doing.append((what[:_SHORT], time.time()))
        self._at_it = ""
        self.ways += way

    def at_it(self, how: str) -> None:
        """What her body is at just now on the way she is on."""
        self._at_it = how

    def did(self, what: str, *, walked: bool, failed: str) -> None:
        """And the end of it."""
        what = what[:_SHORT]
        self._doing = [one for one in self._doing if one[0] != what]
        self._moves.append(Move(time.time(), what, failed))
        if walked:
            self._beside.walked()

    def held(self, stand: Stand) -> None:
        """Something is in her way there."""
        self.worlds.now.floor.held(stand)

    def felt(self, stand: Stand, rays: list[Ray]) -> None:
        self.worlds.now.felt(stand, rays)

    def touched(self, places: Mapping[str, bool]) -> str:
        """Where a hand of another is on her. What is news of it; empty: nothing."""
        return self._skin.take(places).format(hand=self.others.hand)

    def look(self, picture: Picture) -> None:
        self.sight.look(picture, self.others.for_eyes())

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
            self._beside.told(name, now) if self.together else "",
            self._by(name, now) if self.together else "",
            self._skin.told(now).format(hand=self.others.hand),
            _WALKS if self._beside.where.walks else "",
            _POSE.format(pose=pose) if (pose := self._beside.where.pose) else "",
            self._done(now),
            self.aloud.told(now),
            self.sight.told(now),
        ]
        return _block("\n".join(filter(None, parts)))

    def in_short(self) -> str:
        """For a talk somewhere else."""
        if not self._chat:
            return ""
        beside = f", with {self.others.name}" if self.together else ""
        return _block(f"Your body is meanwhile in {self._place}{beside}.")

    def _by(self, name: str, now: float) -> str:
        """The other has a place among the things too."""
        thing = self.worlds.by(self._beside.where.spot(self.sight.stand), now)
        return f"Right by {name}: {thing}." if thing else ""

    def _done(self, now: float) -> str:
        fresh = [move.told(now) for move in self._moves if now - move.at < _RECENT]
        did = f"Your body did: {'; '.join(fresh)}." if fresh else ""
        doing = [f"`{what}`, begun {ago(now - at)}" for what, at in self._doing]
        how = f": {self._at_it}" if self._at_it else ""
        still = (
            f"Your body is not done yet with {'; '.join(doing)}{how}." if doing else ""
        )
        return "\n".join(filter(None, (did, still)))


def _block(text: str) -> str:
    return f"<around_you>\n{escape(text, quote=False)}\n</around_you>"
