"""The time zone of the chat."""

from __future__ import annotations

import logging
from datetime import datetime, tzinfo
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

logger = logging.getLogger(__name__)


def chat_zone(name: str) -> tzinfo:
    """The configured zone, else the one Hermes is set to, else the machine's."""
    name = name or _hermes_zone()
    if name:
        try:
            return ZoneInfo(name)
        except (ZoneInfoNotFoundError, ValueError):
            logger.warning("unknown timezone %r, using the machine's own", name)
    local = datetime.now().astimezone().tzinfo
    assert local is not None
    return local


def _hermes_zone() -> str:
    """The `timezone` of the Hermes config: one setting for her and Hermes."""
    try:
        from hermes_time import get_timezone_name
    except ImportError:
        return ""
    return get_timezone_name() or ""
