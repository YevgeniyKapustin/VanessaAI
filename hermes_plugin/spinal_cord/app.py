"""Hermes hooks of her Telegram chats. Every failure in the gate means silence."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from ..access.policy import called_names, check_tool, full_access
from ..basal_ganglia.typing_hold import held
from ..brainstem.bootstrap import open_groups
from ..brainstem.scope import adapter_for
from ..broca.delivery import Delivery
from ..broca.files import for_guest
from ..broca.reply import SILENT, parse
from ..cerebellum.review import in_review
from ..config.owners import is_owner
from ..motor_cortex.gestures import Gestures
from ..motor_cortex.stickers import Stickers
from ..occipital.heard import heard
from ..prefrontal.doing import running_here
from ..prefrontal.thought import Thought, read
from ..prefrontal.work import Work, noted
from ..shared import Shared
from ..thalamus.gate import Gate
from ..thalamus.turns import Turn, Turns, going_on, is_background_result
from .inbound import Inbound
from .platforms import TELEGRAM

logger = logging.getLogger(__name__)

_SKIP = {"action": "skip"}


class Vanessa:
    def __init__(
        self, shared: Shared, turns: Turns, gate: Gate, stickers: Stickers
    ) -> None:
        self._turns = turns
        self._journal = journal = shared.journal
        self._gate = gate
        self._context = shared.context
        self._album = shared.album
        self._lease = shared.lease
        self._gestures = Gestures(journal, stickers)
        self._delivery = Delivery(journal, self._gestures, shared.album, shared.answers)
        self._mind = shared.inside.mind
        self._work = Work()

    def register(self, ctx: Any, *, telegram: bool) -> None:
        ctx.register_hook("pre_gateway_dispatch", self.on_message)
        ctx.register_hook("pre_llm_call", self.on_turn_start)
        ctx.register_hook("pre_tool_call", self.on_tool)
        ctx.register_hook("post_tool_call", self.on_tool_done)
        # The hold stops the live text in every chat of the profile, an app's too.
        ctx.register_hook("transform_llm_output", self.on_reply, hold_stream=telegram)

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
        if not message.is_edit:
            self._album.add(message, event)
        work = self._work.busy(gateway, event.source)
        verdict = await self._gate.judge(message, work)
        if not verdict.reply:
            await self._gestures.react(event, message, verdict.reaction)
            return {**_SKIP, "reason": verdict.reason}
        adapter = adapter_for(gateway, event.source)
        said = await self._delivery.say(adapter, event, message, verdict.line)
        event.text = noted(event, said, work)
        self._enable_group(message, event.source.chat_name, adapter)
        self._album.show(message.chat_id, event)
        # She may still choose silence after reading the context.
        event.reply_expected = False
        self._turns.open(Turn(message, event, adapter, asyncio.get_running_loop()))
        return None

    def _enable_group(self, message: Inbound, title: str | None, adapter: Any) -> None:
        """A group is on from the owner's first word to her in it."""
        if not message.private and is_owner(message.sender_id):
            self._journal.enable_group(message.chat_id, title or "")
            open_groups(adapter, [message.chat_id])

    def on_turn_start(
        self, session_id: str = "", platform: str = "", sender_id: str = "", **_: Any
    ) -> dict | None:
        """``pre_llm_call``: the talk she did not answer, people, the time."""
        if platform != TELEGRAM:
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
        if self._lease is None:
            return None
        problem = self._lease.before_tool(names, args, tool_call_id)
        return {"action": "block", "message": problem} if problem else None

    def on_tool_done(self, tool_call_id: str = "", **_: Any) -> None:
        """``post_tool_call``: the VPN may close once nothing uses it."""
        if self._lease is not None:
            self._lease.after_tool(tool_call_id)

    def on_reply(
        self,
        response_text: str = "",
        platform: str = "",
        session_id: str = "",
        **_: Any,
    ) -> str | None:
        """``transform_llm_output``: what she says goes out, her thought stays.

        Never empty: Hermes would send the text as the model wrote it.
        """
        if platform != TELEGRAM or in_review():
            return None
        turn = self._turns.current()
        if turn is None or not full_access(turn.message.sender_id):
            response_text = for_guest(response_text)
        thought = read(response_text)
        try:
            sent = self._deliver(turn, thought, session_id) if turn else None
        except Exception:
            logger.exception("delivery failed, sending the answer in one piece")
            sent = None
        return sent or parse(thought.speech).text or SILENT

    def _deliver(self, turn: Turn, thought: Thought, session_id: str) -> str:
        thought = self._mind.keep(turn.message.chat_id, thought)
        self._work.leave(thought.left)
        sent = self._delivery.deliver(turn, thought, session_id)
        # A sticker alone counts for the fuse too: two bots could trade them forever.
        if sent != SILENT or parse(thought.speech).sticker:
            self._gate.answered(turn.message)
        return sent
