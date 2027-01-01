"""What Hermes must be told for her to live in Telegram, done by the plugin itself."""

from __future__ import annotations

import logging
import os
from collections.abc import Iterable
from typing import Any

from .adapter import settle_gates

logger = logging.getLogger(__name__)

_GROUPS_KEY = "group_allowed_chats"
_EXCLUSIVE_KEY = "exclusive_bot_mentions"
_HOME_ENV = "TELEGRAM_HOME_CHANNEL"
FORMS = "agent.disabled_toolsets"
# Hermes' own service chatter would break both silence and character. Only for a
# Telegram bot: an app that talks to Hermes itself lives by these.
QUIET: dict[str, Any] = {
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
    # People speak to her in their own language. Hermes expects English from everybody.
    "stt.language": "",
    # What she saves is no news for the chat.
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
    FORMS: ["clarify"],
}
# Written by the Hermes installer, so not somebody's choice.
STOCK: dict[str, Any] = {
    "group_sessions_per_user": True,
    "display.background_process_notifications": "concise",
    "display.busy_input_mode": "interrupt",
    "display.busy_ack_enabled": True,
    "stt.language": "en",
    "gateway.bot_loop_guard.bot_replies_expect_reply": False,
    "gateway.bot_loop_guard.max_hops": 4,
}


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
