"""Where the other is from her, as her body remembers it: her mind is told of it each time
it has changed."""

from __future__ import annotations

import logging
import math
from collections.abc import Awaitable, Callable
from dataclasses import asdict, dataclass
from typing import Any

from vrchat.balance import Place, around
from vrchat.head import Head

logger = logging.getLogger(__name__)

# What is no news: so many degrees and so many times nearer or farther.
_TURNED, _ASIDE, _NEARER = 20.0, 30.0, 1.3
# And so many metres of her own steps.
_GONE = 1.0
_LEAST = 0.1


@dataclass(frozen=True)
class Where:
    # How far round her body stands turned, in degrees to the right.
    heading: float
    # And where it stands.
    place: Place
    walks: bool
    # The other is before her eyes now.
    seen: bool
    # Degrees to her right and metres; None: she does not know where they are.
    side: float | None
    metres: float | None
    # How she sits or lies; empty: she stands.
    pose: str = ""

    def is_news(self, told: Where | None) -> bool:
        if told is None or self._how() != told._how() or self._has_moved(told):
            return True
        if None in (self.side, told.side):
            return self.side != told.side
        aside = abs(around(self.side - told.side))
        far = self.metres / told.metres
        return aside > _ASIDE or not 1 / _NEARER < far < _NEARER

    def _how(self) -> tuple[bool, bool, str]:
        return self.seen, self.walks, self.pose

    def _has_moved(self, told: Where) -> bool:
        turned = abs(around(self.heading - told.heading)) > _TURNED
        return turned or math.dist(self.place, told.place) > _GONE


class Whereabouts:
    def __init__(
        self,
        head: Head,
        walks: Callable[[], bool],
        pose: Callable[[], str],
        tell: Callable[[dict[str, Any]], Awaitable[None]],
    ) -> None:
        self._head = head
        self._walks = walks
        self._pose = pose
        self._tell = tell
        self._told: Where | None = None

    async def tell(self) -> None:
        """Nothing while it is as she told it last."""
        now = self._now()
        if now.is_news(self._told):
            self._told = now
            logger.info("the other: %s", now)
            await self._tell(asdict(now))

    def _now(self) -> Where:
        seen, head, stand = self._head.seen, self._head, self._head.stand
        right, ahead = stand.place
        return Where(
            heading=round(stand.heading, 1),
            place=(round(right, 1), round(ahead, 1)),
            walks=self._walks(),
            seen=head.sees,
            side=round(seen.side, 1) if seen else None,
            metres=max(_LEAST, round(seen.metres, 1)) if seen else None,
            pose=self._pose(),
        )
