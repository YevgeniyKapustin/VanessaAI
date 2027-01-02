"""What she means to do in a chat takes her back into that talk.

A turn by herself is apart from everybody. In the talk people see that she types, what
they write reaches the turn that runs, and the whole work so far is before her.
"""

from __future__ import annotations

from typing import Any

from ...spinal_cord.outbox import Outbox
from ..broca.reply import SILENT
from ..hippocampus.answers import Answers
from ..prefrontal.thought import read
from ..thalamus.started import CAME_BACK, came_back
from ..thalamus.turns import Turns
from .stream import Stream

_TEXT = (
    f"{CAME_BACK} Nobody wrote: you already answered <current_message>.\n"
    "You thought: {thought}\n"
    "It pulls you to: {pull}\n"
    "Write to the chat when it is done or when you need somebody. "
    "Nothing new to tell: say `[SILENT]`."
)


class Back:
    def __init__(
        self, ctx: Any, turns: Turns, outbox: Outbox, stream: Stream, answers: Answers
    ) -> None:
        self._ctx = ctx
        self._turns = turns
        self._outbox = outbox
        self._stream = stream
        self._answers = answers

    def register(self) -> None:
        self._ctx.register_hook("post_llm_call", self.on_turn_end)

    def start(self, chat_id: int, thought: str, pull: str) -> bool:
        """False when there is no way back: she has had no turn there yet, or the owner
        has not let the plugin begin turns."""
        turn = self._turns.last(chat_id)
        # After a restart the turns are gone, and Hermes still knows the talk.
        address = turn.body.address if turn else self._outbox.way(chat_id)
        if address is None or not self._ctx._gateway_injection_allowed():
            return False
        text = _TEXT.format(thought=thought, pull=pull)
        return bool(self._ctx.inject_message(text, origin=address))

    def on_turn_end(self, platform: str = "", session_id: str = "", **_: Any) -> None:
        """``post_llm_call``: what came of it, for her to feel."""
        if self._turns.hears(platform) and came_back():
            answer = read(self._answers.last(session_id))
            said = "" if answer.point == SILENT else answer.point
            self._stream.ended(said or answer.doing or "")
