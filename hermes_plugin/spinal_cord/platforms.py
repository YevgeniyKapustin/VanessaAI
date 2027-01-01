"""Where people talk to her: a Telegram bot, the Hermes API, VRChat."""

from __future__ import annotations

import os
import sys

from hermes_cli.config import read_raw_config
from hermes_constants import get_hermes_home

TELEGRAM = "telegram"
VRCHAT = "vrchat"
# An app with a chat of its own that reaches Hermes over HTTP, see `api_chat/`.
API = "api_server"
SUBAGENT = "subagent"

_TOKEN = "TELEGRAM_BOT_TOKEN"


def has_telegram() -> bool:
    """Whether this profile has a Telegram bot, by its own files.

    The gateway's loader of its config would load the plugins again, and this is
    asked while they load.
    """
    blocks = read_raw_config().get("platforms") or {}
    block = blocks.get(TELEGRAM) or {}
    if block.get("enabled") is False:
        return False
    return bool(block.get("token") or _token())


def _token() -> str:
    from agent.secret_scope import build_profile_secret_scope

    own = build_profile_secret_scope(get_hermes_home()).get(_TOKEN)
    return own or (os.getenv(_TOKEN, "") if _owns_environment() else "")


def _owns_environment() -> bool:
    """In a gateway of several profiles it is the main one's, not everybody's."""
    gateway = sys.modules.get("gateway.run")
    return gateway is None or gateway._hermes_home == get_hermes_home()
