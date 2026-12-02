from dataclasses import replace
from unittest.mock import AsyncMock

import pytest

from vanessa.core.messages import ContextMessage, StoredMessage
from vanessa.core.session.chat_session_state import ChatSessionState
from vanessa.core.turn import ChatTurnInput
from vanessa.pipeline.context import TurnPipelineContext
from vanessa.pipeline.decision.bot_peer_budget import BotPeerBudget, BotPeerLimits
from vanessa.pipeline.decision.gate.reaction.reaction_gate import ReactionGateResult
from vanessa.pipeline.decision.models import DecisionAction, DecisionReason
from vanessa.pipeline.orchestrator.orchestrator_config import OrchestratorConfig
from vanessa.pipeline.stages import GateStage
from vanessa.pipeline.stages.bot_peer import bot_names_vanessa, record_bot_peer_reply
from vanessa.pipeline.turn_metrics import TurnMetrics

KIRILL = 777
HUMAN = 1
DEPTH = 3


class PlannerCalledError(Exception):
    pass


class FakePlanner:
    def __init__(self) -> None:
        self.calls = 0

    async def prepare(self, *args, **kwargs):
        _ = args, kwargs
        self.calls += 1
        raise PlannerCalledError


def _config() -> OrchestratorConfig:
    return OrchestratorConfig(
        session_window_size=10,
        session_idle_seconds=300.0,
        post_reply_listen_count=3,
        planner_prefilter_enabled=False,
    )


def _ctx(
    *,
    sender: int = KIRILL,
    is_bot: bool = True,
    mentions_bot: bool = False,
    listen: bool = False,
    recent: list[ContextMessage] | None = None,
    message: str = "ну что скажешь",
) -> TurnPipelineContext:
    ctx = TurnPipelineContext(
        turn=ChatTurnInput(
            telegram_chat_id=-100,
            message=message,
            sender_telegram_id=sender,
            sender_first_name="Kirill",
            sender_is_bot=is_bot,
            mentions_bot=mentions_bot,
        ),
        user_msg=StoredMessage(id=1, role="user", content=message),
        session=ChatSessionState(
            messages=[],
            in_listen_window=listen,
            idle_since_last_bot_seconds=None,
            idle_expired=False,
            has_recent_dismissal=False,
        ),
    )
    ctx.recent = recent or []
    return ctx


def _gate(planner: FakePlanner, budget: BotPeerBudget, *, reaction_gate=None) -> GateStage:
    return GateStage(
        planner,  # type: ignore[arg-type]
        None,  # type: ignore[arg-type]
        None,
        _config(),
        TurnMetrics(),
        None,  # type: ignore[arg-type]
        None,  # type: ignore[arg-type]
        reaction_gate=reaction_gate,
        bot_budget=budget,
    )


def _budget() -> BotPeerBudget:
    return BotPeerBudget(BotPeerLimits(max_in_row=3, cooldown_seconds=0))


def _talk(partner: int) -> list[ContextMessage]:
    return [
        ContextMessage(id=1, role="user", content="привет", sender_telegram_id=partner),
        ContextMessage(id=2, role="assistant", content="хай"),
    ]


@pytest.mark.asyncio
async def test_non_addressed_bot_message_never_calls_planner():
    planner = FakePlanner()
    ctx = _ctx()

    assert await _gate(planner, _budget()).run(ctx) is False

    assert planner.calls == 0
    assert ctx.planner_skipped is True
    assert ctx.result is not None
    assert ctx.result.action == DecisionAction.IGNORE.value
    assert ctx.result.reason == DecisionReason.BOT_PEER_SIDE.value


@pytest.mark.asyncio
async def test_bot_status_digest_in_listen_window_stays_side_talk():
    # The agent bot posted a status digest three minutes after Vanessa
    # answered the same bot. That is a broadcast for the room, not a
    # continuation of her dialogue: the listen window alone must not open
    # the bot-to-bot path.
    planner = FakePlanner()
    ctx = _ctx(
        listen=True,
        recent=_talk(KIRILL),
        message=(
            "Сводка за час: +0,8 п.п., закрыто 2, в тест 2, зашли в цикл 9. "
            "https://example.test/status"
        ),
    )

    assert await _gate(planner, _budget()).run(ctx) is False
    assert planner.calls == 0
    assert ctx.result is not None
    assert ctx.result.reason == DecisionReason.BOT_PEER_SIDE.value


