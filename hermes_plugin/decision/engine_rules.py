from ..decision.context import DecisionContext, DecisionRule
from ..decision.gate.protocols import ReplyEligibilityProtocol
from ..decision.metrics_rule import LowAttitudeRule, SenderMetricsRule
from ..decision.models import DecisionResult
from ..decision.protocols import (
    IntentDetectorProtocol,
    NoiseFilterProtocol,
    RateLimiterProtocol,
    TriggerCheckerProtocol,
)
from ..decision.proxy_rules import OwnerDmRule, ProxyQuestionRule
from ..decision.repeated_question import RepeatedQuestionRule
from ..decision.rules import (
    ConsecutiveReplyRule,
    DirectAddressRule,
    HardIgnoreRule,
    IntentRule,
    ListenWindowRule,
    NoiseRule,
    PlannerReplyRule,
    PlannerYesRule,
    RateLimitRule,
    TriggerRule,
)


def default_decision_rules(
    intent_detector: IntentDetectorProtocol,
    trigger_checker: TriggerCheckerProtocol,
    rate_limiter: RateLimiterProtocol,
    noise_filter: NoiseFilterProtocol,
    eligibility: ReplyEligibilityProtocol,
    *,
    block_consecutive_replies: bool,
) -> list[DecisionRule]:
    return [
        RateLimitRule(rate_limiter),
        OwnerDmRule(),
        ProxyQuestionRule(),
        NoiseRule(noise_filter),
        HardIgnoreRule(eligibility),
        RepeatedQuestionRule(),
        LowAttitudeRule(),
        DirectAddressRule(),
        ConsecutiveReplyRule(
            intent_detector,
            trigger_checker,
            enabled=block_consecutive_replies,
        ),
        ListenWindowRule(noise_filter),
        PlannerReplyRule(),
        PlannerYesRule(),
        IntentRule(),
        TriggerRule(),
        SenderMetricsRule(),
    ]


def first_matching_result(
    rules: list[DecisionRule],
    context: DecisionContext,
) -> DecisionResult | None:
    for rule in rules:
        result = rule.evaluate(context)
        if result is not None:
            return result
    return None
