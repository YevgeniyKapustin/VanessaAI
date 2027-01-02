"""Does a message reach Vanessa's full turn?

The gate records every message and keeps two outside rules: her private
chat and commands are her owner's, and talk with other bots stays within
an hourly fuse against two bots answering each other forever.

A message of her owner in private always goes on, and before her turn it stirs in
her what it stirs (``amygdala/stir.py``).

The rest is hers. A group message that catches her (``attention.py``: a call
always does) gets her quick look (``basal_ganglia/look.py``), a tag or a reply
to her too: a tag is not always a call. She speaks, reacts or lets it pass. In
the chats the owner picked she looks only at the messages that call her and at
the few after her own words (``call.py``).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from ...config.owners import is_owner
from ...spinal_cord.signal import Signal
from ..amygdala.stir import Stir
from ..basal_ganglia.look import Look
from ..broca.talking import Talking
from ..hippocampus.journal import Journal
from ..occipital.photos import Album
from ..temporal.people import Archive
from .attention import Attention
from .call import calls, is_passed_by
from .gate_parts import build_parts
from .senses import Senses

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class Verdict:
    reply: bool
    reason: str
    reaction: str | None = None
    line: str | None = None
    moves: tuple[str, ...] = ()
    # The message with what she heard or saw in it.
    heard: Signal | None = None


class Gate:
    def __init__(
        self,
        journal: Journal,
        archive: Archive,
        look: Look,
        stir: Stir,
        attention: Attention,
        album: Album | None = None,
    ) -> None:
        self._attention = attention
        self._senses = Senses(journal, album)
        self._archive = archive
        self._journal = journal
        self._look = look
        self._stir = stir
        self._parts = build_parts()

    async def judge(
        self,
        message: Signal,
        work: str | None = None,
        talking: Talking | None = None,
    ) -> Verdict:
        """Record the message, then decide whether it reaches her turn.

        work notes her turn running in this chat now, if any; talking says her words
        aloud where she is heard.
        """
        if message.is_edit:
            self._journal.edit(message)
            return Verdict(reply=False, reason="edit")
        self._journal.add_user(message)
        if self._is_met(message):
            self._archive.meet(message.sender_id, message.sender_name)
        verdict = await self._decide(message, work, talking)
        self._journal.judged(
            message,
            replied=verdict.reply or bool(verdict.line),
            reason=verdict.reason,
            # Her name may be in what was said aloud.
            called=calls(verdict.heard or message),
        )
        logger.info(
            "gate: reply=%s reason=%s chat=%s message=%s",
            verdict.reply,
            verdict.reason,
            message.chat_id,
            message.message_id,
        )
        return verdict

    async def quiet(self, here: Signal, why: str, talking: Talking | None) -> Verdict:
        """Nobody has said anything: nothing to record and nothing to let through."""
        glance = await self._look.quiet(here, why, talking)
        return Verdict(
            reply=False, reason=glance.reason, line=glance.line, moves=glance.moves
        )

    @staticmethod
    def _is_met(message: Signal) -> bool:
        """A stranger in private is turned away at the door, she never meets them."""
        if message.sender_is_bot:
            return False
        return not message.private or is_owner(message.sender_id)

    def answered(self, message: Signal) -> None:
        """She spoke in answer to it: only real answers count for the fuse."""
        self._parts.note_reply(message)

    async def _decide(
        self, message: Signal, work: str | None, talking: Talking | None
    ) -> Verdict:
        if message.private or message.is_command:
            return await self._owner_only(message)
        blocked = self._bot_blocked(message)
        if blocked:
            return Verdict(reply=False, reason=blocked)
        return await self._heard(message, work, talking)

    async def _heard(
        self, message: Signal, work: str | None, talking: Talking | None
    ) -> Verdict:
        """A message of a group: her look, when it gets that far."""
        if is_passed_by(message, self._journal):
            return Verdict(reply=False, reason="not_called")
        async with self._senses.turn(message.chat_id):
            if not self._attention.catches(message, work):
                return Verdict(reply=False, reason="unnoticed")
            message = await self._senses.take_in(message)
        glance = await self._look.glance(message, work, talking)
        self._attention.looked(message.chat_id, glance)
        return Verdict(
            reply=glance.speak,
            reason=glance.reason,
            reaction=glance.reaction,
            line=glance.line,
            moves=glance.moves,
            heard=message,
        )

    async def _owner_only(self, message: Signal) -> Verdict:
        hers = is_owner(message.sender_id) and not message.for_other_bot
        if hers and not message.is_command:
            async with self._senses.turn(message.chat_id):
                message = await self._senses.take_in(message)
            await self._stir.at(message)
        return Verdict(reply=hers, reason="owner_only", heard=message)

    def _bot_blocked(self, message: Signal) -> str | None:
        bots, chat_id = self._parts.bots, message.chat_id
        if not message.sender_is_bot:
            bots.note_human(chat_id)
            return None
        blocked = bots.blocked_reason(chat_id, message.sender_id)
        return f"bot_{blocked}" if blocked else None
