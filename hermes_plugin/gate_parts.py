"""What the gate still needs: her names and the loop guard for other bots."""

from __future__ import annotations

from dataclasses import dataclass

from .config.content import get_bot_name_aliases
from .config.settings import settings
from .core.session.channel_keys import dialogue_session_key
from .decision.bot_names import compile_bot_name_pattern
from .decision.bot_peer_budget import BotPeerBudget, BotPeerLimits
from .inbound import Inbound


@dataclass(frozen=True, slots=True)
class GateParts:
    bots: BotPeerBudget

    def named(self, text: str) -> bool:
        pattern = compile_bot_name_pattern(get_bot_name_aliases())
        return bool(pattern and pattern.search(text))

    def note_reply(self, message: Inbound) -> None:
        if message.sender_is_bot:
            key = dialogue_session_key(
                channel="telegram", telegram_chat_id=message.chat_id
            )
            self.bots.record_reply(key, message.sender_id)


def build_parts() -> GateParts:
    return GateParts(
        bots=BotPeerBudget(
            BotPeerLimits(
                max_in_row=settings.decision_bot_peer_max_in_row,
                cooldown_seconds=settings.decision_bot_peer_cooldown_seconds,
                max_per_hour=settings.decision_bot_peer_max_per_hour,
            )
        ),
    )
