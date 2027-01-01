"""A moment her model names, in her local time."""

from __future__ import annotations

import re
from datetime import datetime, timedelta, tzinfo

_FULL = re.compile(r"(\d{4}-\d{2}-\d{2})[ T]+(\d{1,2}:\d{2})")
_HOUR = re.compile(r"\d{1,2}:\d{2}")
# People here write dates so, with the year or without it.
_DOTTED = re.compile(
    r"(?<![\d.])(\d{1,2})\.(\d{1,2})(?:\.(\d{4}))?[ ,T]+(\d{1,2}:\d{2})"
)
_HALF_YEAR = timedelta(days=183).total_seconds()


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
    """The same, and `DD.MM HH:MM`; a bare `HH:MM` is the next one to come."""
    if not _HOUR.fullmatch(text):
        full = moment(text, zone)
        return _dotted(text, zone, now) if full is None else full
    local = datetime.fromtimestamp(now, zone)
    at = moment(f"{local:%Y-%m-%d} {text}", zone)
    if at is not None and at <= now:
        return moment(f"{local + timedelta(days=1):%Y-%m-%d} {text}", zone)
    return at


def _dotted(text: str, zone: tzinfo, now: float) -> float | None:
    """Without a year it is this one, or the next when long past."""
    found = _DOTTED.search(text)
    if found is None:
        return None
    day, month, year, hour = found.groups()
    date = f"{int(month):02}-{int(day):02} {hour}"
    if year:
        return moment(f"{year}-{date}", zone)
    this = datetime.fromtimestamp(now, zone).year
    at = moment(f"{this}-{date}", zone)
    if at is not None and now - at > _HALF_YEAR:
        return moment(f"{this + 1}-{date}", zone)
    return at
