"""The one who is with her: where they are, and which of the two has moved.

What her eyes show when she turns is the same as when the other walks off. A person knows
which it was by the feeling of their own movement, and so does she.
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass

from .bearings import Spot, Stand, ago, around, side

# Nearer or farther by so many times catches her eye.
_CAUGHT = 2.0
# Within so many degrees she has not turned away herself.
_STILL = 15.0
# Her eyes tell a distance so badly: in metres, and of the distance itself.
_ABOUT, _OF_IT = 1.2, 0.4
# So much is a move of her own, and it is news for so many seconds.
_TURNED, _WALKED, _NEWS = 60.0, 1.5, 20.0
# They have stood there for so many seconds: worth a word.
_STOOD = 5.0
# So near the name over their head is easily above her sight.
_CLOSE = 1.6


@dataclass(frozen=True, slots=True)
class Where:
    """The one beside her, as her eyes had them last."""

    # Degrees to her right; None: she does not know where they are.
    side: float | None
    metres: float | None
    seen: bool
    walks: bool
    # How she sits or lies herself; empty: she stands.
    pose: str = ""

    def spot(self, stand: Stand) -> Spot | None:
        if self.side is None or self.metres is None:
            return None
        return Stand(stand.heading + self.side, stand.place).ahead(self.metres)


NOWHERE = Where(None, None, seen=False, walks=False)


class Beside:
    def __init__(self) -> None:
        self.where = NOWHERE
        self._seen_at = 0.0
        # How far they were when it last caught her eye.
        self._noticed: float | None = None
        # Where they stand, and since when.
        self._spot: Spot | None = None
        self._since = 0.0
        # How she stood before her own last move, and when that was.
        self._stood = Stand()
        self._moved_at = 0.0

    def walked(self) -> None:
        """She has gone somewhere herself: how far they are is no news."""
        self._noticed = None

    def take(self, where: Where, before: Stand, stand: Stand, *, moving: bool) -> str:
        """What her body tells. What they have done, if it is not she who has moved;
        empty: nothing that catches her eye."""
        lost = self.where.seen and not where.seen
        if where.seen or lost:
            self._seen_at = time.time()
        self.where = where
        self._feel(stand)
        if lost:
            aside = abs(stand.heading - before.heading)
            return "" if moving or aside >= _STILL else "You have lost sight of {name}."
        if not where.seen:
            return ""
        self._place(where, stand)
        return self._catches(where.metres, moving=moving)

    def _feel(self, stand: Stand) -> None:
        turned = abs(stand.heading - self._stood.heading)
        if turned > _TURNED or math.dist(stand.place, self._stood.place) > _WALKED:
            self._stood, self._moved_at = stand, time.time()

    def _place(self, where: Where, stand: Stand) -> None:
        spot = where.spot(stand)
        if spot is None or where.metres is None:
            return
        off = max(_ABOUT, _OF_IT * where.metres)
        if self._spot is None or math.dist(spot, self._spot) > off:
            self._spot, self._since = spot, time.time()

    def _catches(self, metres: float | None, *, moving: bool) -> str:
        before = self._noticed
        if moving or self.where.walks or not (before and metres):
            self._noticed = metres
            return ""
        if 1 / _CAUGHT < metres / before < _CAUGHT:
            return ""
        self._noticed = metres
        nearer = metres < before
        return "{name} has come nearer." if nearer else "{name} has gone farther off."

    def told(self, name: str, now: float) -> str:
        where = self.where
        if where.side is None or where.metres is None:
            return f"You do not know where {name} is."
        far = f"about {max(1, round(where.metres))} m away"
        place = f"{side(around(where.side))}, {far}"
        own = now - self._moved_at < _NEWS
        if where.seen:
            return f"{name} is {place}.{self._still(now, own=own)}"
        unseen = f"You do not see {name}: {ago(now - self._seen_at)} they were {place}."
        if own and self._moved_at >= self._seen_at:
            return f"{unseen} It is you who have turned or walked since."
        close = where.metres < _CLOSE
        return f"{unseen} So near one is easily out of sight." if close else unseen

    def _still(self, now: float, *, own: bool) -> str:
        stood = now - self._since
        if stood < _STOOD:
            return ""
        mine = ": it is you who have turned or walked" if own else ""
        return f" They have not moved for {stood:.0f} seconds{mine}."
