"""Her brain for the owner's phone: the plugin itself reads it.

These files are loaded apart from the plugin, yet in one process with it: its door
for Telegram is there too (``miniapp/door.py``). Hermes gives the package its name.
"""

from __future__ import annotations

import sys
from importlib import import_module
from pathlib import Path
from typing import Any

from .sources import at_home

_PLUGIN = Path(__file__).resolve().parents[2] / "__init__.py"


def brain(home: str) -> dict[str, Any] | None:
    """None when Hermes has not loaded the plugin here."""
    package = _package()
    if package is None:
        return None
    with at_home(home):
        return import_module(f"{package}.miniapp.scan").brain(Path(home))


def _package() -> str | None:
    found = (name for name, module in list(sys.modules.items()) if _is_ours(module))
    return next(found, None)


def _is_ours(module: Any) -> bool:
    file = getattr(module, "__file__", None)
    return bool(file) and Path(file) == _PLUGIN
