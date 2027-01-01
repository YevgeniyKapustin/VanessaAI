"""The items of her mind as she reads them, the same words everywhere."""

from __future__ import annotations

from datetime import date, datetime, tzinfo
from html import escape

from ...spinal_cord.signal import is_group
from ..hippocampus.intentions import Elsewhere, Held

_WORDS = {"mean": "MEAN TO", "wait": "WAITING FOR"}


def item(held: Held, zone: tzinfo, now: float) -> str:
    if held.kind == "doing":
        return f"DOING: {plain(held.what)}"
    since = _day(held.since, zone)
    older = f" (since {since})" if since < _day(now, zone) else ""
    word = _WORDS[held.kind]
    return f"#{held.number} {word}: {plain(held.what)}{_when(held, zone)}{older}"


def other(found: Elsewhere, zone: tzinfo) -> str:
    held = found.held
    what = f"{plain(held.what)}{_when(held, zone)}"
    return f"- #{held.number} {_place(found)}: {what}"


def plain(text: str) -> str:
    return escape(text, quote=False)


def _when(held: Held, zone: tzinfo) -> str:
    """In the very form she is asked to write: she copies it."""
    if not held.moment:
        return ""
    return f". WHEN: {datetime.fromtimestamp(held.moment, zone):%Y-%m-%d %H:%M}"


def _day(at: float, zone: tzinfo) -> date:
    return datetime.fromtimestamp(at, zone).date()


def _place(found: Elsewhere) -> str:
    if not found.held.chat_id:
        return "for yourself"
    if is_group(found.held.chat_id):
        return f"in the group «{plain(found.title or 'untitled')}»"
    return f"in private with {plain(found.person or '?')}"
