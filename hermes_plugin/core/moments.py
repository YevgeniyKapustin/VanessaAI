"""A moment her model names, in her local time."""

from __future__ import annotations

import re
from datetime import datetime, timedelta, tzinfo

_FULL = re.compile(r"(\d{4}-\d{2}-\d{2})[ T]+(\d{1,2}:\d{2})")
_HOUR = re.compile(r"\d{1,2}:\d{2}")


def moment(text: str, zone: tzinfo) -> float | None:
    """`YYYY-MM-DD HH:MM` anywhere in the text; None when there is no such one."""
    found = _FULL.search(text)
    if found is None:
        return None
    try:
        local = datetime.fromisoformat(f"{found[1]}T{found[2].zfill(5)}")
    except ValueError:
        return None
    return local.replace(tzinfo=zone).timestamp()


def moment_ahead(text: str, zone: tzinfo, now: float) -> float | None:
    """The same, and a bare `HH:MM` is the next one to come."""
    if not _HOUR.fullmatch(text):
        return moment(text, zone)
    local = datetime.fromtimestamp(now, zone)
    at = moment(f"{local:%Y-%m-%d} {text}", zone)
    if at is not None and at <= now:
        return moment(f"{local + timedelta(days=1):%Y-%m-%d} {text}", zone)
    return at
