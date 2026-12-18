from ....decision.context import DecisionContext
from ....decision.detectors.intent import IntentResult
from ....decision.gate.addressing.quote_echo import is_recursive_quote_loop
from ....decision.gate.eligibility.eligibility_types import (
    HardIgnoreResult,
)
from ....decision.gate.expectation.reply_expectation import (
    is_dismissal_request,
    is_third_party_about_bot,
)
from ....decision.models import DecisionReason
from ....decision.protocols import IntentDetectorProtocol


def _resolved_intent(
    context: DecisionContext,
    intent_detector: IntentDetectorProtocol,
) -> IntentResult:
    intent = context.intent
    if intent.detected or intent.has_question or intent.mentions_bot:
        return intent
    return intent_detector.detect(context.text)


def _unaddressed_third_party(
    text: str,
    *,
    directly_addressed: bool,
) -> bool:
    return is_third_party_about_bot(text) and not directly_addressed


def _unaddressed_other_participant(
    context: DecisionContext,
    *,
    directly_addressed: bool,
    detected_mentions_bot: bool,
) -> bool:
    return (
        context.reply_to_other_user
        and not directly_addressed
        and not detected_mentions_bot
    )


def _directly_addressed(context: DecisionContext) -> bool:
    return context.mentions_bot or context.reply_to_bot


def _unaddressed_side_talk(
    context: DecisionContext,
    *,
    directly_addressed: bool,
    detected_mentions_bot: bool,
) -> HardIgnoreResult | None:
    if context.mentions_other_user and context.should_reply is False:
        return HardIgnoreResult("side_talk", DecisionReason.NOT_EXPECTED)
    if _unaddressed_third_party(
        context.text,
        directly_addressed=directly_addressed,
    ):
        return HardIgnoreResult("side_talk", DecisionReason.NOT_EXPECTED)
    if _unaddressed_other_participant(
        context,
        directly_addressed=directly_addressed,
        detected_mentions_bot=detected_mentions_bot,
    ):
        return HardIgnoreResult("side_talk", DecisionReason.NOT_EXPECTED)
    return None


def hard_ignore(
    context: DecisionContext,
    *,
    intent_detector: IntentDetectorProtocol,
) -> HardIgnoreResult | None:
    detected = _resolved_intent(context, intent_detector)
    directly_addressed = _directly_addressed(context)

    if is_dismissal_request(context.text):
        return HardIgnoreResult("dismissal", DecisionReason.DISMISSAL)

    if is_recursive_quote_loop(
        context.text,
        context.recent_messages,
        reply_to_bot=context.reply_to_bot,
    ):
        return HardIgnoreResult("quote_echo", DecisionReason.QUOTE_ECHO)

    return _unaddressed_side_talk(
        context,
        directly_addressed=directly_addressed,
        detected_mentions_bot=detected.mentions_bot,
    )
