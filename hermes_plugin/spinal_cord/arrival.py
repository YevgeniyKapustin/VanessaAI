"""Messages that come before the gateway knows her bot wait for that moment.

Telegram hands over what she missed as soon as it is asked, and the gateway puts
the bot on its list only after the connect. In between its access check finds no
bot, so no open groups either, and drops a group message for good.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from ..brainstem.scope import is_listed

logger = logging.getLogger(__name__)

# Ahead of every other handler: PTB runs the groups from the lowest number.
_HANDLER_GROUP = -77
_STEP_SECONDS = 0.05
_LIMIT_SECONDS = 30.0


class Arrival:
    """The start of one connection; over once the gateway has listed the bot."""

    def __init__(self, adapter: Any) -> None:
        self._adapter = adapter
        self._over = False

    def is_early(self) -> bool:
        self._over = self._over or is_listed(self._adapter)
        return not self._over

    async def wait(self, _update: Any, _context: Any) -> None:
        deadline = asyncio.get_running_loop().time() + _LIMIT_SECONDS
        while self.is_early():
            if asyncio.get_running_loop().time() > deadline:
                # Not a reason to keep every next message waiting too.
                self._over = True
                logger.warning("the gateway has not listed the bot, no more waiting")
                return
            await asyncio.sleep(_STEP_SECONDS)


def hold_early(application: Any, adapter: Any) -> None:
    from telegram import Update
    from telegram.ext import TypeHandler

    arrival = Arrival(adapter)

    class Early(TypeHandler):
        def check_update(self, update: object) -> bool:
            return arrival.is_early() and super().check_update(update)

    application.add_handler(Early(Update, arrival.wait), group=_HANDLER_GROUP)
