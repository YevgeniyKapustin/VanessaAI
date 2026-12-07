"""Stopping a running Hermes lookup from Telegram.

The gate loads the sender's running lookups (``PendingLookups``) and shows
them to the planner. The planner model alone decides whether the message
asks to stop one (``hermes_cancel``); no word list decides it. The worker
then finds the run, stops it and confirms the outcome in the chat.
"""

import logging

from vanessa.config.settings import settings
from vanessa.contracts.messages import TaskKind
from vanessa.core.hermes_pending import PendingLookup, PendingLookups
from vanessa.infrastructure.broker.dispatcher import TaskDispatcher
from vanessa.pipeline.context import TurnPipelineContext
from vanessa.pipeline.decision.models import (
    DecisionAction,
    DecisionReason,
    DecisionResult,
)

logger = logging.getLogger(__name__)
NO_PENDING = "(none)"


def _is_telegram_request(ctx: TurnPipelineContext) -> bool:
    turn = ctx.turn
    return (
        turn.channel == "telegram"
        and not turn.sender_is_bot
        and bool(turn.telegram_chat_id and turn.telegram_message_id and turn.sender_telegram_id)
    )


def load_pending(ctx: TurnPipelineContext, pending: PendingLookups | None) -> None:
    """Put the sender's running lookups in this chat on ``ctx``."""
    if pending is None or not _is_telegram_request(ctx):
        return
    turn = ctx.turn
    ctx.hermes_pending = pending.for_sender(turn.telegram_chat_id, turn.sender_telegram_id)


def forget_pending(ctx: TurnPipelineContext, pending: PendingLookups | None) -> None:
    """The sender asked to stop: their lookups no longer count as running."""
    if pending is not None and ctx.turn.telegram_chat_id is not None:
        pending.drop_sender(ctx.turn.telegram_chat_id, ctx.turn.sender_telegram_id)


def replies_to_pending(ctx: TurnPipelineContext) -> bool:
    """The message replies to the sender's own request whose lookup still runs."""
    target = ctx.turn.reply_to_message_id
    return target is not None and any(item.message_id == target for item in ctx.hermes_pending)


def format_pending(lookups: tuple[PendingLookup, ...]) -> str:
    """Planner input: one line per running lookup, oldest first."""
    if not lookups:
        return NO_PENDING
    return "\n".join(f"- «{item.question}» — {_age(item.age_seconds)}" for item in lookups)


def _age(seconds: float) -> str:
    minutes = int(seconds // 60)
    return "asked less than a minute ago" if minutes < 1 else f"asked {minutes} min ago"


def is_hermes_cancel(ctx: TurnPipelineContext) -> bool:
    return _is_telegram_request(ctx) and ctx.turn_plan is not None and ctx.turn_plan.hermes_cancel


def accept_cancel_plan(ctx: TurnPipelineContext) -> bool:
    if not is_hermes_cancel(ctx):
        return False
    ctx.decision = DecisionResult(DecisionAction.REPLY, DecisionReason.PLANNER)
    return True


async def dispatch_cancel(ctx: TurnPipelineContext, dispatcher: TaskDispatcher | None) -> bool:
    if dispatcher is None or not settings.hermes_enabled:
        return False
    turn = ctx.turn
    assert ctx.turn_plan is not None
    try:
        await dispatcher.publish(
            TaskKind.HERMES_CANCEL,
            {
                "telegram_chat_id": turn.telegram_chat_id,
                "telegram_message_id": turn.telegram_message_id,
                "sender_telegram_id": turn.sender_telegram_id,
                "reply_to_message_id": turn.reply_to_message_id,
                "reply_to_bot": turn.reply_to_bot,
                "target": ctx.turn_plan.hermes_cancel_target,
            },
            dedup_key=f"hermes_cancel:{turn.telegram_chat_id}:{turn.telegram_message_id}",
        )
    except Exception:
        logger.exception("hermes_cancel_dispatch_failed")
        return False
    return True
