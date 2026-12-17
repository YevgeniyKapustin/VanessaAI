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
        if self._bot is None:
            return False
        try:
            await self._bot.send_message(chat_id=chat_id, text=text)
        except Exception as exc:  # noqa: BLE001 - any Telegram refusal
            # The type only: Telegram errors may echo the message body.
            logger.warning("not sent: chat=%s error=%s", chat_id, type(exc).__name__)
            return False
        self._journal.add_own(chat_id, text)
        return True
