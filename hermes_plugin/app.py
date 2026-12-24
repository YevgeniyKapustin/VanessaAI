"""Hermes hooks of the plugin. Every failure in the gate means silence."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from .answers import Answers
from .bootstrap import open_groups
from .config.owners import is_owner
from .delivery import Delivery
from .files import for_guest
from .gate import Gate
from .gestures import Gestures
from .heard import heard
from .humor.stickers import Stickers
from .inbound import Inbound
from .journal import Journal
from .photos import Album
from .policy import called_names, check_tool, full_access, hide_tools
from .prompt import TurnContext, apply_identity, identity, with_rules, without_intro
from .reply import SILENT, parse
from .review import has_saved, in_review
from .scope import adapter_for
from .turns import SUBAGENT, TELEGRAM, Turn, Turns, going_on, is_background_result
from .typing_hold import held
from .vpn import Lease
from .work import Work, noted

logger = logging.getLogger(__name__)

_SKIP = {"action": "skip"}


class Vanessa:
    def __init__(
        self,
        turns: Turns,
        journal: Journal,
        gate: Gate,
        context: TurnContext,
        album: Album,
        answers: Answers,
        manual: str = "",
        lease: Lease | None = None,
        work_rules: str = "",
    ) -> None:
        self._turns = turns
        self._journal = journal
        self._gate = gate
        self._context = context
        self._album = album
        self._manual = manual
        self._lease = lease
        self._work_rules = work_rules
        self._stickers = Stickers()
        self._gestures = Gestures(journal, self._stickers)
        self._delivery = Delivery(journal, self._gestures, album, answers)
        self._work = Work()

    def register(self, ctx: Any) -> None:
        ctx.register_hook("pre_gateway_dispatch", self.on_message)
        ctx.register_hook("pre_llm_call", self.on_turn_start)
        ctx.register_hook("pre_tool_call", self.on_tool)
        ctx.register_hook("post_tool_call", self.on_tool_done)
        ctx.register_hook("transform_llm_output", self.on_reply, hold_stream=True)
        ctx.register_middleware("llm_request", self.on_request)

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
        event.text = noted(event.text or "", said)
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
        follow_up = is_background_result()
        return {"context": self._context.build(messages, follow_up=follow_up)}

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

    def on_tool_done(
        self, tool_name: str = "", tool_call_id: str = "", status: str = "", **_: Any
    ) -> None:
        """``post_tool_call``: the VPN may close once nothing uses it."""
        if self._lease is not None:
            self._lease.after_tool(tool_call_id)
        if has_saved(tool_name, status):
            self._gestures.mark_saved(self._turns.current())

    def on_request(
        self,
        request: dict[str, Any],
        platform: str = "",
        session_id: str = "",
        **_: Any,
    ) -> dict[str, Any]:
        """``llm_request`` middleware: her identity opens the system prompt."""
        if platform == SUBAGENT:
            # It works for her and reports to her: the rules, not the character.
            request = with_rules(request, self._work_rules)
            return {"request": request, "source": "vanessa"}
        chat = platform == TELEGRAM
        sender = self._turns.sender(session_id) if chat else None
        work = self._work_rules if full_access(sender) else ""
        block = identity(self._stickers.tags(), self._manual, work, chat=chat)
        request = apply_identity(request, block)
        if chat:
            request = hide_tools(self._turns, session_id, without_intro(request))
        return {"request": request, "source": "vanessa"}

    def on_reply(
        self,
        response_text: str = "",
        platform: str = "",
        session_id: str = "",
        **_: Any,
    ) -> str | None:
        """``transform_llm_output``: blocks, reactions and stickers."""
        if platform != TELEGRAM or in_review():
            return None
        turn = self._turns.current()
        if turn is None or not full_access(turn.message.sender_id):
            response_text = for_guest(response_text)
        try:
            return self._deliver(turn, response_text, session_id)
        except Exception:
            logger.exception("delivery failed, sending the answer in one piece")
            return parse(response_text).text or response_text

    def _deliver(self, turn: Turn | None, text: str, session_id: str) -> str:
        sent = self._delivery.deliver(turn, text, session_id)
        # A sticker alone counts for the fuse too: two bots could trade them forever.
        if turn is not None and (sent != SILENT or parse(text).sticker):
            self._gate.answered(turn.message)
        return sent
