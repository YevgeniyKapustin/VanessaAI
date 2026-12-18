"""The YAML loader of the config folder."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from hermes_yaml import safe_load

_DIR = Path(__file__).parent


def load_yaml(name: str) -> dict[str, Any]:
    return safe_load((_DIR / name).read_text(encoding="utf-8")) or {}
