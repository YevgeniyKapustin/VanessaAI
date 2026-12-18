"""When her free time begins: by itself, the way a person's does.

There is one Vanessa, so there is one free time for all her chats. It comes
when a talk she took part in has gone quiet, or when a plan of hers is due.
It runs as a one-time Hermes cron job: her full agent turn, with every tool.
"""

from __future__ import annotations

import logging
import time
from datetime import UTC, datetime, timedelta, tzinfo
from pathlib import Path

from ..db import Database
from ..journal import Journal
from ..prompt.elsewhere import elsewhere
from .plans import Plans
from .unsaid import Unsaid

logger = logging.getLogger(__name__)

_NAME = "vanessa-free-time"
_STARTED = "free_time_started"
# The last message she had seen when her free time began.
_SEEN = "free_time_seen"
# The last message there was at the previous beat.
_HEARD = "free_time_heard"
# The job fires on the next cron tick after this.
_SOON = timedelta(minutes=1)


class FreeTime:
    def __init__(
        self, db: Database, journal: Journal, unsaid: Unsaid, plans: Plans, zone: tzinfo
    ) -> None:
        self._db = db
        self._journal = journal
        self._unsaid = unsaid
        self._plans = plans
        self._zone = zone
        self._text = (
            Path(__file__).parent.parent / "prompt" / "free_time.md"
        ).read_text(encoding="utf-8")

    async def tick(self) -> None:
        if await self._unsaid.send():
            # Her own free-time words are not a talk that calls her back.
            self._db.set_mark(_SEEN, self._last_message())
        now, last = time.time(), self._last_message()
        if self._due(now, last) and not self._busy():
            self._start(now, last)
        self._db.set_mark(_HEARD, last)

    def _due(self, now: float, last: int) -> bool:
        if self._db.mark(_STARTED) is None or self._plans.due(now):
            return True
        # She has talked since her last free time, and now all is quiet.
        quiet = last == self._db.mark(_HEARD)
        return quiet and self._last_message(role="assistant") > (
            self._db.mark(_SEEN) or 0
        )

    @staticmethod
    def _busy() -> bool:
        """A free time of hers is already on or about to begin."""
        from cron.jobs import list_jobs

        return any(str(job.get("name", "")).startswith(_NAME) for job in list_jobs())

    def _start(self, now: float, last: int) -> None:
        from cron.plugin_api import ensure_named_job

        moment = datetime.now(UTC) + _SOON
        parts = (self._listing(), elsewhere(self._journal, 0, self._zone))
        prompt = self._text.replace("{chats}", "\n".join(parts))
        ensure_named_job(
            f"{_NAME}-{moment:%Y%m%d%H%M}",
            prompt=prompt.replace("{plans}", self._plans.take(now)),
            schedule=moment.isoformat(timespec="seconds"),
            repeat=1,
            deliver="local",
        )
        self._db.set_mark(_STARTED, int(now))
        self._db.set_mark(_SEEN, last)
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
