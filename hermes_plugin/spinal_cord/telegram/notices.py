"""A line Hermes writes to the chat by itself, kept in the log instead."""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)

_PLUGIN_UPDATED = "✓ Plugins updated automatically"


def _keep_in_log(deliver: Any) -> Any:
    async def deliver_notice(self: Any, source: Any, content: str) -> None:
        if str(content or "").lstrip().startswith(_PLUGIN_UPDATED):
            logger.info("plugin update notice kept in the log")
            return
        await deliver(self, source, content)

    return deliver_notice


def quiet_plugin_update_notice() -> None:
    """Hermes writes a chat line when it updates a plugin by itself. The owner
    wants the updates, not the report: the line stays in the gateway log."""
    try:
        from gateway.run_notifications import GatewayNotificationsMixin
    except ImportError:  # not in a gateway process: there is nothing to patch
        return
    deliver = GatewayNotificationsMixin._deliver_platform_notice
    if getattr(deliver, "__name__", "") != "deliver_notice":
        GatewayNotificationsMixin._deliver_platform_notice = _keep_in_log(deliver)
