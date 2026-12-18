"""Her default names from ``gate.yaml`` and the YAML loader of the config folder."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

from hermes_yaml import safe_load

from .settings import settings

_DIR = Path(__file__).parent


def load_yaml(name: str) -> dict[str, Any]:
    return safe_load((_DIR / name).read_text(encoding="utf-8")) or {}


@lru_cache(maxsize=1)
def _default_bot_names() -> tuple[str, ...]:
    return tuple(str(item) for item in load_yaml("gate.yaml")["default_bot_names"])


def get_bot_name_aliases() -> tuple[str, ...]:
    return (*_default_bot_names(), *settings.bot_name_aliases)
