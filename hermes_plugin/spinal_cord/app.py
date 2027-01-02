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
from ..brain.broca.voice_notes import TOOL, VoiceNotes
from ..brain.cerebellum.review import in_review
from ..brain.cingulate.chats import asked_of_her
from ..brain.motor_cortex.gestures import Gestures
from ..brain.motor_cortex.moves import at_once
from ..brain.prefrontal.doing import running_here
from ..brain.prefrontal.thought import Thought, read
from ..brain.prefrontal.work import Work
from ..brain.thalamus.gate import Gate, Verdict
from ..brain.thalamus.started import going_on, is_background_result
from ..brain.thalamus.turns import Turn, Turns
from ..shared import Shared
from .body import Body
from .notices import Notices
from .signal import Signal

logger = logging.getLogger(__name__)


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
        self._speech = shared.speech
        self._notes = VoiceNotes(shared.speech, turns, shared.outbox, shared.journal)
        self._delivery = Delivery(
            shared.journal, self._gestures, shared.album, shared.answers, self._notes
        )
        self._mind = shared.inside.mind
        self._space = shared.inside.space
        self._tiredness = shared.inside.tiredness
        self._work = Work()
        self._notices = Notices()
        self._moving: asyncio.Task[None] | None = None  # kept, or the loop drops it

    def register(self, ctx: Any, *, hold_stream: bool) -> None:
        """The hold stops the live text in every chat of the profile, an app's too."""
        self._notices.register(ctx)
        ctx.register_hook("pre_llm_call", self.on_turn_start)
        ctx.register_hook("pre_tool_call", self.on_tool)
        ctx.register_hook("post_tool_call", self.on_tool_done)
        ctx.register_hook("transform_tool_result", self._notes.on_result)
        ctx.register_hook(
            "transform_llm_output", self.on_reply, hold_stream=hold_stream
        )

    async def take(self, message: Signal, body: Body, work: str | None) -> Taken:
        """``work`` notes her turn running in this chat now, if any."""
        if not message.is_edit:
            self._album.add(message)
        talking = None if work else self._delivery.aloud(body, message)
        verdict = await self._gate.judge(message, work, talking)
        message = verdict.heard or message  # with what she has heard or seen in it
        # Before a turn of hers, or all she has to say to it.
        said = await self._act(body, message, verdict, aloud=bool(talking))
        if not verdict.reply:
            await self._gestures.react(body, message, verdict.reaction)
            return Taken(reply=False, reason=verdict.reason)
        pictures = self._album.show(message)
        self._turns.open(Turn(message, body, asyncio.get_running_loop()))
        return Taken(reply=True, reason=verdict.reason, said=said, pictures=pictures)

    async def quiet(self, here: Signal, body: Body, why: str) -> None:
        """Nobody speaks where she is with somebody: she may, or may move."""
        verdict = await self._gate.quiet(here, why, self._delivery.aloud(body, here))
        await self._act(body, here, verdict, aloud=True)

    async def _act(
        self, body: Body, message: Signal, verdict: Verdict, *, aloud: bool
    ) -> str | None:
        """Her move and her line. ``aloud``: it has been said already."""
        if verdict.moves:
            self._moving = asyncio.create_task(
                at_once(body, message.place, self._space, verdict.moves)
            )
        line = verdict.line
        return line if aloud else await self._delivery.say(body, message, line)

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
        return {"context": "\n".join(filter(None, (running_here(session_id), block)))}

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
        return self._notes.find_words(args) if tool_name == TOOL else None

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
        text = for_guest(response_text) if guest else response_text
        if self._notices.holds(session_id, text):
            return text or SILENT
        thought = read(text)
        words = self._speech.of(thought, [item.message for item in turns])
        if guest:
            words = for_guest(words)
        sent = self._sent(turn, thought, words, session_id) if turn else None
        return sent or parse(words).text or SILENT

    def _sent(self, turn: Turn, *answer: Any) -> str | None:
        try:
            return self._deliver(turn, *answer)
        except Exception:
            logger.exception("delivery failed, sending the answer in one piece")
            return None

    def _deliver(
        self, turn: Turn, thought: Thought, words: str, session_id: str
    ) -> str:
        thought = self._mind.keep(turn.message.chat_id, thought)
        self._work.leave(thought.left)
        sent = self._delivery.deliver(turn, thought, words, session_id)
        # A sticker or a voice note alone counts for the fuse too: two bots could
        # trade them forever.
        if sent != SILENT or parse(words).sticker or turn.aloud:
            self._gate.answered(turn.message)
        return sent
