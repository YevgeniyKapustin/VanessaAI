"""What the gateway knows of her bots."""

from __future__ import annotations

import sys
from typing import Any


def is_listed(adapter: Any) -> bool:
    """Whether the gateway finds this bot when it checks who may write to it."""
    owner = getattr(adapter.gateway_runner, "_owning_profile", None)
    return owner is None or owner(adapter, adapter.platform)[0]


def settle_gates(adapter: Any) -> None:
    """Let Hermes read an edited config now, not at the next message.

    That reading drops every group that is not in the file, so it must come
    before the groups are opened, not after.
    """
    module = sys.modules.get(type(adapter).__module__)
    refresh = getattr(module, "refresh_telegram_gates", None)
    if refresh is not None:
        refresh(adapter)
