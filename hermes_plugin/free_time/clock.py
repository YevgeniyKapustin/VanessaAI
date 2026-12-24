"""When her free time begins: at the moment she has planned, never by itself.

She is one person, so there is one free time for all her chats. With nothing
planned she is asked when she wants the next one (``next_time.py``). It runs
as a one-time Hermes cron job: her full agent turn, with every tool.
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
from ..visible import visible
from .chats import FREE_TIME, occupied, your_chats
from .next_time import NextTime
from .plans import Plans
from .unsaid import Unsaid

logger = logging.getLogger(__name__)

_STARTED = "free_time_started"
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
        next_time: NextTime,
        zone: tzinfo,
    ) -> None:
        self._db = db
        self._journal = journal
        self._outbox = outbox
        self._unsaid = unsaid
        self._plans = plans
        self._next_time = next_time
        self._zone = zone
        self._text = (
            Path(__file__).parent.parent / "prompt" / "free_time.md"
        ).read_text(encoding="utf-8")

    async def tick(self) -> None:
        await self._unsaid.send()
        if occupied(self._outbox):
            return
        now, last = time.time(), self._db.mark(_STARTED)
        if last is None or self._plans.due(now):
            self._start(now)
        elif not self._plans.ahead(now):
            await self._next_time.pick(now, last)

    def _start(self, now: float) -> None:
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
            prompt=visible(prompt.replace("{plans}", self._plans.take(now))),
            schedule=moment.isoformat(timespec="seconds"),
            repeat=1,
            deliver="local",
        )
        self._db.set_mark(_STARTED, int(now))
        logger.info("free time: begins")

    def _listing(self) -> str:
        lines = [
            f"- {chat_id}: {about}"
            for chat_id, about in your_chats(self._db, self._journal).items()
        ]
        return "<your_chats>\n{}\n</your_chats>".format("\n".join(lines))
