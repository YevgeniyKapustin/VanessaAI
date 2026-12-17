"""Should Vanessa answer this message? Default is silence.

Order: access, other bots, cheap prefilter, YES/NO classifier, rule engine.
The classifier fails closed here: nothing after it can still veto a reply.
"""

from __future__ import annotations

from dataclasses import dataclass

from .config.owners import is_owner, owner_id_for
from .config.settings import settings
from .core.messages import ContextMessage
from .core.protocols import LLMChatCompleter
from .core.session import ChatSessionState, build_chat_session_state
from .core.session.channel_keys import dialogue_session_key
from .decision import DecisionAction
from .decision.context import DecisionContext
from .decision.gate.eligibility.user_ignore import apply_owner_ignore_command
from .gate_parts import build_parts
from .ignored import IgnoreList
from .inbound import Inbound
from .journal import Journal
from .people import Archive
from .proxy import is_proxy_question

_UNSURE = frozenset({"error", "ambiguous"})


@dataclass(frozen=True, slots=True)
class Verdict:
    reply: bool
    reason: str


def _silent(reason: str) -> Verdict:
    return Verdict(reply=False, reason=reason)


class Gate:
    def __init__(
        self,
        journal: Journal,
        archive: Archive,
        completer: LLMChatCompleter,
        ignored: IgnoreList,
    ) -> None:
        self._archive = archive
        self._journal = journal
        self._parts = build_parts(completer, ignored)

    async def judge(self, message: Inbound) -> Verdict:
        """Record the message, then decide. Only a reply verdict reaches Hermes."""
        if message.is_edit:
            self._journal.edit(message)
            return _silent("edit")
        self._journal.add_user(message)
        if not message.private and not message.sender_is_bot:
            self._archive.meet(message.sender_id, message.sender_name)
        verdict = await self._decide(message)
        if verdict.reply:
            self._note_reply(message)
        return verdict

    async def _decide(self, message: Inbound) -> Verdict:
        if message.private or message.is_command:
            hers = is_owner(message.sender_id) and not message.for_other_bot
            return Verdict(reply=hers, reason="owner_only")
        session = self._session(message.chat_id)
        self._apply_ignore_command(message, session.recent_messages)
        proxy = is_proxy_question(message)
        blocked = self._bot_blocked(message, proxy=proxy)
        if blocked:
            return _silent(blocked)
        if message.bare_media:
            wanted = message.reply_to_bot or session.in_listen_window
            return Verdict(reply=wanted, reason="media")
        return await self._judge_talk(message, session, proxy=proxy)

    async def _judge_talk(
        self, message: Inbound, session: ChatSessionState, *, proxy: bool
    ) -> Verdict:
        if not proxy:
            veto = self._prefilter_veto(message, session)
            classified = (
                _silent(veto) if veto else await self._classify(message, session)
            )
            if not classified.reply:
                return classified
        return await self._apply_rules(message, session, proxy=proxy)

    def _session(self, chat_id: int) -> ChatSessionState:
        return build_chat_session_state(
            self._journal.talk(chat_id, settings.session_window_size),
            max_idle_seconds=settings.session_idle_seconds,
            listen_max_messages=settings.post_reply_listen_count,
        )

    def _named(self, message: Inbound) -> bool:
        return (
            message.mentions_bot or self._parts.intent.detect(message.text).mentions_bot
        )

    def _apply_ignore_command(
        self, message: Inbound, recent: list[ContextMessage]
    ) -> None:
        owner_id = owner_id_for(message.sender_id)
        if owner_id:
            apply_owner_ignore_command(
                self._parts.ignored,
                chat_id=message.chat_id,
                owner_id=owner_id,
                sender_id=message.sender_id,
                text=message.text,
                recent_messages=recent,
                reply_to_sender_id=message.reply_to_sender_id,
            )

    def _bot_blocked(self, message: Inbound, *, proxy: bool) -> str | None:
        key = dialogue_session_key(channel="telegram", telegram_chat_id=message.chat_id)
        if not message.sender_is_bot:
            self._parts.bots.note_human(key)
            return None
        if not (self._named(message) or message.reply_to_bot or proxy):
            return "bot_side_talk"
        blocked = self._parts.bots.blocked_reason(key, message.sender_id)
        return f"bot_{blocked}" if blocked else None

    def _prefilter_veto(self, message: Inbound, session: ChatSessionState) -> str:
        """Why the message is clearly not for her; empty when it may be."""
        if message.mentions_other_user:
            return ""  # the classifier knows this case better
        verdict = self._parts.prefilter.evaluate(
            message.text,
            session.recent_messages,
            telegram_chat_id=message.chat_id,
            sender_telegram_id=message.sender_id,
            mentions_bot=self._named(message),
            reply_to_bot=message.reply_to_bot,
            reply_to_other_user=message.reply_to_other_user,
        )
        return "" if verdict.run_planner else f"prefilter_{verdict.reason}"

    async def _classify(self, message: Inbound, session: ChatSessionState) -> Verdict:
        addressed = self._named(message) or message.reply_to_bot
        classifier = self._parts.addressed if addressed else self._parts.ambient
        result = await classifier.evaluate(
            message.text,
            session.recent_messages,
            mentions_bot=message.mentions_bot,
            mentions_other_user=message.mentions_other_user,
            reply_to_bot=message.reply_to_bot,
            reply_to_other_user=message.reply_to_other_user,
            in_listen_window=session.in_listen_window,
            sender_telegram_id=message.sender_id,
        )
        reply = addressed if result.reason in _UNSURE else result.respond
        return Verdict(reply=reply, reason=f"classifier_{result.reason}")

    async def _apply_rules(
        self, message: Inbound, session: ChatSessionState, *, proxy: bool
    ) -> Verdict:
        loop = self._parts.loops.update(
            message.sender_id, message.text, session.recent_messages
        )
        person = self._archive.person(message.sender_id)
        result = await self._parts.engine.decide(
            DecisionContext(
                text=message.text,
                telegram_chat_id=message.chat_id,
                channel="telegram",
                recent_messages=session.recent_messages,
                should_reply=True,
                mentions_bot=self._named(message),
                mentions_other_user=message.mentions_other_user,
                reply_to_bot=message.reply_to_bot,
                reply_to_other_user=message.reply_to_other_user,
                in_listen_window=session.in_listen_window,
                sender_telegram_id=message.sender_id,
                sender_metrics=person.metrics if person else None,
                loop_strength=loop.loop_strength,
                annoyance=loop.annoyance,
                proxy_question=proxy,
                sender_is_owner=is_owner(message.sender_id),
            )
        )
        return Verdict(
            reply=result.action == DecisionAction.REPLY, reason=result.reason.value
        )

    def _note_reply(self, message: Inbound) -> None:
        self._parts.engine.record_reply(message.chat_id)
        if message.sender_is_bot:
            key = dialogue_session_key(
                channel="telegram", telegram_chat_id=message.chat_id
            )
            self._parts.bots.record_reply(key, message.sender_id)
