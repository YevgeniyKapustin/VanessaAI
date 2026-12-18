"""Does a message reach Vanessa? In a group, every one does: she decides.

The gate only records the message and keeps two outside rules: her private
chat and commands are her owner's, and talk with other bots stays within
the loop guard Telegram asks of bots. Whether to answer, react or stay
silent is hers to choose in her own turn.
"""

from __future__ import annotations

from dataclasses import dataclass

from .config.owners import is_owner
from .core.session.channel_keys import dialogue_session_key
from .gate_parts import build_parts
from .inbound import Inbound
from .journal import Journal
from .people import Archive
from .proxy import is_proxy_question


@dataclass(frozen=True, slots=True)
class Verdict:
    reply: bool
    reason: str


class Gate:
    def __init__(self, journal: Journal, archive: Archive) -> None:
        self._archive = archive
        self._journal = journal
        self._parts = build_parts()

    async def judge(self, message: Inbound) -> Verdict:
        """Record the message, then decide whether it reaches her turn."""
        if message.is_edit:
            self._journal.edit(message)
            return Verdict(reply=False, reason="edit")
        self._journal.add_user(message)
        if not message.private and not message.sender_is_bot:
            self._archive.meet(message.sender_id, message.sender_name)
        verdict = self._decide(message)
        self._journal.judged(message, replied=verdict.reply, reason=verdict.reason)
        if verdict.reply:
            self._parts.note_reply(message)
        return verdict

    def _decide(self, message: Inbound) -> Verdict:
        if message.private or message.is_command:
            hers = is_owner(message.sender_id) and not message.for_other_bot
            return Verdict(reply=hers, reason="owner_only")
        blocked = self._bot_blocked(message)
        if blocked:
            return Verdict(reply=False, reason=blocked)
        return Verdict(reply=True, reason="hers")

    def _bot_blocked(self, message: Inbound) -> str | None:
        key = dialogue_session_key(channel="telegram", telegram_chat_id=message.chat_id)
        if not message.sender_is_bot:
            self._parts.bots.note_human(key)
            return None
        named = message.mentions_bot or self._parts.named(message.text)
        if not (named or message.reply_to_bot or is_proxy_question(message)):
            return "bot_side_talk"
        blocked = self._parts.bots.blocked_reason(key, message.sender_id)
        return f"bot_{blocked}" if blocked else None
