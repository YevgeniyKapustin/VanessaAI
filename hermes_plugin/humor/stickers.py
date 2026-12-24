"""The sticker pack she has; which one and when is her choice."""

from __future__ import annotations

import logging
from typing import Any

from ..config.content import load_yaml
from ..config.settings import settings

logger = logging.getLogger(__name__)


class Stickers:
    def __init__(self) -> None:
        raw = load_yaml("stickers.yaml")
        self._pack = str(raw["pack"])
        self._catalog: dict[str, dict[str, Any]] = raw["stickers"]
        self._aliases: dict[str, str] = raw["aliases"]
        self._files: list[str] = []

    def tags(self) -> str:
        """Empty when the bot has no stickers: then it never hears of them."""
        if not settings.stickers:
            return ""
        return "; ".join(
            f"{tag} ({item['description']})" for tag, item in self._catalog.items()
        )

    def pick(self, tag: str | None) -> str | None:
        """The sticker of the pack she chose, or None."""
        if not settings.stickers:
            return None
        name = (tag or "").lower()
        name = self._aliases.get(name, name)
        return name if name in self._catalog else None

    async def send(self, bot: Any, chat_id: int, tag: str) -> int | None:
        """Id of the sent message, None when the pack has no such place."""
        index = int(self._catalog[tag]["index"])
        if not self._files:
            pack = await bot.get_sticker_set(self._pack)
            self._files = [sticker.file_id for sticker in pack.stickers]
        if index >= len(self._files):
            return None
        sent = await bot.send_sticker(chat_id=chat_id, sticker=self._files[index])
        return sent.message_id
