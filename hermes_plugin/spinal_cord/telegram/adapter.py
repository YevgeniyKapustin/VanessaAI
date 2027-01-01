"""What the gateway knows of her bots."""

from __future__ import annotations

import sys
from typing import Any


def adapter_for(gateway: Any, source: Any) -> Any:
    """The bot this chat talks to: ``gateway.adapters`` holds only the main one."""
    return gateway._adapter_for_source(source)


def running_key(gateway: Any, source: Any) -> str | None:
    """The session key of this chat while an agent runs in it.

    The key, not the session id: a long turn may compress its history, and
    Hermes gives it a new session id then.
    """
    from gateway.run import _AGENT_PENDING_SENTINEL

    key_for = getattr(gateway, "_session_key_for_source", None)
    key = key_for(source) if key_for else None
    agent = (getattr(gateway, "_running_agents", None) or {}).get(key)
    if agent is None or agent is _AGENT_PENDING_SENTINEL:
        return None
    return key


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
