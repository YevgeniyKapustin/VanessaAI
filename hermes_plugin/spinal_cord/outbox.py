"""Messages Vanessa sends on her own, outside a Hermes turn."""

from __future__ import annotations

import logging
from typing import Any

from ..brain.hippocampus.journal import Journal
from .attach import split, upload

logger = logging.getLogger(__name__)


class Outbox:
    def __init__(self, journal: Journal) -> None:
        self._journal = journal
        self._adapter: Any = None

    def connect(self, adapter: Any) -> None:
        """The live adapter of the channel where she can write first."""
        self._adapter = adapter

    def connected(self) -> bool:
        return self._adapter is not None

    def address(self, chat_id: int) -> str:
        """How Hermes names this chat to send something there; once connected."""
        return f"{self._adapter.platform.value}:{chat_id}"

    def answering(self) -> bool:
        """A turn of hers is on in one of these chats."""
        return bool(getattr(self._adapter, "_active_sessions", None))

    async def post(self, chat_id: int, text: str) -> int | None:
        """The id of the sent message; None when it did not go.

        Through Hermes, as her answers go: it turns her markup into the channel's.
        """
        if self._adapter is None:
            return None
        try:
            sent = await self._adapter.send(str(chat_id), text)
        except Exception as exc:  # noqa: BLE001 - any refusal
            # The type only: the error may echo the message body.
            logger.warning("not sent: chat=%s error=%s", chat_id, type(exc).__name__)
            return None
        if not sent.success or sent.message_id is None:
            logger.warning("not sent: chat=%s error=%s", chat_id, sent.error_kind)
            return None
        message_id = int(sent.message_id)
        self._journal.add_own(chat_id, text, message_id)
        return message_id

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
