"""In what manner she goes: her mind names it, her legs keep to it all the way."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass

from vrchat.osc import Osc

# From one hop to the next: she is in the air for most of it.
_HOP = 0.95


@dataclass(frozen=True)
class Gait:
    # No more of the stick than this.
    most: float = 1.0
    runs: bool = False
    hops: bool = False

    @asynccontextmanager
    async def kept(
        self, osc: Osc, jump: Callable[[], Awaitable[None]]
    ) -> AsyncIterator[None]:
        osc.send("/input/Run", int(self.runs))
        hopping = asyncio.create_task(_hop(jump)) if self.hops else None
        try:
            yield
        finally:
            osc.send("/input/Run", 0)
            if hopping is not None:
                hopping.cancel()

    def forward(self, stick: float) -> float:
        return max(-self.most, min(self.most, stick))


WALK = Gait()
GAITS = {
    "slowly": Gait(most=0.6),
    "running": Gait(runs=True),
    "jumping": Gait(hops=True),
}


async def _hop(jump: Callable[[], Awaitable[None]]) -> None:
    while True:
        await jump()
        await asyncio.sleep(_HOP)
