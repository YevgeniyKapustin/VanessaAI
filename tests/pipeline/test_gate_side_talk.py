import pytest

from vanessa.core.messages import ContextMessage, StoredMessage
from vanessa.core.session.chat_session_state import ChatSessionState
from vanessa.core.turn import ChatTurnInput
from vanessa.pipeline.context import TurnPipelineContext
from vanessa.pipeline.decision import IntentDetector, NoiseFilter, TriggerKeywordChecker
from vanessa.pipeline.decision.detectors.noise import NoiseHeuristics
from vanessa.pipeline.decision.detectors.rate_limit import RateLimiter
from vanessa.pipeline.decision.detectors.session_window import SessionWindowAnalyzer
from vanessa.pipeline.decision.engine import DecisionEngine
from vanessa.pipeline.decision.gate.eligibility.reply_eligibility import (
    ReplyEligibility,
)
from vanessa.pipeline.decision.gate.eligibility.user_ignore import ChatIgnoreRegistry
from vanessa.pipeline.decision.models import DecisionAction, DecisionReason
from vanessa.pipeline.decision.turn_plan import TurnPlan
from vanessa.pipeline.llm.planner.turn_planner import TurnPlanner
from vanessa.pipeline.orchestrator.orchestrator_config import OrchestratorConfig
from vanessa.pipeline.stages import GateStage
from vanessa.pipeline.turn_metrics import TurnMetrics


class FakeMessageRepo:
    async def create(self, **kwargs: object):
        _ = kwargs


def _build_engine() -> DecisionEngine:
    intent = IntentDetector()
    triggers = TriggerKeywordChecker(())
    registry = ChatIgnoreRegistry()
    eligibility = ReplyEligibility(
        intent,
        triggers,
        NoiseFilter(NoiseHeuristics(max_words=1, max_chars=12)),
        registry,
    )
    return DecisionEngine(
        intent_detector=intent,
        trigger_checker=triggers,
        session_analyzer=SessionWindowAnalyzer(10, intent, triggers),
        rate_limiter=RateLimiter(max_replies=0),
        noise_filter=NoiseFilter(NoiseHeuristics(max_words=1, max_chars=12)),
        reply_eligibility=eligibility,
    )


def _gate_with_engine(engine: DecisionEngine) -> GateStage:
    registry = ChatIgnoreRegistry()
    config = OrchestratorConfig(
        session_window_size=10,
        session_idle_seconds=300.0,
        post_reply_listen_count=3,
        planner_prefilter_enabled=False,
    )
    return GateStage(
        TurnPlanner(use_llm=False),
        engine,
        None,
        config,
        TurnMetrics(),
        FakeMessageRepo(),  # type: ignore[arg-type]
        registry,
    )


class ScriptedPlanner:
    def __init__(self, plan: TurnPlan) -> None:
        self._plan = plan

    async def prepare(self, *args: object, **kwargs: object) -> TurnPlan:
        _ = args, kwargs
        return self._plan


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("message", "reply_to_other_user", "mentions_other_user", "should_reply"),
    [
        ("Саша не делает карты по героям", True, False, True),
        ("@someone тут?", False, True, False),
    ],
)
async def test_gate_stage_respects_explicit_replies_and_the_planner_addressee_verdict(
    message: str,
    *,
    reply_to_other_user: bool,
    mentions_other_user: bool,
    should_reply: bool,
):
    engine = _build_engine()
    gate = GateStage(
        ScriptedPlanner(
            TurnPlan(
                original="x",
                text="",
                skip_search=True,
                should_reply=should_reply,
                humor_ok=False,
            )
        ),  # type: ignore[arg-type]
        engine,
        None,
        OrchestratorConfig(
            session_window_size=10,
            session_idle_seconds=300.0,
            post_reply_listen_count=3,
            planner_prefilter_enabled=False,
        ),
        TurnMetrics(),
        FakeMessageRepo(),  # type: ignore[arg-type]
        ChatIgnoreRegistry(),
    )
    ctx = TurnPipelineContext(
        turn=ChatTurnInput(
            telegram_chat_id=-100,
            message=message,
            sender_telegram_id=1,
            reply_to_other_user=reply_to_other_user,
            mentions_other_user=mentions_other_user,
        ),
        user_msg=StoredMessage(id=1, role="user", content="x"),
        session=ChatSessionState(
            messages=[],
            in_listen_window=True,
            idle_since_last_bot_seconds=None,
            idle_expired=False,
            has_recent_dismissal=False,
        ),
    )

    ctx.recent = [
        ContextMessage(
            id=1, role="user", content="Ванесса, какой статус?", sender_telegram_id=1
        ),
        ContextMessage(id=2, role="assistant", content="Пока в работе."),
    ]
    should_continue = await gate.run(ctx)

    assert should_continue is False
    assert ctx.result is not None
    assert ctx.result.action == DecisionAction.IGNORE.value
    assert ctx.result.reason == DecisionReason.NOT_EXPECTED.value


@pytest.mark.asyncio
async def test_gate_stage_allows_listen_window_follow_up():
    recent = [
        ContextMessage(id=1, role="user", content="ванесса..."),
        ContextMessage(id=2, role="assistant", content="Здесь, слушаю"),
        ContextMessage(id=3, role="user", content="втф чё с тобой"),
    ]
    engine = _build_engine()
    gate = GateStage(
        ScriptedPlanner(
            TurnPlan(
                original="втф чё с тобой",
                text="втф чё с тобой",
                skip_search=False,
                should_reply=None,
                humor_ok=False,
            )
        ),  # type: ignore[arg-type]
        engine,
        None,
        OrchestratorConfig(
            session_window_size=10,
            session_idle_seconds=300.0,
            post_reply_listen_count=3,
            planner_prefilter_enabled=False,
        ),
        TurnMetrics(),
        FakeMessageRepo(),  # type: ignore[arg-type]
        ChatIgnoreRegistry(),
    )
    ctx = TurnPipelineContext(
        turn=ChatTurnInput(
            telegram_chat_id=-100,
            message="втф чё с тобой",
            sender_telegram_id=1,
        ),
        user_msg=StoredMessage(id=1, role="user", content="втф чё с тобой"),
        session=ChatSessionState(
            messages=recent,
            in_listen_window=True,
            idle_since_last_bot_seconds=None,
            idle_expired=False,
            has_recent_dismissal=False,
        ),
    )
    ctx.recent = recent

    should_continue = await gate.run(ctx)

    assert should_continue is True
    assert ctx.decision is not None
    assert ctx.decision.action == DecisionAction.REPLY


@pytest.mark.asyncio
async def test_gate_stage_allows_contextual_nickname_address():
    recent = [
        ContextMessage(id=1, role="user", content="продолжай список гомункул"),
    ]
    gate = _gate_with_engine(_build_engine())
    ctx = TurnPipelineContext(
        turn=ChatTurnInput(
            telegram_chat_id=-100,
            message="продолжай список гомункул",
            sender_telegram_id=1,
        ),
        user_msg=StoredMessage(id=1, role="user", content="продолжай список гомункул"),
        session=ChatSessionState(
            messages=recent,
            in_listen_window=True,
            idle_since_last_bot_seconds=None,
            idle_expired=False,
            has_recent_dismissal=False,
        ),
    )
    ctx.recent = recent

    should_continue = await gate.run(ctx)

    assert should_continue is True
