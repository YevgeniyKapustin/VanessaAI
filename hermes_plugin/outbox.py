"""Messages Vanessa sends on her own, outside a Hermes turn."""

from __future__ import annotations

import logging
from typing import Any

from .attach import split, upload
from .journal import Journal

logger = logging.getLogger(__name__)


class Outbox:
    def __init__(self, journal: Journal) -> None:
        self._journal = journal
        self._bot: Any = None
        self._adapter: Any = None

    def connect(self, bot: Any, adapter: Any) -> None:
        """The live bot; Hermes builds a new one at every reconnect."""
        self._bot, self._adapter = bot, adapter

    def answering(self) -> bool:
        """A turn of hers is on in one of this bot's chats."""
        return bool(getattr(self._adapter, "_active_sessions", None))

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

    async def share(self, chat_id: int, text: str) -> int | None:
        """``post`` that also sends the files the text names, after its words.

        0 when there were only files: Hermes does not tell their message ids.
        """
        files, words = split(text)
        message_id = await self.post(chat_id, words) if words else 0
        if message_id is None or not files:
            return message_id
        sent = await self._upload(chat_id, text, len(files))
        return message_id or (0 if sent else None)

    async def _upload(self, chat_id: int, text: str, count: int) -> bool:
        try:
            await upload(self._adapter, chat_id, text)
        except Exception:
            logger.warning("files were not sent: chat=%s", chat_id, exc_info=True)
            return False
        self._journal.add_own(chat_id, "\n".join(["[file]"] * count))
        return True
