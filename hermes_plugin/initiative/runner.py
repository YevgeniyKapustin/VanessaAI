"""She speaks first now and then: one source after another, within the budget."""

from __future__ import annotations

import logging
import time
from collections.abc import Awaitable, Callable, Sequence
from datetime import timedelta

from ..journal import Journal
from ..outbox import Outbox
from .budget import Budget
from .log import InitiativeLog
from .offer import Offer

logger = logging.getLogger(__name__)

# The heart beats every 30 s; the sources call the model, so not that often.
_LOOK_EVERY = timedelta(minutes=5).total_seconds()
Source = Callable[[int, float], Awaitable[Offer | None]]


class Initiative:
    def __init__(
        self,
        journal: Journal,
        outbox: Outbox,
        budget: Budget,
        log: InitiativeLog,
        sources: Sequence[Source],
    ) -> None:
        """``sources``: the first one with something to say wins the turn."""
        self._journal = journal
        self._outbox = outbox
        self._budget = budget
        self._log = log
        self._sources = sources
        self._looked: dict[int, float] = {}

    async def tick(self) -> None:
        now = time.time()
        for chat_id in self._journal.groups():
            if now - self._looked.get(chat_id, 0.0) < _LOOK_EVERY:
                continue
            self._looked[chat_id] = now
            if self._budget.may_speak(chat_id, now):
                await self._speak(chat_id, now)

    async def _speak(self, chat_id: int, now: float) -> None:
        for source in self._sources:
            offer = await source(chat_id, now)
            if offer is None:
                continue
            message_id = await self._outbox.post(chat_id, offer.text)
            if message_id is None:
                return  # Telegram refused: the next look tries again
            offer.done()
            self._log.record(chat_id, offer.kind, message_id, offer.user_id)
            logger.info("initiative: %s chat=%s", offer.kind, chat_id)
            return
