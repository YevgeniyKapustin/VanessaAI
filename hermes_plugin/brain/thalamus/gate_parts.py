"""What the gate still needs: the fuse for other bots."""

from __future__ import annotations

from dataclasses import dataclass

from ...config.settings import settings
from ...spinal_cord.signal import Signal
from ..basal_ganglia.bot_peer_budget import BotPeerBudget, BotPeerLimits


@dataclass(frozen=True, slots=True)
class GateParts:
    bots: BotPeerBudget

    def note_reply(self, message: Signal) -> None:
        if message.sender_is_bot:
            self.bots.record_reply(message.chat_id, message.sender_id)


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
