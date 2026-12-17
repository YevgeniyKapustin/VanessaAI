"""Send a sticker of the pack when the mood fits, but not too often."""

from __future__ import annotations

import logging
import random
from collections.abc import Callable
from typing import Any

from ..config.content import load_yaml

logger = logging.getLogger(__name__)


class Stickers:
    def __init__(self, roll: Callable[[], float] = random.random) -> None:
        raw = load_yaml("stickers.yaml")
        self._pack = str(raw["pack"])
        self._gap = int(raw["min_messages_between"])
        self._catalog: dict[str, dict[str, Any]] = raw["stickers"]
        self._aliases: dict[str, str] = raw["aliases"]
        self._roll = roll
        self._since: dict[int, int] = {}
        self._files: list[str] = []

    def tags(self) -> str:
        return "; ".join(
            f"{tag} ({item['description']})" for tag, item in self._catalog.items()
        )

    def pick(self, chat_id: int, tag: str | None, *, only: bool) -> int | None:
        """Pack position to send, or None. ``only``: the sticker is the answer."""
        since = self._since.get(chat_id, self._gap)
        self._since[chat_id] = since + 1
        name = (tag or "").lower()
        item = self._catalog.get(self._aliases.get(name, name))
        if item is None:
            return None
        if not only and (since < self._gap or self._roll() > item["probability"]):
            return None
        self._since[chat_id] = 0
        return int(item["index"])

    async def send(self, bot: Any, chat_id: int, index: int) -> None:
        if not self._files:
            pack = await bot.get_sticker_set(self._pack)
            self._files = [sticker.file_id for sticker in pack.stickers]
        if index < len(self._files):
            await bot.send_sticker(chat_id=chat_id, sticker=self._files[index])
