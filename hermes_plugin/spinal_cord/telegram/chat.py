"""Her chats with a Telegram bot, put together."""

from __future__ import annotations

import logging
import sys
from typing import Any

from ...brain.cerebellum.audit import seed_audit
from ...config.settings import settings
from ...miniapp import register_door
from ...shared import Shared
from ..app import Vanessa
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


def register_telegram(ctx: Any, shared: Shared, her: Vanessa) -> None:
    """Without a bot no event comes here; the tools are still guarded by the hooks."""
    Nerve(her, shared.journal).register(ctx)
    register_chips(ctx)


def _owner() -> int:
    return min(settings.owner_ids, default=0)
