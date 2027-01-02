"""Where the other is from her, as her body remembers it: her mind is told of it each time
it has changed."""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from dataclasses import asdict, dataclass
from typing import Any

from vrchat.head import Head, around

logger = logging.getLogger(__name__)

# What is no news: so many degrees and so many times nearer or farther.
_TURNED, _ASIDE, _NEARER = 20.0, 30.0, 1.3


@dataclass(frozen=True)
class Where:
    # How far round her body stands turned, in degrees to the right.
    heading: float
    walks: bool
    # The other is before her eyes now.
    seen: bool
    # Degrees to her right and metres; None: she does not know where they are.
    side: float | None
    metres: float | None

    def is_news(self, told: Where | None) -> bool:
        if told is None or (self.seen, self.walks) != (told.seen, told.walks):
            return True
        if abs(around(self.heading - told.heading)) > _TURNED:
            return True
        if None in (self.side, told.side):
            return self.side != told.side
        aside = abs(around(self.side - told.side))
        far = self.metres / told.metres
        return aside > _ASIDE or not 1 / _NEARER < far < _NEARER


class Whereabouts:
    def __init__(
        self,
        head: Head,
        walks: Callable[[], bool],
        tell: Callable[[dict[str, Any]], Awaitable[None]],
    ) -> None:
        self._head = head
        self._walks = walks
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
        seen, head = self._head.seen, self._head
        return Where(
            heading=round(head.heading, 1),
            walks=self._walks(),
            seen=head.sees,
            side=round(seen.side, 1) if seen else None,
            metres=round(seen.metres, 1) if seen else None,
        )
