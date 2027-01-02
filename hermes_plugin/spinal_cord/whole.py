"""Her whole brain put together, once for all the channels that give it signals."""

from __future__ import annotations

from typing import Any

from ..brain.amygdala.stir import Stir
from ..brain.basal_ganglia.look import Look
from ..brain.brainstem.alarm import Alarm
from ..brain.cortex import live
from ..brain.hypothalamus.waiting import Waiting
from ..brain.motor_cortex.moves import Moves
from ..brain.motor_cortex.tools import Tools
from ..brain.prefrontal.onward import Onward
from ..brain.thalamus.attention import Attention
from ..brain.thalamus.gate import Gate
from ..brain.thalamus.turns import Turns
from ..config.settings import settings
from ..shared import Shared
from .app import Vanessa
from .places import PLACES


def build_her(
    ctx: Any, shared: Shared, turns: Turns, tools: Tools, *, hold_stream: bool
) -> Vanessa:
    inside = shared.inside
    live.register(ctx)
    alarm = Alarm(shared.outbox.post, min(settings.owner_ids, default=0))
    look = Look(ctx.llm, shared.context, inside, alarm, shared.standstill)
    stir = Stir(ctx.llm, shared.context, inside)
    attention = Attention(shared.db, inside.tiredness)
    gate = Gate(shared.journal, shared.archive, look, stir, attention, shared.album)
    tools.register(ctx, PLACES)
    Moves(turns, PLACES, inside.space).register(ctx)
    her = Vanessa(shared, turns, gate)
    her.register(ctx, hold_stream=hold_stream)
    Waiting(turns, shared.journal).register(ctx)
    Onward(ctx, turns).register()
    return her
