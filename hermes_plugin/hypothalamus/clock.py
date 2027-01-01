"""When her free time begins: at the moment she has planned, never by itself.

She is one person, so there is one free time for all her chats. With nothing
planned she is asked when she wants the next one (``cingulate/free_time``). It runs
as a one-time Hermes cron job: her full agent turn, with every tool.
"""

from __future__ import annotations

import logging
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

from ..broca.visible import visible
from ..cingulate.free_time.chats import FREE_TIME, occupied, your_chats
from ..cingulate.free_time.next_time import NextTime
from ..cingulate.free_time.unsaid import Unsaid
from ..cingulate.initiative.situation import Situation
from ..db import Database
from ..hippocampus.journal import Journal
from ..prefrontal.awaited import Awaited
from ..prefrontal.doing import still_running
from ..prefrontal.plans import Plans
from ..spinal_cord.outbox import Outbox
from ..temporal.elsewhere import elsewhere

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
        awaited: Awaited,
        next_time: NextTime,
        situation: Situation,
    ) -> None:
        self._db = db
        self._journal = journal
        self._outbox = outbox
        self._unsaid = unsaid
        self._plans = plans
        self._awaited = awaited
        self._next_time = next_time
        self._situation = situation
        self._zone = situation.zone
        self._text = (
            Path(__file__).with_name("free_time.md").read_text(encoding="utf-8")
        )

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
            self._listing(now),
            still_running(),
            elsewhere(self._journal, 0, self._zone),
        )
        local = datetime.now(self._zone)
        prompt = self._text.replace("{chats}", "\n".join(filter(None, parts))).replace(
            "{now}", f"{local:%A %Y-%m-%d %H:%M}"
        )
        ensure_named_job(
            f"{FREE_TIME}-{moment:%Y%m%d%H%M}",
            prompt=visible(prompt.replace("{plans}", self._intentions(now))),
            schedule=moment.isoformat(timespec="seconds"),
            repeat=1,
            deliver="local",
        )
        self._db.set_mark(_STARTED, int(now))
        logger.info("free time: begins")

    def _intentions(self, now: float) -> str:
        """What she came for, and what she has already put off till later."""
        blocks = (self._plans.take(now), self._plans.shown_ahead(now))
        return "\n".join(filter(None, blocks))

    def _listing(self, now: float) -> str:
        lines = []
        for chat_id, about in your_chats(self._db, self._journal).items():
            lines.append(f"- {chat_id}: {about}")
            lines += [
                f"  - you wrote there on your own {own}"
                for own in self._situation.own(chat_id, now)
            ]
            lines += [
                f"  - you wait there for: {line}"
                for line in self._awaited.lines(chat_id)
            ]
        return "<your_chats>\n{}\n</your_chats>".format("\n".join(lines))
