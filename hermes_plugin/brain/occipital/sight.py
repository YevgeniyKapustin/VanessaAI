"""What is before her eyes where she has a body.

A view is looked at as it comes, while the other still speaks, and the last one stays
before her until a new one.
"""

from __future__ import annotations

import asyncio
import logging
import tempfile
from collections.abc import Awaitable, Callable
from pathlib import Path

logger = logging.getLogger(__name__)

# The first time an answer waits for her eyes, so long and no longer.
_WAIT = 0.7


class Sight:
    def __init__(self, describe: Callable[[Path], Awaitable[str]]) -> None:
        self._describe = describe
        self._view = ""
        self._looking: asyncio.Task[None] | None = None

    def look(self, picture: bytes) -> None:
        """Begins to take a new view in. One at a time: what she misses comes again."""
        if self._looking is None or self._looking.done():
            self._looking = asyncio.create_task(self._take_in(picture))

    async def seen(self) -> str:
        """The last view in words, at once; empty when there was none."""
        return self._view or await self.anew(_WAIT)

    async def anew(self, wait: float) -> str:
        """The view she is taking in now, if it comes in time."""
        if self._looking is not None:
            await asyncio.wait({self._looking}, timeout=wait)
        return self._view

    async def _take_in(self, picture: bytes) -> None:
        path = await asyncio.to_thread(_kept, picture)
        try:
            self._view = " ".join((await self._describe(path)).split())
        except Exception:
            logger.warning("she did not make out what she sees", exc_info=True)
        finally:
            await asyncio.to_thread(path.unlink, missing_ok=True)


def _kept(picture: bytes) -> Path:
    with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as file:
        file.write(picture)
    return Path(file.name)
