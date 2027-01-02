"""Messages Vanessa sends on her own, outside a Hermes turn."""

from __future__ import annotations

import logging
from collections import OrderedDict
from typing import Any

from ..brain.hippocampus.journal import Journal
from .attach import play, split, upload
from .body import VoiceNote
from .gateway import way_to
from .reach import is_heard

logger = logging.getLogger(__name__)

_KEPT = 50


class Outbox:
    def __init__(self, journal: Journal) -> None:
        self._journal = journal
        self._adapters: dict[int | None, Any] = {}
        self._notes: OrderedDict[str, VoiceNote] = OrderedDict()

    def connect(self, adapter: Any, *chats: int) -> None:
        """The live adapter of a channel where she can write first.

        ``chats``: its own ones; the one that names none has all the others.
        """
        self._adapters.update(dict.fromkeys(chats or (None,), adapter))

    def connected(self) -> bool:
        return bool(self._adapters)

    def _of(self, chat_id: int) -> Any:
        return self._adapters.get(chat_id, self._adapters.get(None))

    def address(self, chat_id: int) -> str:
        """How Hermes names this chat to send something there; once connected."""
        return f"{self._of(chat_id).platform.value}:{chat_id}"

    def way(self, chat_id: int) -> dict[str, Any] | None:
        """How Hermes names the talk there, to begin a turn in it."""
        adapter = self._of(chat_id)
        return way_to(adapter, chat_id) if adapter is not None else None

    def keep(self, note: VoiceNote) -> None:
        """So that its words are known when a message names its file."""
        self._notes[note.file] = note
        while len(self._notes) > _KEPT:
            self._notes.popitem(last=False)

    def answering(self) -> bool:
        """A turn of hers is on in one of these chats."""
        return any(
            getattr(adapter, "_active_sessions", None)
            for adapter in self._adapters.values()
        )

    async def post(self, chat_id: int, text: str) -> int | None:
        """The id of the sent message; None when it did not go.

        Through Hermes, as her answers go: it turns her markup into the channel's.
        """
        adapter = self._of(chat_id)
        if adapter is None:
            return None
        try:
            sent = await adapter.send(str(chat_id), text)
        except Exception as exc:  # noqa: BLE001 - any refusal
            # The type only: the error may echo the message body.
            logger.warning("not sent: chat=%s error=%s", chat_id, type(exc).__name__)
            return None
        if not sent.success or sent.message_id is None:
            logger.warning("not sent: chat=%s error=%s", chat_id, sent.error_kind)
            return None
        message_id = int(sent.message_id)
        self._keep(chat_id, text, message_id)
        return message_id

    def _keep(self, chat_id: int, text: str, message_id: int) -> None:
        """Aloud, it is known only later how much of it has been heard."""
        if not is_heard(chat_id):
            self._journal.add_own(chat_id, text, message_id)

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
            message_id = await play(self._of(chat_id), chat_id, note.file)
        except Exception:
            logger.warning("a voice note was not sent: chat=%s", chat_id, exc_info=True)
            return None
        if message_id is not None:
            note.gone = True
            self._journal.add_own(chat_id, note.text, message_id or None)
        return message_id

    async def _upload(self, chat_id: int, text: str, count: int) -> int | None:
        try:
            await upload(self._of(chat_id), chat_id, text)
        except Exception:
            logger.warning("files were not sent: chat=%s", chat_id, exc_info=True)
            return None
        self._journal.add_own(chat_id, "\n".join(["[file]"] * count))
        return 0
