from ..decision.context import DecisionContext
from ..decision.gate.addressing.compose_gate import ComposeGatePolicy
from ..decision.models import DecisionReason, DecisionResult
from ..decision.rule_outcomes import _ignore


def apply_compose_gate(
    compose_gate: ComposeGatePolicy,
    result: DecisionResult,
    context: DecisionContext,
    *,
    humor_ok: bool,
) -> DecisionResult:
    if not compose_gate.should_downgrade_to_ignore(
        result,
        context,
        humor_ok=humor_ok,
    ):
        return result
    return _ignore(context, DecisionReason.NOT_EXPECTED)
