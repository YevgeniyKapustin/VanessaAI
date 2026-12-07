"""The planner model alone decides whether a message stops a running lookup."""

from types import SimpleNamespace

from vanessa.core.hermes_pending import PendingLookup, PendingLookups
from vanessa.core.messages import StoredMessage
from vanessa.core.session.chat_session_state import ChatSessionState
from vanessa.core.turn import ChatTurnInput
from vanessa.pipeline.context import TurnPipelineContext
from vanessa.pipeline.decision.gate.eligibility.user_ignore import ChatIgnoreRegistry
from vanessa.pipeline.decision.models import (
    DecisionAction,
    DecisionReason,
    DecisionResult,
)
from vanessa.pipeline.decision.turn_plan import TurnPlan
from vanessa.pipeline.orchestrator.orchestrator_config import OrchestratorConfig
from vanessa.pipeline.stages import GateStage
from vanessa.pipeline.stages.hermes_cancel import (
    NO_PENDING,
    format_pending,
    is_hermes_cancel,
)
from vanessa.pipeline.turn_metrics import TurnMetrics

CHAT_ID = -100
SENDER = 5
REQUEST_ID = 10
QUESTION = "Почему у пользователя не создаётся CRM"


class FakeMessageRepo:
    async def create(self, **kwargs: object):
        _ = kwargs


class ReplyDecision:
    async def decide(self, *args: object, **kwargs: object) -> DecisionResult:
        _ = args, kwargs
        return DecisionResult(DecisionAction.REPLY, DecisionReason.PLANNER)


class FakePlanner:
    def __init__(self, *, cancel: bool) -> None:
        self.cancel = cancel
        self.calls: list[dict] = []

    async def prepare(self, message: str, recent_messages=None, **kwargs) -> TurnPlan:
        _ = recent_messages
        self.calls.append(kwargs)
        return TurnPlan(
            original=message, text="", skip_search=True, should_reply=True,
            hermes_cancel=self.cancel,
        )


class SilentReactionGate:
    def __init__(self) -> None:
        self.calls = 0

    async def evaluate(self, *args: object, **kwargs: object):
        _ = args, kwargs
        self.calls += 1
        return SimpleNamespace(respond=False, reason="no")


def _pending() -> PendingLookups:
    pending = PendingLookups(window_seconds=600)
    pending.note(CHAT_ID, message_id=REQUEST_ID, sender_id=SENDER, question=QUESTION)
    return pending


def _gate(planner: FakePlanner, pending: PendingLookups, reaction_gate=None) -> GateStage:
    config = OrchestratorConfig(
        session_window_size=10,
        session_idle_seconds=300.0,
        post_reply_listen_count=3,
        planner_prefilter_enabled=False,
    )
    return GateStage(
        planner, ReplyDecision(), None, config, TurnMetrics(),
        FakeMessageRepo(),  # type: ignore[arg-type]
        ChatIgnoreRegistry(),
        reaction_gate=reaction_gate,
        hermes_pending=pending,
    )


def _ctx(message: str, **turn: object) -> TurnPipelineContext:
    return TurnPipelineContext(
        turn=ChatTurnInput(
            telegram_chat_id=CHAT_ID,
            message=message,
            sender_telegram_id=SENDER,
            telegram_message_id=20,
            **turn,
        ),
        user_msg=StoredMessage(id=1, role="user", content=message),
        session=ChatSessionState(
            messages=[],
            in_listen_window=False,
            idle_since_last_bot_seconds=None,
            idle_expired=False,
            has_recent_dismissal=False,
        ),
    )


async def test_planner_sees_running_lookup_and_decides_the_stop() -> None:
    planner, pending = FakePlanner(cancel=True), _pending()
    ctx = _ctx("тпррррр, придержи коней", reply_to_bot=True)

    assert await _gate(planner, pending).run(ctx) is True

    assert QUESTION in planner.calls[0]["pending_lookups"]
    assert is_hermes_cancel(ctx)
    assert pending.for_sender(CHAT_ID, SENDER) == ()


async def test_stop_word_without_planner_verdict_cancels_nothing() -> None:
    planner, pending = FakePlanner(cancel=False), _pending()
    ctx = _ctx("отмена", reply_to_bot=True)

    assert await _gate(planner, pending).run(ctx) is True

    assert len(planner.calls) == 1
    assert not is_hermes_cancel(ctx)
    assert len(pending.for_sender(CHAT_ID, SENDER)) == 1


async def test_reply_to_own_running_request_goes_to_the_planner() -> None:
    planner, reaction_gate = FakePlanner(cancel=True), SilentReactionGate()
    ctx = _ctx("не, забей", reply_to_other_user=True, reply_to_message_id=REQUEST_ID)

    assert await _gate(planner, _pending(), reaction_gate).run(ctx) is True

    assert reaction_gate.calls == 0
    assert is_hermes_cancel(ctx)


async def test_other_messages_still_pass_the_reaction_gate() -> None:
    planner, reaction_gate = FakePlanner(cancel=True), SilentReactionGate()
    ctx = _ctx("а у меня тоже не работает", reply_to_other_user=True, reply_to_message_id=3)

    assert await _gate(planner, _pending(), reaction_gate).run(ctx) is False

    assert reaction_gate.calls == 1
    assert planner.calls == []


def test_format_pending_lines() -> None:
    lookups = (PendingLookup(REQUEST_ID, QUESTION, 30), PendingLookup(11, "релиз", 150))

    assert format_pending(()) == NO_PENDING
    assert format_pending(lookups) == (
        f"- «{QUESTION}» — asked less than a minute ago\n- «релиз» — asked 2 min ago"
    )
