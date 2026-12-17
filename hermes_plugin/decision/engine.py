from dataclasses import replace

from ..decision.context import DecisionContext, DecisionRule
from ..decision.engine_gate import apply_compose_gate
from ..decision.engine_rules import (
    default_decision_rules,
    first_matching_result,
)
from ..decision.gate.addressing.compose_gate import ComposeGatePolicy
from ..decision.gate.protocols import ReplyEligibilityProtocol
from ..decision.models import DecisionResult
from ..decision.protocols import (
    IntentDetectorProtocol,
    NoiseFilterProtocol,
    RateLimiterProtocol,
    SessionWindowProtocol,
    TriggerCheckerProtocol,
)
from ..decision.rule_outcomes import _base


class DecisionEngine:
    def __init__(
        self,
        intent_detector: IntentDetectorProtocol,
        trigger_checker: TriggerCheckerProtocol,
        session_analyzer: SessionWindowProtocol,
        rate_limiter: RateLimiterProtocol,
        noise_filter: NoiseFilterProtocol,
        reply_eligibility: ReplyEligibilityProtocol,
        *,
        rules: list[DecisionRule] | None = None,
        block_consecutive_replies: bool = False,
    ) -> None:
        self._intent = intent_detector
        self._triggers = trigger_checker
        self._session = session_analyzer
        self._rate_limiter = rate_limiter
        self._compose_gate = ComposeGatePolicy(reply_eligibility)
        self._rules = rules or default_decision_rules(
            intent_detector,
            trigger_checker,
            rate_limiter,
            noise_filter,
            reply_eligibility,
            block_consecutive_replies=block_consecutive_replies,
        )

    def record_reply(self, chat_id: int | str) -> None:
        self._rate_limiter.record_reply(chat_id)

    async def decide(
        self,
        context: DecisionContext,
        *,
        humor_ok: bool = False,
    ) -> DecisionResult:
        context = replace(
            context,
            intent=self._intent.detect(context.text),
            trigger=self._triggers.detect(context.text),
            session_active=self._session.has_active_request(
                context.recent_messages,
            ),
        )
        result = first_matching_result(self._rules, context)
        if result is None:
            result = _base(context)
        return apply_compose_gate(
            self._compose_gate,
            result,
            context,
            humor_ok=humor_ok,
        )
