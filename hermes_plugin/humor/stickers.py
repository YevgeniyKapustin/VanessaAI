"""The sticker pack she has; which one and when is her choice."""

from __future__ import annotations

import logging
from typing import Any

from ..config.content import load_yaml

logger = logging.getLogger(__name__)


class Stickers:
    def __init__(self) -> None:
        raw = load_yaml("stickers.yaml")
        self._pack = str(raw["pack"])
        self._catalog: dict[str, dict[str, Any]] = raw["stickers"]
        self._aliases: dict[str, str] = raw["aliases"]
        self._files: list[str] = []

    def tags(self) -> str:
        return "; ".join(
            f"{tag} ({item['description']})" for tag, item in self._catalog.items()
        )

    def pick(self, tag: str | None) -> int | None:
        """Pack position of the sticker she chose, or None."""
        name = (tag or "").lower()
        item = self._catalog.get(self._aliases.get(name, name))
        return None if item is None else int(item["index"])

    async def send(self, bot: Any, chat_id: int, index: int) -> None:
        if not self._files:
            pack = await bot.get_sticker_set(self._pack)
            self._files = [sticker.file_id for sticker in pack.stickers]
        if index < len(self._files):
            await bot.send_sticker(chat_id=chat_id, sticker=self._files[index])
