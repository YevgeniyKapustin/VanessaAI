"""Setup the plugin does itself, so that installing it is the whole setup."""

from __future__ import annotations

import logging
import os
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from hermes_cli.config import read_raw_config, save_config
from hermes_constants import get_hermes_home

logger = logging.getLogger(__name__)

# Hermes shows only the first and last 500 characters of a longer block, and the
# chat log, the people and the pictures of a turn are in the middle of ours.
_EVERYWHERE: dict[str, Any] = {
    "hooks.output_spill.max_chars": 60_000,
    # Her words are found and sent inside one hook. Hermes gives it 30 s, and an answer
    # that took longer is replaced by a notice of its own.
    "plugins.hook_callback_timeout": 90,
}
# The gateway copies these into its environment before it loads a plugin, so on
# the first start after the install the file alone comes too late.
_READ_AT_START = {
    "display.busy_input_mode": "HERMES_GATEWAY_BUSY_INPUT_MODE",
    "display.busy_ack_enabled": "HERMES_GATEWAY_BUSY_ACK_ENABLED",
}


def lookup(config: Any, dotted: str) -> Any:
    for key in dotted.split("."):
        config = config.get(key) if isinstance(config, dict) else None
    return config


def write(dotted: str, value: Any) -> None:
    for key in reversed(dotted.split(".")):
        value = {key: value}
    save_config(value, merge_existing=True)


def _is_gateway_of_this_home() -> bool:
    """The environment belongs to the gateway's own home, not to a profile of it."""
    gateway = sys.modules.get("gateway.run")
    return getattr(gateway, "_hermes_home", None) == get_hermes_home()


def set_up_hermes(wanted: Mapping[str, Any], stock: Mapping[str, Any]) -> None:
    """Written once, before the gateway connects; user values stay.

    ``stock``: what the Hermes installer writes, so it is not somebody's choice.
    """
    config = read_raw_config()
    for dotted, value in {**_EVERYWHERE, **wanted}.items():
        if lookup(config, dotted) in (None, stock.get(dotted)):
            write(dotted, value)
            if dotted in _READ_AT_START and _is_gateway_of_this_home():
                os.environ[_READ_AT_START[dotted]] = str(value)
            logger.info("set %s=%s", dotted, value)


def read_rules(path: str) -> str:
    if not path:
        return ""
    try:
        return Path(path).expanduser().read_text(encoding="utf-8").strip()
    except OSError:
        logger.warning("work rules are not readable: %s", path)
        return ""
