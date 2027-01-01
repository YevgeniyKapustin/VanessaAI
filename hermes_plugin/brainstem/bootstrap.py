"""Setup the plugin does itself, so that installing it is the whole setup."""

from __future__ import annotations

import logging
import os
import sys
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from hermes_cli.config import read_raw_config, save_config
from hermes_constants import get_hermes_home

from ..db import Database
from .scope import settle_gates

logger = logging.getLogger(__name__)

_GROUPS_KEY = "group_allowed_chats"
_EXCLUSIVE_KEY = "exclusive_bot_mentions"
_HOME_ENV = "TELEGRAM_HOME_CHANNEL"
# Hermes shows only the first and last 500 characters of a longer block, and the
# chat log, the people and the pictures of a turn are in the middle of ours.
_EVERYWHERE: dict[str, Any] = {"hooks.output_spill.max_chars": 60_000}
_FORMS = "agent.disabled_toolsets"
_FORMS_BACK = "forms_given_back"
# Hermes' own service chatter would break both silence and character. Only for a
# Telegram bot: an app that talks to Hermes itself lives by these.
_QUIET: dict[str, Any] = {
    "display.platforms.telegram.tool_progress": "off",
    "display.platforms.telegram.interim_assistant_messages": False,
    "display.platforms.telegram.long_running_notifications": False,
    "display.platforms.telegram.busy_ack_detail": False,
    "display.platforms.telegram.suppress_warning_notifications": True,
    # The end of her command still starts her turn, only the chat line about it goes.
    # `error` would keep the line for a failed one. The price of `off`: a command
    # watched for a pattern or by heartbeat does not wake her on those.
    "display.background_process_notifications": "off",
    "onboarding.profile_build": "off",
    # A voice message is for her to hear, the chat does not need it back in writing.
    "stt.echo_transcripts": False,
    # What she saved shows as a reaction, see `review.py`.
    "display.memory_notifications": "off",
    # A helper works on its own and she is free to talk. With interim messages off
    # Hermes would keep her waiting for it inside the turn.
    "delegation.gateway_mode": "background",
    # A new message reaches the running work, the stock mode would replace it.
    "display.busy_input_mode": "steer",
    "display.busy_ack_enabled": False,
    # Bots are part of her chats: an exchange with one does not end at her first
    # reply. The hourly cap of her own gate stops an endless loop.
    "gateway.bot_loop_guard.bot_replies_expect_reply": True,
    "gateway.bot_loop_guard.max_hops": 20,
    # She is one person in a group. A session per member split her in parallel
    # copies that did not know each other's work and took it for somebody else's.
    "group_sessions_per_user": False,
    # Hermes' own form with numbered options and a "skip" line. She asks in words.
    _FORMS: ["clarify"],
}
# Written by the Hermes installer, so not somebody's choice.
_STOCK: dict[str, Any] = {
    "group_sessions_per_user": True,
    "display.background_process_notifications": "concise",
    "display.busy_input_mode": "interrupt",
    "display.busy_ack_enabled": True,
    "gateway.bot_loop_guard.bot_replies_expect_reply": False,
    "gateway.bot_loop_guard.max_hops": 4,
}
# The gateway copies these into its environment before it loads a plugin, so on
# the first start after the install the file alone comes too late.
_READ_AT_START = {
    "display.busy_input_mode": "HERMES_GATEWAY_BUSY_INPUT_MODE",
    "display.busy_ack_enabled": "HERMES_GATEWAY_BUSY_ACK_ENABLED",
}


def _lookup(config: Any, path: list[str]) -> Any:
    for key in path:
        config = config.get(key) if isinstance(config, dict) else None
    return config


def _nested(path: list[str], value: Any) -> dict[str, Any]:
    for key in reversed(path):
        value = {key: value}
    return value


def _is_gateway_of_this_home() -> bool:
    """The environment belongs to the gateway's own home, not to a profile of it."""
    gateway = sys.modules.get("gateway.run")
    return getattr(gateway, "_hermes_home", None) == get_hermes_home()


def set_up_hermes(*, telegram: bool) -> None:
    """Written once, before the gateway connects; user values stay."""
    config = read_raw_config()
    for dotted, value in (_EVERYWHERE | (_QUIET if telegram else {})).items():
        path = dotted.split(".")
        if _lookup(config, path) in (None, _STOCK.get(dotted)):
            save_config(_nested(path, value), merge_existing=True)
            if dotted in _READ_AT_START and _is_gateway_of_this_home():
                os.environ[_READ_AT_START[dotted]] = str(value)
            logger.info("set %s=%s", dotted, value)


def give_back_forms(db: Database) -> None:
    """Version 0.1.0 switched them off without a bot too, in an app that needs them.

    Done once: whoever switches them off later means it.
    """
    if "gateway.run" not in sys.modules or db.mark(_FORMS_BACK) is not None:
        return
    db.set_mark(_FORMS_BACK, 1)
    path = _FORMS.split(".")
    if _lookup(read_raw_config(), path) == _QUIET[_FORMS]:
        save_config(_nested(path, []), merge_existing=True)
        logger.info("Hermes' own questions with options are back")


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


def read_rules(path: str) -> str:
    if not path:
        return ""
    try:
        return Path(path).expanduser().read_text(encoding="utf-8").strip()
    except OSError:
        logger.warning("work rules are not readable: %s", path)
        return ""


def use_owner_chat_as_home(owner_ids: Iterable[int]) -> None:
    """Cron results go to the owner, and no «set a home channel» notice in groups."""
    owner = next(iter(sorted(owner_ids)), None)
    if owner is not None:
        os.environ.setdefault(_HOME_ENV, str(owner))


def open_groups(adapter: Any, chat_ids: Iterable[int]) -> set[int]:
    """Let every member of these groups reach the gate; returns all open groups.

    Only the live adapter changes, on purpose. The config file would keep a
    group open after the plugin is gone, with nobody left to stop a guest from
    running commands. The process environment is not read for a profile.
    """
    settle_gates(adapter)
    extra = adapter.config.extra
    known = extra.get(_GROUPS_KEY) or []
    if isinstance(known, str):
        known = [item.strip() for item in known.split(",") if item.strip()]
    added = [str(item) for item in chat_ids if str(item) not in map(str, known)]
    if added:
        extra[_GROUPS_KEY] = [*known, *added]
        logger.info("groups enabled: %s", added)
    # Hermes drops a message that tags another bot before any plugin sees it.
    # She keeps quiet there by her own gate, but the talk belongs in her journal.
    extra.setdefault(_EXCLUSIVE_KEY, False)
    everything = {str(item) for item in (*known, *added)}
    return {int(item) for item in everything if item.lstrip("-").isdigit()}
