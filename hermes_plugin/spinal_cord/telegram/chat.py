"""Her chats with a Telegram bot, put together: the gate, the look, the bot's tools."""

from __future__ import annotations

import logging
import sys
from typing import Any

from ...amygdala.stir import Stir
from ...basal_ganglia.look import Look
from ...brainstem.alarm import Alarm
from ...cerebellum.audit import seed_audit
from ...config.settings import settings
from ...hypothalamus.waiting import Waiting
from ...miniapp import register_door
from ...motor_cortex.stickers import Stickers
from ...motor_cortex.tools import Tools
from ...prefrontal.onward import Onward
from ...shared import Shared
from ...thalamus.gate import Gate
from ...thalamus.turns import Turns
from ..app import Vanessa
from ..places import PLACES
from .chips import register as register_chips
from .nerve import Nerve
from .notices import quiet_plugin_update_notice
from .setup import use_owner_chat_as_home

logger = logging.getLogger(__name__)


def prepare_telegram(ctx: Any, shared: Shared) -> None:
    """Only when there is a bot: nothing of it is of use without one."""
    from hermes_constants import get_hermes_home
    from plugins.plugin_storage import plugin_data_dir

    # A cron or CLI process has no chats to police: the owner is only needed
    # in the gateway, where guests write to her.
    if not settings.owner_ids and "gateway.run" in sys.modules:
        logger.warning("no owner: set TELEGRAM_ALLOWED_USERS or the owner_ids setting")
    quiet_plugin_update_notice()
    use_owner_chat_as_home(settings.owner_ids)
    data = plugin_data_dir("vanessa")
    seed_audit(shared.db, shared.posts, _owner(), get_hermes_home(), data)
    register_door(ctx)


def register_telegram(
    ctx: Any, shared: Shared, turns: Turns, stickers: Stickers, *, telegram: bool
) -> Tools:
    """Without a bot no event comes here; the tools are still guarded by the hooks."""
    inside, alarm = shared.inside, Alarm(shared.outbox.post, _owner())
    look = Look(ctx.llm, shared.context, inside, alarm)
    stir = Stir(ctx.llm, shared.context, inside)
    gate = Gate(shared.journal, shared.archive, look, stir)
    tools = Tools(
        turns, shared.journal, shared.posts, shared.outbox, inside.mind, shared.lease
    )
    tools.register(ctx, PLACES)
    her = Vanessa(shared, turns, gate, stickers)
    Nerve(her, shared.journal).register(ctx)
    her.register(ctx, hold_stream=telegram)
    Waiting(turns, shared.journal).register(ctx)
    register_chips(ctx)
    Onward(ctx, turns).register()
    return tools


def _owner() -> int:
    return min(settings.owner_ids, default=0)
