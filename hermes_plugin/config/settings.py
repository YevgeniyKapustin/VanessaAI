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
    {
        "vanessa_archive",
        "vanessa_schedule",
        "vanessa_ask_owner",
        "vanessa_meanwhile",
    }
)


@dataclass(slots=True)
class Settings:
    owner_ids: frozenset[int] = frozenset()
    owner_names: tuple[str, ...] = ()
    proxy_chat_ids: frozenset[int] = frozenset()
    # Chats she reads only when called, and what calls her besides `name`.
    on_call_chats: frozenset[int] = frozenset()
    call_names: tuple[str, ...] = ()
    guest_tools: frozenset[str] = OWN_GUEST_TOOLS.union(DEFAULT_GUEST_TOOLS)
    proxy_tools: frozenset[str] = frozenset()

    # Her name and a file with another persona: one plugin can live as somebody else.
    name: str = "Vanessa"
    persona: str = ""
    # A file with rules for work tasks: shown to those who may use every tool.
    work_rules: str = ""
    timezone: str = ""
    # Where her body in VRChat comes to, on this machine alone; 0: she has none.
    vrchat_port: int = 0
    vpn_profile: str = ""
    vpn_for: tuple[str, ...] = DEFAULT_VPN_FOR
    vpn_idle_minutes: int = 5

    # Traits of her life, on or off per profile.
    reflection: bool = True  # her nights
    memory: bool = True  # notes and portraits of people
    activity: bool = True  # her thoughts and what she does by herself
    other_chats: bool = True  # what she said elsewhere lately
    stickers: bool = True  # her own pack, with her face

    session_window_size: int = 20

    decision_bot_peer_max_in_row: int = 0
    decision_bot_peer_cooldown_seconds: float = 0.0
    decision_bot_peer_max_per_hour: int = 20


_TEXT_KEYS = (
    "persona",
    "work_rules",
    "timezone",
    "vpn_profile",
)
_ALLOWED = "TELEGRAM_ALLOWED_USERS"
_TRAITS = ("reflection", "memory", "activity", "other_chats", "stickers")

settings = Settings()


def _items(raw: Any) -> list[str]:
    values: Iterable[Any] = raw.split(",") if isinstance(raw, str) else raw or ()
    return [text for value in values if (text := str(value).strip())]


def _flag(raw: Any) -> bool:
    """A trait is on unless the setting says off."""
    if raw is None:
        return True
    if isinstance(raw, str):
        return raw.strip().lower() not in ("false", "no", "off", "0", "")
    return bool(raw)


def ids(raw: Any) -> frozenset[int]:
    return frozenset(int(text) for text in _items(raw) if text.lstrip("-").isdigit())


def _allowlist() -> str:
    """Of this very profile: the process environment is the main profile's."""
    from agent.secret_scope import build_profile_secret_scope
    from hermes_constants import get_hermes_home

    own = build_profile_secret_scope(get_hermes_home())
    return own.get(_ALLOWED) or os.getenv(_ALLOWED, "")


def configure(get_config: Callable[[str, Any], Any]) -> Settings:
    """Apply the plugin's config entry. Owners default to the gateway allowlist."""
    owners = ids(get_config("owner_ids", []))
    settings.owner_ids = owners or ids(_allowlist())
    settings.owner_names = tuple(_items(get_config("owner_names", [])))
    settings.proxy_chat_ids = ids(get_config("proxy_chat_ids", []))
    settings.on_call_chats = ids(get_config("on_call_chats", []))
    settings.call_names = tuple(_items(get_config("call_names", [])))
    settings.guest_tools = OWN_GUEST_TOOLS.union(
        _items(get_config("guest_tools", list(DEFAULT_GUEST_TOOLS)))
    )
    settings.proxy_tools = frozenset(_items(get_config("proxy_tools", [])))
    settings.vpn_for = tuple(_items(get_config("vpn_for", list(DEFAULT_VPN_FOR))))
    settings.vpn_idle_minutes = int(get_config("vpn_idle_minutes", 5) or 5)
    settings.vrchat_port = int(get_config("vrchat_port", 0) or 0)
    settings.name = str(get_config("name", "") or "").strip() or "Vanessa"
    for key in _TEXT_KEYS:
        setattr(settings, key, str(get_config(key, "") or "").strip())
    for key in _TRAITS:
        setattr(settings, key, _flag(get_config(key, None)))
    # The old name: a profile that turned it off stays off.
    settings.activity = settings.activity and _flag(get_config("free_time", None))
    return settings
