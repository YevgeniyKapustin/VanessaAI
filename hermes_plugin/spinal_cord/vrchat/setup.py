"""VRChat put together: the channel in Hermes and her nerve there."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from ...config.settings import settings
from ...shared import Shared
from ..app import Vanessa
from ..platforms import TELEGRAM, VRCHAT
from ..telegram.setup import QUIET
from .nerve import Nerve
from .place import ROOM, TITLE
from .room import Room

# A voice proves nobody's name, and in a live talk a long list of tools only holds her up:
# there she has her own ones and the web, no commands and files of the host and no work
# systems.
_TOOLS = ["no_mcp", "vanessa", "vanessa_body", "vanessa_memory", "web"]


def wanted() -> dict[str, Any]:
    """What Hermes must be told for her to live there."""
    quiet = {
        name.replace(f".{TELEGRAM}.", f".{VRCHAT}."): value
        for name, value in QUIET.items()
    }
    return {**quiet, f"platform_toolsets.{VRCHAT}": _TOOLS}


def register_vrchat(
    ctx: Any, shared: Shared, her: Vanessa, start: Callable[[], None]
) -> None:
    """``start``: begins her life between the messages, if nothing has begun it yet."""
    room, nerve = Room(shared, start), Nerve(her)
    # Without a home Hermes tells everybody there to set one, and it would be said aloud.
    home = {"chat_id": str(ROOM), "name": TITLE}

    def body(config: Any) -> Any:
        from .adapter import VRChat

        return VRChat(config, room, nerve)

    ctx.register_platform(
        name=VRCHAT,
        label=TITLE,
        adapter_factory=body,
        check_fn=lambda: True,
        is_connected=lambda config: bool((config.extra or {}).get("port")),
        env_enablement_fn=lambda: {
            "port": settings.vrchat_port,
            "home_channel": home,
        },
        # Nobody writes here: all that comes is from her own body, over the line
        # that only this machine can reach. Her gate decides the rest.
        trusted_inbound=True,
        emoji="🥽",
    )
    nerve.register(ctx)
