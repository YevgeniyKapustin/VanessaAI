"""From words heard in the room to a signal. Every failure here means silence."""

from __future__ import annotations

import logging
from typing import Any

from ...brain.prefrontal.work import Work, noted
from ..app import Vanessa
from ..gateway import adapter_for, running_key
from ..platforms import VRCHAT
from ..signal import Signal
from .body import RoomBody

logger = logging.getLogger(__name__)

_SKIP = {"action": "skip"}


class Nerve:
    def __init__(self, her: Vanessa) -> None:
        self._her = her
        self._work = Work()

    def register(self, ctx: Any) -> None:
        ctx.register_hook("pre_gateway_dispatch", self.on_words)

    async def on_words(self, event: Any, gateway: Any, **_: Any) -> dict | None:
        """``pre_gateway_dispatch``."""
        if event.source.platform.value != VRCHAT:
            return None
        try:
            return await self._admit(event, gateway)
        except Exception:
            logger.exception("gate failed, staying silent")
            return {**_SKIP, "reason": "gate_error"}

    async def quiet(self, event: Any, adapter: Any, why: str) -> None:
        """Nobody has said anything, and something comes to her all the same."""
        await self._her.quiet(_signal(event), RoomBody(event, adapter), why)

    async def _admit(self, event: Any, gateway: Any) -> dict | None:
        work = self._work.busy(running_key(gateway, event.source))
        body = RoomBody(event, adapter_for(gateway, event.source))
        taken = await self._her.take(_signal(event), body, work)
        if not taken.reply:
            return {**_SKIP, "reason": taken.reason}
        event.text = noted(event.text, taken.said, work)
        event.reply_expected = False
        return None


def _signal(event: Any) -> Signal:
    source, scene = event.source, event.raw_message
    return Signal(
        chat_id=int(source.chat_id),
        private=False,
        sender_id=int(source.user_id),
        sender_name=source.user_name or "",
        text=event.text,
        message_id=int(event.message_id),
        # There are only the two of them: whatever is said is said to her.
        mentions_bot=True,
        sent_at=event.timestamp,
        place=scene.place,
        around=scene.around,
    )
