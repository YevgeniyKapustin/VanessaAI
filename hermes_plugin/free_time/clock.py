"""When her free time begins: by itself, the way a person's does.

She is one person, so there is one free time for all her chats. It comes
when a talk she took part in has gone quiet, or when a plan of hers is due.
It runs as a one-time Hermes cron job: her full agent turn, with every tool.
"""

from __future__ import annotations

import logging
import time
from datetime import UTC, datetime, timedelta, tzinfo
from pathlib import Path

from ..db import Database
from ..doing import still_running
from ..journal import Journal
from ..outbox import Outbox
from ..prompt.elsewhere import elsewhere
from .chats import FREE_TIME, away, occupied, your_chats
from .plans import Plans
from .unsaid import Unsaid

logger = logging.getLogger(__name__)

_STARTED = "free_time_started"
# The last message there was in her last free time.
_SEEN = "free_time_seen"
# The last message there was at the previous beat.
_HEARD = "free_time_heard"
# The job fires on the next cron tick after this.
_SOON = timedelta(minutes=1)


class FreeTime:
    def __init__(
        self,
        db: Database,
        journal: Journal,
        outbox: Outbox,
        unsaid: Unsaid,
        plans: Plans,
        zone: tzinfo,
    ) -> None:
        self._db = db
        self._journal = journal
        self._outbox = outbox
        self._unsaid = unsaid
        self._plans = plans
        self._zone = zone
        self._text = (
            Path(__file__).parent.parent / "prompt" / "free_time.md"
        ).read_text(encoding="utf-8")

    async def tick(self) -> None:
        said = await self._unsaid.send()
        now, last = time.time(), self._last_message()
        if said or away(FREE_TIME):
            # What she says meanwhile, here or there, does not call for the next one.
            self._db.set_mark(_SEEN, last)
        if self._due(now, last) and not occupied(self._outbox):
            self._start(now, last)
        self._db.set_mark(_HEARD, last)

    def _due(self, now: float, last: int) -> bool:
        if self._db.mark(_STARTED) is None or self._plans.due(now):
            return True
        if self._plans.ahead(now):
            return False  # she chose when; a quiet talk does not call her back
        # She has talked since her last free time, and now all is quiet.
        quiet = last == self._db.mark(_HEARD)
        return quiet and self._last_message(role="assistant") > (
            self._db.mark(_SEEN) or 0
        )

    def _start(self, now: float, last: int) -> None:
        from cron.plugin_api import ensure_named_job

        moment = datetime.now(UTC) + _SOON
        parts = (
            self._listing(),
            still_running(),
            elsewhere(self._journal, 0, self._zone),
        )
        local = datetime.now(self._zone)
        prompt = self._text.replace("{chats}", "\n".join(filter(None, parts))).replace(
            "{now}", f"{local:%A %Y-%m-%d %H:%M}"
        )
        ensure_named_job(
            f"{FREE_TIME}-{moment:%Y%m%d%H%M}",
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
            f"- {chat_id}: {about}"
            for chat_id, about in your_chats(self._db, self._journal).items()
        ]
        return "<your_chats>\n{}\n</your_chats>".format("\n".join(lines))