@pytest.mark.asyncio
async def test_listen_window_of_other_partner_stops_bot():
    planner = FakePlanner()
    ctx = _ctx(listen=True, recent=_talk(HUMAN))
    assert await _gate(planner, _budget()).run(ctx) is False
    assert planner.calls == 0


@pytest.mark.asyncio
async def test_reply_loop_with_bot_stops_at_depth_then_human_resets():
    planner = FakePlanner()
    budget = _budget()
    gate = _gate(planner, budget)
    for _ in range(DEPTH):
        ctx = _ctx(mentions_bot=True)
        with pytest.raises(PlannerCalledError):
            await gate.run(ctx)
        record_bot_peer_reply(budget, ctx)

    stopped = _ctx(mentions_bot=True)
    assert await gate.run(stopped) is False
    assert stopped.result.reason == DecisionReason.BOT_PEER_LIMIT.value
    assert planner.calls == DEPTH

    with pytest.raises(PlannerCalledError):
        await gate.run(_ctx(sender=HUMAN, is_bot=False))
    with pytest.raises(PlannerCalledError):
        await gate.run(_ctx(mentions_bot=True))


@pytest.mark.asyncio
async def test_bot_naming_vanessa_reaches_the_planner():
    planner = FakePlanner()
    ctx = _ctx(message="Ванесса, скинь ссылку на макет")

    with pytest.raises(PlannerCalledError):
        await _gate(planner, _budget()).run(ctx)

    assert planner.calls == 1
    assert ctx.bot_mentions_name is True


@pytest.mark.asyncio
async def test_bot_status_remark_without_her_name_stays_side_talk():
    planner = FakePlanner()
    ctx = _ctx(message="макет обновил, всё готово")

    assert await _gate(planner, _budget()).run(ctx) is False
    assert planner.calls == 0


def test_her_name_in_plain_text_needs_no_mention_entity():
    assert bot_names_vanessa("ванесса, глянь пожалуйста") is True
    assert bot_names_vanessa("макет обновил") is False


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("chat_type", "mentions_bot", "reply_to_bot", "message", "expects_planner"),
    [
        ("supergroup", False, False, "@someone, готово?", False),
        ("group", False, False, "@someone, Ванесса уже проверила?", False),
        ("supergroup", True, False, "@vanessa_bot, спроси @someone", True),
        ("supergroup", False, True, "проверь у @someone", True),
        ("supergroup", False, False, "Ванесса, спроси @someone", True),
        ("private", False, False, "спроси @someone", True),
    ],
)
async def test_tagging_another_user_respects_the_reaction_classifier(
    chat_type, mentions_bot, reply_to_bot, message, expects_planner
):
    planner = FakePlanner()
    ctx = _ctx(sender=HUMAN, is_bot=False, listen=True, message=message)
    ctx.turn = replace(
        ctx.turn,
        chat_type=chat_type,
        mentions_bot=mentions_bot,
        reply_to_bot=reply_to_bot,
        mentions_other_user=True,
    )
    reaction_gate = AsyncMock()
    reaction_gate.evaluate.return_value = ReactionGateResult(respond=expects_planner)
    gate = _gate(planner, _budget(), reaction_gate=reaction_gate)

    if expects_planner:
        with pytest.raises(PlannerCalledError):
            await gate.run(ctx)
        assert planner.calls == 1
    else:
        assert await gate.run(ctx) is False
        assert planner.calls == 0
        assert ctx.result is not None
        assert ctx.result.reason == DecisionReason.REACTION_GATE.value
    reaction_gate.evaluate.assert_awaited_once()
    assert reaction_gate.evaluate.call_args.kwargs["mentions_other_user"] is True


def test_hermes_follow_up_counts_as_second_reply():
    budget = BotPeerBudget(BotPeerLimits(max_in_row=2, cooldown_seconds=0))
    ctx = _ctx(mentions_bot=True)
    ctx.hermes_status = "asked"
    record_bot_peer_reply(budget, ctx)
    assert budget.blocked_reason("telegram:-100", KIRILL) == "depth"


def test_reply_to_human_is_not_counted():
    budget = BotPeerBudget(BotPeerLimits(max_in_row=1, cooldown_seconds=0))
    record_bot_peer_reply(budget, _ctx(sender=HUMAN, is_bot=False))
    assert budget.allows("telegram:-100", HUMAN)
