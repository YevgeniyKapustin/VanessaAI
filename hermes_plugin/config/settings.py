"""Plugin settings: defaults below, overrides from ``hermes plugins config vanessa``.

One mutable instance per process: the gate modules read it at call time, so
``configure`` at plugin load is enough.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any

DEFAULT_GUEST_TOOLS = ("web_search", "web_extract", "vision_analyze")
DEFAULT_VPN_FOR = ("mcp__gitlab__*", "mcp__kubernetes__*", "glab", "kubectl")
# Her own tools that anybody in the chat may use.
OWN_GUEST_TOOLS = frozenset(
    {"vanessa_archive", "vanessa_schedule", "vanessa_ask_owner"}
)


@dataclass(slots=True)
class Settings:
    owner_ids: frozenset[int] = frozenset()
    owner_names: tuple[str, ...] = ()
    proxy_chat_ids: frozenset[int] = frozenset()
    guest_tools: frozenset[str] = OWN_GUEST_TOOLS.union(DEFAULT_GUEST_TOOLS)
    proxy_tools: frozenset[str] = frozenset()

    # A file with rules for work tasks: shown to those who may use every tool.
    work_rules: str = ""
    timezone: str = ""
    vpn_profile: str = ""
    vpn_for: tuple[str, ...] = DEFAULT_VPN_FOR
    vpn_idle_minutes: int = 5
    # How often she may speak first in one chat; 0 switches it off.
    initiative_per_day: int = 2

    bot_name_aliases: tuple[str, ...] = ()
    planner_model: str = ""
    session_window_size: int = 20
    session_idle_seconds: int = 300
    post_reply_listen_count: int = 4

    decision_rate_limit_per_minute: int = 10
    decision_prefilter_defer_questions: bool = True
    decision_reaction_gate_enabled: bool = True
    decision_reaction_gate_model: str = ""
    # Room for a model that thinks before the one-word verdict.
    decision_reaction_gate_max_tokens: int = 1024
    decision_reaction_gate_recent_window: int = 4
    decision_reaction_gate_heuristics_enabled: bool = True
    decision_reaction_gate_bypass_reply_to_bot: bool = True
    # No planner runs after the classifier here, so the listen window is judged.
    decision_reaction_gate_bypass_listen_window: bool = False
    decision_continuation_follow_up_enabled: bool = True
    decision_metrics_rule_enabled: bool = True
    decision_toxicity_ignore_threshold: float = 0.8
    decision_trust_ignore_threshold: float = 30.0
    decision_low_attitude_rule_enabled: bool = True
    decision_annoyance_ignore_threshold: float = 0.6
    decision_low_attitude_trust_threshold: float = 25.0
    decision_low_attitude_sympathy_threshold: float = -0.3
    decision_bot_peer_max_in_row: int = 0
    decision_bot_peer_cooldown_seconds: float = 0.0
    decision_bot_peer_max_per_hour: int = 20


_TEXT_KEYS = (
    "work_rules",
    "timezone",
    "vpn_profile",
)

settings = Settings()


def _items(raw: Any) -> list[str]:
    values: Iterable[Any] = raw.split(",") if isinstance(raw, str) else raw or ()
    return [text for value in values if (text := str(value).strip())]


def _ids(raw: Any) -> frozenset[int]:
    return frozenset(int(text) for text in _items(raw) if text.lstrip("-").isdigit())


def configure(get_config: Callable[[str, Any], Any]) -> Settings:
    """Apply the plugin's config entry. Owners default to the gateway allowlist."""
    owners = _ids(get_config("owner_ids", []))
    settings.owner_ids = owners or _ids(os.getenv("TELEGRAM_ALLOWED_USERS", ""))
    settings.owner_names = tuple(_items(get_config("owner_names", [])))
    settings.bot_name_aliases = tuple(_items(get_config("bot_names", [])))
    settings.proxy_chat_ids = _ids(get_config("proxy_chat_ids", []))
    settings.guest_tools = OWN_GUEST_TOOLS.union(
        _items(get_config("guest_tools", list(DEFAULT_GUEST_TOOLS)))
    )
    settings.proxy_tools = frozenset(_items(get_config("proxy_tools", [])))
    settings.vpn_for = tuple(_items(get_config("vpn_for", list(DEFAULT_VPN_FOR))))
    settings.vpn_idle_minutes = int(get_config("vpn_idle_minutes", 5) or 5)
    settings.initiative_per_day = int(get_config("initiative_per_day", 2) or 0)
    for key in _TEXT_KEYS:
        setattr(settings, key, str(get_config(key, "") or "").strip())
    settings.decision_reaction_gate_model = str(get_config("gate_model", "") or "")
    return settings
