"""She speaks first now and then. When, and whether at all, is her choice.

A source with nothing to offer costs nothing. One that asked her gets her
answer: the message, silence, or the moment she wants to look again.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Awaitable, Callable, Iterable, Sequence

from ....spinal_cord.outbox import Outbox
from ...accumbens.log import InitiativeLog
from ...hippocampus.journal import Journal
from .offer import Later, Offer, retry_later

logger = logging.getLogger(__name__)

Source = Callable[[int, float], Awaitable[Offer | Later | None]]
Chats = Callable[[float], Iterable[int]]


class Initiative:
    def __init__(
        self,
        journal: Journal,
        outbox: Outbox,
        log: InitiativeLog,
        sources: Sequence[Source],
        chats: Chats,
    ) -> None:
        """``sources``: the first one with something to say wins the turn.

        ``chats``: where to look besides her groups, e.g. a planned post in a DM.
        """
        self._journal = journal
        self._outbox = outbox
        self._log = log
        self._sources = sources
        self._chats = chats
        # (chat, source): she wants to look again then, not before.
        self._wake: dict[tuple[int, int], float] = {}

    async def tick(self) -> None:
        if not self._outbox.connected():
            return
        now = time.time()
        for chat_id in {*self._journal.groups(), *self._chats(now)}:
            await self._look(chat_id, now)

    async def _look(self, chat_id: int, now: float) -> None:
        for index in range(len(self._sources)):
            if now >= self._wake.get((chat_id, index), 0.0) and await self._ask(
                chat_id, index, now
            ):
                return

    async def _ask(self, chat_id: int, index: int, now: float) -> bool:
        """True when she spoke: one message of her own per beat is enough."""
        key = (chat_id, index)
        offer = await self._sources[index](chat_id, now)
        if isinstance(offer, Later):
            self._wake[key] = offer.at
            logger.info("initiative: later chat=%s source=%s", chat_id, index)
            return False
        if offer is None:
            return False
        if not await self._send(chat_id, offer):
            self._wake[key] = retry_later(now).at
        return True

    async def _send(self, chat_id: int, offer: Offer) -> bool:
        message_id = await self._outbox.post(chat_id, offer.text)
        if message_id is None:
            return False
        offer.done()
        self._log.record(chat_id, offer.kind, message_id, offer.user_id)
        logger.info("initiative: %s chat=%s", offer.kind, chat_id)
        return True
