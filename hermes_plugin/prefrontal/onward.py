"""She stopped halfway: the next turn begins by itself.

A turn ends with her words, so a report from the middle of a task ends the task
too, and nothing wakes her until somebody writes again. In her thought she names what
is left (`thought.py`), and Hermes' ``inject_message`` puts a turn of her own behind
this one. Whether to go on is always hers, the code only tells her how many turns in
a row nobody has written.

Hermes lets a plugin start turns only with the owner's switch in the config,
``plugins.entries.vanessa.allow_gateway_injection``. Without it nothing here runs.
"""

from __future__ import annotations

import logging
from typing import Any

from ..broca.reply import SILENT
from ..spinal_cord.platforms import TELEGRAM
from ..thalamus.turns import GO_ON, Turns, nobody_wrote
from .work import Work

logger = logging.getLogger(__name__)

_MESSAGE = (
    f"{GO_ON} Nobody wrote: you already answered <current_message> and stopped "
    "halfway. Left: {left}\n"
    "Do it now. Write to the chat when it is done or when you need somebody. "
    "You asked for an OK and wait for it, or nothing new to tell: say `[SILENT]`."
)
_ALONE = "\nIt is your turn number {number} in a row with nobody writing."


def _message(left: str, alone: int) -> str:
    text = _MESSAGE.format(left=left)
    return text + _ALONE.format(number=alone) if alone > 1 else text


class Onward:
    def __init__(self, ctx: Any, turns: Turns) -> None:
        self._ctx = ctx
        self._turns = turns
        self._work = Work()
        # chat: her turns in a row that no person started
        self._alone: dict[int, int] = {}

    def register(self) -> None:
        self._ctx.register_hook("post_llm_call", self.on_turn_end)
        if not self._allowed():
            logger.info("she stops halfway: allow_gateway_injection is off")

    def _allowed(self) -> bool:
        return self._ctx._gateway_injection_allowed()

    def on_turn_end(
        self, assistant_response: str = "", platform: str = "", **_: Any
    ) -> None:
        """``post_llm_call``: her thought is read by now, in `app.on_reply`."""
        turn = self._turns.current() if platform == TELEGRAM else None
        job = self._work.latest()
        if turn is None or job is None:
            return
        chat_id = turn.message.chat_id
        alone = self._count_alone(chat_id)
        job.ended = True
        silent = (assistant_response or "").strip() in ("", SILENT)
        if silent or not job.left or not self._allowed():
            return
        # Kept before the turn begins: an older one may wait in front of it.
        job.onward = _message(job.left, alone + 1)
        sent = self._ctx.inject_message(job.onward, origin=turn.event.source.to_dict())
        logger.info("onward: goes on=%s chat=%s: %s", sent, chat_id, job.left)

    def _count_alone(self, chat_id: int) -> int:
        alone = self._alone.get(chat_id, 0) + 1 if nobody_wrote() else 0
        self._alone[chat_id] = alone
        return alone
