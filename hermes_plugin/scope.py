"""What Hermes binds for a chat turn and the plugin must bind for its own work."""

from __future__ import annotations

import asyncio
import contextlib
import sys
from pathlib import Path
from typing import Any


def profile_scope(home: Path) -> Any:
    """Whose keys a background job uses; without it Hermes refuses them.

    Only a gateway that serves several profiles asks for that, and this is the
    stock mode of a fresh install.
    """
    from agent.secret_scope import is_multiplex_active

    if not is_multiplex_active():
        return contextlib.nullcontext()
    from gateway.run import _async_profile_runtime_scope

    return _async_profile_runtime_scope(home)


def gateway_loop() -> asyncio.AbstractEventLoop | None:
    """The loop of the running gateway, for a thread of its own; None outside it."""
    gateway = sys.modules.get("gateway.run")
    running = getattr(gateway, "_gateway_runner_ref", lambda: None)()
    return getattr(running, "_gateway_loop", None)


def adapter_for(gateway: Any, source: Any) -> Any:
    """The bot this chat talks to: ``gateway.adapters`` holds only the main one."""
    return gateway._adapter_for_source(source)


def is_listed(adapter: Any) -> bool:
    """Whether the gateway finds this bot when it checks who may write to it."""
    owner = getattr(adapter.gateway_runner, "_owning_profile", None)
    return owner is None or owner(adapter, adapter.platform)[0]


def is_restarting(adapter: Any) -> bool:
    """A restart is asked for and comes as soon as no turn is running."""
    return bool(getattr(adapter.gateway_runner, "_restart_requested", False))


def settle_gates(adapter: Any) -> None:
    """Let Hermes read an edited config now, not at the next message.

    That reading drops every group that is not in the file, so it must come
    before the groups are opened, not after.
    """
    module = sys.modules.get(type(adapter).__module__)
    refresh = getattr(module, "refresh_telegram_gates", None)
    if refresh is not None:
        refresh(adapter)
