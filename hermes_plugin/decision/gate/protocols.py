from typing import Protocol

from ...core.messages import ContextMessage
from ...decision.context import DecisionContext
from ...decision.gate.eligibility.reply_eligibility import (
    HardIgnoreResult,
    PrefilterVerdict,
)


class ReplyEligibilityProtocol(Protocol):
    def hard_ignore(self, context: DecisionContext) -> HardIgnoreResult | None: ...

    def evaluate_prefilter(
        self,
        text: str,
        recent_messages: list[ContextMessage],
        *,
        telegram_chat_id: int = 0,
        sender_telegram_id: int = 0,
        mentions_bot: bool = False,
        reply_to_bot: bool = False,
        reply_to_other_user: bool = False,
        addressing: str = "telegram",
        force_listen_window: bool = False,
    ) -> PrefilterVerdict: ...

    def should_block_compose(
        self,
        context: DecisionContext,
        *,
        humor_ok: bool = False,
    ) -> bool: ...
