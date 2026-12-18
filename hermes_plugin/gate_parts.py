"""Wires the rule engine, the prefilter and the classifiers of the gate."""

from __future__ import annotations

from dataclasses import dataclass

from .config.content import get_bot_name_aliases, get_content, get_trigger_keywords
from .config.settings import settings
from .core.protocols import LLMChatCompleter
from .core.session.channel_keys import dialogue_session_key
from .decision import (
    DecisionEngine,
    IntentDetector,
    NoiseFilter,
    PlannerPrefilter,
    RateLimiter,
    SessionWindowAnalyzer,
    TriggerKeywordChecker,
)
from .decision.bot_peer_budget import BotPeerBudget, BotPeerLimits
from .decision.gate.addressing.bot_names import opens_with_bot_name
from .decision.gate.eligibility.reply_eligibility import ReplyEligibility
from .decision.gate.reaction.reaction_gate import ReactionGate
from .decision.repeated_loop import LoopRegistry
from .ignored import IgnoreList
from .inbound import Inbound


@dataclass(frozen=True, slots=True)
class GateParts:
    intent: IntentDetector
    ignored: IgnoreList
    prefilter: PlannerPrefilter
    engine: DecisionEngine
    # String heuristics are trusted only for a message that clearly calls her:
    # «кто идёт?» or «Боря, видел, что Ванесса написала?» is a question, but
    # not to Vanessa.
    addressed: ReactionGate
    ambient: ReactionGate
    loops: LoopRegistry
    bots: BotPeerBudget

    def classifier(self, message: Inbound) -> ReactionGate:
        called = (
            message.mentions_bot
            or message.reply_to_bot
            or opens_with_bot_name(message.text, get_bot_name_aliases())
        )
        return self.addressed if called else self.ambient

    def note_reply(self, message: Inbound) -> None:
        self.engine.record_reply(message.chat_id)
        if message.sender_is_bot:
            key = dialogue_session_key(
                channel="telegram", telegram_chat_id=message.chat_id
            )
            self.bots.record_reply(key, message.sender_id)


def build_parts(completer: LLMChatCompleter, ignored: IgnoreList) -> GateParts:
    content = get_content()
    intent = IntentDetector(bot_names=get_bot_name_aliases())
    triggers = TriggerKeywordChecker(keywords=get_trigger_keywords())
    noise = NoiseFilter()
    eligibility = ReplyEligibility(
        intent,
        triggers,
        noise,
        ignored,
        post_reply_listen_count=settings.post_reply_listen_count,
        post_reply_listen_idle_seconds=settings.session_idle_seconds,
    )
    engine = DecisionEngine(
        intent_detector=intent,
        trigger_checker=triggers,
        session_analyzer=SessionWindowAnalyzer(
            window_size=settings.session_window_size,
            intent_detector=intent,
            trigger_checker=triggers,
        ),
        rate_limiter=RateLimiter(
            max_replies=settings.decision_rate_limit_per_minute, window_seconds=60
        ),
        noise_filter=noise,
        reply_eligibility=eligibility,
        block_consecutive_replies=content.decision.block_consecutive_replies,
    )
    return GateParts(
        intent=intent,
        ignored=ignored,
        prefilter=PlannerPrefilter(eligibility),
        engine=engine,
        addressed=ReactionGate(content, llm_client=completer),
        ambient=ReactionGate(content, llm_client=completer, heuristics_enabled=False),
        loops=LoopRegistry(),
        bots=BotPeerBudget(
            BotPeerLimits(
                max_in_row=settings.decision_bot_peer_max_in_row,
                cooldown_seconds=settings.decision_bot_peer_cooldown_seconds,
                max_per_hour=settings.decision_bot_peer_max_per_hour,
            )
        ),
    )
