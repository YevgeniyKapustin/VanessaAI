"""What is drawn on an animated sticker somebody sent.

Hermes looks at a still sticker by itself and puts the words into the event. Of
an animated or a video one it takes the emoji only. Telegram gives each of them
a still picture, so the same look goes to that one. The words stay in Hermes'
own cache: one look per sticker.
"""

from __future__ import annotations

import asyncio
import json
import logging
from pathlib import PurePosixPath
from typing import Any

logger = logging.getLogger(__name__)

# The message waits for it, so a slow look leaves the emoji alone.
_TIMEOUT = 12.0


async def see_animated(event: Any) -> None:
    """Puts the description into the event, in the words Hermes uses itself."""
    sticker = getattr(event.raw_message, "sticker", None)
    if sticker is None or not (sticker.is_animated or sticker.is_video):
        return
    from gateway.sticker_cache import build_sticker_injection

    try:
        description = await asyncio.wait_for(_described(sticker), _TIMEOUT)
    except Exception:
        logger.warning("an animated sticker was not seen", exc_info=True)
        return
    if description:
        event.text = build_sticker_injection(
            description, sticker.emoji or "", sticker.set_name or ""
        )


async def _described(sticker: Any) -> str | None:
    from gateway.sticker_cache import (
        cache_sticker_description_async,
        get_cached_description,
    )

    known = get_cached_description(sticker.file_unique_id)
    if known:
        return known["description"]
    if sticker.thumbnail is None:
        return None
    description = await _look(sticker.thumbnail)
    if description:
        await cache_sticker_description_async(
            sticker.file_unique_id,
            description,
            sticker.emoji or "",
            sticker.set_name or "",
        )
    return description


async def _look(picture: Any) -> str | None:
    from gateway.platforms.base import cache_image_from_bytes_async
    from gateway.sticker_cache import STICKER_VISION_PROMPT
    from tools.vision_tools import vision_analyze_tool

    file = await picture.get_file()
    content = bytes(await file.download_as_bytearray())
    suffix = PurePosixPath(file.file_path or "").suffix or ".webp"
    path = await cache_image_from_bytes_async(content, ext=suffix)
    answer = json.loads(
        await vision_analyze_tool(image_url=path, user_prompt=STICKER_VISION_PROMPT)
    )
    return answer.get("analysis") if answer.get("success") else None
