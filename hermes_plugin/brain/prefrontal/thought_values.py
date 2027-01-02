"""What stands after the words of her thought: texts, moments and numbers."""

from __future__ import annotations

import re
from html import unescape
from typing import NamedTuple

from ...core.side_lines import value
from .thought_shape import Line

_LENGTH = 300
# She is shown since when an item is hers and may copy it.
_SINCE = re.compile(r"\(\s*since\b[^()]*\)[\s.*_`]*$", re.IGNORECASE)
_PARENTHESES = re.compile(r"\([^()]*\)")
_HASHED = re.compile(r"[#№][ \t]*(\d+)")
_LISTED = re.compile(r"[\s*_`\[]*\d+(?:(?:[\s,;&+]|and\b|и\b)+\d+)*")
_REFERENCE = re.compile(r"#(\d{1,9})(?!\d)[\s.:*_`]*")
# More is no number of hers, and the database would not take it.
_HIGHEST = 10**9


class Part(NamedTuple):
    kind: str
    # Of the item it refers to; 0: none.
    number: int
    text: str


def plain(raw: str) -> str:
    """One value. What she is shown is escaped, and she may copy it."""
    return value(unescape(_SINCE.sub("", raw.rstrip())), _LENGTH)


def referred(text: str) -> tuple[int, str]:
    """The `#12` a value begins with, and the rest of it."""
    found = _REFERENCE.match(text)
    if found is None:
        return 0, text
    return int(found[1]), plain(text[found.end() :])


def numbers(text: str) -> tuple[int, ...]:
    """With `#` or `№` if there are such, else the plain ones it begins with."""
    while (shorter := _PARENTHESES.sub(" ", text)) != text:
        text = shorter
    listed = _LISTED.match(text)
    found = _HASHED.findall(text) or re.findall(r"\d+", listed[0] if listed else "")
    return tuple(dict.fromkeys(n for n in map(int, found) if n < _HIGHEST))


def items(parts: list[Part], kind: str) -> tuple[Line, ...]:
    """Each with the moment that stands right after it."""
    pairs = zip(parts, [*parts[1:], Part("", 0, "")], strict=False)
    found = (_item(part, after) for part, after in pairs if part.kind == kind)
    return tuple(filter(None, found))


def _item(part: Part, after: Part) -> Line | None:
    number, what = referred(plain(part.text))
    # «— (it is played, the matter is closed)»: nothing, and why.
    if not what or not _PARENTHESES.sub("", what).strip(" .,;—–-"):
        return None
    when = _moment(after.text) if after.kind == "when" else ""
    return Line(what, when, part.number or number)


def _moment(raw: str) -> str:
    """Without the bracket left of «(WHEN: …)»."""
    text = plain(raw)
    return text if "(" in text else text.rstrip(")")
