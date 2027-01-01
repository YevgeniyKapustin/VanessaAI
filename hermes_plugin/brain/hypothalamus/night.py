"""When she sleeps: sleepy by her rhythm, and at a quiet moment.

Not in the middle of a talk of hers, and not in the middle of what she does. With
``reflection`` each sleep goes over the day once, as a one-time Hermes cron job:
her full agent turn, with every tool.
"""

from __future__ import annotations

import logging
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

from ...config.settings import settings
from ...db import Database
from ...spinal_cord.outbox import Outbox
from ..broca.visible import visible
from ..cingulate.chats import SLEEP, occupied, your_chats
from ..cortex.inside import Inside
from ..hippocampus.journal import Journal
from ..hippocampus.replay import replayed
from .rhythm import State
from .tiredness import UNTIL

logger = logging.getLogger(__name__)

# The local day, as YYYYMMDD, of the last day she went over.
_NIGHT = "sleep_night"
# The last message there was when she fell asleep the time before.
SINCE = "sleep_since"
# Since when she slept the last time she went over the day.
_DONE = "sleep_done"
# So long after her last word a talk still keeps her up.
_IN_TALK = 900
_SOON = timedelta(minutes=1)
_DAY = timedelta(days=1).total_seconds()


class Sleep:
    def __init__(
        self,
        db: Database,
        journal: Journal,
        outbox: Outbox,
        inside: Inside,
    ) -> None:
        self._db = db
        self._journal = journal
        self._outbox = outbox
        self._inside = inside
        self._tiredness = inside.tiredness
        self._zone = inside.zone
        self._text = Path(__file__).with_name("sleep.md").read_text(encoding="utf-8")

    async def tick(self) -> None:
        now, rhythm = time.time(), self._tiredness.rhythm
        if not rhythm.kept():
            # A new install: her first day to go over is this one.
            self._db.set_mark(_DONE, int(rhythm.beat(now).asleep))
            return
        state = rhythm.beat(now)
        if self._quiet(now):
            self._settle(state, now, self._last_message())

    def _settle(self, state: State, now: float, last: int) -> None:
        """A quiet moment: she may fall asleep, and each sleep is gone over once."""
        if not state.asleep and self._tiredness.rhythm.sleepy(state):
            state = self._tiredness.rhythm.fall_asleep(now)
        if state.asleep and self._db.mark(_DONE) != int(state.asleep):
            self._sleep(state.asleep, state.woke, last)

    def _sleep(self, asleep: float, woke: float, last: int) -> None:
        since = self._db.mark(UNTIL) or 0
        # The day she lived through, though she may fall asleep past midnight.
        lived = datetime.fromtimestamp(woke, self._zone).date()
        if settings.reflection:
            self._go_over(asleep, since, str(lived))
        self._tiredness.rest(asleep)
        self._db.set_mark(_DONE, int(asleep))
        self._db.set_mark(_NIGHT, int(f"{lived:%Y%m%d}"))
        self._db.set_mark(SINCE, since)
        self._db.set_mark(UNTIL, last)
        logger.info("sleep: falls asleep")

    def _go_over(self, asleep: float, since: int, day: str) -> None:
        from cron.plugin_api import ensure_named_job

        moment = datetime.now(UTC) + _SOON
        slept = self._tiredness.slept_at() or asleep - _DAY
        again = replayed(self._db, self._journal, slept, self._zone)
        parts = (*self._inside.of_day(slept), again, self._listing(since))
        prompt = self._text.replace("{date}", day).replace(
            "{day}", "\n".join(filter(None, parts))
        )
        ensure_named_job(
            f"{SLEEP}-{moment:%Y%m%d%H%M}",
            prompt=visible(prompt),
            schedule=moment.isoformat(timespec="seconds"),
            repeat=1,
            deliver="local",
        )

    def _quiet(self, now: float) -> bool:
        sql = "SELECT MAX(created_at) FROM messages WHERE role = 'assistant'"
        spoke = self._db.rows(sql)[0][0] or 0
        return now - spoke > _IN_TALK and not occupied(self._outbox)

    def _last_message(self) -> int:
        return int(self._db.rows("SELECT MAX(id) FROM messages")[0][0] or 0)

    def _listing(self, since: int) -> str:
        counts = dict(
            self._db.rows(
                "SELECT chat_id, COUNT(*) FROM messages WHERE id > ? "
                "AND role IN ('user', 'assistant') GROUP BY chat_id",
                since,
            )
        )
        lines = [
            f"- {chat_id}: {about}, {counts.get(chat_id, 0)} messages"
            for chat_id, about in your_chats(self._db, self._journal).items()
        ]
        return "<your_chats>\n{}\n</your_chats>".format("\n".join(lines))
