"""Her look back at the end of a turn: did she stop halfway?

A turn ends with her words, so a report from the middle of a task ends the task
too, and nothing wakes her until somebody writes again. After every answer a
short call of her own model, with the chat log and no tools, decides if work is
left that she can do now. Then she goes on in a turn of her own, started by
Hermes' ``inject_message``; the person's report is already in the chat.

Hermes lets a plugin start turns only with the owner's switch in the config,
``plugins.entries.vanessa.allow_gateway_injection``. Without it nothing here runs.
"""

from __future__ import annotations

import asyncio
import logging
from functools import cache
from pathlib import Path
from typing import Any

from ..prompt import TurnContext
from ..reply import SILENT
from ..turns import GO_ON, TELEGRAM, Turn, Turns, nobody_wrote
from ..work import Job, Work

logger = logging.getLogger(__name__)

_TIMEOUT = 30.0
_PROMPT = Path(__file__).parent.parent / "prompt" / "onward.md"
# Turns in a row without a word from anybody: a fuse against going on forever.
_FUSE = 20
_ASK = (
    "\n\nYour two lines: WAITING FOR: <what> or nothing; "
    "then GO ON — <what is left>, or DONE."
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
    """What she still has to do; None when she is done or waits for people."""
    waiting, _, decision = answer.replace("`", "").strip().partition("\n")
    line = decision.strip()
    if "nothing" not in waiting.lower() or not line.upper().startswith("GO ON"):
        return None
    return line[len("GO ON") :].strip(" .:—-\n") or "the rest of the work"


def _woken_later(session_id: str) -> bool:
    """A helper or a background command still runs; its end starts her turn."""
    from hermes_cli.goals import count_active_delegations, gather_background_processes

    if count_active_delegations(session_id):
        return True
    running = gather_background_processes(owner_task_id=session_id)
    return any(process.get("notify_on_complete") for process in running)


class Onward:
    def __init__(self, ctx: Any, turns: Turns, context: TurnContext) -> None:
        self._ctx = ctx
        self._turns = turns
        self._context = context
        self._work = Work()
        # chat: turns in a row that no person started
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
        answer = (assistant_response or "").strip()
        if turn is None or job is None or answer in ("", SILENT):
            return
        if self._allowed() and self._may_go_on(turn.message.chat_id, job, session_id):
            look = self._look(turn, job, answer)
            asyncio.run_coroutine_threadsafe(look, turn.loop)

    def _may_go_on(self, chat_id: int, job: Job, session_id: str) -> bool:
        alone = self._alone.get(chat_id, 0) + 1 if nobody_wrote() else 0
        self._alone[chat_id] = alone
        if alone >= _FUSE:
            logger.warning(
                "onward: %s turns in a row, stopping chat=%s", alone, chat_id
            )
            return False
        # On her own and without a single tool she only talks about the work.
        if alone and not job.steps:
            return False
        return not _woken_later(session_id)

    async def _look(self, turn: Turn, job: Job, answer: str) -> None:
        """Any failure ends the work here, as it was before."""
        try:
            left = await self._ask(turn, job, answer)
            # A newer turn has its own look back at its end.
            if left is None or self._work.latest() is not job:
                return
            sent = self._ctx.inject_message(
                _MESSAGE.format(left=left), origin=turn.event.source.to_dict()
            )
        except Exception:
            logger.warning("look back failed", exc_info=True)
            return
        logger.info("onward: goes on=%s chat=%s", sent, turn.message.chat_id)

    async def _ask(self, turn: Turn, job: Job, answer: str) -> str | None:
        steps = "\n".join(job.steps) or "none"
        content = (
            f"{self._context.build([turn.message])}\n\n"
            f"<your_steps>\n{steps}\n</your_steps>\n"
            f"<your_answer>\n{answer}\n</your_answer>{_ASK}"
        )
        messages = [
            {"role": "system", "content": _rules()},
            {"role": "user", "content": content},
        ]
        result = await self._ctx.llm.acomplete(
            messages, timeout=_TIMEOUT, purpose="onward"
        )
        text = (result.text or "").strip()
        said = " / ".join(text.split("\n"))[:240]
        logger.info("look back %s: %s", turn.message.message_id, said)
        return _left(text)
