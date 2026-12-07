"""A queued lookup counts as running until its result is posted."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from vanessa.config.settings import settings
from vanessa.core.hermes_pending import PendingLookup, PendingLookups
from vanessa.core.turn import ChatTurnInput
from vanessa.pipeline.context import TurnPipelineContext
from vanessa.pipeline.decision.turn_plan import TurnPlan
from vanessa.pipeline.stages.retrieve_hermes import run_hermes_step

CHAT_ID = -100500
SENDER = 2
QUESTION = "почему коробка не создаёт CRM?"


@pytest.fixture(autouse=True)
def _hermes_on(monkeypatch) -> None:
    monkeypatch.setattr(settings, "hermes_enabled", True)
    monkeypatch.setattr(settings, "hermes_timeout_seconds", 0.05)


def _ctx(*, ask: bool) -> TurnPipelineContext:
    ctx = TurnPipelineContext(
        turn=ChatTurnInput(
            telegram_chat_id=CHAT_ID,
            message="глянь",
            sender_telegram_id=SENDER,
            telegram_message_id=7,
        )
    )
    ctx.turn_plan = TurnPlan(
        original="глянь", text="", skip_search=True,
        ask_hermes=ask, hermes_query=QUESTION if ask else "",
    )
    return ctx


def _hermes() -> SimpleNamespace:
    return SimpleNamespace(is_online=AsyncMock(return_value=True))


async def test_queued_ask_is_noted_as_running() -> None:
    pending = PendingLookups(window_seconds=600)
    ctx = _ctx(ask=True)

    await run_hermes_step(ctx, _hermes(), MagicMock(), None, pending)

    assert ctx.hermes_status == "asked"
    [lookup] = pending.for_sender(CHAT_ID, SENDER)
    assert (lookup.message_id, lookup.question) == (7, QUESTION)


async def test_offline_ask_is_not_noted() -> None:
    pending = PendingLookups(window_seconds=600)
    hermes = SimpleNamespace(is_online=AsyncMock(return_value=False))

    await run_hermes_step(_ctx(ask=True), hermes, MagicMock(), None, pending)

    assert pending.for_sender(CHAT_ID, SENDER) == ()


async def test_turn_without_ask_knows_the_earlier_lookup_runs() -> None:
    ctx = _ctx(ask=False)
    ctx.hermes_pending = (PendingLookup(7, QUESTION, 30),)
    dispatcher = MagicMock()

    await run_hermes_step(ctx, _hermes(), dispatcher, None, PendingLookups(window_seconds=600))

    assert ctx.hermes_status == "pending"
    dispatcher.submit.assert_not_called()


async def test_turn_without_ask_or_running_lookup_has_no_status() -> None:
    ctx = _ctx(ask=False)

    await run_hermes_step(ctx, _hermes(), MagicMock(), None, None)

    assert ctx.hermes_status is None
