"""Her body in Telegram: the bot of the chat, bound to one message."""

from __future__ import annotations

import asyncio
from typing import Any

from ..attach import play
from ..body import Known
from . import chips
from .stickers import Pack


class TelegramBody:
    def __init__(self, event: Any, adapter: Any, pack: Pack) -> None:
        """Made on the gateway loop, when the message comes."""
        self.event = event
        self._adapter = adapter
        self._pack = pack
        self._loop = asyncio.get_running_loop()
        # Hermes sends the answer as one to this event.
        self._answered = event

    @property
    def address(self) -> dict[str, Any]:
        return self.event.source.to_dict()

    def follow(self, first: TelegramBody) -> None:
        self._answered = first.event

    def quote(self, *, on: bool) -> None:
        """Hermes sends the answer to a late message as one to the first message."""
        if not on:
            self._answered.reply_anchor_override = ""
        elif self._answered is not self.event and not self.event.source.thread_id:
            self._answered.reply_anchor_override = str(self.event.message_id)

    async def say(self, text: str, *, quote: bool = False) -> bool:
        anchor = self.event.message_id if quote else None
        result = await self._adapter.send(self._chat, text, reply_to=anchor)
        return bool(result.success)

    async def show(self, path: str) -> bool:
        result = await self._adapter.send_image_file(self._chat, path)
        return bool(result.success)

    async def play(self, path: str) -> int | None:
        return await play(self._adapter, self._chat, path)

    async def react(self, emoji: str) -> None:
        await self._bot.set_message_reaction(
            chat_id=int(self._chat),
            message_id=int(self.event.message_id),
            reaction=emoji,
        )

    async def sticker(self, tag: str) -> int | None:
        return await self._pack.send(self._bot, int(self._chat), tag)

    def offer(self, answer: str, questions: tuple[str, ...], known: Known) -> None:
        chips.attach(self.event, self._loop, answer, questions, known)

    @property
    def _chat(self) -> str:
        return str(self.event.source.chat_id)

    @property
    def _bot(self) -> Any:
        return self.event.raw_message.get_bot()
