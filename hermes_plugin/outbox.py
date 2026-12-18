"""Messages Vanessa sends on her own, outside a Hermes turn."""

from __future__ import annotations

import logging
from typing import Any

from .journal import Journal

logger = logging.getLogger(__name__)


class Outbox:
    def __init__(self, journal: Journal) -> None:
        self._journal = journal
        self._bot: Any = None

    def connect(self, bot: Any) -> None:
        """The live bot; Hermes builds a new one at every reconnect."""
        self._bot = bot

    async def send(self, chat_id: int, text: str) -> bool:
        return await self.post(chat_id, text) is not None

    async def post(self, chat_id: int, text: str) -> int | None:
        """The Telegram id of the sent message; None when it did not go."""
        if self._bot is None:
            return None
        try:
            sent = await self._bot.send_message(chat_id=chat_id, text=text)
        except Exception as exc:  # noqa: BLE001 - any Telegram refusal
            # The type only: Telegram errors may echo the message body.
            logger.warning("not sent: chat=%s error=%s", chat_id, type(exc).__name__)
            return None
        self._journal.add_own(chat_id, text, sent.message_id)
        return sent.message_id
