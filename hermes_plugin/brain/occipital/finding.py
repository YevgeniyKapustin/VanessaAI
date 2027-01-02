"""Where in the picture before her eyes a thing is: what her feet need to go to it.

What a thing is and where it is are two different looks, as they are in a person.
"""

from __future__ import annotations

import asyncio
import logging
import re
import tempfile
from collections.abc import Awaitable, Callable
from pathlib import Path

logger = logging.getLogger(__name__)

_ASKED = Path(__file__).with_name("finding.md").read_text(encoding="utf-8").strip()
_POINT = re.compile(r"(\d+(?:\.\d+)?)\D+(\d+(?:\.\d+)?)")
_WHOLE = 1000.0

type Describe = Callable[[Path, str], Awaitable[str]]
# Of the width and the height of a picture, from 0 to 1, from the left and the top.
type Point = tuple[float, float]


async def find(describe: Describe, picture: bytes, what: str) -> Point | None:
    """None when it is not in the picture."""
    answer = await asked(describe, picture, _ASKED.replace("{what}", what))
    logger.info("where is %r: %s", what[:40], answer[:60])
    point = _POINT.search(answer)
    if point is None:
        return None
    x, y = (min(1.0, float(number) / _WHOLE) for number in point.groups())
    return x, y


async def asked(describe: Describe, picture: bytes, question: str) -> str:
    """One question to her eyes about one picture."""
    path = await asyncio.to_thread(_kept, picture)
    try:
        return await describe(path, question)
    finally:
        await asyncio.to_thread(path.unlink, missing_ok=True)


def _kept(picture: bytes) -> Path:
    with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as file:
        file.write(picture)
    return Path(file.name)
