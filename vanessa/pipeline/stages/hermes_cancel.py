"""Telegram cancellation intent and dispatch to the worker."""

import logging
import re

from vanessa.config.content import get_bot_name_aliases
from vanessa.config.settings import settings
from vanessa.contracts.messages import TaskKind
from vanessa.infrastructure.broker.dispatcher import TaskDispatcher
from vanessa.pipeline.context import TurnPipelineContext
from vanessa.pipeline.decision.gate.addressing.continuation import (
    last_bot_reply_partner_sender_id,
)
from vanessa.pipeline.decision.models import (
    DecisionAction,
    DecisionReason,
    DecisionResult,
)
from vanessa.pipeline.decision.turn_plan import TurnPlan
from vanessa.pipeline.proxy.mode import is_private_chat
from vanessa.pipeline.stages.gate_decision import pipeline_in_listen_window

logger = logging.getLogger(__name__)
_CANCEL = re.compile(
    r"(?:отмена|отмени(?: (?:это|задачу|поручение))?|"
    r"останови(?: (?:это|(?:текущую )?задачу|поручение|гермеса|hermes))?|"
    r"стоп(?: гермес)?|не надо(?: (?:ничего делать|делать|продолжать))?|"
    r"не делай(?: (?:это|задачу))?|не продолжай|прекрати(?: работу)?)"
)


def _strip_address(ctx: TurnPipelineContext) -> tuple[str, bool]:
    text = ctx.turn.message.casefold().strip().rstrip(".!")
    prefix, *rest = re.split(r"[,!:]", text, maxsplit=1)
    if rest and prefix.strip() in get_bot_name_aliases():
        return rest[0].strip(), True
    if ctx.turn.mentions_bot and text.startswith("@"):
        return re.sub(r"^@\w+[,\s:!]+", "", text), True
    return text, False


def _is_telegram_request(ctx: TurnPipelineContext) -> bool:
    turn = ctx.turn
    return (
        turn.channel == "telegram"
        and not turn.sender_is_bot
        and bool(turn.telegram_chat_id and turn.telegram_message_id and turn.sender_telegram_id)
    )


def _has_cancel_address(ctx: TurnPipelineContext, *, vocative: bool) -> bool:
    turn = ctx.turn
    if is_private_chat(turn) or turn.reply_to_bot or turn.mentions_bot or vocative:
        return True
    if turn.reply_to_other_user:
        return turn.reply_to_sender_telegram_id == turn.sender_telegram_id
    return (
        not turn.mentions_other_user
        and pipeline_in_listen_window(ctx)
        and last_bot_reply_partner_sender_id(ctx.recent) == turn.sender_telegram_id
    )


def explicit_cancel_plan(ctx: TurnPipelineContext) -> TurnPlan | None:
    if not _is_telegram_request(ctx):
        return None
    text, vocative = _strip_address(ctx)
    text = re.sub(r"^(?:вс[её]|ладно|давай)[, ]+|[, ]+пожалуйста$", "", text)
    if not _CANCEL.fullmatch(text) or not _has_cancel_address(ctx, vocative=vocative):
        return None
    return TurnPlan(
        original=ctx.turn.message, text="", skip_search=True, should_reply=True,
        hermes_cancel=True,
    )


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
