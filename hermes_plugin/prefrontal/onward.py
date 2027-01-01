"""Her look back at the end of a turn: did she stop halfway?

A turn ends with her words, so a report from the middle of a task ends the task
too, and nothing wakes her until somebody writes again. After every answer a
short call of her own model, with the chat log and no tools, decides if work is
left that she can do now. Then she goes on in a turn of her own, started by
Hermes' ``inject_message``; the person's report is already in the chat.

The code only tells her how things stand (what still runs, how long nobody has
written, what she waits for); whether to go on is always hers.

A restart that waits for her to be free would come between the two and the work
would be lost, so then her turn does not end before the look back does.

Hermes lets a plugin start turns only with the owner's switch in the config,
``plugins.entries.vanessa.allow_gateway_injection``. Without it nothing here runs.
"""

from __future__ import annotations

import asyncio
import logging
import re
from concurrent.futures import wait
from functools import cache
from pathlib import Path
from typing import Any

from ..amygdala.feelings import Feelings, take_out
from ..brainstem.scope import is_restarting
from ..broca.reply import SILENT
from ..cortex.context import TurnContext
from ..hippocampus.answers import Answers
from ..spinal_cord.platforms import TELEGRAM
from ..thalamus.turns import GO_ON, Turns, nobody_wrote
from .awaited import Awaited, waited_for
from .ending import End, still_running
from .work import Work

logger = logging.getLogger(__name__)

_TIMEOUT = 30.0
# Less than the 30 seconds Hermes gives a hook.
_HOLD_SECONDS = 20.0
_PROMPT = Path(__file__).with_name("onward.md")
# "Current" reads as written after her answer, as if it replied to it.
_CURRENT = re.compile(r"(?<=<)(/?)current_message\b")
_ASK = (
    "\n\nNobody has replied to <your_answer> yet."
    "\n\nYour three lines: WAITING FOR: <what> or nothing; "
    "then GO ON — <what is left>, or DONE; then FELT: <what> or nothing."
)
_MESSAGE = (
    f"{GO_ON} Nobody wrote: you already answered <current_message> and stopped "
    "halfway. Left: {left}\n"
    "Do it now. Write to the chat when it is done or when you need somebody. "
    "You asked for an OK and wait for it, or nothing new to tell: `[SILENT]`."
)


@cache
def _rules() -> str:
    return _PROMPT.read_text(encoding="utf-8").strip()


def _left(answer: str) -> str | None:
    """What she decided to go on with; None when she is done."""
    lines = [line.strip() for line in answer.replace("`", "").splitlines()]
    going = next((line for line in lines if line.upper().startswith("GO ON")), None)
    if going is None:
        return None
    return going[len("GO ON") :].strip(" .:—-") or "the rest of the work"


class Onward:
    def __init__(
        self,
        ctx: Any,
        turns: Turns,
        context: TurnContext,
        answers: Answers,
        awaited: Awaited,
        feelings: Feelings,
    ) -> None:
        self._ctx = ctx
        self._answers = answers
        self._turns = turns
        self._context = context
        self._awaited = awaited
        self._feelings = feelings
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
        self,
        assistant_response: str = "",
        session_id: str = "",
        platform: str = "",
        **_: Any,
    ) -> None:
        """Runs on the agent's thread; the look itself runs on the gateway loop."""
        turn = self._turns.current() if platform == TELEGRAM else None
        job = self._work.latest()
        if turn is None or job is None:
            return
        alone = self._count_alone(turn.message.chat_id)
        answer = (assistant_response or "").strip()
        if answer in ("", SILENT) or not self._allowed():
            return
        whole = self._answers.whole(session_id, answer)
        end = End(turn, job, whole, alone, still_running(session_id))
        # The look judges this answer alone, without what she waited for before it.
        self._awaited.settle(turn.message)
        job.looked_back = True
        look = asyncio.run_coroutine_threadsafe(self._look(end), turn.loop)
        if is_restarting(turn.adapter):
            wait([look], timeout=_HOLD_SECONDS)

    def _count_alone(self, chat_id: int) -> int:
        alone = self._alone.get(chat_id, 0) + 1 if nobody_wrote() else 0
        self._alone[chat_id] = alone
        return alone

    async def _look(self, end: End) -> None:
        """Any failure ends the work here, as it was before."""
        turn = end.turn
        try:
            left = await self._ask(end)
            # A newer turn has its own look back at its end.
            if left is None or self._work.latest() is not end.job:
                return
            # Kept before the turn begins: an older one may wait in front of it.
            end.job.onward = _MESSAGE.format(left=left)
            sent = self._ctx.inject_message(
                end.job.onward, origin=turn.event.source.to_dict()
            )
        except Exception:
            logger.warning("look back failed", exc_info=True)
            return
        logger.info("onward: goes on=%s chat=%s", sent, turn.message.chat_id)

    async def _ask(self, end: End) -> str | None:
        message = end.turn.message
        context = _CURRENT.sub(r"\1answered_message", self._context.glance(message))
        content = f"{context}\n\n{end.shown()}{_ASK}"
        messages = [
            {"role": "system", "content": _rules()},
            {"role": "user", "content": content},
        ]
        result = await self._ctx.llm.acomplete(
            messages, timeout=_TIMEOUT, purpose="onward"
        )
        text, felt = take_out((result.text or "").strip())
        self._feelings.stir(message, felt)
        said = " / ".join(text.splitlines())[:240]
        logger.info("look back %s: %s / felt: %s", message.message_id, said, felt)
        self._awaited.settle(message, waited_for(text))
        return _left(text)
