"""The first look at a photo that caught her: what is on it, before she feels it.

The one description the album makes of every picture, only sooner.
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from ...spinal_cord.signal import Signal

# So many tries the album gives a picture: taken while it is looked at here.
_TAKEN = 3


def file_name(message: Signal, source: Path) -> str:
    return f"{message.chat_id}_{message.message_id}_{source.name}"


async def glimpse(album: Any, message: Signal) -> str:
    """What the pictures of this very message show."""
    names = [file_name(message, Path(source)) for source in message.pictures]
    seen = await asyncio.gather(*(_look(album, message.chat_id, one) for one in names))
    return " ".join(filter(None, seen))


async def _look(album: Any, chat_id: int, name: str) -> str:
    rows = album.db.rows(
        "SELECT id, caption, tries FROM photos WHERE chat_id = ? AND file = ? "
        "ORDER BY id DESC LIMIT 1",
        chat_id,
        name,
    )
    if not rows:
        return ""
    number, caption, tries = rows[0]
    # Looked at already, or the album is at it now.
    if caption or tries:
        return caption
    album.db.write("UPDATE photos SET tries = ? WHERE id = ?", _TAKEN, number)
    said = ""
    try:
        said = await album.caption(number, name)
    finally:
        # Nothing came of it: the album tries again later.
        if not said:
            album.db.write("UPDATE photos SET tries = 1 WHERE id = ?", number)
    return said
