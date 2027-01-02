"""From a Telegram event to a signal and back to the gateway.

Every failure here means silence.
"""

from __future__ import annotations

import logging
from dataclasses import replace
from typing import Any

from ...brain.hippocampus.journal import Journal
from ...brain.prefrontal.work import Work, noted
from ...config.owners import is_owner
from ..app import Vanessa
from ..gateway import adapter_for, running_key
from ..platforms import TELEGRAM
from ..signal import Signal
from .body import TelegramBody
from .heard import heard
from .inbound import name_pictures
from .setup import open_groups
from .stickers import Pack
from .typing_hold import held
from .voice import way_to_hear

logger = logging.getLogger(__name__)

_SKIP = {"action": "skip"}


class Nerve:
    def __init__(self, her: Vanessa, journal: Journal) -> None:
        self._her = her
        self._journal = journal
        self._pack = Pack()
        self._work = Work()

    def register(self, ctx: Any) -> None:
        ctx.register_hook("pre_gateway_dispatch", self.on_message)

    async def on_message(self, event: Any, gateway: Any, **_: Any) -> dict | None:
        """``pre_gateway_dispatch``: the only place where silence is decided."""
        if event.source.platform.value != TELEGRAM:
            return None
        try:
            with held(event, gateway):
                return await self._admit(event, gateway)
        except Exception:
            # Without this Hermes would treat the failed hook as "answer".
            logger.exception("gate failed, staying silent")
            return {**_SKIP, "reason": "gate_error"}

    async def _admit(self, event: Any, gateway: Any) -> dict | None:
        message = await heard(event, self._journal)
        if message is None:
            return {**_SKIP, "reason": "no_sender"}
        message = replace(message, hear=way_to_hear(event, gateway))
        adapter = adapter_for(gateway, event.source)
        work = self._work.busy(running_key(gateway, event.source))
        body = TelegramBody(event, adapter, self._pack)
        taken = await self._her.take(message, body, work)
        if not taken.reply:
            return {**_SKIP, "reason": taken.reason}
        if work:
            name_pictures(event)
        # Hermes lets only a plain text into the turn that runs, the rest waits for its end.
        midway = None if event.media_urls else work
        event.text = noted(event.text, taken.said, midway, taken.shown)
        event.media_urls.extend(taken.pictures)
        event.media_types.extend("image/jpeg" for _ in taken.pictures)
        # She may still choose silence after reading the context.
        event.reply_expected = False
        self._enable_group(message, event.source.chat_name, adapter)
        return None

    def _enable_group(self, message: Signal, title: str | None, adapter: Any) -> None:
        """A group is on from the owner's first word to her in it."""
        if not message.private and is_owner(message.sender_id):
            self._journal.enable_group(message.chat_id, title or "")
            open_groups(adapter, [message.chat_id])
