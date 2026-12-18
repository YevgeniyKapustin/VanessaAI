"""When her free time begins: when she said, or when life calls if she said nothing.

There is one Vanessa, so there is one free time for all her chats. It runs as
a one-time Hermes cron job: her full agent turn, with every tool she has.
"""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import UTC, datetime, timedelta, tzinfo
from pathlib import Path

from ..db import Database
from ..journal import Journal
from ..prompt.elsewhere import elsewhere

logger = logging.getLogger(__name__)

_NAME = "vanessa-free-time"
_NEXT = "free_time_next"
_STARTED = "free_time_started"
# The last message she had seen when her free time began.
_SEEN = "free_time_seen"
# The job fires on the next cron tick after this.
_SOON = timedelta(minutes=1)


class FreeTime:
    def __init__(self, db: Database, journal: Journal, zone: tzinfo) -> None:
        self._db = db
        self._journal = journal
        self._zone = zone
        self._text = (
            Path(__file__).parent.parent / "prompt" / "free_time.md"
        ).read_text(encoding="utf-8")
        # The gateway loop: her tools run in a cron thread and send through it.
        self.loop: asyncio.AbstractEventLoop | None = None

    def plan(self, at: float) -> None:
        """Her own word on when the next free time begins."""
        self._db.set_mark(_NEXT, int(at))

    async def tick(self) -> None:
        self.loop = asyncio.get_running_loop()
        now = time.time()
        if self._due(now) and not self._busy():
            self._start(now)

    def _due(self, now: float) -> bool:
        started = self._db.mark(_STARTED)
        if started is None:
            return True
        planned = self._db.mark(_NEXT) or 0
        if planned > started:
            return now >= planned
        # Nothing planned: somebody writing to her anywhere calls her back.
        return self._last_message(role="user") > (self._db.mark(_SEEN) or 0)

    @staticmethod
    def _busy() -> bool:
        """A free time of hers is already on or about to begin."""
        from cron.jobs import list_jobs

        return any(str(job.get("name", "")).startswith(_NAME) for job in list_jobs())

    def _start(self, now: float) -> None:
        from cron.plugin_api import ensure_named_job

        moment = datetime.now(UTC) + _SOON
        chats = "\n".join((self._listing(), elsewhere(self._journal, 0, self._zone)))
        ensure_named_job(
            f"{_NAME}-{moment:%Y%m%d%H%M}",
            prompt=self._text.replace("{chats}", chats),
            schedule=moment.isoformat(timespec="seconds"),
            repeat=1,
            deliver="local",
        )
        self._db.set_mark(_STARTED, int(now))
        self._db.set_mark(_SEEN, self._last_message())
        logger.info("free time: begins")

    def _last_message(self, role: str | None = None) -> int:
        rows = self._db.rows(
            "SELECT MAX(id) FROM messages WHERE ? IS NULL OR role = ?", role, role
        )
        return int(rows[0][0] or 0)

    def _listing(self) -> str:
        lines = [
            f"- {chat_id}: group «{title or 'без названия'}»"
            for chat_id, title in self._journal.groups().items()
        ]
        rows = self._db.rows(
            # SQLite takes the name from the row with MAX(id).
            "SELECT chat_id, sender_name, MAX(id) FROM messages WHERE chat_id > 0 "
            "AND role = 'user' GROUP BY chat_id"
        )
        lines += [f"- {chat_id}: private chat with {name}" for chat_id, name, _ in rows]
        return "<your_chats>\n{}\n</your_chats>".format("\n".join(lines))
