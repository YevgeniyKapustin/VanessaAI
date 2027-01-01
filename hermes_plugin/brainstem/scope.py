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
