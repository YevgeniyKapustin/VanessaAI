"""No free time is planned: she picks when the next one is."""

from __future__ import annotations

import logging
import re
from datetime import datetime, tzinfo

from ...prefrontal.plans import Plans
from ..initiative.offer import Ask, retry_later

logger = logging.getLogger(__name__)

_ANSWER = re.compile(r"(\d{4}-\d{2}-\d{2})[ T](\d{1,2}:\d{2})")
# Only the moment is asked for, and her chats are not shown: with them she takes a
# chore out of the last talk. For an aim of her own she has `vanessa_free_time`.
_ABOUT = "free time"
_TASK = """You have no free time planned. It is time of your own, to do whatever you
feel like or nothing at all, and it comes only at a moment you have picked.

Your local time now: {now}.
Your last free time began: {last}.

When do you want the next one? Answer with the moment alone: YYYY-MM-DD HH:MM."""


class NextTime:
    def __init__(self, plans: Plans, ask: Ask, zone: tzinfo) -> None:
        self._plans = plans
        self._ask = ask
        self._zone = zone
        # After a failed call or an unusable answer she is asked again then.
        self._retry_at = 0.0

    async def pick(self, now: float, last: float) -> None:
        if now < self._retry_at:
            return
        prompt = _TASK.replace("{now}", self._local(now)).replace(
            "{last}", self._local(last)
        )
        try:
            raw = await self._ask(prompt, purpose="free_time_next", persona=True)
        except Exception:
            logger.warning("free time: the question failed", exc_info=True)
            raw = ""
        self._keep(raw, now)

    def _keep(self, raw: str, now: float) -> None:
        found = _ANSWER.search(raw)
        at = self._moment(found) if found else None
        if found is None or at is None or at <= now:
            self._retry_at = retry_later(now).at
            return
        self._plans.add(at, _ABOUT)
        logger.info("free time: she picked %s", self._local(at))

    def _moment(self, found: re.Match[str]) -> float | None:
        try:
            moment = datetime.fromisoformat(f"{found[1]}T{found[2].zfill(5)}")
        except ValueError:
            return None
        return moment.replace(tzinfo=self._zone).timestamp()

    def _local(self, moment: float) -> str:
        return f"{datetime.fromtimestamp(moment, self._zone):%A %Y-%m-%d %H:%M}"
