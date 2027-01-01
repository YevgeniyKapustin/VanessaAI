"""Messages Vanessa sends on her own, outside a Hermes turn."""

from __future__ import annotations

import logging
from collections import OrderedDict
from typing import Any

from ..brain.hippocampus.journal import Journal
from .attach import play, split, upload
from .body import VoiceNote

logger = logging.getLogger(__name__)

_KEPT = 50


class Outbox:
    def __init__(self, journal: Journal) -> None:
        self._journal = journal
        self._adapter: Any = None
        self._notes: OrderedDict[str, VoiceNote] = OrderedDict()

    def connect(self, adapter: Any) -> None:
        """The live adapter of the channel where she can write first."""
        self._adapter = adapter

    def connected(self) -> bool:
        return self._adapter is not None

    def address(self, chat_id: int) -> str:
        """How Hermes names this chat to send something there; once connected."""
        return f"{self._adapter.platform.value}:{chat_id}"

    def keep(self, note: VoiceNote) -> None:
        """So that its words are known when a message names its file."""
        self._notes[note.file] = note
        while len(self._notes) > _KEPT:
            self._notes.popitem(last=False)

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
        notes = [self._notes[file] for file, _ in files if file in self._notes]
        sent = [await self._play(chat_id, note) for note in notes]
        if len(files) > len(notes):
            for note in notes:
                text = text.replace(f"MEDIA:{note.file}", "")
            sent.append(await self._upload(chat_id, text, len(files) - len(notes)))
        known = (number for number in sent if number is not None)
        return message_id or next(known, None)

    async def _play(self, chat_id: int, note: VoiceNote) -> int | None:
        try:
            message_id = await play(self._adapter, chat_id, note.file)
        except Exception:
            logger.warning("a voice note was not sent: chat=%s", chat_id, exc_info=True)
            return None
        if message_id is not None:
            note.gone = True
            self._journal.add_own(chat_id, note.text, message_id or None)
        return message_id

    async def _upload(self, chat_id: int, text: str, count: int) -> int | None:
        try:
            await upload(self._adapter, chat_id, text)
        except Exception:
            logger.warning("files were not sent: chat=%s", chat_id, exc_info=True)
            return None
        self._journal.add_own(chat_id, "\n".join(["[file]"] * count))
        return 0
