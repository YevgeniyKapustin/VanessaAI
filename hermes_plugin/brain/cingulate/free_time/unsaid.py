"""What she wrote in free time, on its way to the chat.

Free time runs in a Hermes cron worker, a process of its own with no way to the
chats. Her words wait here, and the gateway sends them on its next tick.
"""

from __future__ import annotations

import asyncio
import logging
import time

from ....db import Database
from ....spinal_cord.outbox import Outbox
from ...accumbens.log import InitiativeLog
from ...broca.reply import parse
from ...broca.text_format import polish

logger = logging.getLogger(__name__)

_PAUSE_SECONDS = 0.9


class Unsaid:
    def __init__(self, db: Database, outbox: Outbox, log: InitiativeLog) -> None:
        self._db = db
        self._outbox = outbox
        self._log = log

    def put(self, chat_id: int, text: str, expected: str) -> None:
        self._db.write(
            "INSERT INTO unsaid (chat_id, text, created_at, expected) "
            "VALUES (?, ?, ?, ?)",
            chat_id,
            text,
            time.time(),
            expected,
        )

    async def send(self) -> None:
        rows = self._db.rows(
            "SELECT id, chat_id, text, expected FROM unsaid ORDER BY id"
        )
        for row_id, chat_id, text, expected in rows:
            # Gone from the queue first: a failed send is not tried again forever.
            self._db.write("DELETE FROM unsaid WHERE id = ?", row_id)
            message_id = await self._post(int(chat_id), str(text))
            if message_id is None:
                continue
            if message_id:
                self._log.record(
                    int(chat_id), "free_time", message_id, expected=str(expected)
                )
            logger.info("free time: said in chat=%s", chat_id)

    async def _post(self, chat_id: int, text: str) -> int | None:
        """Paragraphs go as separate messages, the way her replies in a talk do."""
        first = None
        for number, block in enumerate(parse(text).blocks):
            if number:
                await asyncio.sleep(_PAUSE_SECONDS)
            message_id = await self._outbox.share(chat_id, polish(block))
            if message_id is None:
                break
            first = first or message_id
        return first
