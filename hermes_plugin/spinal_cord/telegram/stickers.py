"""Her stickers as Telegram has them: a pack and a position in it."""

from __future__ import annotations

from typing import Any

from ...config.content import load_yaml


class Pack:
    def __init__(self) -> None:
        raw = load_yaml("stickers.yaml")
        self._name = str(raw["pack"])
        self._places = {
            tag: int(item["index"]) for tag, item in raw["stickers"].items()
        }
        self._files: list[str] = []

    async def send(self, bot: Any, chat_id: int, tag: str) -> int | None:
        """Id of the sent message, None when the pack has no such place."""
        if not self._files:
            pack = await bot.get_sticker_set(self._name)
            self._files = [sticker.file_id for sticker in pack.stickers]
        index = self._places[tag]
        if index >= len(self._files):
            return None
        sent = await bot.send_sticker(chat_id=chat_id, sticker=self._files[index])
        return sent.message_id
