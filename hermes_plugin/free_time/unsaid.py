"""What she wrote in free time, on its way to the chat.

Free time runs in a Hermes cron worker, a process of its own with no Telegram
bot. Her words wait here, and the gateway sends them on its next tick.
"""

from __future__ import annotations

import logging
import time

from ..db import Database
from ..initiative import InitiativeLog
from ..outbox import Outbox

logger = logging.getLogger(__name__)


class Unsaid:
    def __init__(self, db: Database, outbox: Outbox, log: InitiativeLog) -> None:
        self._db = db
        self._outbox = outbox
        self._log = log

    def put(self, chat_id: int, text: str) -> None:
        self._db.write(
            "INSERT INTO unsaid (chat_id, text, created_at) VALUES (?, ?, ?)",
            chat_id,
            text,
            time.time(),
        )

    async def send(self) -> int:
        """How many of her words went out."""
        sent = 0
        rows = self._db.rows("SELECT id, chat_id, text FROM unsaid ORDER BY id")
        for row_id, chat_id, text in rows:
            # Gone from the queue first: a failed send is not tried again forever.
            self._db.write("DELETE FROM unsaid WHERE id = ?", row_id)
            message_id = await self._outbox.post(int(chat_id), str(text))
            if message_id is not None:
                self._log.record(int(chat_id), "free_time", message_id)
                logger.info("free time: said in chat=%s", chat_id)
                sent += 1
        return sent
