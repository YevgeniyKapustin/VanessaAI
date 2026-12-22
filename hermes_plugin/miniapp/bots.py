"""The bots of this gateway: every profile has its own token, owners and readers."""

from __future__ import annotations

import contextlib
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ..config.settings import ids

_PLUGIN = "vanessa"


@dataclass(frozen=True, slots=True)
class Bot:
    home: Path
    owners: frozenset[int]
    readers: frozenset[int]
    token: str = field(repr=False)


def bots() -> Iterator[Bot]:
    from agent.secret_scope import build_profile_secret_scope
    from hermes_cli.profiles import profiles_to_serve

    for _, home in profiles_to_serve(multiplex=True):
        secrets = build_profile_secret_scope(home)
        token = secrets.get("TELEGRAM_BOT_TOKEN")
        own = _settings(home)
        owners = ids(own.get("owner_ids")) or ids(
            secrets.get("TELEGRAM_ALLOWED_USERS", "")
        )
        if token and owners:
            yield Bot(home, owners, ids(own.get("page_readers")), token)


def page_url() -> str | None:
    """Where the dashboard is open to the world; Telegram takes only https."""
    from hermes_constants import get_default_hermes_root

    dashboard = _config(get_default_hermes_root()).get("dashboard") or {}
    site = str(dashboard.get("public_url") or "").rstrip("/")
    if not site.startswith("https://"):
        return None
    return f"{site}/dashboard-plugins/{_PLUGIN}/web/app.html"


def _settings(home: Path) -> dict[str, Any]:
    entries = (_config(home).get("plugins") or {}).get("entries") or {}
    entry = entries.get(_PLUGIN) or {}
    return entry.get("settings") or entry.get("config") or {}


def _config(home: Path) -> dict[str, Any]:
    from hermes_cli.config import load_config_readonly

    with _at(home):
        return load_config_readonly() or {}


@contextlib.contextmanager
def _at(home: Path) -> Iterator[None]:
    from hermes_constants import reset_hermes_home_override, set_hermes_home_override

    token = set_hermes_home_override(home)
    try:
        yield
    finally:
        reset_hermes_home_override(token)
