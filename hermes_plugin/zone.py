"""The time zone of the chat."""

from __future__ import annotations

import logging
from datetime import datetime, tzinfo
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

logger = logging.getLogger(__name__)


def chat_zone(name: str) -> tzinfo:
    """The configured zone, else the zone of the machine."""
    if name:
        try:
            return ZoneInfo(name)
        except (ZoneInfoNotFoundError, ValueError):
            logger.warning("unknown timezone %r, using the machine's own", name)
    local = datetime.now().astimezone().tzinfo
    assert local is not None
    return local
