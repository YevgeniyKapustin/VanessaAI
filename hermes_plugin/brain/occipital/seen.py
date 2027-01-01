"""What is drawn on a moving sticker somebody sent.

The look goes to its still picture. The words stay in Hermes' own cache: one look
per sticker.
"""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

logger = logging.getLogger(__name__)

# The message waits for it, so a slow look leaves the emoji alone.
_TIMEOUT = 12.0


@dataclass(frozen=True, slots=True)
class Drawn:
    # The same for the same sticker, whoever sends it.
    key: str
    emoji: str
    pack: str
    # Its still picture and the suffix of the file; None when there is none.
    still: Callable[[], Awaitable[tuple[bytes, str]]] | None


async def see(drawn: Drawn) -> str | None:
    """The description, in the words Hermes uses itself."""
    from gateway.sticker_cache import build_sticker_injection

    try:
        description = await asyncio.wait_for(_described(drawn), _TIMEOUT)
    except Exception:
        logger.warning("an animated sticker was not seen", exc_info=True)
        return None
    if not description:
        return None
    return build_sticker_injection(description, drawn.emoji, drawn.pack)


async def _described(drawn: Drawn) -> str | None:
    from gateway.sticker_cache import (
        cache_sticker_description_async,
        get_cached_description,
    )

    known = get_cached_description(drawn.key)
    if known:
        return known["description"]
    if drawn.still is None:
        return None
    description = await _look(*await drawn.still())
    if description:
        await cache_sticker_description_async(
            drawn.key, description, drawn.emoji, drawn.pack
        )
    return description


async def _look(picture: bytes, suffix: str) -> str | None:
    from gateway.platforms.base import cache_image_from_bytes_async
    from gateway.sticker_cache import STICKER_VISION_PROMPT
    from tools.vision_tools import vision_analyze_tool

    path = await cache_image_from_bytes_async(picture, ext=suffix)
    answer = json.loads(
        await vision_analyze_tool(image_url=path, user_prompt=STICKER_VISION_PROMPT)
    )
    return answer.get("analysis") if answer.get("success") else None
