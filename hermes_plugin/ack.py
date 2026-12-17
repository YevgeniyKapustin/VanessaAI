"""A short «гляну» when the work behind an answer takes long.

One Hermes run does the whole job, so without this line a question about work
would hang in silence for a minute or more.
"""

from __future__ import annotations

import asyncio
import logging
import random
from collections.abc import Callable, Sequence

from .journal import Journal
from .turns import Turn

logger = logging.getLogger(__name__)

_PATIENCE_SECONDS = 6.0
_OWN_PREFIX = "vanessa_"
_HANDOVER = "delegate_task"
_LINES = (
    "Ща гляну",
    "Секунду, копаю",
    "Лезу смотреть",
    "Гляну, не теряй",
    "Ща раскопаю",
    "Погоди, проверяю",
)


class Ack:
    def __init__(
        self, journal: Journal, choose: Callable[[Sequence[str]], str] = random.choice
    ) -> None:
        self._journal = journal
        self._choose = choose

    def on_tool(self, turn: Turn | None, names: list[str]) -> None:
        """Called on the agent's thread before every tool."""
        if turn is None or turn.acked:
            return
        # She says it herself when she hands the work over.
        if all(name.startswith(_OWN_PREFIX) or name == _HANDOVER for name in names):
            return
        asyncio.run_coroutine_threadsafe(self._say_later(turn), turn.loop)

    async def _say_later(self, turn: Turn) -> None:
        await asyncio.sleep(_PATIENCE_SECONDS)
        if turn.done or turn.acked:
            return
        turn.acked = True
        line, chat_id = self._choose(_LINES), turn.message.chat_id
        try:
            result = await turn.adapter.send(
                str(chat_id), line, reply_to=turn.event.message_id
            )
        except Exception:
            logger.warning("short line was not sent", exc_info=True)
            return
        if result.success:
            self._journal.add_own(chat_id, line)
