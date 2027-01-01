"""When she sleeps: once a night, the way a person's day ends.

The night begins when the day has changed in her time zone. She falls asleep
at the first quiet moment after that: not while somebody is still talking, and
not in the middle of her own free time. Sleep runs as a one-time Hermes cron
job: her full agent turn, with every tool.
"""

from __future__ import annotations

import logging
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from ...db import Database
from ...spinal_cord.outbox import Outbox
from ..broca.visible import visible
from ..cingulate.free_time.chats import occupied, your_chats
from ..cortex.inside import Inside
from ..hippocampus.journal import Journal
from .tiredness import UNTIL

logger = logging.getLogger(__name__)

_NAME = "vanessa-sleep"
# The local day, as YYYYMMDD, of her last sleep.
_NIGHT = "sleep_night"
# The last message there was when she fell asleep the time before.
SINCE = "sleep_since"
_HEARD = "sleep_heard"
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
        today = int(f"{datetime.now(self._zone):%Y%m%d}")
        last = self._last_message()
        night = self._db.mark(_NIGHT)
        if night is None:
            # A new install: her first night is the next one.
            self._db.set_mark(_NIGHT, today)
        elif (
            night != today
            and last == self._db.mark(_HEARD)
            and not occupied(self._outbox)
        ):
            self._fall_asleep(today, last)
        self._db.set_mark(_HEARD, last)

    def _fall_asleep(self, today: int, last: int) -> None:
        from cron.plugin_api import ensure_named_job

        since = self._db.mark(UNTIL) or 0
        moment = datetime.now(UTC) + _SOON
        slept = self._tiredness.slept_at() or moment.timestamp() - _DAY
        parts = (*self._inside.of_day(slept), self._listing(since))
        # The day that has just ended.
        ended = date.fromisoformat(str(today)) - timedelta(days=1)
        prompt = self._text.replace("{date}", str(ended)).replace(
            "{day}", "\n".join(filter(None, parts))
        )
        ensure_named_job(
            f"{_NAME}-{today}",
            prompt=visible(prompt),
            schedule=moment.isoformat(timespec="seconds"),
            repeat=1,
            deliver="local",
        )
        self._tiredness.rest(moment.timestamp())
        self._db.set_mark(_NIGHT, today)
        self._db.set_mark(SINCE, since)
        self._db.set_mark(UNTIL, last)
        logger.info("sleep: falls asleep")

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
