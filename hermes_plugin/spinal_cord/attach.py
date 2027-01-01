"""Files in a message she sends outside a Hermes turn.

In a turn Hermes uploads what a ``MEDIA:`` line names. A message of her own does
not pass that code, so it is called from here.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

from ..brain.broca.files import has_file, without_paths


def split(text: str) -> tuple[list[tuple[str, bool]], str]:
    """The files a text names, and its words without them."""
    if not has_file(text):
        return [], text
    from gateway.platforms.base import BasePlatformAdapter

    files, words = BasePlatformAdapter.extract_media(text)
    return files, without_paths(words).strip()


def lost(text: str) -> list[str]:
    """Named files that will not go: not there, or Hermes keeps them private."""
    files, _ = split(text)
    if not files:
        return []
    from gateway.platforms.base import BasePlatformAdapter

    dropped: list[dict[str, str]] = []
    BasePlatformAdapter.filter_media_delivery_paths(files, dropped=dropped)
    return [item["path"] for item in dropped]


async def play(adapter: Any, chat_id: int | str, path: str) -> int | None:
    """A voice note: its id, 0 when that is not known, None when it did not go."""
    sent = await adapter.send_voice(str(chat_id), path, is_voice=True)
    return int(sent.message_id or 0) if sent.success else None


async def upload(adapter: Any, chat_id: int, text: str) -> None:
    """Pictures go as one album, the rest by its kind, as in her answers."""
    place = SimpleNamespace(chat_id=str(chat_id), platform=adapter.platform)
    await adapter.gateway_runner._deliver_media_from_response(
        text, SimpleNamespace(source=place), adapter, {}
    )
