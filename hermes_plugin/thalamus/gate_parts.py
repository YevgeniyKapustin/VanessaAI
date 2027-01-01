"""What the gate still needs: the fuse for other bots."""

from __future__ import annotations

from dataclasses import dataclass

from ..basal_ganglia.bot_peer_budget import BotPeerBudget, BotPeerLimits
from ..config.settings import settings
from ..core.session.channel_keys import dialogue_session_key
from ..spinal_cord.inbound import Inbound


@dataclass(frozen=True, slots=True)
class GateParts:
    bots: BotPeerBudget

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
