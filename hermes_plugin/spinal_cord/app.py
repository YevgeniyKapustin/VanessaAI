"""Where a signal goes into her brain and her words come out, whatever the channel.

The nerve of a channel calls ``take``; the rest are Hermes' hooks of the turn.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from typing import Any

from ..access.policy import called_names, check_tool, full_access
from ..brain.broca.delivery import Delivery
from ..brain.broca.files import for_guest
from ..brain.broca.reply import SILENT, parse
from ..brain.cerebellum.review import in_review
from ..brain.cingulate.chats import asked_of_her
from ..brain.motor_cortex.gestures import Gestures
from ..brain.prefrontal.doing import running_here
from ..brain.prefrontal.thought import Thought, read
from ..brain.prefrontal.work import Work
from ..brain.thalamus.gate import Gate
from ..brain.thalamus.turns import Turn, Turns, going_on, is_background_result
from ..shared import Shared
from .body import Body
from .signal import Signal

logger = logging.getLogger(__name__)

_VOICE_NOTE = "text_to_speech"
_NO_VOICE = "No words came for the voice note: answer in writing."


@dataclass(frozen=True, slots=True)
class Taken:
    """What became of a signal; with ``reply`` her turn begins."""

    reply: bool
    reason: str
    # A line she has already said to it.
    said: str | None = None
    # Files of older pictures she has not seen yet.
    pictures: tuple[str, ...] = ()


class Vanessa:
    def __init__(self, shared: Shared, turns: Turns, gate: Gate) -> None:
        self._turns = turns
        self._gate = gate
        self._context = shared.context
        self._album = shared.album
        self._lease = shared.lease
        self._gestures = Gestures(shared.journal, shared.stickers)
        self._delivery = Delivery(
            shared.journal, self._gestures, shared.album, shared.answers
        )
        self._speech = shared.speech
        self._mind = shared.inside.mind
        self._tiredness = shared.inside.tiredness
        self._work = Work()

    def register(self, ctx: Any, *, hold_stream: bool) -> None:
        """The hold stops the live text in every chat of the profile, an app's too."""
        ctx.register_hook("pre_llm_call", self.on_turn_start)
        ctx.register_hook("pre_tool_call", self.on_tool)
        ctx.register_hook("post_tool_call", self.on_tool_done)
        ctx.register_hook(
            "transform_llm_output", self.on_reply, hold_stream=hold_stream
        )

    async def take(self, message: Signal, body: Body, work: str | None) -> Taken:
        """``work`` notes her turn running in this chat now, if any."""
        if not message.is_edit:
            self._album.add(message)
        verdict = await self._gate.judge(message, work)
        # With what she has heard or seen in it.
        message = verdict.heard or message
        if not verdict.reply:
            await self._gestures.react(body, message, verdict.reaction)
            return Taken(reply=False, reason=verdict.reason)
        said = await self._delivery.say(body, message, verdict.line)
        pictures = self._album.show(message)
        self._turns.open(Turn(message, body, asyncio.get_running_loop()))
        return Taken(reply=True, reason=verdict.reason, said=said, pictures=pictures)

    def on_turn_start(
        self, session_id: str = "", platform: str = "", sender_id: str = "", **_: Any
    ) -> dict | None:
        """``pre_llm_call``: the talk she did not answer, people, the time."""
        if not self._turns.hears(platform):
            return None
        if self._work.is_late(going_on()):
            # It would answer what was written meanwhile, and so would its own turn.
            logger.info("the work is done already, no turn to go on")
            return {"action": "block", "message": SILENT}
        self._turns.bind_sender(session_id, sender_id)
        messages = [turn.message for turn in self._turns.waiting()]
        self._work.begin(messages)
        if not messages:
            return None
        block = self._context.build(messages, follow_up=is_background_result())
        running = running_here(session_id)
        return {"context": f"{running}\n{block}" if running else block}

    def on_tool(
        self,
        tool_name: str = "",
        args: Any = None,
        session_id: str = "",
        tool_call_id: str = "",
        **_: Any,
    ) -> dict | None:
        """``pre_tool_call``: no owner's tools for guests, a VPN for work tools."""
        self._work.step(tool_name, args)
        refused = check_tool(self._turns, tool_name, session_id, args)
        if refused:
            return refused
        names = called_names(tool_name, args)
        problem = self._lease and self._lease.before_tool(names, args, tool_call_id)
        if problem:
            return {"action": "block", "message": problem}
        return self._aloud(args) if tool_name == _VOICE_NOTE else None

    def _aloud(self, args: Any) -> dict | None:
        """A voice note is her words too, and they are found in the same place."""
        messages = [turn.message for turn in self._turns.waiting()]
        point = str((args or {}).get("text") or "")
        if not messages or not point:
            return None
        words = self._speech.aloud(point, messages)
        if words is None:
            return {"action": "block", "message": _NO_VOICE}
        return {"action": "modify", "args": {"text": words}}

    def on_tool_done(
        self, tool_call_id: str = "", session_id: str = "", **_: Any
    ) -> None:
        """``post_tool_call``: work tires, and the VPN may close once nothing uses it."""
        if asked_of_her(session_id or ""):
            self._tiredness.worked()
        if self._lease is not None:
            self._lease.after_tool(tool_call_id)

    def on_reply(
        self,
        response_text: str = "",
        platform: str = "",
        session_id: str = "",
        **_: Any,
    ) -> str | None:
        """``transform_llm_output``: her words go out, her thought stays.

        Never empty: Hermes would send the text as the model wrote it.
        """
        if not self._turns.hears(platform) or in_review():
            return None
        turns = self._turns.waiting()
        turn = turns[-1] if turns else None
        guest = turn is None or not full_access(turn.message.sender_id)
        thought = read(for_guest(response_text) if guest else response_text)
        words = self._speech.of(thought, [item.message for item in turns])
        if guest:
            words = for_guest(words)
        try:
            sent = self._deliver(turn, thought, words, session_id) if turn else None
        except Exception:
            logger.exception("delivery failed, sending the answer in one piece")
            sent = None
        return sent or parse(words).text or SILENT

    def _deliver(
        self, turn: Turn, thought: Thought, words: str, session_id: str
    ) -> str:
        thought = self._mind.keep(turn.message.chat_id, thought)
        self._work.leave(thought.left)
        sent = self._delivery.deliver(turn, thought, words, session_id)
        # A sticker alone counts for the fuse too: two bots could trade them forever.
        if sent != SILENT or parse(words).sticker:
            self._gate.answered(turn.message)
        return sent
